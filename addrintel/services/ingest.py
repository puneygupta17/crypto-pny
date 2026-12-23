"""Import one source: fetch, snapshot, parse, validate, check, apply."""

import hashlib
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from addrintel.domain.claim import make_claim
from addrintel.storage import repository as repo

ETHEREUM = 1
# Refuse a run that has lost more than 20% of the source's active claims.
MIN_KEPT = 0.8


@dataclass
class ImportReport:
    source: str
    run_id: int
    status: str = "failed"
    added: int = 0
    unchanged: int = 0
    withdrawn: int = 0
    rejected: list[tuple[int, str, str]] = field(default_factory=list)  # line, value, reason
    position: str = "line"  # what the number in `rejected` counts
    # Valid listings that are out of scope, such as other chains: reason -> count.
    skipped: Counter = field(default_factory=Counter)
    error: str | None = None


def import_source(db, source, snapshot_dir: str | Path, *, force: bool = False) -> ImportReport:
    """Run one import. Failures are recorded and returned, not raised."""
    # Committed on its own, so that a failed run still leaves a record.
    with db:
        source_id = repo.save_source(db, source.name, source.url, source.default_confidence)
        run_id = repo.start_run(db, source_id)
    report = ImportReport(source.name, run_id)
    report.position = getattr(source, "position", report.position)
    digest = None

    try:
        data = source.fetch()
        digest = _save_snapshot(data, Path(snapshot_dir) / source.name, source.extension)
        claims = _validate(source, data, report)
        _check_size(len(claims), repo.count_active_labels(db, source_id), force)

        with db:  # all of this is applied, or none of it
            for claim in claims:
                result = repo.save_label(
                    db,
                    address_id=repo.save_address(db, ETHEREUM, claim.address),
                    source_id=source_id,
                    category=claim.category,
                    confidence=claim.confidence,
                    source_ref=claim.source_ref,
                    note=claim.note,
                    run_id=run_id,
                )
                setattr(report, result, getattr(report, result) + 1)
            report.withdrawn = repo.withdraw_missing(db, source_id, run_id)
            report.status = "succeeded"
            _record(db, report, digest)
    except Exception as error:  # one bad source must not stop the others
        report.status = "failed"
        report.added = report.unchanged = report.withdrawn = 0  # rolled back
        report.error = str(error) or type(error).__name__
        with db:
            _record(db, report, digest)
    return report


def _save_snapshot(data: bytes, folder: Path, extension: str) -> str:
    """Keep exactly what was imported, named by its SHA-256."""
    digest = hashlib.sha256(data).hexdigest()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{digest}.{extension}").write_bytes(data)
    return digest


def _validate(source, data: bytes, report: ImportReport) -> list:
    claims = {}
    for line, record in source.parse(data):
        if "skip" in record:
            report.skipped[record["skip"]] += 1
            continue
        try:
            if "error" in record:
                raise ValueError(record["error"])
            claim = make_claim(record, source.default_confidence)
            if (claim.address, claim.category) in claims:
                raise ValueError("repeats an earlier line")
            claims[claim.address, claim.category] = claim
        except ValueError as error:
            report.rejected.append((line, record.get("address", ""), str(error)))
    return list(claims.values())


def _check_size(new: int, previous: int, force: bool) -> None:
    if new == 0:
        raise ValueError("no valid claims")
    if new < previous * MIN_KEPT and not force:
        raise ValueError(
            f"only {new} valid claims, down from {previous}; use --force if this is expected"
        )


def _record(db, report: ImportReport, digest: str | None) -> None:
    for line, value, reason in report.rejected:
        repo.add_rejected(db, report.run_id, value, f"{report.position} {line}: {reason}")
    repo.finish_run(
        db, report.run_id, report.status, snapshot_sha256=digest, added=report.added,
        unchanged=report.unchanged, withdrawn=report.withdrawn,
        rejected=len(report.rejected), error=report.error,
    )

"""Claims typed in or uploaded by the person using the website.

They have their own source, so an import from a file or a download never
withdraws them. Each change is recorded as a run, which gives it a date.
"""

import csv

from addrintel.domain.claim import make_claim
from addrintel.services.ingest import ETHEREUM, ImportReport
from addrintel.sources.manual import ManualCsv
from addrintel.storage import repository as repo

SOURCE = "website"
MAX_ADDRESSES = 1000  # per submission
MAX_CSV_BYTES = 2_000_000
MAX_CSV_ROWS = 10_000


def add_claims(db, addresses: list[str], **details: str) -> ImportReport:
    """Make the same claim about each address.

    `details` holds category, confidence, source_ref and note. Bad addresses are
    reported and the good ones are still saved. Raise ValueError if the whole
    submission is unusable.
    """
    if not addresses:
        raise ValueError("enter at least one address")
    if len(addresses) > MAX_ADDRESSES:
        raise ValueError(f"at most {MAX_ADDRESSES} addresses at a time")

    claims, rejected = {}, []
    for number, address in enumerate(addresses, 1):
        try:
            claim = make_claim({**details, "address": address}, "medium")
            claims[claim.address] = claim
        except ValueError as error:
            rejected.append((number, address, str(error)))
    return _save(db, claims.values(), rejected, "entry")


def add_csv(db, data: bytes) -> ImportReport:
    """Add the claims in a CSV file with the same columns as the manual one.

    Unlike an import, this never withdraws claims that are missing from the
    file. Raise ValueError if the whole file is unusable.
    """
    if len(data) > MAX_CSV_BYTES:
        raise ValueError(f"the file is larger than {MAX_CSV_BYTES // 1_000_000} MB")
    try:
        rows = []
        for row in ManualCsv("upload").parse(data):
            rows.append(row)
            if len(rows) > MAX_CSV_ROWS:
                raise ValueError(f"at most {MAX_CSV_ROWS:,} rows at a time")
    except UnicodeDecodeError:
        raise ValueError("the file is not UTF-8 text; save it as CSV UTF-8") from None
    except csv.Error as error:
        raise ValueError(f"the file is not valid CSV: {error}") from None
    if not rows:
        raise ValueError("the file has no rows")

    claims, rejected = {}, []
    for line, record in rows:
        try:
            if "error" in record:
                raise ValueError(record["error"])
            claim = make_claim(record, ManualCsv.default_confidence)
            if (claim.address, claim.category) in claims:
                raise ValueError("repeats an earlier line")
            claims[claim.address, claim.category] = claim
        except ValueError as error:
            rejected.append((line, record.get("address", ""), str(error)))
    return _save(db, claims.values(), rejected, "line")


def _save(db, claims, rejected: list, position: str) -> ImportReport:
    """Save the claims as one run, all or none."""
    report = ImportReport(SOURCE, run_id=0, position=position, rejected=rejected)
    if not claims:
        return report  # nothing to save, so no run

    with db:
        source_id = repo.save_source(db, SOURCE, "added on the website", "medium")
        report.run_id = repo.start_run(db, source_id)
        for claim in claims:
            result = repo.save_label(
                db,
                address_id=repo.save_address(db, ETHEREUM, claim.address),
                source_id=source_id,
                category=claim.category,
                confidence=claim.confidence,
                source_ref=claim.source_ref,
                note=claim.note,
                run_id=report.run_id,
            )
            setattr(report, result, getattr(report, result) + 1)
        for number, value, reason in rejected:
            repo.add_rejected(db, report.run_id, value, f"{position} {number}: {reason}")
        repo.finish_run(
            db, report.run_id, "succeeded", added=report.added,
            unchanged=report.unchanged, rejected=len(rejected),
        )
    report.status = "succeeded"
    return report


def withdraw_claim(db, label_id: int) -> None:
    """Withdraw a claim made on the website. It stays as history.

    Claims from other sources cannot be withdrawn here: the next import would
    simply add them again.
    """
    with db:  # raising inside rolls the new run back
        source_id = repo.save_source(db, SOURCE, "added on the website", "medium")
        run_id = repo.start_run(db, source_id)
        if not repo.withdraw_label(db, label_id, source_id, run_id):
            raise ValueError("that claim cannot be withdrawn here")
        repo.finish_run(db, run_id, "succeeded", withdrawn=1)

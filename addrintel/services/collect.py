"""Claims typed in by the person using the website.

They have their own source, so an import from a file or a download never
withdraws them. Each change is recorded as a run, which gives it a date.
"""

from addrintel.domain.claim import make_claim
from addrintel.services.ingest import ETHEREUM, ImportReport
from addrintel.storage import repository as repo

SOURCE = "website"
MAX_ADDRESSES = 1000  # per submission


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

    report = ImportReport(SOURCE, run_id=0, position="entry", rejected=rejected)
    if not claims:
        return report  # nothing to save, so no run

    with db:
        source_id = repo.save_source(db, SOURCE, "added on the website", "medium")
        report.run_id = repo.start_run(db, source_id)
        for claim in claims.values():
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
        report.status = "succeeded"
        for number, value, reason in rejected:
            repo.add_rejected(db, report.run_id, value, f"entry {number}: {reason}")
        repo.finish_run(
            db, report.run_id, report.status, added=report.added,
            unchanged=report.unchanged, rejected=len(rejected),
        )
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

"""The overview: what has been collected so far."""

from dataclasses import dataclass

from addrintel.services.ingest import ETHEREUM
from addrintel.storage import repository as repo


@dataclass
class Overview:
    addresses: int  # with at least one active claim
    claims: int  # active
    several_categories: int  # addresses whose active claims differ in category
    checked: int  # addresses whose account type has been looked up
    categories: list  # code and claims, riskiest first, including empty ones
    sources: list  # name, claims, last_success, last_status
    runs: list  # the latest few


def overview(db) -> Overview:
    totals = repo.totals(db, ETHEREUM)
    return Overview(
        addresses=totals["addresses"],
        claims=totals["claims"],
        several_categories=totals["several_categories"],
        checked=repo.count_checked(db, ETHEREUM),
        categories=repo.claims_by_category(db, ETHEREUM),
        sources=repo.source_summary(db, ETHEREUM),
        runs=repo.recent_runs(db, 5),
    )

"""Answer "what is this address, and why do we think so?"."""

from dataclasses import dataclass

from addrintel.domain.address import check_address
from addrintel.services.ingest import ETHEREUM
from addrintel.storage import repository as repo


@dataclass
class LookupResult:
    address: str  # lowercase
    active: list  # claims that stand now, riskiest first
    withdrawn: list  # history: claims their source no longer makes
    account_type: str | None = None  # None until it has been checked
    checked_at: str | None = None


def lookup(db, address: str) -> LookupResult:
    """Everything stored about an address. Raise ValueError if it is not one."""
    address = address.strip()  # pasted text often carries spaces
    result = check_address(address)
    if result == "invalid":
        raise ValueError("not an Ethereum address: expected 0x and 40 hex characters")
    if result == "bad_checksum":
        raise ValueError(
            "checksum does not match: a character may be mistyped, so check the address"
        )

    claims = repo.labels_for(db, ETHEREUM, address)
    found = LookupResult(
        address.lower(),
        active=[c for c in claims if c["withdrawn_at"] is None],
        withdrawn=[c for c in claims if c["withdrawn_at"] is not None],
    )
    stored = repo.get_address(db, ETHEREUM, address)
    if stored and stored["account_type"] != "unchecked":
        found.account_type = stored["account_type"]
        found.checked_at = stored["checked_at"]
    return found

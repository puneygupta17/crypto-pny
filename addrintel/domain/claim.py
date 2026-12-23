"""What makes a record from any source acceptable. Pure rules only."""

from dataclasses import dataclass

from addrintel.domain.address import check_address

CATEGORIES = ("sanctioned", "scam", "mixer", "exchange", "contract")
CONFIDENCES = ("low", "medium", "high")


@dataclass(frozen=True)
class Claim:
    """One source saying one thing about one address."""

    address: str  # lowercase
    category: str
    confidence: str
    source_ref: str
    note: str | None


def make_claim(record: dict[str, str], default_confidence: str) -> Claim:
    """Validate a raw record. Raise ValueError with the reason if it is bad."""
    address = record.get("address", "")
    result = check_address(address)
    if result in ("invalid", "bad_checksum"):
        raise ValueError(f"address is {result}")

    category = record.get("category", "").lower()
    if category not in CATEGORIES:
        raise ValueError(f"unknown category {category!r}")

    confidence = record.get("confidence", "").lower() or default_confidence
    if confidence not in CONFIDENCES:
        raise ValueError(f"unknown confidence {confidence!r}")

    source_ref = record.get("source_ref", "")
    if not source_ref:
        raise ValueError("source_ref is empty")

    return Claim(
        address.lower(), category, confidence, source_ref, record.get("note") or None
    )

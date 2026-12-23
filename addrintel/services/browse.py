"""Search and filter the active claims."""

import re
from dataclasses import asdict, dataclass

from addrintel.domain.account import DESCRIPTIONS
from addrintel.domain.claim import CATEGORIES, CONFIDENCES
from addrintel.services.ingest import ETHEREUM
from addrintel.storage import repository as repo

MAX_TEXT = 200
# The start of an address, up to a whole one. This can use the address index.
_PREFIX = re.compile(r"0x[0-9a-f]{0,40}")


@dataclass(frozen=True)
class Filters:
    """What to look for. An empty value means "any"."""

    q: str = ""
    category: str = ""
    source: str = ""
    confidence: str = ""
    account_type: str = ""

    def chosen(self) -> dict[str, str]:
        """Only the filters in use."""
        return {name: value for name, value in asdict(self).items() if value}


def make_filters(db, values) -> Filters:
    """Read filters from a mapping of strings. Raise ValueError on unknown values."""
    filters = Filters(**{name: values.get(name, "").strip() for name in asdict(Filters())})
    if len(filters.q) > MAX_TEXT or "\0" in filters.q:
        raise ValueError(f"search for at most {MAX_TEXT} ordinary characters")
    allowed = {
        "category": CATEGORIES,
        "confidence": CONFIDENCES,
        "account_type": DESCRIPTIONS,
        "source": repo.source_names(db),
    }
    for name, options in allowed.items():
        value = getattr(filters, name)
        if value and value not in options:
            raise ValueError(f"unknown {name.replace('_', ' ')}")
    return filters


def count(db, filters: Filters) -> int:
    return repo.count_claims(db, ETHEREUM, **_conditions(filters))


def search(db, filters: Filters, *, limit: int = -1, offset: int = 0):
    """Matching claims, oldest first, read row by row. A limit of -1 means all."""
    return repo.find_claims(
        db, ETHEREUM, limit=limit, offset=offset, **_conditions(filters)
    )


def looks_like_address(text: str) -> bool:
    return bool(_PREFIX.fullmatch(text.lower()))


def _conditions(filters: Filters) -> dict[str, str]:
    """Search by prefix when the text starts like an address, else anywhere."""
    chosen = filters.chosen()
    text = chosen.pop("q", "")
    if looks_like_address(text):
        if len(text) > 2:  # a bare "0x" matches every address
            chosen["prefix"] = text.lower()
    elif text:
        chosen["text"] = text
    return chosen

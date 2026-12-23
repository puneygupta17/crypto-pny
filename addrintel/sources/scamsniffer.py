"""Adapter for the address list in Scam Sniffer's open database (GPL-3.0).

Scam Sniffer stopped updating this list in February 2024; only their list of
domains is still maintained. The claims are therefore low confidence.
GPL-3.0 allows private use. Passing the data on to others brings obligations.
"""

import json

from addrintel.sources.http import get
from addrintel.sources.merge import group_by_address


class ScamSniffer:
    name = "scamsniffer"
    url = (
        "https://raw.githubusercontent.com/scamsniffer/scam-database/"
        "main/blacklist/address.json"
    )
    default_confidence = "low"
    extension = "json"
    position = "entry"

    def fetch(self) -> bytes:
        return get(self.url)

    def parse(self, data: bytes):
        """Yield (entry number, record). Raise ValueError if the file is unusable."""
        entries = json.loads(data.decode("utf-8-sig"))
        if not isinstance(entries, list):
            raise ValueError("expected a list of addresses")

        found = []
        for number, address in enumerate(entries, start=1):
            if isinstance(address, str):
                found.append((address.strip(), number))
            else:
                yield number, {"error": "entry is not text"}

        for address, numbers in group_by_address(found).values():
            yield numbers[0], {
                "address": address,
                "category": "scam",
                "source_ref": "Scam Sniffer blacklist/address.json",
                "note": "list not updated since February 2024",
            }

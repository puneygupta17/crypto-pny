"""Adapter for the MyEtherWallet address darklist (MIT licence).

Community reports, mostly from 2017-2018 and not updated since November 2020,
so the claims are low confidence.
"""

import json

from addrintel.sources.http import get
from addrintel.sources.merge import group_by_address


class MewDarklist:
    name = "mew_darklist"
    url = (
        "https://raw.githubusercontent.com/MyEtherWallet/ethereum-lists/"
        "master/src/addresses/addresses-darklist.json"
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
            raise ValueError("expected a list of entries")

        found = []
        for number, entry in enumerate(entries, start=1):
            if not isinstance(entry, dict) or not isinstance(entry.get("address"), str):
                yield number, {"error": "entry has no address"}
                continue
            found.append((entry["address"].strip(), (number, entry)))

        for address, listings in group_by_address(found).values():
            number = listings[0][0]
            comments = dict.fromkeys(  # unique, in file order
                str(entry.get("comment") or "").strip() for _, entry in listings
            )
            dates = sorted({str(e["date"]) for _, e in listings if e.get("date")})
            yield number, {
                "address": address,
                "category": "scam",
                "source_ref": "MyEtherWallet addresses-darklist.json"
                + (f", dated {', '.join(dates)}" if dates else ""),
                "note": "; ".join(c for c in comments if c),
            }

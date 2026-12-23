"""Adapter for the OFAC Specially Designated Nationals (SDN) list, XML format.

A work of the US government, so not under copyright (17 U.S.C. 105).
The list is not exhaustive: an address that is missing is not thereby safe.
"""

from defusedxml.ElementTree import fromstring

from addrintel.sources.http import get
from addrintel.sources.merge import group_by_address

ID_PREFIX = "Digital Currency Address - "

# What each OFAC currency tag means. A tag that is in none of these is rejected,
# so that a new one is noticed and mapped by a person.
ETHEREUM_TAGS = {"ETH"}
# Tokens exist on several chains and the tag does not say which. The address
# format decides: 0x... is stored as Ethereum, anything else (Tron, Bitcoin) is not.
TOKEN_TAGS = {"USDC", "USDT"}
# Known chains that are not Ethereum (chain_id 1). Some of them also use 0x
# addresses, but a listing for that chain says nothing about Ethereum.
OTHER_CHAIN_TAGS = {
    "ARB", "BCH", "BNB", "BSC", "BSV", "BTG", "DASH", "DOGE", "ETC",
    "LTC", "SOL", "TRX", "XBT", "XMR", "XRP", "XVG", "ZEC",
}


class OfacSdn:
    name = "ofac_sdn"
    url = "https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/SDN.XML"
    default_confidence = "high"
    extension = "xml"
    position = "SDN entry"

    def fetch(self) -> bytes:
        return get(self.url)

    def parse(self, data: bytes):
        """Yield (SDN entry uid, record). Raise ValueError if the file is unusable."""
        root = fromstring(data)
        namespace, _, tag = root.tag.rpartition("}")
        if tag != "sdnList":
            raise ValueError(f"not an SDN list: root element is {tag!r}")
        ns = namespace + "}" if namespace else ""

        ethereum = []
        for entry in root.iter(f"{ns}sdnEntry"):
            uid = int(entry.findtext(f"{ns}uid") or 0)
            programs = [p.text for p in entry.iter(f"{ns}program") if p.text]
            for item in entry.iter(f"{ns}id"):
                id_type = (item.findtext(f"{ns}idType") or "").strip()
                if not id_type.startswith(ID_PREFIX):
                    continue
                currency = id_type.removeprefix(ID_PREFIX).strip()
                address = (item.findtext(f"{ns}idNumber") or "").strip()

                if currency in ETHEREUM_TAGS or (
                    currency in TOKEN_TAGS and address.lower().startswith("0x")
                ):
                    ethereum.append((address, (uid, currency, programs)))
                elif currency in TOKEN_TAGS:
                    yield uid, {"skip": f"{currency} on a non-Ethereum address"}
                elif currency in OTHER_CHAIN_TAGS:
                    yield uid, {"skip": f"{currency} is not Ethereum"}
                else:
                    yield uid, {
                        "address": address,
                        "error": f"unmapped OFAC currency tag {currency!r}",
                    }

        for address, listings in group_by_address(ethereum).values():
            uids = sorted({uid for uid, _, _ in listings})
            tags = sorted({currency for _, currency, _ in listings})
            programs = sorted({p for _, _, names in listings for p in names})
            # No names of people or organisations: the entry number leads to them.
            yield uids[0], {
                "address": address,
                "category": "sanctioned",
                "source_ref": f"OFAC SDN entry {', '.join(map(str, uids))}",
                "note": f"programs: {', '.join(programs)}; OFAC tags: {', '.join(tags)}",
            }

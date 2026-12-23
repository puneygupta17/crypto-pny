"""The sources that are fetched from the internet, by name."""

from addrintel.sources.mew import MewDarklist
from addrintel.sources.ofac import OfacSdn
from addrintel.sources.scamsniffer import ScamSniffer

DOWNLOADED = {source.name: source for source in (OfacSdn, MewDarklist, ScamSniffer)}

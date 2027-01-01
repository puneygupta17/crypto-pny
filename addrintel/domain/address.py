"""Pure address rules: no files, network or database here."""

import re

from eth_utils import keccak

# "0x" followed by exactly 40 hex characters (20 bytes).
_SHAPE = re.compile(r"0x[0-9a-fA-F]{40}")

# An address inside longer text, but not the start of a longer hex string.
_INSIDE = re.compile(r"0[xX]([0-9a-fA-F]{40})(?![0-9a-fA-F])")
_BARE = re.compile(r"[0-9a-fA-F]{40}")


def tidy_address(text: str) -> str:
    """Forgive how an address was pasted: quotes, punctuation, no "0x", a link.

    Only the wrapping changes, never the 40 characters, so the checksum still
    catches typos. Text holding two different addresses is left alone.
    """
    text = text.strip().strip("\"'`<>()[]{}.,;:").strip()
    if _BARE.fullmatch(text):
        return "0x" + text
    found = set(_INSIDE.findall(text))
    return "0x" + found.pop() if len(found) == 1 else text


def check_address(address: str) -> str:
    """Return 'invalid', 'no_checksum', 'valid' or 'bad_checksum' (EIP-55)."""
    if not _SHAPE.fullmatch(address):
        return "invalid"

    body = address[2:]
    # One case throughout means the writer did not encode a checksum.
    if body == body.lower() or body == body.upper():
        return "no_checksum"

    return "valid" if body == _checksum_case(body.lower()) else "bad_checksum"


def _checksum_case(body: str) -> str:
    """Capitalise a lowercase address body as EIP-55 prescribes."""
    # The hash is of the 40 characters as text, not of the 20 bytes they encode.
    digest = keccak(text=body).hex()
    # Character i is uppercase when hash digit i is 8 or more.
    return "".join(
        ch.upper() if int(digest[i], 16) >= 8 else ch for i, ch in enumerate(body)
    )

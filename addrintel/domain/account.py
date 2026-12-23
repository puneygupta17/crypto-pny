"""Pure account-type rules: no files, network or database here."""

import re

# EIP-7702 delegation designator: 0xef0100 followed by a 20-byte address,
# 23 bytes in all. https://eips.ethereum.org/EIPS/eip-7702
_DELEGATION = re.compile(r"0xef0100[0-9a-f]{40}")
_HEX_BYTES = re.compile(r"0x(?:[0-9a-f]{2})*")

# What each stored account_type means. 'eoa' is only "no code when checked":
# an unused address, or a contract not yet deployed there, looks the same.
DESCRIPTIONS = {
    "unchecked": "not checked yet",
    "eoa": "no code when checked (an EOA, or an unused or not-yet-deployed contract address)",
    "contract": "contract (has code)",
    "delegated": "EOA delegating to a contract (EIP-7702)",
}


def classify_code(code: str) -> str:
    """Turn an eth_getCode result into 'eoa', 'contract' or 'delegated'.

    Raise ValueError if it is not hex bytes, so junk is never read as a type.
    """
    text = code.lower() if isinstance(code, str) else ""
    if not _HEX_BYTES.fullmatch(text):
        raise ValueError("code is not a 0x-prefixed string of hex bytes")
    if text == "0x":
        return "eoa"
    if _DELEGATION.fullmatch(text):
        return "delegated"
    return "contract"

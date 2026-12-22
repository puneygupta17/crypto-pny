"""Pure address rules: no files, network or database here."""


def check_address(address: str) -> str:
    """Return 'invalid', 'no_checksum', 'valid' or 'bad_checksum' (EIP-55).

    Hints: eth_utils.keccak(text=...).hex() gives the hash as hex;
    int(ch, 16) turns a hex character into a number.
    """
    raise NotImplementedError("your exercise")

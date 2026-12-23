"""Join repeated listings of one address, so a source makes one claim about it."""

from addrintel.domain.address import check_address


def group_by_address(items):
    """Group (address, detail) pairs. Return {key: (address, [details])}.

    Valid addresses are grouped ignoring letter case. An invalid one keeps its
    exact spelling, so that it is still reported as rejected.
    """
    groups = {}
    for address, detail in items:
        valid = check_address(address) not in ("invalid", "bad_checksum")
        key = address.lower() if valid else address
        groups.setdefault(key, (address, []))[1].append(detail)
    return groups

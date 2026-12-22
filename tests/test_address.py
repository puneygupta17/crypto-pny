import pytest

from addrintel.domain.address import check_address


# Delete this marker once you have written check_address.
@pytest.mark.xfail(raises=NotImplementedError, reason="validator not written yet")
@pytest.mark.parametrize(
    "address, expected",
    [
        ("0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed", "valid"),
        ("0x5aaeb6053f3e94c9b9a09f33669435e7ef1beaed", "no_checksum"),
        ("0x5AAeb6053F3E94C9b9A09f33669435E7Ef1BeAed", "bad_checksum"),
        ("0x12345", "invalid"),
    ],
)
def test_check_address(address, expected):
    assert check_address(address) == expected

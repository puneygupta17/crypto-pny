import pytest

from addrintel.domain.address import check_address


@pytest.mark.parametrize(
    "address, expected",
    [
        # Examples published in EIP-55
        ("0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed", "valid"),
        ("0xfB6916095ca1df60bB79Ce92cE3Ea74c37c5d359", "valid"),
        ("0xdbF03B407c01E7cD3CBea99509d93f8DDDC8C6FB", "valid"),
        ("0xD1220A0cf47c7B9Be7A2E6BA89F429762e7b9aDb", "valid"),
        # One case throughout
        ("0x5aaeb6053f3e94c9b9a09f33669435e7ef1beaed", "no_checksum"),
        ("0x5AAEB6053F3E94C9B9A09F33669435E7EF1BEAED", "no_checksum"),
        ("0x" + "1" * 40, "no_checksum"),
        # EIP-55 lists these as correct checksums that happen to use one case.
        # We still answer no_checksum: the case could not reveal a typing error
        # reliably enough to tell them apart from unchecksummed input.
        ("0x52908400098527886E0F7030069857D2E4169EE7", "no_checksum"),
        ("0xde709f2102306220921060314715629080e2fb77", "no_checksum"),
        # One letter's case changed
        ("0x5AAeb6053F3E94C9b9A09f33669435E7Ef1BeAed", "bad_checksum"),
        # Wrong shape
        ("0x12345", "invalid"),
        ("5aaeb6053f3e94c9b9a09f33669435e7ef1beaed", "invalid"),
        ("0x" + "g" * 40, "invalid"),
        ("0x" + "a" * 41, "invalid"),
        ("0x" + "a" * 40 + "\n", "invalid"),
        ("", "invalid"),
    ],
)
def test_check_address(address, expected):
    assert check_address(address) == expected

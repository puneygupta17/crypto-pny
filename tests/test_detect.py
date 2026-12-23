import argparse
import io
import json
import urllib.error

import pytest

from addrintel import cli_detect
from addrintel.domain.account import classify_code
from addrintel.services.detect import MAX_FAILURES_IN_A_ROW, detect
from addrintel.sources.rpc import RpcClient, RpcError
from addrintel.storage import repository as repo

SECRET = "not-a-real-key"
URL = f"https://rpc.example.invalid/v3/{SECRET}"
DESIGNATOR = "0xef0100" + "11" * 20


def address(n):
    return f"0x{n:040x}"


class FakeRpc:
    def __init__(self, codes=None, chain=1):
        self.codes, self.chain, self.asked = codes or {}, chain, []

    def chain_id(self):
        return self.chain

    def get_code(self, addr):
        self.asked.append(addr)
        code = self.codes.get(addr, RpcError("eth_getCode failed: TimeoutError"))
        if isinstance(code, Exception):
            raise code
        return code


@pytest.fixture
def db(tmp_path):
    connection = repo.connect(tmp_path / "t.db")
    yield connection
    connection.close()


def add(db, *numbers):
    with db:
        for n in numbers:
            repo.save_address(db, 1, address(n))


def types(db):
    rows = db.execute("SELECT account_type FROM address ORDER BY id")
    return [row["account_type"] for row in rows]


@pytest.mark.parametrize(
    "code, expected",
    [
        ("0x", "eoa"),
        ("0x6080604052", "contract"),
        (DESIGNATOR, "delegated"),
        (DESIGNATOR.upper().replace("0X", "0x"), "delegated"),
        (DESIGNATOR + "00", "contract"),  # one byte too long
        (DESIGNATOR[:-2], "contract"),  # one byte too short
    ],
)
def test_classify_code(code, expected):
    assert classify_code(code) == expected


@pytest.mark.parametrize("junk", ["", "0x0", "0xzz", "6080", None])
def test_classify_rejects_junk(junk):
    with pytest.raises(ValueError):
        classify_code(junk)


def test_one_failure_keeps_the_others(db):
    add(db, 1, 2, 3, 4)
    codes = {address(1): "0x", address(3): DESIGNATOR, address(4): "junk"}
    report = detect(db, FakeRpc(codes))
    db.rollback()  # anything not committed would disappear here
    assert types(db) == ["eoa", "unchecked", "delegated", "unchecked"]
    assert [a for a, _ in report.failures] == [address(2), address(4)]


def test_limit_and_already_checked(db):
    add(db, 1, 2)
    rpc = FakeRpc({address(1): "0x", address(2): "0x00"})
    detect(db, rpc, limit=1)
    detect(db, rpc)
    assert rpc.asked == [address(1), address(2)]
    assert types(db) == ["eoa", "contract"]


def test_wrong_chain_writes_nothing(db):
    add(db, 1)
    rpc = FakeRpc({address(1): "0x"}, chain=11155111)
    with pytest.raises(RpcError):
        detect(db, rpc)
    assert rpc.asked == []
    assert types(db) == ["unchecked"]


def test_gives_up_after_repeated_failures(db):
    add(db, *range(MAX_FAILURES_IN_A_ROW + 3))
    report = detect(db, FakeRpc())
    assert len(report.failures) == MAX_FAILURES_IN_A_ROW
    assert report.not_tried == 3


def client_replying(reply):
    client = RpcClient(URL)

    def fake_open(request, timeout):
        assert timeout > 0
        if isinstance(reply, Exception):
            raise reply
        return io.BytesIO(reply)

    client._open = fake_open
    return client


def test_client_reads_results():
    assert client_replying(b'{"result": "0x1"}').chain_id() == 1
    assert client_replying(b'{"result": "0x"}').get_code(address(1)) == "0x"


@pytest.mark.parametrize(
    "reply",
    [
        json.dumps({"error": {"code": -32000, "message": f"bad key {SECRET}"}}).encode(),
        urllib.error.HTTPError(URL, 401, f"no {SECRET}", {}, None),
        urllib.error.URLError(f"cannot reach {URL}"),
        ValueError(f"unknown url type: {URL}"),
        TimeoutError(),
        b"<html>",
        b"[]",
        b"{}",
        b'{"result": null}',
    ],
)
def test_client_errors_never_show_the_url(reply):
    with pytest.raises(RpcError) as caught:
        client_replying(reply).get_code(address(1))
    assert SECRET not in str(caught.value)
    assert caught.value.__suppress_context__ or caught.value.__context__ is None


@pytest.mark.parametrize("url", [f"ftp://host/{SECRET}", SECRET, f"http://[{SECRET}"])
def test_client_rejects_bad_urls(url):
    with pytest.raises(RpcError) as caught:
        RpcClient(url)
    assert SECRET not in str(caught.value)


def parse(*argv):
    parser = argparse.ArgumentParser()
    cli_detect.add_commands(parser.add_subparsers())
    return parser.parse_args(["detect", *argv])


def test_command(db, monkeypatch, capsys):
    add(db, 1)
    monkeypatch.delenv("ADDRINTEL_RPC_URL", raising=False)
    assert cli_detect.run(parse(), db) == 1

    monkeypatch.setenv("ADDRINTEL_RPC_URL", URL)
    monkeypatch.setattr(cli_detect, "RpcClient", lambda url: FakeRpc({address(1): "0x"}))
    assert cli_detect.run(parse("--limit", "5"), db) == 0
    output = capsys.readouterr()
    assert "no code when checked" in output.out
    assert SECRET not in output.out + output.err

    with pytest.raises(SystemExit):
        parse("--limit", "0")

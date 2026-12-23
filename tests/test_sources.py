"""Adapters, tested on small made-up files. No test touches the network."""

from pathlib import Path

import pytest

from addrintel.services.ingest import import_source
from addrintel.sources import http
from addrintel.sources.mew import MewDarklist
from addrintel.sources.ofac import OfacSdn
from addrintel.sources.scamsniffer import ScamSniffer
from addrintel.storage import repository as repo

FIXTURES = Path(__file__).parent / "fixtures"


def digits(digit):
    return "0x" + str(digit) * 40


@pytest.fixture
def db():
    connection = repo.connect(":memory:")
    yield connection
    connection.close()


@pytest.fixture
def run(db, tmp_path):
    def do(source, data):
        source.fetch = lambda: data
        return import_source(db, source, tmp_path / "snapshots")

    return do


def labels(db):
    return {
        row["address"]: row
        for row in db.execute(
            "SELECT address, category_code, confidence, source_ref, note "
            "FROM label JOIN address ON address.id = label.address_id"
        )
    }


def test_ofac_stores_only_ethereum_claims(run, db):
    report = run(OfacSdn(), (FIXTURES / "ofac_sample.xml").read_bytes())
    assert (report.status, report.added) == ("succeeded", 2)
    stored = labels(db)
    assert set(stored) == {digits(1), digits(2)}
    one = stored[digits(1)]
    assert (one["category_code"], one["confidence"]) == ("sanctioned", "high")
    assert one["source_ref"] == "OFAC SDN entry 100, 200"
    assert one["note"] == "programs: TEST1, TEST2; OFAC tags: ETH, USDT"


def test_ofac_reports_what_it_left_out(run, db):
    report = run(OfacSdn(), (FIXTURES / "ofac_sample.xml").read_bytes())
    assert dict(report.skipped) == {
        "USDT on a non-Ethereum address": 1,
        "BSC is not Ethereum": 1,
        "XBT is not Ethereum": 1,
    }
    assert [(n, value, reason) for n, value, reason in report.rejected] == [
        (100, digits(4), "unmapped OFAC currency tag 'NEWCOIN'"),
        (200, "0x1234", "address is invalid"),
    ]
    stored = db.execute("SELECT reason FROM rejected_record ORDER BY id").fetchone()[0]
    assert stored.startswith("SDN entry 100: ")


@pytest.mark.parametrize(
    "data",
    [
        b"<html>maintenance page</html>",
        b"<sdnList><sdnEntry>",  # cut off
        b'<!DOCTYPE x [<!ENTITY a "b">]><sdnList>&a;</sdnList>',  # refused by defusedxml
    ],
)
def test_ofac_refuses_an_unusable_file(run, data):
    assert run(OfacSdn(), data).status == "failed"


def test_mew_joins_repeats_and_rejects_bad_entries(run, db):
    report = run(MewDarklist(), (FIXTURES / "mew_sample.json").read_bytes())
    assert (report.status, report.added, len(report.rejected)) == ("succeeded", 2, 2)
    one = labels(db)[digits(1)]
    assert (one["category_code"], one["confidence"]) == ("scam", "low")
    assert one["note"] == "made-up fake sale; made-up second report"
    assert one["source_ref"].endswith("dated 2018-01-01, 2018-02-01")


def test_scamsniffer_reads_a_list_of_addresses(run, db):
    report = run(ScamSniffer(), (FIXTURES / "scamsniffer_sample.json").read_bytes())
    assert (report.status, report.added, len(report.rejected)) == ("succeeded", 2, 2)
    assert labels(db)[digits(2)]["confidence"] == "low"


@pytest.mark.parametrize("source", [MewDarklist(), ScamSniffer()])
def test_json_of_the_wrong_shape_fails(run, source):
    assert run(source, b'{"message": "Not Found"}').status == "failed"


def test_requests_have_a_timeout_and_a_generic_user_agent(monkeypatch):
    seen = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, limit):
            return b"ok"

    def fake_urlopen(request, timeout):
        seen.update(agent=request.get_header("User-agent"), timeout=timeout)
        return Response()

    monkeypatch.setattr(http, "urlopen", fake_urlopen)
    assert OfacSdn().fetch() == b"ok"
    assert seen == {"agent": http.USER_AGENT, "timeout": http.TIMEOUT_SECONDS}

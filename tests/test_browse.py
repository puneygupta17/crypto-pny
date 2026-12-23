import csv
import io

import pytest

from addrintel.storage import repository as repo
from app import create_app

ONE, TWO, THREE = ("0x" + digit * 40 for digit in "1a3")


@pytest.fixture
def client(tmp_path):
    path = tmp_path / "web.db"
    db = repo.connect(path)
    with db:
        for source, address, category, confidence, ref, note in (
            ("list_a", ONE, "scam", "low", "100% fake", None),
            ("list_a", TWO, "mixer", "high", "report_7", "Seen twice"),
            ("list_b", TWO, "scam", "low", "=1+1", "<script>x</script>"),
        ):
            source_id = repo.save_source(db, source, "https://example.org", "low")
            repo.save_label(
                db, address_id=repo.save_address(db, 1, address), source_id=source_id,
                category=category, confidence=confidence, source_ref=ref, note=note,
                run_id=repo.start_run(db, source_id),
            )
        repo.set_account_type(db, 1, TWO, "contract")
    db.close()
    return create_app(path).test_client()


def found(client, **filters):
    """(address, category) pairs, read from the CSV; the page must agree on the count."""
    text = client.get("/addresses.csv", query_string=filters).data.decode("utf-8-sig")
    rows = [(r["address"], r["category"]) for r in csv.DictReader(io.StringIO(text))]
    page = client.get("/addresses", query_string=filters).text
    assert (f"{len(rows)} matching" in page) if rows else ("No active claims match" in page)
    return rows


@pytest.mark.parametrize("filters, expected", [
    ({}, [(ONE, "scam"), (TWO, "mixer"), (TWO, "scam")]),
    ({"category": "scam"}, [(ONE, "scam"), (TWO, "scam")]),
    ({"category": "scam", "source": "list_b"}, [(TWO, "scam")]),
    ({"confidence": "high"}, [(TWO, "mixer")]),
    ({"account_type": "unchecked"}, [(ONE, "scam")]),
    ({"q": "0x11"}, [(ONE, "scam")]),
    ({"q": TWO.upper().replace("0X", "0x")}, [(TWO, "mixer"), (TWO, "scam")]),
    ({"q": "0x"}, [(ONE, "scam"), (TWO, "mixer"), (TWO, "scam")]),
    ({"q": "1111"}, [(ONE, "scam")]),  # part of an address
    ({"q": "seen TWICE"}, [(TWO, "mixer")]),
    ({"q": "%"}, [(ONE, "scam")]),  # a wildcard is an ordinary character
    ({"q": "_"}, [(TWO, "mixer")]),
    ({"q": "\\"}, []),
    ({"q": "' OR 1=1 --"}, []),
])
def test_filters(client, filters, expected):
    assert found(client, **filters) == expected


def test_no_match_is_not_called_safe(client):
    page = client.get("/addresses", query_string={"q": THREE}).text
    assert "Unknown does not mean safe" in page


def test_unknown_values_are_refused(client):
    for query in ("category=x", "source=x", "confidence=x", "account_type=x", "q=%00"):
        assert client.get(f"/addresses?{query}").status_code == 400
        assert client.get(f"/addresses.csv?{query}").status_code == 400


def test_odd_page_numbers_do_not_crash(client):
    for page in ("0", "-5", "x", "9" * 30):
        assert "3 matching" in client.get(f"/addresses?page={page}").text


def test_source_text_is_escaped(client):
    assert "<script>" not in client.get("/addresses").text
    assert "'=1+1" in client.get("/addresses.csv").text


def test_withdrawn_claims_are_left_out(client, tmp_path):
    db = repo.connect(tmp_path / "web.db")
    with db:
        db.execute("UPDATE label SET withdrawn_run_id = 1 WHERE category_code = 'mixer'")
    db.close()
    assert found(client, q="0xaa") == [(TWO, "scam")]


def test_paging_keeps_filters(client, tmp_path):
    db = repo.connect(tmp_path / "web.db")
    with db:
        source = repo.save_source(db, "many", "x", "low")
        run = repo.start_run(db, source)
        for number in range(101):
            repo.save_label(
                db, address_id=repo.save_address(db, 1, f"0x{number:040x}"),
                source_id=source, category="scam", confidence="low", source_ref="x",
                run_id=run,
            )
    db.close()
    first = client.get("/addresses?source=many&category=scam").text
    assert "Page 1 of 2" in first
    assert "page=2&amp;category=scam&amp;source=many" in first
    second = client.get("/addresses?source=many&page=2").text
    assert second.count("/lookup?address=") == 1 and "Next" not in second

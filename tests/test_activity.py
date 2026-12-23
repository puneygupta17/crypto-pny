import io

import pytest

from addrintel.services import collect
from addrintel.sources.rpc import RpcError
from addrintel.storage import repository as repo
from app import activity, create_app

ONE, TWO = "0x" + "1" * 40, "0x" + "2" * 40
HEADER = "address,category,confidence,source_ref,note\n"
SECRET_URL = "https://rpc.example.invalid/v3/not-a-real-key"


@pytest.fixture
def path(tmp_path):
    return tmp_path / "web.db"


@pytest.fixture
def client(path, monkeypatch):
    monkeypatch.delenv(activity.URL_VARIABLE, raising=False)
    return create_app(path).test_client()


def post(client, url, **form):
    client.get("/upload")
    with client.session_transaction() as session:
        form["token"] = session["token"]
    return client.post(url, data=form)


def upload(client, text):
    data = text if isinstance(text, bytes) else text.encode()
    return post(client, "/upload", file=(io.BytesIO(data), "claims.csv"))


def test_upload_reports_lines_and_links_to_the_run(client):
    page = upload(client, f"{HEADER}{ONE},scam,low,seen,\n<b>,scam,low,seen,\n")
    assert page.status_code == 200
    assert "1 added, 0 updated, 1 rejected" in page.text and "/runs/1" in page.text
    detail = client.get("/runs/1").text
    assert "line 3: address is invalid" in detail
    assert "&lt;b&gt;" in detail and "<code><b>" not in detail


def test_upload_never_withdraws(client, path):
    upload(client, f"{HEADER}{ONE},scam,low,seen,\n")
    upload(client, f"{HEADER}{TWO},scam,low,seen,\n")
    db = repo.connect(path)
    assert repo.labels_for(db, 1, ONE)[0]["withdrawn_at"] is None
    db.close()


@pytest.mark.parametrize("data, message", [
    ("address,category\n", "missing columns"),
    (HEADER, "no rows"),
    (b"\xff\xfe\x00", "not UTF-8"),
    (HEADER + f'{ONE},scam,low,"seen"x,\n', "not valid CSV"),
    (HEADER + "bad,scam,low,seen,\n", "Nothing was saved"),
])
def test_unusable_upload_is_explained(client, data, message):
    response = upload(client, data)
    assert response.status_code == 400 and message in response.text


def test_upload_limits(client, monkeypatch):
    monkeypatch.setattr(collect, "MAX_CSV_ROWS", 1)
    rows = f"{HEADER}{ONE},scam,low,seen,\n{TWO},scam,low,seen,\n"
    assert "at most 1 rows" in upload(client, rows).text
    monkeypatch.setattr(collect, "MAX_CSV_BYTES", 10)
    assert "larger than" in upload(client, rows).text


def test_upload_without_file_or_token(client):
    assert post(client, "/upload").status_code == 400
    assert client.post("/upload").status_code == 400


def test_template_has_the_columns(client):
    assert client.get("/upload/template.csv").text.strip() == HEADER.strip()


def test_missing_run_is_404(client):
    assert client.get("/runs/99").status_code == 404
    assert client.get("/runs/" + "9" * 30).status_code == 404


def test_run_pages_rejected_records(client, path):
    db = repo.connect(path)
    with db:
        run = repo.start_run(db, repo.save_source(db, "extra", "x", "low"))
        for n in range(activity.PAGE_SIZE + 1):
            repo.add_rejected(db, run, f"value-{n}.", "bad")
    db.close()
    first, second = client.get(f"/runs/{run}").text, client.get(f"/runs/{run}?page=2").text
    assert "value-0." in first and "value-100." not in first and "Next" in first
    assert "value-100." in second and "Next" not in second


def test_sources_include_never_imported_and_unknown(client, path):
    page = client.get("/sources").text
    assert "ofac_sdn" in page and "Nothing imported yet" in page
    db = repo.connect(path)
    with db:
        repo.save_source(db, "extra", "x", "low")
    db.close()
    assert "extra" in client.get("/sources").text


def test_detect_without_url_has_no_button(client):
    page = client.get("/detect").text
    assert activity.URL_VARIABLE in page and "Check addresses" not in page
    assert post(client, "/detect", limit="1").status_code == 400


class FakeRpc:
    chain = 1

    def __init__(self, url):
        assert url == SECRET_URL

    def chain_id(self):
        return self.chain

    def get_code(self, address):
        if address == TWO:
            raise RpcError("eth_getCode failed: TimeoutError")
        return "0x6001"


def test_detect_reports_results_and_hides_the_url(client, monkeypatch):
    upload(client, f"{HEADER}{ONE},scam,low,seen,\n{TWO},scam,low,seen,\n")
    monkeypatch.setenv(activity.URL_VARIABLE, SECRET_URL)
    monkeypatch.setattr(activity, "RpcClient", FakeRpc)
    assert "operator sees" in client.get("/detect").text
    assert post(client, "/detect", limit="101").status_code == 400
    page = post(client, "/detect", limit="2").text
    assert "1 checked, 1 failed" in page and "TimeoutError" in page
    assert "1 addresses not checked yet" in page and "not-a-real-key" not in page

    monkeypatch.setattr(FakeRpc, "chain", 5)
    response = post(client, "/detect", limit="1")
    assert response.status_code == 400 and "chain 5" in response.text
    assert "not-a-real-key" not in response.text


def test_invalid_url_is_not_shown(client, monkeypatch):
    monkeypatch.setenv(activity.URL_VARIABLE, "ftp://not-a-real-key")
    response = post(client, "/detect", limit="1")
    assert response.status_code == 400 and "not-a-real-key" not in response.text

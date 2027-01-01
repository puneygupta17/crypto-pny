import pytest

from addrintel.services.dashboard import overview
from addrintel.storage import repository as repo
from app import create_app

ADDRESS = "0x" + "1" * 40


@pytest.fixture
def client(tmp_path):
    path = tmp_path / "web.db"
    db = repo.connect(path)
    with db:
        source = repo.save_source(db, "test", "https://example.org", "low")
        repo.save_label(
            db, address_id=repo.save_address(db, 1, ADDRESS), source_id=source,
            category="scam", confidence="low", source_ref="<script>alert(1)</script>",
            run_id=repo.start_run(db, source),
        )
    db.close()
    return create_app(path).test_client()


def test_lookup_shows_claim_and_escapes_source_text(client):
    page = client.get("/lookup", query_string={"address": ADDRESS}).text
    assert "Highest risk: scam" in page
    assert "<script>" not in page and "&lt;script&gt;" in page


def test_unknown_is_not_called_safe(client):
    page = client.get("/lookup", query_string={"address": "0x" + "2" * 40}).text
    assert "Unknown does not mean safe" in page


def test_bad_address_is_refused(client):
    assert client.get("/lookup?address=0x123").status_code == 400


def test_lists_and_runs(client):
    assert ADDRESS in client.get("/category/scam").text
    assert ADDRESS not in client.get("/category/scam?page=2").text
    assert client.get("/category/nothing").status_code == 404
    assert client.get("/runs").status_code == 200


def test_foreign_host_name_is_refused(client):
    assert client.get("/", headers={"Host": "evil.example"}).status_code == 400


def token(client):
    client.get("/add")
    with client.session_transaction() as session:
        return session["token"]


def add(client, addresses, **changes):
    form = {"token": token(client), "addresses": addresses, "category": "mixer",
            "confidence": "high", "source_ref": "my research", **changes}
    return client.post("/add", data=form)


def test_add_many_and_report_bad_ones(client):
    other = "0x" + "3" * 40
    page = add(client, f"{other}\nnonsense").text
    assert "1 added, 0 updated, 1 rejected" in page
    assert "Highest risk: mixer" in client.get("/lookup", query_string={"address": other}).text


def test_missing_reference_saves_nothing(client):
    other = "0x" + "3" * 40
    assert add(client, other, source_ref="").status_code == 400
    assert other not in client.get("/category/mixer").text


def test_form_without_token_is_refused(client):
    assert client.post("/add", data={"addresses": ADDRESS}).status_code == 400


def test_withdraw_keeps_history_and_only_for_website_claims(client):
    add(client, ADDRESS)
    page = client.get("/lookup", query_string={"address": ADDRESS}).text
    assert page.count(">Withdraw</button>") == 1  # not on the other source's claim
    label_id = page.split('action="/withdraw/')[1].split('"')[0]
    form = {"token": token(client), "address": ADDRESS}
    page = client.post(f"/withdraw/{label_id}", data=form, follow_redirects=True).text
    assert "Withdrawn claims" in page and ">Withdraw</button>" not in page
    page = client.post("/withdraw/1", data=form, follow_redirects=True).text
    assert "cannot be withdrawn here" in page


def test_csv_download(client):
    response = client.get("/category/scam.csv")
    assert response.mimetype == "text/csv" and ADDRESS in response.text


def test_dashboard_counts_active_claims_only(client, tmp_path):
    add(client, ADDRESS)  # now both scam and mixer
    db = repo.connect(tmp_path / "web.db")
    counts = overview(db)
    assert (counts.addresses, counts.claims, counts.several_categories) == (1, 2, 1)
    assert {c["code"]: c["claims"] for c in counts.categories}["exchange"] == 0
    with db:
        db.execute("UPDATE label SET withdrawn_run_id = 1 WHERE category_code = 'mixer'")
    counts = overview(db)
    db.close()
    assert (counts.addresses, counts.claims, counts.several_categories) == (1, 1, 0)


def test_dashboard_works_when_empty(tmp_path):
    page = create_app(tmp_path / "new.db").test_client().get("/")
    assert page.status_code == 200 and "Nothing collected yet" in page.text


def test_lookup_forgives_how_an_address_was_pasted(client):
    for pasted in (f" '{ADDRESS}', ", ADDRESS[2:], f"https://etherscan.io/address/{ADDRESS}#code"):
        page = client.get("/lookup", query_string={"address": pasted}).text
        assert "Highest risk: scam" in page, pasted


def test_a_longer_hash_is_not_cut_down_to_an_address(client):
    response = client.get("/lookup", query_string={"address": ADDRESS + "1" * 24})
    assert response.status_code == 400


def test_suggest_offers_stored_addresses(client):
    assert client.get("/suggest?q=0x11").json == [ADDRESS]
    assert client.get("/suggest?q=0x").json == []
    assert client.get("/suggest?q=alert").json == []


def test_styles_are_reused_between_pages(client):
    assert client.get("/static/style.css").cache_control.max_age == 60

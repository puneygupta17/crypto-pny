import re

import pytest

from addrintel.storage import repository as repo
from app import PUBLIC_PAGES, create_app

ADDRESS = "0x" + "1" * 40


@pytest.fixture
def app(tmp_path):
    path = tmp_path / "public.db"
    db = repo.connect(path)
    with db:
        source = repo.save_source(db, "website", "", "low")
        repo.save_label(
            db, address_id=repo.save_address(db, 1, ADDRESS), source_id=source,
            category="scam", confidence="low", source_ref="test",
            run_id=repo.start_run(db, source),
        )
    db.close()
    return create_app(path, public=True)


def test_every_page_that_changes_data_is_closed(app):
    client = app.test_client()
    closed = [r for r in app.url_map.iter_rules() if r.endpoint not in PUBLIC_PAGES]
    assert closed
    for rule in closed:
        url = rule.rule.replace("<int(max=9223372036854775807):label_id>", "1")
        assert client.open(url, method="OPTIONS").status_code == 404, url
        method = "POST" if "POST" in rule.methods else "GET"
        assert client.open(url, method=method).status_code == 404, url


@pytest.mark.parametrize("url", [
    "/", "/about", "/addresses", "/addresses.csv", "/sources", "/runs", "/runs/1",
    "/category/scam", "/category/scam.csv", f"/lookup?address={ADDRESS}",
])
def test_reading_works_and_offers_no_changes(app, url):
    response = app.test_client().get(url)
    assert response.status_code == 200
    if not url.split("?")[0].endswith(".csv"):
        assert not re.search(r'href="/(add|upload|detect)["?/]|method="post"', response.text)


def test_render_host_name_is_accepted(tmp_path, monkeypatch):
    monkeypatch.setenv("RENDER_EXTERNAL_HOSTNAME", "example.onrender.com")
    client = create_app(tmp_path / "a.db", public=True).test_client()
    assert client.get("/", headers={"Host": "example.onrender.com"}).status_code == 200

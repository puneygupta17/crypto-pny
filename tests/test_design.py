"""Layout, error pages and security headers."""

import re

import pytest

from app import MAX_REQUEST, create_app

PAGES = ("/", "/lookup", "/add", "/runs", "/about", "/category/scam")


@pytest.fixture
def app(tmp_path):
    return create_app(tmp_path / "web.db")


@pytest.mark.parametrize("path", PAGES)
def test_pages_have_headers_and_no_inline_code(app, path):
    response = app.test_client().get(path)
    assert response.status_code == 200
    policy = response.headers["Content-Security-Policy"]
    assert "default-src 'none'" in policy and "frame-ancestors 'none'" in policy
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert "Referrer-Policy" in response.headers
    # The policy would block these, so a page that uses them would look broken.
    assert "script-src 'self';" in policy
    assert not re.search(r"<script(?![^>]*\ssrc=\"/static/)|<style|\sstyle=|\son\w+=", response.text)


@pytest.mark.parametrize(
    "path, name", [("/", "Dashboard"), ("/runs", "Import runs"), ("/category/scam", "Addresses")]
)
def test_only_the_current_page_is_marked(app, path, name):
    page = app.test_client().get(path).text
    assert re.findall(r'aria-current="page">([^<]+)<', page) == [name]


def test_missing_page(app):
    response = app.test_client().get("/nothing")
    assert response.status_code == 404 and "Page not found" in response.text


def test_expired_form_says_so(app):
    response = app.test_client().post("/add", data={})
    assert response.status_code == 400 and "form has expired" in response.text


def test_refused_host_gets_the_error_page(app):
    response = app.test_client().get("/", headers={"Host": "evil.example"})
    assert response.status_code == 400 and "Request not accepted" in response.text


def test_too_large(app):
    response = app.test_client().post("/add", data=b"x" * (MAX_REQUEST + 1),
                                      content_type="application/x-www-form-urlencoded")
    assert response.status_code == 413 and "Too much data" in response.text


def test_crash_does_not_leak_details(app):
    @app.get("/crash")
    def crash():
        raise RuntimeError("secret detail")

    response = app.test_client().get("/crash")
    assert response.status_code == 500
    assert "Something went wrong" in response.text and "secret detail" not in response.text
    assert "Content-Security-Policy" in response.headers


def test_brand_name_and_logo(app):
    page = app.test_client().get("/").text
    assert "<title>crypto&amp;CRYPTO</title>" in page
    assert "crypto<i>&amp;</i><b>CRYPTO</b>" in page
    for name in ("favicon.svg", "apple-touch-icon.png"):
        assert f"/static/{name}" in page
        assert app.test_client().get(f"/static/{name}").status_code == 200


def test_effect_scripts_are_served(app):
    client = app.test_client()
    assert 'src="/static/effects/main.js"' in client.get("/").text
    names = re.findall(r'from "\./(\w+\.js)"', client.get("/static/effects/main.js").text)
    assert names
    for name in names:
        response = client.get(f"/static/effects/{name}")
        # The nosniff header makes a browser refuse a script with any other type.
        assert response.status_code == 200 and "javascript" in response.content_type

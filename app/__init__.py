"""The web app: a local website over the addrintel services.

This file sets the app up; the pages are in routes.py.
"""

import os
import secrets
from datetime import datetime
from pathlib import Path

from flask import Flask, abort, g, render_template, request, session

from addrintel.domain.claim import CATEGORIES
from addrintel.sources.downloaded import DOWNLOADED
from addrintel.storage import repository as repo
from app import activity, browse, routes

MAX_REQUEST = 5 * 1024 * 1024  # bytes, including an uploaded file

# The browser may load only this site's own files. Code written inside a page is
# still refused, so text from a source can never run as a script.
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
    "connect-src 'self'; "
    "form-action 'self'; base-uri 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",  # addresses you look up stay out of other sites' logs
}

ERRORS = {
    400: ("Request not accepted", "Something in the request was not valid. Go back and try again."),
    404: ("Page not found", "There is nothing at this address on the site."),
    413: ("Too much data", "The form or file is too large. Split it into smaller parts."),
    500: ("Something went wrong", "The site could not show this page. Try again later."),
}


SOURCE_NAMES = {  # what people read; the stored names stay short and fixed
    "ofac_sdn": "OFAC sanctions list",
    "mew_darklist": "MyEtherWallet darklist",
    "scamsniffer": "Scam Sniffer",
    "website": "Added by you",
    "manual": "Manual CSV",
}


# The only pages a public site serves. A new page is closed until it is listed.
PUBLIC_PAGES = frozenset({
    "static", "home", "about", "look_up", "category", "download", "addresses",
    "addresses_csv", "suggest", "source_list", "runs", "run_detail",
})


def readable_time(stored: str | None) -> str:
    """'2026-12-23 16:30:13' as '23 Dec 2026, 16:30', or '' if there is none."""
    return f"{datetime.fromisoformat(stored):%d %b %Y, %H:%M}" if stored else ""


def create_app(database: str | Path, sources=DOWNLOADED, *, public=False) -> Flask:
    """`public` makes a read-only site for strangers; otherwise it is your own."""
    app = Flask(__name__)
    snapshots = Path(database).parent / "snapshots"
    app.secret_key = secrets.token_hex()  # new each start; signs the session cookie
    app.config["SESSION_COOKIE_SAMESITE"] = "Strict"
    app.config["MAX_CONTENT_LENGTH"] = MAX_REQUEST
    # Reuse styles and scripts for a minute. Checking them again on every page makes
    # Chrome skip the page transition. After an edit, wait a minute or hard-reload.
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 60
    # Refuse other host names, so another website cannot reach this one by
    # pointing its own name at your Mac (DNS rebinding).
    app.config["TRUSTED_HOSTS"] = ["127.0.0.1", "localhost"]
    if host := os.environ.get("RENDER_EXTERNAL_HOSTNAME"):  # set by Render
        app.config["TRUSTED_HOSTS"].append(host)

    app.add_template_filter(readable_time, "when")
    app.add_template_filter(lambda name: SOURCE_NAMES.get(name, name), "source")

    def db():
        if "db" not in g:  # one connection per request
            g.db = repo.connect(database)
        return g.db

    @app.after_request
    def add_security_headers(response):
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        return response

    def show_error(error):
        heading, message = ERRORS[error.code]
        if error.code == 400 and error.description != type(error).description:
            message = error.description  # a reason written by this app
        return render_template("error.html", heading=heading, message=message), error.code

    for code in ERRORS:
        app.register_error_handler(code, show_error)

    @app.teardown_appcontext
    def close(_error):
        if "db" in g:
            g.db.close()

    @app.before_request
    def refuse_changes_when_public():
        # Registered before the form check, so a refused page does nothing at all.
        if public and request.endpoint is not None:
            if request.method not in ("GET", "HEAD") or request.endpoint not in PUBLIC_PAGES:
                abort(404)

    def form_token() -> str:
        if "token" not in session:
            session["token"] = secrets.token_hex()
        return session["token"]

    @app.before_request
    def check_form_token():
        # Another site open in your browser can send a form here, but it cannot
        # read this token, so its form is refused (CSRF).
        if request.method == "POST":
            sent = request.form.get("token", "")
            if not secrets.compare_digest(sent.encode(), form_token().encode()):
                abort(400, "This form has expired. Reload the page and try again.")

    @app.context_processor
    def shared():
        return {
            "categories": CATEGORIES, "form_token": form_token, "public": public,
            "contact": os.environ.get("ADDRINTEL_CONTACT", "").strip(),
        }

    routes.add_routes(app, db, sources, snapshots)
    browse.add_routes(app, db)
    activity.add_routes(app, db)
    return app

"""The web app: a local website over the addrintel services.

This file sets the app up; the pages are in routes.py.
"""

import secrets
from pathlib import Path

from flask import Flask, abort, g, render_template, request, session

from addrintel.domain.claim import CATEGORIES
from addrintel.sources.downloaded import DOWNLOADED
from addrintel.storage import repository as repo
from app import activity, browse, routes

MAX_REQUEST = 5 * 1024 * 1024  # bytes, including an uploaded file

# The browser may load only this site's own styles and images: no scripts at all.
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'none'; style-src 'self'; img-src 'self'; "
    "form-action 'self'; base-uri 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",  # addresses you look up stay out of other sites' logs
}

ERRORS = {
    400: ("Request not accepted", "Something in the request was not valid. Go back and try again."),
    404: ("Page not found", "There is nothing at this address on the site."),
    413: ("Too much data", "The form or file is too large. Split it into smaller parts."),
    500: ("Something went wrong", "The error is shown in the Terminal window running the site."),
}


def create_app(database: str | Path, sources=DOWNLOADED) -> Flask:
    app = Flask(__name__)
    snapshots = Path(database).parent / "snapshots"
    app.secret_key = secrets.token_hex()  # new each start; signs the session cookie
    app.config["SESSION_COOKIE_SAMESITE"] = "Strict"
    app.config["MAX_CONTENT_LENGTH"] = MAX_REQUEST
    # Refuse other host names, so another website cannot reach this one by
    # pointing its own name at your Mac (DNS rebinding).
    app.config["TRUSTED_HOSTS"] = ["127.0.0.1", "localhost"]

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
        return {"categories": CATEGORIES, "form_token": form_token}

    routes.add_routes(app, db, sources, snapshots)
    browse.add_routes(app, db)
    activity.add_routes(app, db)
    return app

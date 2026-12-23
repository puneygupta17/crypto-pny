"""A local website over the same services as the command line."""

import io
import secrets
from itertools import islice
from pathlib import Path

from flask import (
    Flask, abort, flash, g, redirect, render_template, request, session, url_for,
)

from addrintel.domain.account import DESCRIPTIONS
from addrintel.domain.claim import CATEGORIES, CONFIDENCES
from addrintel.services import collect
from addrintel.services.export import write_csv
from addrintel.services.ingest import ETHEREUM, import_source
from addrintel.services.lookup import lookup
from addrintel.sources.downloaded import DOWNLOADED
from addrintel.storage import repository as repo

PAGE_SIZE = 100


def create_app(database: str | Path, sources=DOWNLOADED) -> Flask:
    app = Flask(__name__)
    snapshots = Path(database).parent / "snapshots"
    app.secret_key = secrets.token_hex()  # new each start; signs the session cookie
    app.config["SESSION_COOKIE_SAMESITE"] = "Strict"
    # Refuse other host names, so another website cannot reach this one by
    # pointing its own name at your Mac (DNS rebinding).
    app.config["TRUSTED_HOSTS"] = ["127.0.0.1", "localhost"]

    def db():
        if "db" not in g:  # one connection per request
            g.db = repo.connect(database)
        return g.db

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

    @app.get("/")
    def home():
        address = request.args.get("address", "").strip()
        found = error = None
        if address:
            try:
                found = lookup(db(), address)
            except ValueError as problem:
                error = str(problem)
        return render_template(
            "lookup.html", address=address, found=found, error=error,
            descriptions=DESCRIPTIONS,
        ), 400 if error else 200

    @app.get("/category/<name>")
    def category(name):
        if name not in CATEGORIES:
            abort(404)
        page = max(request.args.get("page", 1, type=int), 1)
        start = (min(page, 1_000_000) - 1) * PAGE_SIZE
        cursor = repo.active_labels_in(db(), ETHEREUM, name)
        # One extra row tells us whether there is a next page.
        rows = list(islice(cursor, start, start + PAGE_SIZE + 1))
        return render_template(
            "category.html", name=name, page=page,
            rows=rows[:PAGE_SIZE], more=len(rows) > PAGE_SIZE,
        )

    @app.route("/add", methods=["GET", "POST"])
    def add():
        form = {"addresses": request.args.get("address", ""), "confidence": "medium"}
        report = error = None
        if request.method == "POST":
            names = ("addresses", "category", "confidence", "source_ref", "note")
            form = {name: request.form.get(name, "").strip() for name in names}
            details = {name: form[name] for name in names[1:]}
            try:
                report = collect.add_claims(
                    db(), form["addresses"].replace(",", " ").split(), **details
                )
            except ValueError as problem:
                error = str(problem)
        failed = error or (report and report.status != "succeeded")
        return render_template(
            "add.html", form=form, report=report, error=error,
            confidences=CONFIDENCES,
        ), 400 if failed else 200

    @app.post("/withdraw/<int:label_id>")
    def withdraw(label_id):
        try:
            collect.withdraw_claim(db(), label_id)
            flash("Claim withdrawn. It is kept as history.")
        except ValueError as problem:
            flash(str(problem))
        return redirect(url_for("home", address=request.form.get("address", "")))

    @app.get("/category/<name>.csv")
    def download(name):
        if name not in CATEGORIES:
            abort(404)
        text = io.StringIO()
        write_csv(text, repo.active_labels_in(db(), ETHEREUM, name))
        return app.response_class(
            text.getvalue().encode("utf-8-sig"),
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename={name}.csv"},
        )

    @app.get("/runs")
    def runs():
        return render_template(
            "runs.html", runs=repo.recent_runs(db(), 50), sources=sources
        )

    @app.post("/import")
    def run_import():
        source = sources.get(request.form.get("source", ""))
        if source is None:
            abort(404)
        report = import_source(db(), source(), snapshots)
        if report.status == "succeeded":
            flash(
                f"{report.source}: {report.added} added, {report.unchanged} unchanged, "
                f"{report.withdrawn} withdrawn, {len(report.rejected)} rejected"
            )
        else:
            flash(f"{report.source} failed: {report.error}")
        return redirect(url_for("runs"))

    return app

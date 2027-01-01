"""Pages for searching and filtering the collected addresses."""

import io

from flask import abort, render_template, request

from addrintel.domain.account import DESCRIPTIONS
from addrintel.domain.claim import CONFIDENCES
from addrintel.services import browse
from addrintel.services.export import write_csv
from addrintel.storage import repository as repo

PAGE_SIZE = 100


def add_routes(app, db) -> None:
    """Attach the pages. `db` is a function returning this request's connection."""

    @app.get("/addresses")
    def addresses():
        filters, rows, total, error = browse.Filters(), [], 0, None
        try:
            filters = browse.make_filters(db(), request.args)
            total = browse.count(db(), filters)
        except ValueError as problem:
            error = str(problem)
        pages = max((total + PAGE_SIZE - 1) // PAGE_SIZE, 1)
        page = min(max(request.args.get("page", 1, type=int), 1), pages)
        if total:
            start = (page - 1) * PAGE_SIZE
            rows = browse.search(db(), filters, limit=PAGE_SIZE, offset=start).fetchall()
        return render_template(
            "addresses.html", filters=filters, chosen=filters.chosen(), rows=rows,
            total=total, page=page, pages=pages, error=error,
            sources=repo.source_names(db()), confidences=CONFIDENCES,
            account_types=DESCRIPTIONS,
        ), 400 if error else 200

    @app.get("/suggest")
    def suggest():
        return browse.suggest(db(), request.args.get("q", "")[:42])

    @app.get("/addresses.csv")
    def addresses_csv():
        try:
            filters = browse.make_filters(db(), request.args)
        except ValueError as problem:
            abort(400, str(problem))
        text = io.StringIO()
        write_csv(text, browse.search(db(), filters))
        return app.response_class(
            text.getvalue().encode("utf-8-sig"),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=addresses.csv"},
        )

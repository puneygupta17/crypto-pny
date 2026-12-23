"""Pages about sources, single import runs, CSV upload and contract detection."""

import os

from flask import abort, render_template, request

from addrintel.domain.account import DESCRIPTIONS
from addrintel.domain.claim import CONFIDENCES
from addrintel.services import collect
from addrintel.services.detect import detect
from addrintel.services.ingest import ETHEREUM
from addrintel.sources.manual import COLUMNS
from addrintel.sources.mew import MewDarklist
from addrintel.sources.ofac import OfacSdn
from addrintel.sources.rpc import RpcClient, RpcError
from addrintel.sources.scamsniffer import ScamSniffer
from addrintel.storage import repository as repo

URL_VARIABLE = "ADDRINTEL_RPC_URL"
PAGE_SIZE = 100
MAX_SHOWN = 100  # rejected rows listed after an upload
MAX_DETECT = 100
LARGEST_ID = 2**63 - 1  # SQLite's limit

# What a reader needs to judge each source: see the adapters in addrintel/sources.
SOURCES = [
    {
        "name": OfacSdn.name, "url": OfacSdn.url, "trust": OfacSdn.default_confidence,
        "about": "The US government's sanctions list (OFAC Specially Designated Nationals).",
        "terms": "A work of the US government, so not under copyright.",
        "freshness": "Not exhaustive: an address that is missing is not thereby safe.",
    },
    {
        "name": MewDarklist.name, "url": MewDarklist.url,
        "trust": MewDarklist.default_confidence,
        "about": "Community reports of scam addresses, collected by MyEtherWallet.",
        "terms": "MIT licence.",
        "freshness": "Mostly from 2017-2018; not updated since November 2020.",
    },
    {
        "name": ScamSniffer.name, "url": ScamSniffer.url,
        "trust": ScamSniffer.default_confidence,
        "about": "The address list in Scam Sniffer's open database.",
        "terms": "GPL-3.0: private use is allowed; passing the data on brings obligations.",
        "freshness": "Address list not updated since February 2024.",
    },
    {
        "name": "manual", "url": None, "trust": "set per claim (medium if blank)",
        "about": "Your own verified claims, imported from data/manual.csv.",
        "terms": "Your own data.",
        "freshness": "As current as the file. Rows you remove are withdrawn at the next import.",
    },
    {
        "name": collect.SOURCE, "url": None, "trust": "set per claim (medium if blank)",
        "about": "Claims you add or upload on this website.",
        "terms": "Your own data.",
        "freshness": "Stays until you withdraw it.",
    },
]


def add_routes(app, db) -> None:
    """Attach the pages. `db` is a function returning this request's connection."""

    @app.get(f"/runs/<int(max={LARGEST_ID}):run_id>")
    def run_detail(run_id):
        run = repo.get_run(db(), run_id)
        if run is None:
            abort(404)
        page = min(max(request.args.get("page", 1, type=int), 1), 1_000_000)
        rejected = repo.rejected_in_run(db(), run_id, PAGE_SIZE + 1, (page - 1) * PAGE_SIZE)
        return render_template(
            "run.html", run=run, page=page, rejected=rejected[:PAGE_SIZE],
            more=len(rejected) > PAGE_SIZE,
        )

    @app.get("/sources")
    def source_list():
        stored = {row["name"]: row for row in repo.source_summary(db(), ETHEREUM)}
        known = [(info, stored.pop(info["name"], None)) for info in SOURCES]
        # Anything else in the database is still listed, without a description.
        known += [({"name": name}, row) for name, row in stored.items()]
        return render_template("sources.html", sources=known)

    @app.route("/upload", methods=["GET", "POST"])
    def upload():
        report = error = None
        if request.method == "POST":
            file = request.files.get("file")
            try:
                if file is None or not file.filename:
                    raise ValueError("choose a CSV file first")
                # One byte over the limit is enough to know it is too big.
                report = collect.add_csv(db(), file.read(collect.MAX_CSV_BYTES + 1))
            except ValueError as problem:
                error = str(problem)
        failed = error or (report and report.status != "succeeded")
        return render_template(
            "upload.html", report=report, error=error, columns=COLUMNS,
            confidences=CONFIDENCES, max_rows=collect.MAX_CSV_ROWS,
            max_mb=collect.MAX_CSV_BYTES // 1_000_000, max_shown=MAX_SHOWN,
        ), 400 if failed else 200

    @app.get("/upload/template.csv")
    def upload_template():
        return app.response_class(
            ",".join(COLUMNS) + "\r\n",
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=template.csv"},
        )

    @app.route("/detect", methods=["GET", "POST"])
    def detect_contracts():
        url = os.environ.get(URL_VARIABLE, "").strip()
        report = error = None
        if request.method == "POST":
            limit = request.form.get("limit", type=int)
            if not url:
                error = f"{URL_VARIABLE} is not set"
            elif limit is None or not 1 <= limit <= MAX_DETECT:
                error = f"choose a number from 1 to {MAX_DETECT}"
            else:
                try:
                    report = detect(db(), RpcClient(url), limit=limit)
                except RpcError as problem:  # its messages never contain the URL
                    error = str(problem)
        return render_template(
            "detect.html", ready=bool(url), variable=URL_VARIABLE, report=report,
            error=error, unchecked=repo.count_unchecked(db(), ETHEREUM),
            max_detect=MAX_DETECT, descriptions=DESCRIPTIONS,
        ), 400 if error else 200

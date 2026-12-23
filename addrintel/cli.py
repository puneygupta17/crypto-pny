"""Command line: read arguments, call a service, print the result."""

import argparse
from pathlib import Path

from addrintel import cli_detect, cli_query
from addrintel.services.ingest import import_source
from addrintel.sources.downloaded import DOWNLOADED
from addrintel.sources.manual import ManualCsv
from addrintel.storage import repository as repo
from addrintel.web import create_app


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="addrintel")
    parser.add_argument("--data", default="data", help="folder for the database and snapshots")
    commands = parser.add_subparsers(dest="command", required=True)
    importer = commands.add_parser("import", help="import claims from a source")
    importer.add_argument("source", choices=["manual", *DOWNLOADED, "all"])
    importer.add_argument("--file", help="manual CSV (default: <data>/manual.csv)")
    importer.add_argument("--force", action="store_true", help="accept a large drop in claims")
    cli_query.add_commands(commands)
    cli_detect.add_commands(commands)
    web = commands.add_parser("web", help="open the website on this computer only")
    web.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)

    data = Path(args.data)
    data.mkdir(parents=True, exist_ok=True)
    if args.command == "web":
        # 127.0.0.1 means only this computer can connect.
        create_app(data.resolve() / "addrintel.db").run(host="127.0.0.1", port=args.port)
        return 0
    db = repo.connect(data / "addrintel.db")
    try:
        if args.command == "import":
            return _import(args, db, data)
        if args.command == "detect":
            return cli_detect.run(args, db)
        return cli_query.run(args, db)
    finally:
        db.close()


def _import(args, db, data: Path) -> int:
    available = {"manual": lambda: ManualCsv(args.file or data / "manual.csv"), **DOWNLOADED}
    names = list(available) if args.source == "all" else [args.source]

    succeeded = True
    for name in names:
        report = import_source(db, available[name](), data / "snapshots", force=args.force)
        succeeded = succeeded and report.status == "succeeded"
        print(
            f"{report.source}: {report.status} (run {report.run_id}): "
            f"{report.added} added, {report.unchanged} unchanged, "
            f"{report.withdrawn} withdrawn, {len(report.rejected)} rejected"
        )
        for number, value, reason in report.rejected:
            print(f"  {report.position} {number}: {value!r}: {reason}")
        for reason, count in sorted(report.skipped.items()):
            print(f"  skipped {count}: {reason}")
        if report.error:
            print(f"  error: {report.error}")
    return 0 if succeeded else 1

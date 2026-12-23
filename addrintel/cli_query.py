"""The commands that read the database: lookup, list and runs."""

import argparse
import sys
import unicodedata

from addrintel.domain.account import DESCRIPTIONS
from addrintel.domain.claim import CATEGORIES
from addrintel.services.export import write_csv
from addrintel.services.ingest import ETHEREUM
from addrintel.services.lookup import lookup
from addrintel.storage import repository as repo

def add_commands(subparsers) -> None:
    look = subparsers.add_parser("lookup", help="what is known about an address")
    look.add_argument("address")

    lister = subparsers.add_parser("list", help="active claims in one category")
    lister.add_argument("--category", required=True, choices=CATEGORIES)
    lister.add_argument("--csv", metavar="FILE", help="write to a CSV file (replaces it)")

    runs = subparsers.add_parser("runs", help="recent import runs")
    runs.add_argument("--limit", type=_positive, default=10, help="how many (default: 10)")


def run(args, db) -> int:
    """Run the command named by args.command. Return the exit status."""
    commands = {"lookup": _lookup, "list": _list, "runs": _runs}
    return commands[args.command](args, db)


def _positive(text: str) -> int:
    number = int(text)
    if number < 1:  # SQLite reads a negative LIMIT as "no limit"
        raise argparse.ArgumentTypeError("must be 1 or more")
    return number


def _clean(value) -> str:
    """Make stored text safe to print.

    Control and format characters can rewrite the terminal or reorder what is
    on screen, so they are shown as escapes instead.
    """
    return "".join(
        ch.encode("unicode_escape").decode()
        if unicodedata.category(ch) in ("Cc", "Cf", "Cs", "Zl", "Zp")
        else ch
        for ch in str(value)
    )


def _lookup(args, db) -> int:
    try:
        found = lookup(db, args.address)
    except ValueError as error:
        print(f"error: {_clean(error)}", file=sys.stderr)
        return 1

    print(f"Address: {found.address}")
    if found.account_type:
        kind = DESCRIPTIONS.get(found.account_type, found.account_type)
        print(f"Account type: {_clean(kind)}, checked {found.checked_at} UTC")
    else:
        print("Account type: not checked")

    if found.active:
        print(f"Highest risk: {found.active[0]['category']}")
        print(f"\nActive claims ({len(found.active)}):")
        for claim in found.active:
            _print_claim(claim)
    elif found.withdrawn:
        print(
            "\nNo active claims: every claim below has been withdrawn."
            "\nUnknown does not mean safe."
        )
    else:
        print(
            "\nNo claims found in the sources imported so far."
            "\nUnknown does not mean safe."
        )

    if found.withdrawn:
        print(f"\nWithdrawn claims, kept as history ({len(found.withdrawn)}):")
        for claim in found.withdrawn:
            _print_claim(claim)
    return 0


def _print_claim(claim) -> None:
    print(
        f"  {claim['category']}  (confidence: {claim['confidence']},"
        f" source: {_clean(claim['source'])})"
    )
    print(f"    reference: {_clean(claim['source_ref'])}")
    if claim["note"]:
        print(f"    note: {_clean(claim['note'])}")
    seen = f"    first seen {claim['first_seen']}, last seen {claim['last_seen']}"
    if claim["withdrawn_at"]:
        seen += f", withdrawn {claim['withdrawn_at']}"
    print(f"{seen} (UTC)")


def _list(args, db) -> int:
    rows = repo.active_labels_in(db, ETHEREUM, args.category)
    if args.csv:
        try:
            count = _write_csv(args.csv, rows)
        except OSError as error:
            print(f"error: cannot write the CSV file: {_clean(error)}", file=sys.stderr)
            return 1
        print(f"Wrote {count} active {args.category} claims to {_clean(args.csv)}")
        return 0

    count = 0
    for row in rows:
        print(
            f"{row['address']}  {row['confidence']}  {_clean(row['source'])}"
            f"  {_clean(row['source_ref'])}"
        )
        count += 1
    print(f"{count} active {args.category} claims")
    return 0


def _write_csv(path: str, rows) -> int:
    # utf-8-sig so that Excel reads non-English text correctly.
    with open(path, "w", newline="", encoding="utf-8-sig") as file:
        return write_csv(file, rows)


def _runs(args, db) -> int:
    rows = repo.recent_runs(db, args.limit)
    if not rows:
        print("No import runs yet.")
    for row in rows:
        print(
            f"run {row['id']}  {row['started_at']} UTC  {_clean(row['source'])}"
            f"  {row['status']}: {row['added']} added, {row['unchanged']} unchanged,"
            f" {row['withdrawn']} withdrawn, {row['rejected']} rejected"
        )
        if row["error"]:
            print(f"  error: {_clean(row['error'])}")
    return 0

"""The `detect` command."""

import argparse
import os
import sys

from addrintel.domain.account import DESCRIPTIONS
from addrintel.services.detect import detect
from addrintel.sources.rpc import RpcClient, RpcError

URL_VARIABLE = "ADDRINTEL_RPC_URL"


def add_commands(subparsers) -> None:
    parser = subparsers.add_parser(
        "detect",
        help="check which addresses have code",
        description=f"Ask the Ethereum node at ${URL_VARIABLE} for the code at each "
        "unchecked address. The node's operator sees the addresses.",
    )
    parser.add_argument("--limit", type=_positive, help="check at most this many")


def run(args, db) -> int:
    url = os.environ.get(URL_VARIABLE, "").strip()
    if not url:
        print(f"set {URL_VARIABLE} to an Ethereum JSON-RPC URL", file=sys.stderr)
        return 1
    try:
        report = detect(db, RpcClient(url), limit=args.limit)
    except RpcError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    print(f"checked {sum(report.counts.values())}, failed {len(report.failures)}")
    for account_type, number in sorted(report.counts.items()):
        print(f"  {number}  {DESCRIPTIONS[account_type]}")
    for address, reason in report.failures:
        print(f"  {address}: {reason}")
    if report.not_tried:
        print(f"  stopped after repeated failures; {report.not_tried} not tried")
    return 1 if report.failures else 0


def _positive(text: str) -> int:
    try:
        number = int(text)
    except ValueError:
        number = 0
    if number < 1:
        raise argparse.ArgumentTypeError("must be a whole number above 0")
    return number

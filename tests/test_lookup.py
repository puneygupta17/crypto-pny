import argparse
import csv

import pytest

from addrintel import cli_query
from addrintel.services.lookup import lookup
from addrintel.storage import repository as repo

ADDRESS = "0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed"  # valid EIP-55
OTHER = "0x" + "1" * 40


@pytest.fixture
def db():
    connection = repo.connect(":memory:")
    yield connection
    connection.close()


def claim(db, category="scam", address=ADDRESS, source="manual", ref="ref", note=None):
    """Store one claim in its own run. Return (source id, run id)."""
    source_id = repo.save_source(db, source, "url", "medium")
    run_id = repo.start_run(db, source_id)
    repo.save_label(
        db, address_id=repo.save_address(db, 1, address), source_id=source_id,
        category=category, confidence="high", source_ref=ref, run_id=run_id, note=note,
    )
    repo.finish_run(db, run_id, "succeeded", added=1)
    return source_id, run_id


def withdraw(db, source_id):
    repo.withdraw_missing(db, source_id, repo.start_run(db, source_id))


def command(db, *argv):
    parser = argparse.ArgumentParser()
    cli_query.add_commands(parser.add_subparsers(dest="command", required=True))
    return cli_query.run(parser.parse_args(argv), db)


def test_claims_come_riskiest_first_with_history_apart(db):
    old, _ = claim(db, "sanctioned", source="old")
    withdraw(db, old)
    claim(db, "exchange", source="a")
    claim(db, "scam", source="b")

    found = lookup(db, f" {ADDRESS} ")
    assert [c["category"] for c in found.active] == ["scam", "exchange"]
    assert [c["category"] for c in found.withdrawn] == ["sanctioned"]
    assert found.account_type is None


@pytest.mark.parametrize(
    "address, message",
    [("0x12", "not an Ethereum address"), ("0x5AAe" + ADDRESS[6:], "checksum")],
)
def test_bad_input_is_refused(db, capsys, address, message):
    assert command(db, "lookup", address) == 1
    assert message in capsys.readouterr().err


def test_unknown_address_is_not_called_safe(db, capsys):
    assert command(db, "lookup", OTHER) == 0
    out = capsys.readouterr().out
    assert "No claims found" in out
    assert "Unknown does not mean safe." in out


def test_all_withdrawn_is_not_called_safe(db, capsys):
    source_id, _ = claim(db)
    withdraw(db, source_id)
    command(db, "lookup", ADDRESS.lower())
    out = capsys.readouterr().out
    assert "No active claims" in out
    assert "Unknown does not mean safe." in out
    assert "Withdrawn claims, kept as history (1)" in out
    assert "Highest risk" not in out


def test_account_type_is_shown_once_checked(db, capsys):
    claim(db)
    repo.set_account_type(db, 1, ADDRESS, "delegated")
    command(db, "lookup", ADDRESS)
    assert "EIP-7702" in capsys.readouterr().out


def test_control_characters_are_not_printed(db, capsys):
    claim(db, ref="a\x1b[2Jb", note="x\ry\u202ez\nFake line")
    command(db, "lookup", ADDRESS)
    command(db, "list", "--category", "scam")
    out = capsys.readouterr().out
    assert not {"\x1b", "\r", "\u202e"} & set(out)
    assert "a\\x1b[2Jb" in out
    assert "x\\ry\\u202ez\\nFake line" in out


def test_list_has_only_active_claims_of_the_category(db, capsys):
    source_id, _ = claim(db, address=OTHER, source="old")
    withdraw(db, source_id)
    claim(db, "scam")
    claim(db, "mixer", address="0x" + "2" * 40)
    command(db, "list", "--category", "scam")
    out = capsys.readouterr().out
    assert ADDRESS.lower() in out and OTHER not in out and "2" * 40 not in out
    assert "1 active scam claims" in out


@pytest.mark.parametrize("start", ["=", "+", "-", "@", "\t", "\r", "\n"])
def test_csv_escapes_formulas_in_every_field(db, tmp_path, start):
    text = f"{start}1+1"
    claim(db, source=text, ref=text, note=text)
    path = tmp_path / "out.csv"
    assert command(db, "list", "--category", "scam", "--csv", str(path)) == 0
    with open(path, newline="", encoding="utf-8-sig") as file:
        [row] = list(csv.DictReader(file))
    assert row["address"] == ADDRESS.lower()
    assert [row["source"], row["source_ref"], row["note"]] == ["'" + text] * 3


def test_unwritable_csv_is_reported(db, tmp_path, capsys):
    path = str(tmp_path / "missing" / "out.csv")
    assert command(db, "list", "--category", "scam", "--csv", path) == 1
    assert "cannot write" in capsys.readouterr().err


def test_runs_shows_newest_first_with_errors(db, capsys):
    command(db, "runs")
    assert "No import runs yet." in capsys.readouterr().out

    source_id, _ = claim(db)
    failed = repo.start_run(db, source_id)
    repo.finish_run(db, failed, "failed", error="no valid claims")
    command(db, "runs")
    out = capsys.readouterr().out
    assert out.index("failed") < out.index("succeeded")
    assert "error: no valid claims" in out

    command(db, "runs", "--limit", "1")
    assert "succeeded" not in capsys.readouterr().out


def test_runs_limit_must_be_positive(db):
    with pytest.raises(SystemExit):
        command(db, "runs", "--limit", "-1")

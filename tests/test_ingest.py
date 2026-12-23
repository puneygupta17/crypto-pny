from pathlib import Path

import pytest

from addrintel.cli import main
from addrintel.domain.claim import CATEGORIES
from addrintel.services.ingest import import_source
from addrintel.sources.manual import ManualCsv
from addrintel.storage import repository as repo

SAMPLE = Path(__file__).parent / "fixtures" / "manual_sample.csv"
HEADER = "address,category,confidence,source_ref,note\n"


def row(digit, category="scam", ref="ref"):
    return f"0x{str(digit) * 40},{category},,{ref},\n"


@pytest.fixture
def db():
    connection = repo.connect(":memory:")
    yield connection
    connection.close()


@pytest.fixture
def run(db, tmp_path):
    """Write the text to a CSV file and import it."""

    def do(text, **options):
        path = tmp_path / "claims.csv"
        path.write_text(text, encoding="utf-8")
        return import_source(db, ManualCsv(path), tmp_path / "snapshots", **options)

    return do


def active(db):
    return db.execute("SELECT COUNT(*) FROM label WHERE withdrawn_run_id IS NULL").fetchone()[0]


def test_sample_file_imports_good_rows_and_reports_bad_ones(run, db):
    report = run(SAMPLE.read_text())
    assert (report.status, report.added) == ("succeeded", 3)
    assert [(line, reason) for line, _, reason in report.rejected] == [
        (5, "address is bad_checksum"),
        (6, "source_ref is empty"),
    ]
    assert db.execute("SELECT COUNT(*) FROM rejected_record").fetchone()[0] == 2


def test_reimport_changes_nothing(run, db):
    run(HEADER + row(1) + row(2))
    report = run(HEADER + row(1) + row(2))
    assert (report.added, report.unchanged, report.withdrawn) == (0, 2, 0)
    assert active(db) == 2


def test_small_drop_withdraws_the_missing_claim(run, db):
    run(HEADER + "".join(row(n) for n in range(1, 6)))
    report = run(HEADER + "".join(row(n) for n in range(1, 5)))  # exactly 20% fewer
    assert (report.status, report.withdrawn, active(db)) == ("succeeded", 1, 4)


def test_large_drop_is_refused_unless_forced(run, db):
    run(HEADER + row(1) + row(2) + row(3))
    refused = run(HEADER + row(1))
    assert refused.status == "failed"
    assert "down from 3" in refused.error
    assert active(db) == 3

    forced = run(HEADER + row(1), force=True)
    assert (forced.status, forced.withdrawn, active(db)) == ("succeeded", 2, 1)


@pytest.mark.parametrize(
    "text, message",
    [
        (HEADER, "no valid claims"),
        ("address,category\n", "missing columns"),
        (HEADER + '"never closed', "unexpected end of data"),
    ],
)
def test_unusable_file_fails_and_keeps_old_claims(run, db, text, message):
    run(HEADER + row(1))
    report = run(text, force=True)
    assert report.status == "failed"
    assert message in report.error
    assert active(db) == 1


def test_error_halfway_rolls_everything_back(run, db, monkeypatch):
    real = repo.save_label
    calls = []

    def fail_second(*args, **kwargs):
        calls.append(1)
        if len(calls) == 2:
            raise RuntimeError("boom")
        return real(*args, **kwargs)

    monkeypatch.setattr(repo, "save_label", fail_second)
    report = run(HEADER + row(1) + row(2))
    assert (report.status, report.error, report.added) == ("failed", "boom", 0)
    assert active(db) == 0
    assert db.execute("SELECT status FROM import_run").fetchone()[0] == "failed"


def test_bad_rows_are_rejected_one_by_one(run):
    report = run(HEADER + row(1) + row(1) + row(2, category="nice") + "0x12,scam,,ref,a,b\n\n")
    assert report.added == 1
    assert [reason for _, _, reason in report.rejected] == [
        "repeats an earlier line",
        "unknown category 'nice'",
        "too many columns",
    ]


def test_excel_byte_order_mark_is_accepted(run):
    assert run("\ufeff" + HEADER + row(1)).added == 1


def test_missing_file_is_a_failed_run(db, tmp_path):
    report = import_source(db, ManualCsv(tmp_path / "nope.csv"), tmp_path / "snapshots")
    assert report.status == "failed"


def test_categories_match_the_database(db):
    stored = db.execute("SELECT code FROM category ORDER BY risk_rank")
    assert tuple(r["code"] for r in stored) == CATEGORIES


def test_command_line(tmp_path, capsys):
    data = str(tmp_path / "data")
    assert main(["--data", data, "import", "manual", "--file", str(SAMPLE)]) == 0
    assert "3 added" in capsys.readouterr().out
    assert len(list((tmp_path / "data" / "snapshots" / "manual").iterdir())) == 1

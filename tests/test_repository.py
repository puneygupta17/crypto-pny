import sqlite3

import pytest

from addrintel.storage import repository as repo

ADDRESS = "0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed"


@pytest.fixture
def db():
    connection = repo.connect(":memory:")
    yield connection
    connection.close()


def claim(db, source="ofac", category="sanctioned", run_id=None):
    """Save one claim the way an import would. Return (result, source_id, run_id)."""
    source_id = repo.save_source(db, source, "https://example.org", "high")
    run_id = run_id or repo.start_run(db, source_id)
    result = repo.save_label(
        db,
        address_id=repo.save_address(db, 1, ADDRESS),
        source_id=source_id,
        category=category,
        confidence="high",
        source_ref="entry 1",
        run_id=run_id,
    )
    return result, source_id, run_id


def test_reimport_creates_no_duplicates(db):
    assert claim(db)[0] == "added"
    assert claim(db)[0] == "unchanged"
    assert len(repo.labels_for(db, 1, ADDRESS)) == 1
    assert db.execute("SELECT COUNT(*) FROM address").fetchone()[0] == 1


def test_conflicting_claims_are_kept_riskiest_first(db):
    claim(db, source="community", category="exchange")
    claim(db, source="ofac", category="sanctioned")
    found = [row["category"] for row in repo.labels_for(db, 1, ADDRESS)]
    assert found == ["sanctioned", "exchange"]


def test_withdrawn_claim_stays_as_history_and_can_return(db):
    _, source_id, _ = claim(db)
    later_run = repo.start_run(db, source_id)
    assert repo.withdraw_missing(db, source_id, later_run) == 1
    assert repo.count_active_labels(db, source_id) == 0
    assert repo.labels_for(db, 1, ADDRESS)[0]["withdrawn_at"] is not None

    assert claim(db)[0] == "added"
    history = repo.labels_for(db, 1, ADDRESS)
    assert [row["withdrawn_at"] is None for row in history] == [True, False]


def test_withdrawing_leaves_other_sources_alone(db):
    claim(db, source="community", category="scam")
    _, ofac, _ = claim(db)
    repo.withdraw_missing(db, ofac, repo.start_run(db, ofac))
    assert [row["source"] for row in repo.labels_for(db, 1, ADDRESS)
            if row["withdrawn_at"] is None] == ["community"]


def test_failed_transaction_leaves_nothing_behind(db):
    with pytest.raises(sqlite3.IntegrityError):
        with db:
            claim(db)
            claim(db, category="not-a-category")
    assert repo.labels_for(db, 1, ADDRESS) == []


def test_data_survives_reopening(tmp_path):
    path = tmp_path / "test.db"
    first = repo.connect(path)
    with first:
        claim(first)
    first.close()

    second = repo.connect(path)  # must not try to create the tables again
    assert len(repo.labels_for(second, 1, ADDRESS)) == 1
    second.close()


def test_unknown_address_has_no_claims(db):
    assert repo.labels_for(db, 1, ADDRESS) == []

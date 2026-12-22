import sqlite3
from pathlib import Path

import addrintel.storage

SCHEMA = Path(addrintel.storage.__file__).with_name("schema.sql")


def make_db():
    db = sqlite3.connect(":memory:")
    db.executescript(SCHEMA.read_text())
    return db


def test_schema_loads_with_categories():
    count = make_db().execute("SELECT COUNT(*) FROM category").fetchone()[0]
    assert count == 5


def test_uppercase_address_is_refused():
    db = make_db()
    try:
        db.execute("INSERT INTO address (chain_id, address) VALUES (1, ?)", ("0x" + "A" * 40,))
    except sqlite3.IntegrityError:
        return
    raise AssertionError("uppercase address was stored")

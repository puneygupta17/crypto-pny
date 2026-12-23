"""All SQL lives here.

No function commits. The caller owns the transaction (`with db:`), so several
calls succeed or fail together.
"""

import sqlite3
from pathlib import Path

SCHEMA = Path(__file__).with_name("schema.sql")


def connect(path: str | Path) -> sqlite3.Connection:
    """Open the database, creating the tables if it is new."""
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row  # read columns by name
    db.execute("PRAGMA foreign_keys = ON")  # off by default, per connection
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name = 'label'").fetchone():
        # One transaction, so a crash cannot leave half a schema.
        db.executescript(f"BEGIN;\n{SCHEMA.read_text()}\nCOMMIT;")
    return db


def save_source(db, name: str, url: str, default_confidence: str) -> int:
    """Add the source, or update it if the name exists. Return its id."""
    db.execute(
        """INSERT INTO source (name, url, default_confidence) VALUES (?, ?, ?)
           ON CONFLICT (name) DO UPDATE SET
             url = excluded.url, default_confidence = excluded.default_confidence""",
        (name, url, default_confidence),
    )
    return db.execute("SELECT id FROM source WHERE name = ?", (name,)).fetchone()["id"]


def start_run(db, source_id: int) -> int:
    return db.execute(
        "INSERT INTO import_run (source_id) VALUES (?)", (source_id,)
    ).lastrowid


def finish_run(
    db, run_id: int, status: str, *, snapshot_sha256=None, added=0,
    unchanged=0, withdrawn=0, rejected=0, error=None,
) -> None:
    db.execute(
        """UPDATE import_run SET finished_at = datetime('now'), status = ?,
             snapshot_sha256 = ?, added = ?, unchanged = ?, withdrawn = ?,
             rejected = ?, error = ?
           WHERE id = ?""",
        (status, snapshot_sha256, added, unchanged, withdrawn, rejected, error, run_id),
    )


def save_address(db, chain_id: int, address: str) -> int:
    """Return the id of this chain + address, creating it if needed.

    The address must already be validated; this only lowercases it.
    """
    key = (chain_id, address.lower())
    db.execute(
        """INSERT INTO address (chain_id, address) VALUES (?, ?)
           ON CONFLICT (chain_id, address) DO NOTHING""",
        key,
    )
    return db.execute(
        "SELECT id FROM address WHERE chain_id = ? AND address = ?", key
    ).fetchone()["id"]


def save_label(
    db, *, address_id: int, source_id: int, category: str, confidence: str,
    source_ref: str, run_id: int, note: str | None = None,
) -> str:
    """Record a source's claim. Return 'added' or 'unchanged'.

    An active claim is refreshed. A withdrawn one stays as history, so a claim
    that comes back becomes a new row.
    """
    active = db.execute(
        """SELECT id FROM label
           WHERE address_id = ? AND source_id = ? AND category_code = ?
             AND withdrawn_run_id IS NULL""",
        (address_id, source_id, category),
    ).fetchone()
    if active:
        db.execute(
            """UPDATE label SET confidence = ?, source_ref = ?, note = ?,
                 last_run_id = ?
               WHERE id = ?""",
            (confidence, source_ref, note, run_id, active["id"]),
        )
        return "unchanged"

    db.execute(
        """INSERT INTO label (address_id, source_id, category_code, confidence,
             source_ref, note, first_run_id, last_run_id)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (address_id, source_id, category, confidence, source_ref, note, run_id, run_id),
    )
    return "added"


def withdraw_missing(db, source_id: int, run_id: int) -> int:
    """Withdraw this source's claims that this run did not see. Return how many."""
    return db.execute(
        """UPDATE label SET withdrawn_run_id = ?
           WHERE source_id = ? AND last_run_id <> ? AND withdrawn_run_id IS NULL""",
        (run_id, source_id, run_id),
    ).rowcount


def withdraw_label(db, label_id: int, source_id: int, run_id: int) -> int:
    """Withdraw one active claim of this source. Return 1, or 0 if there is none."""
    return db.execute(
        """UPDATE label SET withdrawn_run_id = ?
           WHERE id = ? AND source_id = ? AND withdrawn_run_id IS NULL""",
        (run_id, label_id, source_id),
    ).rowcount


def count_active_labels(db, source_id: int) -> int:
    return db.execute(
        """SELECT COUNT(*) FROM label
           WHERE source_id = ? AND withdrawn_run_id IS NULL""",
        (source_id,),
    ).fetchone()[0]


def add_rejected(db, run_id: int, raw_value: str, reason: str) -> None:
    db.execute(
        "INSERT INTO rejected_record (run_id, raw_value, reason) VALUES (?, ?, ?)",
        (run_id, raw_value, reason),
    )


def labels_for(db, chain_id: int, address: str) -> list[sqlite3.Row]:
    """Every claim about an address: active before withdrawn, riskiest first."""
    return db.execute(
        """SELECT l.id, l.category_code AS category, l.confidence, l.source_ref,
                  l.note, s.name AS source,
                  first.started_at AS first_seen,
                  last.started_at AS last_seen,
                  gone.started_at AS withdrawn_at
           FROM address a
           JOIN label l ON l.address_id = a.id
           JOIN source s ON s.id = l.source_id
           JOIN category c ON c.code = l.category_code
           JOIN import_run first ON first.id = l.first_run_id
           JOIN import_run last ON last.id = l.last_run_id
           LEFT JOIN import_run gone ON gone.id = l.withdrawn_run_id
           WHERE a.chain_id = ? AND a.address = ?
           ORDER BY l.withdrawn_run_id IS NOT NULL, c.risk_rank, s.name""",
        (chain_id, address.lower()),
    ).fetchall()


def unchecked_addresses(db, chain_id: int) -> list[str]:
    """Addresses whose account type has not been looked up yet."""
    rows = db.execute(
        """SELECT address FROM address
           WHERE chain_id = ? AND account_type = 'unchecked' ORDER BY id""",
        (chain_id,),
    )
    return [row["address"] for row in rows]


def set_account_type(db, chain_id: int, address: str, account_type: str) -> None:
    db.execute(
        """UPDATE address SET account_type = ?, checked_at = datetime('now')
           WHERE chain_id = ? AND address = ?""",
        (account_type, chain_id, address.lower()),
    )


def get_address(db, chain_id: int, address: str) -> sqlite3.Row | None:
    """The stored account type of one address, or None if it is not stored."""
    return db.execute(
        """SELECT account_type, checked_at FROM address
           WHERE chain_id = ? AND address = ?""",
        (chain_id, address.lower()),
    ).fetchone()


def active_labels_in(db, chain_id: int, category: str) -> sqlite3.Cursor:
    """Active claims in one category, oldest first.

    Returns the cursor, not a list, so a large export is read row by row.
    """
    return db.execute(
        """SELECT a.address, l.category_code AS category, l.confidence,
                  s.name AS source, l.source_ref, l.note,
                  first.started_at AS first_seen,
                  last.started_at AS last_seen,
                  a.account_type
           FROM label l
           JOIN address a ON a.id = l.address_id
           JOIN source s ON s.id = l.source_id
           JOIN import_run first ON first.id = l.first_run_id
           JOIN import_run last ON last.id = l.last_run_id
           WHERE l.category_code = ? AND l.withdrawn_run_id IS NULL
             AND a.chain_id = ?
           ORDER BY l.id""",
        (category, chain_id),
    )


def recent_runs(db, limit: int) -> list[sqlite3.Row]:
    """The latest import runs, newest first."""
    return db.execute(
        """SELECT r.id, s.name AS source, r.started_at, r.finished_at, r.status,
                  r.added, r.unchanged, r.withdrawn, r.rejected, r.error
           FROM import_run r
           JOIN source s ON s.id = r.source_id
           ORDER BY r.id DESC
           LIMIT ?""",
        (limit,),
    ).fetchall()

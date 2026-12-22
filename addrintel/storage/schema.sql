PRAGMA foreign_keys = ON;  -- set this on every connection

CREATE TABLE chain (
  chain_id INTEGER PRIMARY KEY,
  name     TEXT NOT NULL UNIQUE
);

CREATE TABLE address (
  id           INTEGER PRIMARY KEY,
  chain_id     INTEGER NOT NULL REFERENCES chain,
  address      TEXT NOT NULL CHECK (length(address) = 42 AND address = lower(address)),
  account_type TEXT NOT NULL DEFAULT 'unchecked'
               CHECK (account_type IN ('unchecked','eoa','contract','delegated')),
  checked_at   TEXT,
  UNIQUE (chain_id, address)
);

CREATE TABLE source (
  id                 INTEGER PRIMARY KEY,
  name               TEXT NOT NULL UNIQUE,
  url                TEXT NOT NULL,
  default_confidence TEXT NOT NULL CHECK (default_confidence IN ('low','medium','high')),
  terms_note         TEXT
);

CREATE TABLE category (
  code      TEXT PRIMARY KEY,
  risk_rank INTEGER NOT NULL
);

CREATE TABLE import_run (
  id              INTEGER PRIMARY KEY,
  source_id       INTEGER NOT NULL REFERENCES source,
  started_at      TEXT NOT NULL DEFAULT (datetime('now')),
  finished_at     TEXT,
  status          TEXT NOT NULL DEFAULT 'running'
                  CHECK (status IN ('running','succeeded','failed')),
  snapshot_sha256 TEXT,
  added INTEGER DEFAULT 0, unchanged INTEGER DEFAULT 0,
  withdrawn INTEGER DEFAULT 0, rejected INTEGER DEFAULT 0,
  error TEXT
);

CREATE TABLE label (
  id               INTEGER PRIMARY KEY,
  address_id       INTEGER NOT NULL REFERENCES address,
  source_id        INTEGER NOT NULL REFERENCES source,
  category_code    TEXT NOT NULL REFERENCES category,
  confidence       TEXT NOT NULL CHECK (confidence IN ('low','medium','high')),
  source_ref       TEXT NOT NULL CHECK (length(trim(source_ref)) > 0),
  note             TEXT,
  first_run_id     INTEGER NOT NULL REFERENCES import_run,
  last_run_id      INTEGER NOT NULL REFERENCES import_run,
  withdrawn_run_id INTEGER REFERENCES import_run
);

-- one active claim per address, source and category
CREATE UNIQUE INDEX label_active ON label (address_id, source_id, category_code)
  WHERE withdrawn_run_id IS NULL;
CREATE INDEX label_by_category ON label (category_code) WHERE withdrawn_run_id IS NULL;
CREATE INDEX label_by_address  ON label (address_id);

CREATE TABLE rejected_record (
  id        INTEGER PRIMARY KEY,
  run_id    INTEGER NOT NULL REFERENCES import_run,
  raw_value TEXT NOT NULL,
  reason    TEXT NOT NULL
);

INSERT INTO chain VALUES (1,'ethereum');
INSERT INTO category VALUES
  ('sanctioned',1),('scam',2),('mixer',3),('exchange',4),('contract',5);

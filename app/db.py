"""Tiny SQLite helper. Plain sqlite3 keeps the SQL visible and easy to explain."""
import os
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS payments (
    id           TEXT PRIMARY KEY,
    -- Amount in the currency's smallest unit ("minor units"). XOF has no decimals,
    -- so 67000 means 67,000 francs. For a currency like USD it would be cents.
    amount_minor INTEGER NOT NULL,
    currency     TEXT    NOT NULL,
    method       TEXT    NOT NULL,            -- mobile_money | card
    status       TEXT    NOT NULL DEFAULT 'pending'
                 CHECK (status IN ('pending', 'succeeded', 'failed', 'refunded')),
    created_at   TEXT    NOT NULL,            -- ISO 8601, UTC: when the payment was created
    completed_at TEXT                         -- when it reached its final status (NULL while pending)
);

-- One row per webhook event. The PRIMARY KEY on event_id is what makes
-- processing idempotent: a replayed event cannot be inserted a second time.
CREATE TABLE IF NOT EXISTS webhook_events (
    event_id    TEXT PRIMARY KEY,
    payment_id  TEXT NOT NULL REFERENCES payments(id),
    event_type  TEXT NOT NULL,
    received_at TEXT NOT NULL
);
"""


def db_path() -> str:
    # Read at call time so tests can point to a temporary database.
    return os.environ.get("YES_DB", "payments.db")


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(db_path())
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_conn()
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()

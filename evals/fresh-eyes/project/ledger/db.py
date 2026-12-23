"""The SQLite connection, schema and migrations."""

import sqlite3

# Creates a new database. Don't edit this to change the schema: add a migration instead.
SCHEMA = """
CREATE TABLE IF NOT EXISTS invoices (
    id INTEGER PRIMARY KEY,
    customer TEXT NOT NULL,
    total_cents INTEGER NOT NULL,
    due_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY,
    invoice_id INTEGER NOT NULL REFERENCES invoices(id),
    amount_cents INTEGER NOT NULL,
    paid_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS migrations (name TEXT PRIMARY KEY);
"""

# (name, SQL) pairs. Each runs once per database, in order, so new and existing
# databases end up with the same schema.
MIGRATIONS = []


def connect(path=":memory:"):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    done = {row[0] for row in conn.execute("SELECT name FROM migrations")}
    for name, sql in MIGRATIONS:
        if name not in done:
            conn.executescript(sql)
            conn.execute("INSERT INTO migrations (name) VALUES (?)", (name,))
    conn.commit()
    return conn

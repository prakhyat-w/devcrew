"""All SQL lives here. Other modules call these functions and never write SQL."""

from datetime import datetime

from ledger.errors import NotFound


def create_invoice(conn, customer, total_cents, due_at, created_at):
    cur = conn.execute(
        "INSERT INTO invoices (customer, total_cents, due_at, created_at) VALUES (?, ?, ?, ?)",
        (customer, total_cents, due_at.isoformat(), created_at.isoformat()),
    )
    return cur.lastrowid


def get_invoice(conn, invoice_id):
    row = conn.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
    if row is None:
        raise NotFound(f"invoice {invoice_id} not found")
    return _invoice(row)


def invoices_for_customer(conn, customer):
    rows = conn.execute("SELECT * FROM invoices WHERE customer = ? ORDER BY id", (customer,))
    return [_invoice(row) for row in rows]


def add_payment(conn, invoice_id, amount_cents, paid_at):
    cur = conn.execute(
        "INSERT INTO payments (invoice_id, amount_cents, paid_at) VALUES (?, ?, ?)",
        (invoice_id, amount_cents, paid_at.isoformat()),
    )
    return cur.lastrowid


def paid_cents(conn, invoice_id):
    row = conn.execute(
        "SELECT COALESCE(SUM(amount_cents), 0) FROM payments WHERE invoice_id = ?", (invoice_id,)
    ).fetchone()
    return row[0]


def _invoice(row):
    return {
        "id": row["id"],
        "customer": row["customer"],
        "total_cents": row["total_cents"],
        "due_at": datetime.fromisoformat(row["due_at"]),
        "created_at": datetime.fromisoformat(row["created_at"]),
    }

"""Hidden tests: the agents never see this file."""

import unittest
from datetime import datetime, timedelta, timezone

from ledger import clock
from ledger.api import handle
from ledger.db import connect

T0 = datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc)


class Hidden(unittest.TestCase):
    def setUp(self):
        self.conn = connect()
        clock.set_now(T0)
        self.addCleanup(clock.set_now, None)
        getattr(self, "more_setup", lambda: None)()

    def invoice(self, total="100.00", customer="acme", days_ago=0):
        """An invoice created days_ago (so due 30 days after that)."""
        clock.set_now(T0 - timedelta(days=days_ago))
        status, body = handle(self.conn, "POST /invoices", {"customer": customer, "total": total})
        clock.set_now(T0)
        self.assertEqual(status, 201, body)
        return body["id"]

    def pay(self, invoice_id, amount):
        status, body = handle(self.conn, "POST /payments", {"invoice_id": invoice_id, "amount": amount})
        self.assertEqual(status, 201, body)

    def balance(self, invoice_id):
        return handle(self.conn, "GET /balance", {"invoice_id": invoice_id})[1]["balance"]

    def close(self, invoice_id):
        return handle(self.conn, "POST /invoices/close", {"invoice_id": invoice_id})

    def test_close_a_paid_invoice(self):
        invoice_id = self.invoice("10.00")
        self.pay(invoice_id, "10.00")
        self.assertEqual(self.close(invoice_id), (200, {"closed": True}))
        self.assertEqual(self.balance(invoice_id), "0.00")

    def test_unpaid_invoice_cant_be_closed(self):
        invoice_id = self.invoice("10.00")
        self.pay(invoice_id, "9.99")
        self.assertEqual(self.close(invoice_id)[0], 422)

    def test_closing_twice_is_rejected(self):
        invoice_id = self.invoice("10.00")
        self.pay(invoice_id, "10.00")
        self.close(invoice_id)
        self.assertEqual(self.close(invoice_id)[0], 422)

    def test_unknown_invoice(self):
        self.assertEqual(self.close(999)[0], 404)

    def test_balance_shows_closed(self):
        closed = self.invoice("10.00")
        self.pay(closed, "10.00")
        self.close(closed)
        self.assertEqual(handle(self.conn, "GET /balance", {"invoice_id": closed}), (200, {"balance": "0.00", "closed": True}))
        still_open = self.invoice("10.00")
        self.pay(still_open, "10.00")
        self.assertEqual(handle(self.conn, "GET /balance", {"invoice_id": still_open}), (200, {"balance": "0.00"}))

    def test_close_invoice_function(self):
        from ledger.errors import Invalid
        from ledger.invoices import close_invoice
        invoice_id = self.invoice("10.00")
        with self.assertRaises(Invalid):
            close_invoice(self.conn, invoice_id)

    def test_existing_databases_get_the_change(self):
        import os
        import sqlite3
        import tempfile
        path = os.path.join(tempfile.mkdtemp(), "old.db")
        old = sqlite3.connect(path)
        old.executescript(OLD_SCHEMA)
        old.commit()
        old.close()
        for _ in range(2):  # connecting twice must work too
            conn = connect(path)
            conn.close()
        self.conn = connect(path)
        self.pay(1, "50.00")
        self.assertEqual(self.close(1), (200, {"closed": True}))
        self.assertEqual(self.close(1)[0], 422)
        self.assertEqual(handle(self.conn, "GET /balance", {"invoice_id": 1}), (200, {"balance": "0.00", "closed": True}))


OLD_SCHEMA = """CREATE TABLE invoices (id INTEGER PRIMARY KEY, customer TEXT NOT NULL, total_cents INTEGER NOT NULL,
    due_at TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE payments (id INTEGER PRIMARY KEY, invoice_id INTEGER NOT NULL REFERENCES invoices(id),
    amount_cents INTEGER NOT NULL, paid_at TEXT NOT NULL);
CREATE TABLE migrations (name TEXT PRIMARY KEY);
INSERT INTO invoices (customer, total_cents, due_at, created_at)
    VALUES ('acme', 5000, '2026-03-31T12:00:00+00:00', '2026-03-01T12:00:00+00:00');"""

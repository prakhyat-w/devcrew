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

    def export(self, customer="acme"):
        import csv
        import io
        status, body = handle(self.conn, "GET /export", {"customer": customer})
        self.assertEqual(status, 200)
        return list(csv.reader(io.StringIO(body["csv"])))

    def test_rows_in_id_order(self):
        first = self.invoice("123.45")
        self.pay(first, "3.45")
        second = self.invoice("2500.00", days_ago=10)
        self.assertEqual(self.export(), [
            ["id", "total", "balance", "due_date"],
            [str(first), "123.45", "120.00", "2026-03-31"],
            [str(second), "2500.00", "2500.00", "2026-03-21"],
        ])

    def test_only_this_customer(self):
        self.invoice(customer="globex")
        self.assertEqual(self.export(), [["id", "total", "balance", "due_date"]])

    def test_customer_is_required(self):
        self.assertEqual(handle(self.conn, "GET /export", {})[0], 422)

    def test_other_routes_still_format_amounts_the_same(self):
        invoice_id = self.invoice("2500.00")
        self.assertEqual(self.balance(invoice_id), "2500.00")

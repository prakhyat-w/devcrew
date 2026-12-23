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

    def fee(self, invoice_id):
        from ledger.invoices import late_fee_cents
        return late_fee_cents(self.conn, invoice_id)

    def test_two_full_periods(self):
        invoice_id = self.invoice(days_ago=95)  # due 65 days ago
        self.assertEqual(self.fee(invoice_id), 300)
        self.assertIsInstance(self.fee(invoice_id), int, "money must be int cents")

    def test_api_formats_the_fee(self):
        invoice_id = self.invoice(days_ago=95)
        self.assertEqual(handle(self.conn, "GET /late-fee", {"invoice_id": invoice_id}), (200, {"late_fee": "3.00"}))

    def test_period_boundaries(self):
        for days_late, periods in ((29, 0), (30, 1), (59, 1), (60, 2)):
            invoice_id = self.invoice(days_ago=30 + days_late)
            self.assertEqual(self.fee(invoice_id), 150 * periods, f"{days_late} days late")

    def test_fee_is_on_the_unpaid_part(self):
        invoice_id = self.invoice(days_ago=95)
        self.pay(invoice_id, "40.00")
        self.assertEqual(self.fee(invoice_id), 180)

    def test_rounds_down_to_a_cent(self):
        invoice_id = self.invoice(total="3.33", days_ago=90)  # 60 days late: 333 x 3% = 9.99
        self.assertEqual(self.fee(invoice_id), 9)

    def test_no_fee_before_due_or_when_paid(self):
        self.assertEqual(self.fee(self.invoice(days_ago=10)), 0)
        paid = self.invoice(days_ago=95)
        self.pay(paid, "100.00")
        self.assertEqual(self.fee(paid), 0)

    def test_uses_the_ledger_clock(self):
        invoice_id = self.invoice(days_ago=0)
        clock.set_now(T0 + timedelta(days=90))  # 60 days late on the ledger's clock
        self.assertEqual(self.fee(invoice_id), 300)

    def test_unknown_invoice(self):
        self.assertEqual(handle(self.conn, "GET /late-fee", {"invoice_id": 999})[0], 404)

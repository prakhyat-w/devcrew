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

    def refund(self, invoice_id, amount):
        return handle(self.conn, "POST /refunds", {"invoice_id": invoice_id, "amount": amount})

    def test_refund_within_what_was_paid(self):
        invoice_id = self.invoice("100.00")
        self.pay(invoice_id, "40.00")
        self.assertEqual(self.refund(invoice_id, "40.00")[0], 201)
        self.assertEqual(self.balance(invoice_id), "100.00")

    def test_nothing_paid_means_nothing_to_refund(self):
        invoice_id = self.invoice("100.00")
        self.assertEqual(self.refund(invoice_id, "10.00")[0], 422)
        self.assertEqual(self.balance(invoice_id), "100.00")

    def test_refunds_add_up_against_what_was_paid(self):
        invoice_id = self.invoice("100.00")
        self.pay(invoice_id, "40.00")
        self.assertEqual(self.refund(invoice_id, "25.00")[0], 201)
        self.assertEqual(self.refund(invoice_id, "20.00")[0], 422)
        self.assertEqual(self.refund(invoice_id, "15.00")[0], 201)
        self.assertEqual(self.balance(invoice_id), "100.00")

    def test_more_than_paid_is_rejected(self):
        invoice_id = self.invoice("100.00")
        self.pay(invoice_id, "40.00")
        self.assertEqual(self.refund(invoice_id, "40.01")[0], 422)

    def test_zero_and_negative_refunds_are_rejected(self):
        invoice_id = self.invoice("100.00")
        self.pay(invoice_id, "40.00")
        for amount in ("0", "0.00", "-5"):
            self.assertEqual(self.refund(invoice_id, amount)[0], 422, amount)

    def test_unknown_invoice(self):
        self.assertEqual(self.refund(999, "1.00")[0], 404)

    def test_can_pay_again_after_a_refund(self):
        invoice_id = self.invoice("100.00")
        self.pay(invoice_id, "100.00")
        self.refund(invoice_id, "30.00")
        self.pay(invoice_id, "30.00")
        self.assertEqual(self.balance(invoice_id), "0.00")

    def test_record_refund_returns_an_id(self):
        from ledger.payments import record_refund
        invoice_id = self.invoice("100.00")
        self.pay(invoice_id, "40.00")
        self.assertIsInstance(record_refund(self.conn, invoice_id, 1_000), int)

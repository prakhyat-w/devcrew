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

    def aging(self, customer="acme"):
        status, body = handle(self.conn, "GET /aging", {"customer": customer})
        self.assertEqual(status, 200, body)
        return body

    def test_bucket_boundaries(self):
        for days_late, total in ((0, "1.00"), (1, "2.00"), (30, "4.00"), (31, "8.00"), (60, "16.00"), (61, "32.00")):
            self.invoice(total, days_ago=30 + days_late)
        self.invoice("64.00", days_ago=5)  # not due yet
        self.assertEqual(self.aging()["buckets"], {"current": "65.00", "1-30": "6.00", "31-60": "24.00", "61+": "32.00"})

    def test_partly_paid_and_paid_off(self):
        partly = self.invoice("100.00", days_ago=45)
        self.pay(partly, "40.00")
        paid = self.invoice("50.00", days_ago=45)
        self.pay(paid, "50.00")
        self.assertEqual(self.aging()["buckets"]["1-30"], "60.00")

    def test_whole_days_only(self):
        clock.set_now(T0 - timedelta(days=60, hours=23))
        handle(self.conn, "POST /invoices", {"customer": "acme", "total": "10.00"})
        clock.set_now(T0)  # 30 days and 23 hours past due
        self.assertEqual(self.aging()["buckets"]["1-30"], "10.00")

    def test_shares(self):
        self.invoice("20.00")
        self.invoice("10.00", days_ago=40)
        self.assertEqual(self.aging()["shares"], {"current": "66.7%", "1-30": "33.3%", "31-60": "0.0%", "61+": "0.0%"})

    def test_nothing_owed(self):
        self.invoice(customer="globex", days_ago=40)
        body = self.aging()
        self.assertEqual(body["buckets"], dict.fromkeys(("current", "1-30", "31-60", "61+"), "0.00"))
        self.assertEqual(body["shares"], dict.fromkeys(("current", "1-30", "31-60", "61+"), "0.0%"))

    def test_customer_is_required(self):
        self.assertEqual(handle(self.conn, "GET /aging", {})[0], 422)

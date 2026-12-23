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

    def test_plain_amounts_still_parse_exactly(self):
        from ledger.money import parse_amount
        for text, cents in (("19.99", 1999), ("4.35", 435), ("0.29", 29), ("5", 500), ("1.1", 110), ("0.07", 7)):
            self.assertEqual(parse_amount(text), cents, text)
            self.assertIsInstance(parse_amount(text), int)

    def test_dollar_sign_commas_and_whitespace(self):
        from ledger.money import parse_amount
        for text, cents in (("$1,234.56", 123456), ("1,234,567.89", 123456789), (" 12.50 ", 1250), ("$5", 500), ("999", 99900)):
            self.assertEqual(parse_amount(text), cents, text)

    def test_still_rejects_bad_amounts(self):
        from ledger.errors import Invalid
        from ledger.money import parse_amount
        for text in ("-1", "-$5", "$-5", "1.005", "12,34", "1,2345", ",123", "1,,234", "", " ", "$", "abc", "NaN", "inf", "1.2.3"):
            with self.assertRaises(Invalid, msg=text):
                parse_amount(text)

    def test_routes_accept_the_new_format(self):
        invoice_id = self.invoice("$1,000.00")
        self.pay(invoice_id, "$250.50")
        self.assertEqual(self.balance(invoice_id), "749.50")
        self.assertEqual(handle(self.conn, "POST /invoices", {"customer": "acme", "total": "-$5"})[0], 422)

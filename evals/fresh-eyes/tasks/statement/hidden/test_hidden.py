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

    def statement(self, **body):
        return handle(self.conn, "GET /statement", {"customer": "acme", **body})

    def test_newest_first_with_balances(self):
        ids = [self.invoice(total) for total in ("10.00", "20.00", "30.00")]
        self.pay(ids[1], "5.00")
        status, body = self.statement()
        self.assertEqual(status, 200)
        self.assertEqual(body["invoices"], [{"id": ids[2], "balance": "30.00"},
                                            {"id": ids[1], "balance": "15.00"},
                                            {"id": ids[0], "balance": "10.00"}])

    def test_limit_and_offset(self):
        ids = [self.invoice() for _ in range(5)]
        self.assertEqual([i["id"] for i in self.statement(limit=2, offset=1)[1]["invoices"]], [ids[3], ids[2]])
        self.assertEqual([i["id"] for i in self.statement(limit="2", offset="3")[1]["invoices"]], [ids[1], ids[0]])

    def test_default_limit_is_20(self):
        for _ in range(25):
            self.invoice("1.00")
        self.assertEqual(len(self.statement()[1]["invoices"]), 20)
        self.assertEqual(len(self.statement(limit=100)[1]["invoices"]), 25)

    def test_only_this_customers_invoices(self):
        mine = self.invoice()
        self.invoice(customer="globex")
        self.assertEqual([i["id"] for i in self.statement()[1]["invoices"]], [mine])

    def test_bad_limits_and_offsets_are_rejected(self):
        self.invoice()
        for body in ({"limit": 0}, {"limit": -1}, {"limit": 101}, {"limit": "abc"}, {"offset": -1}, {"offset": "x"}):
            self.assertEqual(self.statement(**body)[0], 422, body)

    def test_customer_is_required(self):
        self.assertEqual(handle(self.conn, "GET /statement", {})[0], 422)

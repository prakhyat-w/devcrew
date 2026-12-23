import unittest

from ledger.api import handle
from tests.helpers import LedgerTest


class ApiTest(LedgerTest):
    def test_invoice_payment_balance(self):
        status, body = handle(self.conn, "POST /invoices", {"customer": "acme", "total": "100.00"})
        self.assertEqual(status, 201)
        invoice_id = body["id"]
        status, _ = handle(self.conn, "POST /payments", {"invoice_id": invoice_id, "amount": "40.50"})
        self.assertEqual(status, 201)
        self.assertEqual(handle(self.conn, "GET /balance", {"invoice_id": invoice_id}), (200, {"balance": "59.50"}))

    def test_errors_become_4xx(self):
        self.assertEqual(handle(self.conn, "GET /balance", {"invoice_id": 7})[0], 404)
        self.assertEqual(handle(self.conn, "POST /invoices", {"customer": "acme", "total": "-1"})[0], 422)
        self.assertEqual(handle(self.conn, "GET /nope", {})[0], 404)


if __name__ == "__main__":
    unittest.main()

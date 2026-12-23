import unittest
from datetime import timedelta

from ledger import clock, invoices, payments
from ledger.errors import Invalid, NotFound
from tests.helpers import T0, LedgerTest


class InvoicesTest(LedgerTest):
    def test_create_and_balance(self):
        invoice_id = invoices.create_invoice(self.conn, "acme", 10_000)
        payments.record_payment(self.conn, invoice_id, 2_500)
        self.assertEqual(invoices.balance_cents(self.conn, invoice_id), 7_500)

    def test_create_rejects_bad_input(self):
        with self.assertRaises(Invalid):
            invoices.create_invoice(self.conn, "", 100)
        with self.assertRaises(Invalid):
            invoices.create_invoice(self.conn, "acme", 0)

    def test_unknown_invoice(self):
        with self.assertRaises(NotFound):
            invoices.balance_cents(self.conn, 99)

    def test_overdue_after_payment_terms(self):
        invoice_id = invoices.create_invoice(self.conn, "acme", 10_000)
        self.assertFalse(invoices.is_overdue(self.conn, invoice_id))
        clock.set_now(T0 + timedelta(days=31))
        self.assertTrue(invoices.is_overdue(self.conn, invoice_id))
        payments.record_payment(self.conn, invoice_id, 10_000)
        self.assertFalse(invoices.is_overdue(self.conn, invoice_id))


if __name__ == "__main__":
    unittest.main()

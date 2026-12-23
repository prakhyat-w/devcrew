import unittest

from ledger import invoices, payments
from ledger.errors import Invalid
from tests.helpers import LedgerTest


class PaymentsTest(LedgerTest):
    def test_rejects_zero_and_overpayment(self):
        invoice_id = invoices.create_invoice(self.conn, "acme", 1_000)
        for amount in (0, -5, 1_001):
            with self.assertRaises(Invalid):
                payments.record_payment(self.conn, invoice_id, amount)


if __name__ == "__main__":
    unittest.main()

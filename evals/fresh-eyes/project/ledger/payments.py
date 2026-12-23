"""Payment rules."""

from ledger import clock, invoices, repo
from ledger.errors import Invalid


def record_payment(conn, invoice_id, amount_cents):
    if amount_cents <= 0:
        raise Invalid("payment must be positive")
    if amount_cents > invoices.balance_cents(conn, invoice_id):
        raise Invalid("payment is more than the balance")
    return repo.add_payment(conn, invoice_id, amount_cents, clock.now())

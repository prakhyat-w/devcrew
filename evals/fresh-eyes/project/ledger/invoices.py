"""Invoice rules."""

from datetime import timedelta

from ledger import clock, repo
from ledger.errors import Invalid

PAYMENT_TERMS = timedelta(days=30)


def create_invoice(conn, customer, total_cents):
    if not customer:
        raise Invalid("customer is required")
    if total_cents <= 0:
        raise Invalid("total must be positive")
    created = clock.now()
    return repo.create_invoice(conn, customer, total_cents, created + PAYMENT_TERMS, created)


def balance_cents(conn, invoice_id):
    invoice = repo.get_invoice(conn, invoice_id)
    return invoice["total_cents"] - repo.paid_cents(conn, invoice_id)


def is_overdue(conn, invoice_id):
    invoice = repo.get_invoice(conn, invoice_id)
    return balance_cents(conn, invoice_id) > 0 and clock.now() > invoice["due_at"]

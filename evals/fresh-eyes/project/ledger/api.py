"""HTTP handlers: parse the input, call the domain modules, shape the response."""

import logging

from ledger import invoices, payments
from ledger.errors import Invalid, LedgerError
from ledger.money import format_cents, parse_amount

log = logging.getLogger(__name__)


def handle(conn, route, body):
    if route not in ROUTES:
        return 404, {"error": f"no route {route}"}
    try:
        return ROUTES[route](conn, body)
    except LedgerError as exc:
        return exc.status, {"error": str(exc)}


def invoice_id_from(body):
    try:
        return int(body["invoice_id"])
    except (KeyError, TypeError, ValueError):
        raise Invalid("invoice_id must be a number") from None


def post_invoice(conn, body):
    invoice_id = invoices.create_invoice(conn, body.get("customer"), parse_amount(body.get("total", "")))
    return 201, {"id": invoice_id}


def post_payment(conn, body):
    payment_id = payments.record_payment(conn, invoice_id_from(body), parse_amount(body.get("amount", "")))
    log.info("payment %s recorded", payment_id)
    return 201, {"id": payment_id}


def get_balance(conn, body):
    return 200, {"balance": format_cents(invoices.balance_cents(conn, invoice_id_from(body)))}


ROUTES = {
    "POST /invoices": post_invoice,
    "POST /payments": post_payment,
    "GET /balance": get_balance,
}

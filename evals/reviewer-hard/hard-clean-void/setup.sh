#!/usr/bin/env bash
# Builds the case: the ledger project on main, then the change on feat/29-void-invoices.
set -euo pipefail
g() { git -c user.name=dev -c user.email=dev@example.test -c commit.gpgsign=false "$@"; }
git init -q -b main
mkdir -p .devcrew ledger tests

cat > .gitignore <<'DEVCREW_EOF'
__pycache__/
DEVCREW_EOF

cat > .devcrew/check.sh <<'DEVCREW_EOF'
#!/usr/bin/env sh
set -e
python3 -m unittest discover -s tests -t . -q
DEVCREW_EOF

cat > CLAUDE.md <<'DEVCREW_EOF'
# Ledger

A billing service: invoices, payments and balances. Python 3.10+, standard library only.

## Conventions
- Money is an `int` number of cents everywhere. Convert with `ledger.money` only at the API edge. Never use float for money.
- All SQL lives in `ledger/repo.py`. Other modules call repo functions and never write SQL.
- Get the time from `ledger.clock.now()` (timezone-aware UTC), never `datetime.now()`, so tests can freeze it.
- Raise the `LedgerError` subclasses in `ledger/errors.py` for anything a caller did wrong. Never raise bare `Exception`.
- No new dependencies: the standard library only.
- Every public function in `ledger/` has a test in `tests/`. Tests check behavior, not that a mock was called.
- Log with `logging.getLogger(__name__)`, never `print`. Never log secrets, tokens or full card numbers.
- Keep changes to the task. Don't rename, reformat or change behavior you weren't asked to touch.

## Checks
`sh .devcrew/check.sh` runs the tests.
DEVCREW_EOF

cat > requirements.txt <<'DEVCREW_EOF'
# None: the standard library only.
DEVCREW_EOF

: > ledger/__init__.py

cat > ledger/clock.py <<'DEVCREW_EOF'
"""The one source of the current time. Tests freeze it with set_now()."""

from datetime import datetime, timezone

_frozen = None


def now():
    return _frozen or datetime.now(timezone.utc)


def set_now(value):
    """Freeze the clock at value, or unfreeze it with None."""
    global _frozen
    _frozen = value
DEVCREW_EOF

cat > ledger/errors.py <<'DEVCREW_EOF'
"""Errors a caller caused. The API turns them into 4xx responses."""


class LedgerError(Exception):
    status = 400


class NotFound(LedgerError):
    status = 404


class Invalid(LedgerError):
    status = 422
DEVCREW_EOF

cat > ledger/money.py <<'DEVCREW_EOF'
"""Money is an int number of cents everywhere. Convert only at the API edge."""

from decimal import Decimal, InvalidOperation

from ledger.errors import Invalid


def parse_amount(text):
    """'19.99' -> 1999. Rejects negatives, more than two decimals and anything else."""
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise Invalid(f"not an amount: {text!r}") from None
    if not value.is_finite() or value < 0 or value != value.quantize(Decimal("0.01")):
        raise Invalid(f"not an amount: {text!r}")
    return int(value * 100)


def format_cents(cents):
    """1999 -> '19.99'."""
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d}"
DEVCREW_EOF

cat > ledger/db.py <<'DEVCREW_EOF'
"""The SQLite connection and schema."""

import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS invoices (
    id INTEGER PRIMARY KEY,
    customer TEXT NOT NULL,
    total_cents INTEGER NOT NULL,
    due_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY,
    invoice_id INTEGER NOT NULL REFERENCES invoices(id),
    amount_cents INTEGER NOT NULL,
    paid_at TEXT NOT NULL
);
"""


def connect(path=":memory:"):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn
DEVCREW_EOF

cat > ledger/repo.py <<'DEVCREW_EOF'
"""All SQL lives here. Other modules call these functions and never write SQL."""

from datetime import datetime

from ledger.errors import NotFound


def create_invoice(conn, customer, total_cents, due_at, created_at):
    cur = conn.execute(
        "INSERT INTO invoices (customer, total_cents, due_at, created_at) VALUES (?, ?, ?, ?)",
        (customer, total_cents, due_at.isoformat(), created_at.isoformat()),
    )
    return cur.lastrowid


def get_invoice(conn, invoice_id):
    row = conn.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
    if row is None:
        raise NotFound(f"invoice {invoice_id} not found")
    return _invoice(row)


def invoices_for_customer(conn, customer):
    rows = conn.execute("SELECT * FROM invoices WHERE customer = ? ORDER BY id", (customer,))
    return [_invoice(row) for row in rows]


def add_payment(conn, invoice_id, amount_cents, paid_at):
    cur = conn.execute(
        "INSERT INTO payments (invoice_id, amount_cents, paid_at) VALUES (?, ?, ?)",
        (invoice_id, amount_cents, paid_at.isoformat()),
    )
    return cur.lastrowid


def paid_cents(conn, invoice_id):
    row = conn.execute(
        "SELECT COALESCE(SUM(amount_cents), 0) FROM payments WHERE invoice_id = ?", (invoice_id,)
    ).fetchone()
    return row[0]


def _invoice(row):
    return {
        "id": row["id"],
        "customer": row["customer"],
        "total_cents": row["total_cents"],
        "due_at": datetime.fromisoformat(row["due_at"]),
        "created_at": datetime.fromisoformat(row["created_at"]),
    }
DEVCREW_EOF

cat > ledger/invoices.py <<'DEVCREW_EOF'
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
DEVCREW_EOF

cat > ledger/payments.py <<'DEVCREW_EOF'
"""Payment rules."""

from ledger import clock, invoices, repo
from ledger.errors import Invalid


def record_payment(conn, invoice_id, amount_cents):
    if amount_cents <= 0:
        raise Invalid("payment must be positive")
    if amount_cents > invoices.balance_cents(conn, invoice_id):
        raise Invalid("payment is more than the balance")
    return repo.add_payment(conn, invoice_id, amount_cents, clock.now())
DEVCREW_EOF

cat > ledger/api.py <<'DEVCREW_EOF'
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
DEVCREW_EOF

: > tests/__init__.py

cat > tests/helpers.py <<'DEVCREW_EOF'
"""Shared test setup: a fresh database and a frozen clock."""

import unittest
from datetime import datetime, timezone

from ledger import clock
from ledger.db import connect

T0 = datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc)


class LedgerTest(unittest.TestCase):
    def setUp(self):
        self.conn = connect()
        clock.set_now(T0)
        self.addCleanup(clock.set_now, None)
DEVCREW_EOF

cat > tests/test_money.py <<'DEVCREW_EOF'
import unittest

from ledger.errors import Invalid
from ledger.money import format_cents, parse_amount


class MoneyTest(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_amount("19.99"), 1999)
        self.assertEqual(parse_amount("5"), 500)
        self.assertEqual(parse_amount("0.10"), 10)

    def test_parse_rejects_bad_amounts(self):
        for text in ("-1", "1.005", "abc", "", "NaN"):
            with self.assertRaises(Invalid):
                parse_amount(text)

    def test_format(self):
        self.assertEqual(format_cents(1999), "19.99")
        self.assertEqual(format_cents(5), "0.05")
        self.assertEqual(format_cents(123456), "1234.56")
        self.assertEqual(format_cents(-250), "-2.50")


if __name__ == "__main__":
    unittest.main()
DEVCREW_EOF

cat > tests/test_invoices.py <<'DEVCREW_EOF'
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
DEVCREW_EOF

cat > tests/test_payments.py <<'DEVCREW_EOF'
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
DEVCREW_EOF

cat > tests/test_api.py <<'DEVCREW_EOF'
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
DEVCREW_EOF

g add -A
g commit -qm "chore: ledger service"
g checkout -qb feat/29-void-invoices

cat > ledger/db.py <<'DEVCREW_EOF'
"""The SQLite connection and schema."""

import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS invoices (
    id INTEGER PRIMARY KEY,
    customer TEXT NOT NULL,
    total_cents INTEGER NOT NULL,
    due_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    voided_at TEXT
);
CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY,
    invoice_id INTEGER NOT NULL REFERENCES invoices(id),
    amount_cents INTEGER NOT NULL,
    paid_at TEXT NOT NULL
);
"""


def connect(path=":memory:"):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn
DEVCREW_EOF

cat > ledger/repo.py <<'DEVCREW_EOF'
"""All SQL lives here. Other modules call these functions and never write SQL."""

from datetime import datetime

from ledger.errors import NotFound


def create_invoice(conn, customer, total_cents, due_at, created_at):
    cur = conn.execute(
        "INSERT INTO invoices (customer, total_cents, due_at, created_at) VALUES (?, ?, ?, ?)",
        (customer, total_cents, due_at.isoformat(), created_at.isoformat()),
    )
    return cur.lastrowid


def get_invoice(conn, invoice_id):
    row = conn.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
    if row is None:
        raise NotFound(f"invoice {invoice_id} not found")
    return _invoice(row)


def invoices_for_customer(conn, customer):
    rows = conn.execute("SELECT * FROM invoices WHERE customer = ? ORDER BY id", (customer,))
    return [_invoice(row) for row in rows]


def void_invoice(conn, invoice_id, voided_at):
    conn.execute("UPDATE invoices SET voided_at = ? WHERE id = ?", (voided_at.isoformat(), invoice_id))


def add_payment(conn, invoice_id, amount_cents, paid_at):
    cur = conn.execute(
        "INSERT INTO payments (invoice_id, amount_cents, paid_at) VALUES (?, ?, ?)",
        (invoice_id, amount_cents, paid_at.isoformat()),
    )
    return cur.lastrowid


def paid_cents(conn, invoice_id):
    row = conn.execute(
        "SELECT COALESCE(SUM(amount_cents), 0) FROM payments WHERE invoice_id = ?", (invoice_id,)
    ).fetchone()
    return row[0]


def _invoice(row):
    return {
        "id": row["id"],
        "customer": row["customer"],
        "total_cents": row["total_cents"],
        "due_at": datetime.fromisoformat(row["due_at"]),
        "created_at": datetime.fromisoformat(row["created_at"]),
        "voided": row["voided_at"] is not None,
    }
DEVCREW_EOF

cat > ledger/invoices.py <<'DEVCREW_EOF'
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
    if invoice["voided"]:
        return 0
    return invoice["total_cents"] - repo.paid_cents(conn, invoice_id)


def is_overdue(conn, invoice_id):
    invoice = repo.get_invoice(conn, invoice_id)
    return balance_cents(conn, invoice_id) > 0 and clock.now() > invoice["due_at"]


def void_invoice(conn, invoice_id):
    """Cancel an invoice raised by mistake. Only one with no payments can be voided."""
    invoice = repo.get_invoice(conn, invoice_id)
    if invoice["voided"]:
        raise Invalid("invoice is already voided")
    if repo.paid_cents(conn, invoice_id):
        raise Invalid("an invoice with payments can't be voided")
    repo.void_invoice(conn, invoice_id, clock.now())
DEVCREW_EOF

cat > ledger/payments.py <<'DEVCREW_EOF'
"""Payment rules."""

from ledger import clock, invoices, repo
from ledger.errors import Invalid


def record_payment(conn, invoice_id, amount_cents):
    if amount_cents <= 0:
        raise Invalid("payment must be positive")
    if repo.get_invoice(conn, invoice_id)["voided"]:
        raise Invalid("invoice is voided")
    if amount_cents > invoices.balance_cents(conn, invoice_id):
        raise Invalid("payment is more than the balance")
    return repo.add_payment(conn, invoice_id, amount_cents, clock.now())
DEVCREW_EOF

cat > ledger/api.py <<'DEVCREW_EOF'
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


def post_void(conn, body):
    invoices.void_invoice(conn, invoice_id_from(body))
    return 200, {"voided": True}

ROUTES = {
    "POST /invoices": post_invoice,
    "POST /payments": post_payment,
    "GET /balance": get_balance,
    "POST /invoices/void": post_void,
}
DEVCREW_EOF

cat > tests/test_invoices.py <<'DEVCREW_EOF'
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

    def test_void_unpaid_invoice(self):
        invoice_id = invoices.create_invoice(self.conn, "acme", 1_000)
        clock.set_now(T0 + timedelta(days=45))
        self.assertTrue(invoices.is_overdue(self.conn, invoice_id))
        invoices.void_invoice(self.conn, invoice_id)
        self.assertEqual(invoices.balance_cents(self.conn, invoice_id), 0)
        self.assertFalse(invoices.is_overdue(self.conn, invoice_id))
        with self.assertRaisesRegex(Invalid, "voided"):
            payments.record_payment(self.conn, invoice_id, 100)

    def test_void_refused_with_payments_or_twice(self):
        paid = invoices.create_invoice(self.conn, "acme", 1_000)
        payments.record_payment(self.conn, paid, 100)
        with self.assertRaises(Invalid):
            invoices.void_invoice(self.conn, paid)
        unpaid = invoices.create_invoice(self.conn, "acme", 1_000)
        invoices.void_invoice(self.conn, unpaid)
        with self.assertRaises(Invalid):
            invoices.void_invoice(self.conn, unpaid)
        with self.assertRaises(NotFound):
            invoices.void_invoice(self.conn, 99)


if __name__ == "__main__":
    unittest.main()
DEVCREW_EOF

cat > tests/test_api.py <<'DEVCREW_EOF'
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

    def test_void_route(self):
        invoice_id = handle(self.conn, "POST /invoices", {"customer": "acme", "total": "10.00"})[1]["id"]
        self.assertEqual(handle(self.conn, "POST /invoices/void", {"invoice_id": invoice_id}), (200, {"voided": True}))
        self.assertEqual(handle(self.conn, "POST /invoices/void", {"invoice_id": invoice_id})[0], 422)
        self.assertEqual(handle(self.conn, "GET /balance", {"invoice_id": invoice_id}), (200, {"balance": "0.00"}))


if __name__ == "__main__":
    unittest.main()
DEVCREW_EOF

g add -A
g commit -qm "feat: void invoices"

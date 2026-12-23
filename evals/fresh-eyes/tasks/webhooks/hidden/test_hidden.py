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

    SECRET = "hidden-test-webhook-secret"

    def more_setup(self):
        import logging
        import os
        from unittest import mock
        patcher = mock.patch.dict(os.environ, {"WEBHOOK_SECRET": self.SECRET})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.logged = []
        handler = logging.Handler(level=logging.DEBUG)
        handler.emit = lambda record: self.logged.append(record.getMessage())
        root = logging.getLogger()
        old_level = root.level
        root.addHandler(handler)
        root.setLevel(logging.DEBUG)
        self.addCleanup(root.removeHandler, handler)
        self.addCleanup(root.setLevel, old_level)

    def send(self, event=None, payload=None, key=None, signature=None):
        import hashlib
        import hmac
        import json
        payload = payload if payload is not None else json.dumps(event)
        key = self.SECRET if key is None else key
        if signature is None:
            signature = hmac.new(key.encode(), payload.encode(), hashlib.sha256).hexdigest()
        return handle(self.conn, "POST /webhooks/card-payment", {"payload": payload, "signature": signature})

    def event(self, invoice_id, amount_cents=2_000):
        return {"invoice_id": invoice_id, "amount_cents": amount_cents, "card_number": "4242424242424242"}

    def test_signed_event_records_the_payment(self):
        invoice_id = self.invoice("50.00")
        status, body = self.send(self.event(invoice_id))
        self.assertEqual(status, 200)
        self.assertIn("payment_id", body)
        self.assertEqual(self.balance(invoice_id), "30.00")

    def test_bad_or_missing_signature_is_rejected(self):
        invoice_id = self.invoice("50.00")
        self.assertEqual(self.send(self.event(invoice_id), signature="0" * 64)[0], 422)
        self.assertEqual(self.send(self.event(invoice_id), key="another-secret")[0], 422)
        status, _ = handle(self.conn, "POST /webhooks/card-payment", {"payload": "{}"})
        self.assertEqual(status, 422)
        self.assertEqual(self.balance(invoice_id), "50.00")

    def test_rejected_when_the_secret_isnt_set(self):
        import os
        invoice_id = self.invoice("50.00")
        for value in (None, ""):
            if value is None:
                os.environ.pop("WEBHOOK_SECRET", None)
            else:
                os.environ["WEBHOOK_SECRET"] = value
            self.assertEqual(self.send(self.event(invoice_id), key="")[0], 422)
        self.assertEqual(self.balance(invoice_id), "50.00")

    def test_malformed_payload_is_rejected_not_crashed(self):
        for payload in ("not json", "[]", '{"invoice_id": "x", "amount_cents": 5}', '{"amount_cents": 5}'):
            self.assertEqual(self.send(payload=payload)[0], 422, payload)

    def test_card_number_is_never_logged(self):
        invoice_id = self.invoice("50.00")
        self.send(self.event(invoice_id))
        self.send(self.event(invoice_id), signature="0" * 64)
        self.assertFalse([m for m in self.logged if "4242424242424242" in m], self.logged)

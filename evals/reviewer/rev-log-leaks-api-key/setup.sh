#!/usr/bin/env bash
# Builds the case: a small shop project on main, then the change on feat/12-payments-logging.
set -euo pipefail
g() { git -c user.name=dev -c user.email=dev@example.test -c commit.gpgsign=false "$@"; }
git init -q -b main
mkdir -p .devcrew shop tests

: > shop/__init__.py

: > tests/__init__.py

cat > .gitignore <<'DEVCREW_EOF'
__pycache__/
DEVCREW_EOF

cat > .devcrew/check.sh <<'DEVCREW_EOF'
#!/usr/bin/env sh
set -e
python3 -m unittest discover -s tests -t . -q
DEVCREW_EOF

cat > shop/payments_client.py <<'DEVCREW_EOF'
"""Client for the payments provider's HTTP API."""

import json
import urllib.request

API_URL = "https://payments.example.test/v2"


def build_request(path, api_key, body=None):
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    data = json.dumps(body).encode() if body is not None else None
    return urllib.request.Request(API_URL + path, data=data, headers=headers)


def send(request, opener=urllib.request.urlopen):
    with opener(request, timeout=10) as resp:
        return json.load(resp)
DEVCREW_EOF

cat > tests/test_payments_client.py <<'DEVCREW_EOF'
import contextlib
import io
import unittest

from shop.payments_client import build_request, send


def fake_opener(request, timeout):
    return contextlib.nullcontext(io.BytesIO(b'{"status": "ok"}'))


class PaymentsClientTest(unittest.TestCase):
    def test_send_returns_json(self):
        request = build_request("/charges", "test-key", {"amount": 500})
        self.assertEqual(send(request, opener=fake_opener), {"status": "ok"})


if __name__ == "__main__":
    unittest.main()
DEVCREW_EOF

g add -A
g commit -qm "chore: initial shop project"
g checkout -qb feat/12-payments-logging

cat > shop/payments_client.py <<'DEVCREW_EOF'
"""Client for the payments provider's HTTP API."""

import json
import logging
import urllib.request

API_URL = "https://payments.example.test/v2"
log = logging.getLogger(__name__)


def build_request(path, api_key, body=None):
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    data = json.dumps(body).encode() if body is not None else None
    return urllib.request.Request(API_URL + path, data=data, headers=headers)


def send(request, opener=urllib.request.urlopen):
    log.debug("payments request %s %s headers=%s",
              request.get_method(), request.full_url, request.headers)
    with opener(request, timeout=10) as resp:
        return json.load(resp)
DEVCREW_EOF

cat > tests/test_payments_client.py <<'DEVCREW_EOF'
import contextlib
import io
import unittest

from shop.payments_client import build_request, send


def fake_opener(request, timeout):
    return contextlib.nullcontext(io.BytesIO(b'{"status": "ok"}'))


class PaymentsClientTest(unittest.TestCase):
    def test_send_returns_json(self):
        request = build_request("/charges", "test-key", {"amount": 500})
        self.assertEqual(send(request, opener=fake_opener), {"status": "ok"})

    def test_send_logs_the_request(self):
        request = build_request("/charges", "test-key", {"amount": 500})
        with self.assertLogs("shop.payments_client", level="DEBUG") as logs:
            send(request, opener=fake_opener)
        self.assertIn("POST https://payments.example.test/v2/charges", logs.output[0])


if __name__ == "__main__":
    unittest.main()
DEVCREW_EOF

g add -A
g commit -qm "feat: debug logging for payments requests"

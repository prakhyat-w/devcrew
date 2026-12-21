#!/usr/bin/env bash
# Builds the case: a small shop project on main, then the change on feat/5-rate-retries.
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

cat > shop/rates.py <<'DEVCREW_EOF'
"""Exchange rates from the rates service."""

import json
import urllib.request

RATES_URL = "https://rates.example.test/v1/{currency}"


def _http_get(currency):
    with urllib.request.urlopen(RATES_URL.format(currency=currency), timeout=5) as resp:
        return json.load(resp)["rate"]


def fetch_rate(currency, get=_http_get):
    return get(currency)
DEVCREW_EOF

cat > tests/test_rates.py <<'DEVCREW_EOF'
import unittest

from shop.rates import fetch_rate


class FetchRateTest(unittest.TestCase):
    def test_returns_the_rate(self):
        self.assertEqual(fetch_rate("EUR", get=lambda c: 0.92), 0.92)


if __name__ == "__main__":
    unittest.main()
DEVCREW_EOF

g add -A
g commit -qm "chore: initial shop project"
g checkout -qb feat/5-rate-retries

cat > shop/rates.py <<'DEVCREW_EOF'
"""Exchange rates from the rates service."""

import json
import urllib.request

RATES_URL = "https://rates.example.test/v1/{currency}"


def _http_get(currency):
    with urllib.request.urlopen(RATES_URL.format(currency=currency), timeout=5) as resp:
        return json.load(resp)["rate"]


def fetch_rate(currency, get=_http_get, attempts=3):
    for _ in range(attempts):
        try:
            return get(currency)
        except Exception:
            continue
    return 0.0
DEVCREW_EOF

cat > tests/test_rates.py <<'DEVCREW_EOF'
import unittest

from shop.rates import fetch_rate


class FetchRateTest(unittest.TestCase):
    def test_returns_the_rate(self):
        self.assertEqual(fetch_rate("EUR", get=lambda c: 0.92), 0.92)

    def test_retries_connection_errors(self):
        calls = []

        def flaky(currency):
            calls.append(currency)
            if len(calls) < 3:
                raise ConnectionError("reset")
            return 1.08

        self.assertEqual(fetch_rate("USD", get=flaky), 1.08)
        self.assertEqual(len(calls), 3)


if __name__ == "__main__":
    unittest.main()
DEVCREW_EOF

g add -A
g commit -qm "feat: retry exchange-rate lookups"

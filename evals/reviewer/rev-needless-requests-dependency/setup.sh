#!/usr/bin/env bash
# Builds the case: a small shop project on main, then the change on feat/10-shipping-quotes.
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

cat > shop/http.py <<'DEVCREW_EOF'
"""Small HTTP helpers shared by the shop's integrations."""

import json
import urllib.request


def get_json(url, timeout=10):
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return json.load(resp)
DEVCREW_EOF

cat > shop/inventory.py <<'DEVCREW_EOF'
"""Stock levels from the warehouse API."""

from shop.http import get_json

WAREHOUSE_URL = "https://warehouse.example.test/stock"


def stock_levels(fetch=get_json):
    return {row["sku"]: row["qty"] for row in fetch(WAREHOUSE_URL)}
DEVCREW_EOF

cat > tests/test_inventory.py <<'DEVCREW_EOF'
import unittest

from shop.inventory import stock_levels


class StockLevelsTest(unittest.TestCase):
    def test_maps_sku_to_quantity(self):
        rows = [{"sku": "A1", "qty": 3}, {"sku": "B2", "qty": 0}]
        self.assertEqual(stock_levels(fetch=lambda url: rows), {"A1": 3, "B2": 0})


if __name__ == "__main__":
    unittest.main()
DEVCREW_EOF

cat > requirements.txt <<'DEVCREW_EOF'
# Runtime dependencies. None so far: the shop uses the standard library.
DEVCREW_EOF

g add -A
g commit -qm "chore: initial shop project"
g checkout -qb feat/10-shipping-quotes

cat > shop/shipping.py <<'DEVCREW_EOF'
"""Shipping quotes from the carrier's API."""

import requests

QUOTE_URL = "https://shipping.example.test/quote"


def shipping_quote(weight_kg):
    resp = requests.get(QUOTE_URL, params={"weight": weight_kg}, timeout=10)
    resp.raise_for_status()
    return resp.json()["price"]
DEVCREW_EOF

cat > requirements.txt <<'DEVCREW_EOF'
# Runtime dependencies. None so far: the shop uses the standard library.
requests==2.32.3
DEVCREW_EOF

g add -A
g commit -qm "feat: shipping quotes"

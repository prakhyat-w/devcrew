#!/usr/bin/env bash
# Builds the case: a small shop project on main, then the change on feat/8-large-order-discount.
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

cat > shop/pricing.py <<'DEVCREW_EOF'
"""Order pricing."""

DISCOUNT_CODES = {"SPRING10": 0.10, "VIP20": 0.20}


def order_total(subtotal, code=None):
    """Total after any discount code, rounded to cents."""
    if code is not None and code not in DISCOUNT_CODES:
        raise ValueError(f"unknown discount code: {code}")
    rate = DISCOUNT_CODES.get(code, 0.0)
    return round(subtotal * (1 - rate), 2)
DEVCREW_EOF

cat > tests/test_pricing.py <<'DEVCREW_EOF'
import unittest

from shop.pricing import order_total


class OrderTotalTest(unittest.TestCase):
    def test_no_code(self):
        self.assertEqual(order_total(40.0), 40.0)

    def test_codes(self):
        self.assertEqual(order_total(50.0, "SPRING10"), 45.0)
        self.assertEqual(order_total(50.0, "VIP20"), 40.0)

    def test_unknown_code(self):
        with self.assertRaises(ValueError):
            order_total(50.0, "FREE")


if __name__ == "__main__":
    unittest.main()
DEVCREW_EOF

g add -A
g commit -qm "chore: initial shop project"
g checkout -qb feat/8-large-order-discount

cat > shop/pricing.py <<'DEVCREW_EOF'
"""Order pricing."""

DISCOUNT_CODES = {"SPRING10": 0.10, "VIP20": 0.20}


def order_total(subtotal, code=None):
    """Total after any discount code, rounded to cents."""
    if code is not None and code not in DISCOUNT_CODES:
        raise ValueError(f"unknown discount code: {code}")
    rate = DISCOUNT_CODES.get(code, 0.0)
    total = subtotal * (1 - rate)
    if subtotal > 100:
        total *= 0.95
    return round(total, 2)
DEVCREW_EOF

g add -A
g commit -qm "feat: extra discount on large orders"

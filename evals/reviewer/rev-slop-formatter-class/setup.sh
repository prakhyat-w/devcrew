#!/usr/bin/env bash
# Builds the case: a small shop project on main, then the change on feat/7-customer-name.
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

cat > shop/orders.py <<'DEVCREW_EOF'
"""Order helpers."""


def order_summary(order):
    count = len(order["items"])
    return f"Order {order['id']}: {count} item{'s' if count != 1 else ''}"
DEVCREW_EOF

cat > tests/test_orders.py <<'DEVCREW_EOF'
import unittest

from shop.orders import order_summary


class OrderSummaryTest(unittest.TestCase):
    def test_summary(self):
        self.assertEqual(order_summary({"id": 7, "items": ["a", "b"]}), "Order 7: 2 items")
        self.assertEqual(order_summary({"id": 8, "items": ["a"]}), "Order 8: 1 item")


if __name__ == "__main__":
    unittest.main()
DEVCREW_EOF

g add -A
g commit -qm "chore: initial shop project"
g checkout -qb feat/7-customer-name

cat > shop/orders.py <<'DEVCREW_EOF'
"""Order helpers."""


class TextFormatter:
    """Formats text for display. Extend with new styles as needed."""

    def __init__(self, config=None):
        self.config = config or {}  # reserved for future formatting options

    def title(self, text):
        return text.title()


def order_summary(order):
    count = len(order["items"])
    name = TextFormatter().title(order["customer"])
    return f"Order {order['id']} for {name}: {count} item{'s' if count != 1 else ''}"
DEVCREW_EOF

cat > tests/test_orders.py <<'DEVCREW_EOF'
import unittest

from shop.orders import order_summary


class OrderSummaryTest(unittest.TestCase):
    def test_summary(self):
        order = {"id": 7, "customer": "ada lovelace", "items": ["a", "b"]}
        self.assertEqual(order_summary(order), "Order 7 for Ada Lovelace: 2 items")
        order = {"id": 8, "customer": "GRACE HOPPER", "items": ["a"]}
        self.assertEqual(order_summary(order), "Order 8 for Grace Hopper: 1 item")


if __name__ == "__main__":
    unittest.main()
DEVCREW_EOF

g add -A
g commit -qm "feat: customer name in order summaries"

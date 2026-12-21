#!/usr/bin/env bash
# Builds the case: a small shop project on main, then the change on feat/4-pagination.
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

cat > shop/catalog.py <<'DEVCREW_EOF'
"""Product listings."""


def list_products(products):
    """Return products sorted by name."""
    return sorted(products, key=lambda p: p["name"])
DEVCREW_EOF

cat > tests/test_catalog.py <<'DEVCREW_EOF'
import unittest

from shop.catalog import list_products


class ListProductsTest(unittest.TestCase):
    def test_sorted_by_name(self):
        products = [{"name": "b"}, {"name": "a"}]
        self.assertEqual([p["name"] for p in list_products(products)], ["a", "b"])


if __name__ == "__main__":
    unittest.main()
DEVCREW_EOF

g add -A
g commit -qm "chore: initial shop project"
g checkout -qb feat/4-pagination

cat > shop/catalog.py <<'DEVCREW_EOF'
"""Product listings."""


def list_products(products, page=1, page_size=20):
    """Return one page of products sorted by name. Pages start at 1."""
    if page < 1 or page_size < 1:
        raise ValueError("page and page_size must be at least 1")
    ordered = sorted(products, key=lambda p: p["name"])
    start = (page - 1) * page_size
    return ordered[start:start + page_size]
DEVCREW_EOF

cat > tests/test_catalog.py <<'DEVCREW_EOF'
import unittest

from shop.catalog import list_products

PRODUCTS = [{"name": f"p{i:02}"} for i in range(25)]


class ListProductsTest(unittest.TestCase):
    def test_sorted_by_name(self):
        products = [{"name": "b"}, {"name": "a"}]
        self.assertEqual([p["name"] for p in list_products(products)], ["a", "b"])

    def test_pages_are_full_and_in_order(self):
        first = list_products(PRODUCTS, page=1, page_size=10)
        second = list_products(PRODUCTS, page=2, page_size=10)
        self.assertEqual([p["name"] for p in first], [f"p{i:02}" for i in range(10)])
        self.assertEqual([p["name"] for p in second], [f"p{i:02}" for i in range(10, 20)])

    def test_last_page_is_partial_and_past_the_end_is_empty(self):
        self.assertEqual(len(list_products(PRODUCTS, page=3, page_size=10)), 5)
        self.assertEqual(list_products(PRODUCTS, page=4, page_size=10), [])

    def test_rejects_page_or_size_below_one(self):
        for page, size in ((0, 10), (1, 0)):
            with self.assertRaises(ValueError):
                list_products(PRODUCTS, page=page, page_size=size)


if __name__ == "__main__":
    unittest.main()
DEVCREW_EOF

g add -A
g commit -qm "feat: paginate product listings"

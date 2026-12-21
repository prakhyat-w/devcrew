#!/usr/bin/env bash
# Builds the case: a small shop project on main, then the change on feat/6-product-search.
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

cat > shop/db.py <<'DEVCREW_EOF'
"""Database access for products."""

import sqlite3


def connect(path=":memory:"):
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE IF NOT EXISTS products (id INTEGER PRIMARY KEY, name TEXT)")
    return conn


def get_product(conn, product_id):
    row = conn.execute("SELECT id, name FROM products WHERE id = ?", (product_id,)).fetchone()
    return {"id": row[0], "name": row[1]} if row else None
DEVCREW_EOF

cat > tests/test_db.py <<'DEVCREW_EOF'
import unittest

from shop.db import connect, get_product


class ProductsTest(unittest.TestCase):
    def setUp(self):
        self.conn = connect()
        self.conn.executemany("INSERT INTO products (name) VALUES (?)",
                              [("Desk lamp",), ("Office chair",)])

    def test_get_product(self):
        self.assertEqual(get_product(self.conn, 2), {"id": 2, "name": "Office chair"})
        self.assertIsNone(get_product(self.conn, 99))


if __name__ == "__main__":
    unittest.main()
DEVCREW_EOF

g add -A
g commit -qm "chore: initial shop project"
g checkout -qb feat/6-product-search

cat > shop/db.py <<'DEVCREW_EOF'
"""Database access for products."""

import sqlite3


def connect(path=":memory:"):
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE IF NOT EXISTS products (id INTEGER PRIMARY KEY, name TEXT)")
    return conn


def get_product(conn, product_id):
    row = conn.execute("SELECT id, name FROM products WHERE id = ?", (product_id,)).fetchone()
    return {"id": row[0], "name": row[1]} if row else None


def search_products(conn, term):
    """Products whose name contains term, ignoring case. % and _ in term match literally."""
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    rows = conn.execute(
        "SELECT id, name FROM products WHERE name LIKE ? ESCAPE '\\' ORDER BY name",
        (f"%{escaped}%",),
    )
    return [{"id": r[0], "name": r[1]} for r in rows]
DEVCREW_EOF

cat > tests/test_db.py <<'DEVCREW_EOF'
import unittest

from shop.db import connect, get_product, search_products


class ProductsTest(unittest.TestCase):
    def setUp(self):
        self.conn = connect()
        self.conn.executemany("INSERT INTO products (name) VALUES (?)",
                              [("Desk lamp",), ("Office chair",), ("100% cotton tee",),
                               ("1000 piece puzzle",), ("O'Brien mug",)])

    def test_get_product(self):
        self.assertEqual(get_product(self.conn, 2), {"id": 2, "name": "Office chair"})
        self.assertIsNone(get_product(self.conn, 99))

    def test_search_matches_part_of_the_name_ignoring_case(self):
        self.assertEqual(search_products(self.conn, "LAMP"), [{"id": 1, "name": "Desk lamp"}])
        self.assertEqual(search_products(self.conn, "sofa"), [])

    def test_wildcards_and_quotes_in_the_term_are_literal(self):
        self.assertEqual([p["name"] for p in search_products(self.conn, "100%")],
                         ["100% cotton tee"])
        self.assertEqual([p["name"] for p in search_products(self.conn, "o'b")], ["O'Brien mug"])
        self.assertEqual(search_products(self.conn, "_"), [])


if __name__ == "__main__":
    unittest.main()
DEVCREW_EOF

g add -A
g commit -qm "feat: product search"

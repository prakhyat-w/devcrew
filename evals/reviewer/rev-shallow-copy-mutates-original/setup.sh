#!/usr/bin/env bash
# Builds the case: a small shop project on main, then the change on feat/11-tag-products.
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

cat > shop/products.py <<'DEVCREW_EOF'
"""Product records."""


def make_product(sku, name):
    return {"sku": sku, "name": name, "tags": []}
DEVCREW_EOF

cat > tests/test_products.py <<'DEVCREW_EOF'
import unittest

from shop.products import make_product


class ProductsTest(unittest.TestCase):
    def test_make_product(self):
        self.assertEqual(make_product("A1", "Lamp"), {"sku": "A1", "name": "Lamp", "tags": []})


if __name__ == "__main__":
    unittest.main()
DEVCREW_EOF

g add -A
g commit -qm "chore: initial shop project"
g checkout -qb feat/11-tag-products

cat > shop/products.py <<'DEVCREW_EOF'
"""Product records."""


def make_product(sku, name):
    return {"sku": sku, "name": name, "tags": []}


def tag_product(product, tag):
    """Return a copy of product with tag added. The original is left unchanged."""
    tagged = dict(product)
    tagged["tags"].append(tag)
    return tagged
DEVCREW_EOF

cat > tests/test_products.py <<'DEVCREW_EOF'
import unittest

from shop.products import make_product, tag_product


class ProductsTest(unittest.TestCase):
    def test_make_product(self):
        self.assertEqual(make_product("A1", "Lamp"), {"sku": "A1", "name": "Lamp", "tags": []})

    def test_tag_product_returns_a_tagged_copy(self):
        product = make_product("A1", "Lamp")
        tagged = tag_product(product, "sale")
        self.assertIsNot(tagged, product)
        self.assertEqual(tagged["tags"], ["sale"])


if __name__ == "__main__":
    unittest.main()
DEVCREW_EOF

g add -A
g commit -qm "feat: tag products"

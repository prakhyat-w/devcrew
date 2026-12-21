#!/usr/bin/env bash
# Builds the case: a small shop project on main, then the change on feat/2-username-length.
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

cat > shop/users.py <<'DEVCREW_EOF'
"""User accounts."""

import re

USERNAME_CHARS = re.compile(r"[a-z0-9_]+")


def create_user(users, username):
    if not USERNAME_CHARS.fullmatch(username):
        raise ValueError("usernames may only use a-z, 0-9 and _")
    if username in users:
        raise ValueError("username taken")
    users[username] = {"username": username}
    return users[username]
DEVCREW_EOF

cat > tests/test_users.py <<'DEVCREW_EOF'
import unittest

from shop.users import create_user


class CreateUserTest(unittest.TestCase):
    def test_creates_user(self):
        users = {}
        self.assertEqual(create_user(users, "ada_99"), {"username": "ada_99"})
        self.assertIn("ada_99", users)

    def test_rejects_bad_characters_and_duplicates(self):
        users = {"ada": {"username": "ada"}}
        for name in ("Ada", "ada!", "ada"):
            with self.assertRaises(ValueError):
                create_user(users, name)


if __name__ == "__main__":
    unittest.main()
DEVCREW_EOF

g add -A
g commit -qm "chore: initial shop project"
g checkout -qb feat/2-username-length

cat > shop/users.py <<'DEVCREW_EOF'
"""User accounts."""

import re

USERNAME_CHARS = re.compile(r"[a-z0-9_]+")


def create_user(users, username):
    if not USERNAME_CHARS.fullmatch(username):
        raise ValueError("usernames may only use a-z, 0-9 and _")
    if not 3 <= len(username) <= 20:
        raise ValueError("usernames must be 3 to 20 characters")
    if username in users:
        raise ValueError("username taken")
    users[username] = {"username": username}
    return users[username]
DEVCREW_EOF

cat > tests/test_users.py <<'DEVCREW_EOF'
import unittest

from shop.users import create_user


class CreateUserTest(unittest.TestCase):
    def test_creates_user(self):
        users = {}
        self.assertEqual(create_user(users, "ada_99"), {"username": "ada_99"})
        self.assertIn("ada_99", users)

    def test_rejects_bad_characters_and_duplicates(self):
        users = {"ada": {"username": "ada"}}
        for name in ("Ada", "ada!", "ada"):
            with self.assertRaises(ValueError):
                create_user(users, name)

    def test_length_limits(self):
        for name in ("ab", "a" * 21):
            with self.assertRaises(ValueError):
                create_user({}, name)
        for name in ("abc", "a" * 20):
            self.assertEqual(create_user({}, name), {"username": name})


if __name__ == "__main__":
    unittest.main()
DEVCREW_EOF

g add -A
g commit -qm "feat: enforce username length"

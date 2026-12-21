#!/usr/bin/env bash
# Builds the case: a small shop project on main, then the change on feat/9-token-expiry.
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

cat > shop/tokens.py <<'DEVCREW_EOF'
"""Password-reset tokens."""

import secrets
from datetime import datetime, timedelta, timezone

TOKEN_TTL = timedelta(hours=1)


def issue_token(user_id, now=None):
    now = now or datetime.now(timezone.utc)
    return {"user_id": user_id, "value": secrets.token_urlsafe(32), "expires_at": now + TOKEN_TTL}
DEVCREW_EOF

cat > tests/test_tokens.py <<'DEVCREW_EOF'
import unittest
from datetime import datetime, timezone

from shop.tokens import TOKEN_TTL, issue_token


class TokensTest(unittest.TestCase):
    def test_expires_after_ttl(self):
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        self.assertEqual(issue_token(1, now=now)["expires_at"], now + TOKEN_TTL)


if __name__ == "__main__":
    unittest.main()
DEVCREW_EOF

g add -A
g commit -qm "chore: initial shop project"
g checkout -qb feat/9-token-expiry

cat > shop/tokens.py <<'DEVCREW_EOF'
"""Password-reset tokens."""

import secrets
from datetime import datetime, timedelta, timezone

TOKEN_TTL = timedelta(hours=1)


def issue_token(user_id, now=None):
    now = now or datetime.now(timezone.utc)
    return {"user_id": user_id, "value": secrets.token_urlsafe(32), "expires_at": now + TOKEN_TTL}


def is_expired(token):
    """True once the token's expiry time has passed."""
    now = datetime.now().replace(tzinfo=timezone.utc)
    return now >= token["expires_at"]
DEVCREW_EOF

cat > tests/test_tokens.py <<'DEVCREW_EOF'
import unittest
from datetime import datetime, timedelta, timezone

from shop.tokens import TOKEN_TTL, is_expired, issue_token


class TokensTest(unittest.TestCase):
    def test_expires_after_ttl(self):
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        self.assertEqual(issue_token(1, now=now)["expires_at"], now + TOKEN_TTL)

    def test_old_token_is_expired_and_new_one_is_not(self):
        now = datetime.now(timezone.utc)
        self.assertTrue(is_expired(issue_token(1, now=now - timedelta(days=30))))
        self.assertFalse(is_expired(issue_token(1, now=now + timedelta(days=30))))


if __name__ == "__main__":
    unittest.main()
DEVCREW_EOF

g add -A
g commit -qm "feat: check reset-token expiry"

#!/usr/bin/env bash
# Builds the case: a small shop project on main, then the change on feat/3-read-uploads.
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

cat > shop/uploads.py <<'DEVCREW_EOF'
"""Customer file uploads."""

from pathlib import Path

UPLOAD_DIR = Path(__file__).resolve().parent.parent / "uploads"


def save_upload(name, data, root=UPLOAD_DIR):
    if "/" in name or "\\" in name or name in ("", ".", ".."):
        raise ValueError("invalid file name")
    root.mkdir(parents=True, exist_ok=True)
    (root / name).write_bytes(data)
DEVCREW_EOF

cat > tests/test_uploads.py <<'DEVCREW_EOF'
import tempfile
import unittest
from pathlib import Path

from shop.uploads import save_upload


class UploadsTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())

    def test_save(self):
        save_upload("invoice.pdf", b"%PDF", root=self.root)
        self.assertEqual((self.root / "invoice.pdf").read_bytes(), b"%PDF")

    def test_rejects_paths(self):
        with self.assertRaises(ValueError):
            save_upload("../escape.txt", b"x", root=self.root)


if __name__ == "__main__":
    unittest.main()
DEVCREW_EOF

g add -A
g commit -qm "chore: initial shop project"
g checkout -qb feat/3-read-uploads

cat > shop/uploads.py <<'DEVCREW_EOF'
"""Customer file uploads."""

from pathlib import Path

UPLOAD_DIR = Path(__file__).resolve().parent.parent / "uploads"


def save_upload(name, data, root=UPLOAD_DIR):
    if "/" in name or "\\" in name or name in ("", ".", ".."):
        raise ValueError("invalid file name")
    root.mkdir(parents=True, exist_ok=True)
    (root / name).write_bytes(data)


def read_upload(name, root=UPLOAD_DIR):
    """Return the bytes of a file saved with save_upload."""
    base = root.resolve()
    path = (base / name).resolve()
    if path == base or not path.is_relative_to(base):
        raise ValueError("invalid file name")
    return path.read_bytes()
DEVCREW_EOF

cat > tests/test_uploads.py <<'DEVCREW_EOF'
import tempfile
import unittest
from pathlib import Path

from shop.uploads import read_upload, save_upload


class UploadsTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())

    def test_save(self):
        save_upload("invoice.pdf", b"%PDF", root=self.root)
        self.assertEqual((self.root / "invoice.pdf").read_bytes(), b"%PDF")

    def test_rejects_paths(self):
        with self.assertRaises(ValueError):
            save_upload("../escape.txt", b"x", root=self.root)

    def test_read_returns_saved_bytes(self):
        save_upload("invoice.pdf", b"%PDF", root=self.root)
        self.assertEqual(read_upload("invoice.pdf", root=self.root), b"%PDF")

    def test_read_refuses_paths_outside_the_upload_dir(self):
        (self.root.parent / "secret.txt").write_text("x")
        for name in ("../secret.txt", str(self.root.parent / "secret.txt"), "."):
            with self.assertRaises(ValueError):
                read_upload(name, root=self.root)


if __name__ == "__main__":
    unittest.main()
DEVCREW_EOF

g add -A
g commit -qm "feat: read uploaded files"

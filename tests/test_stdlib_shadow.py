"""A pip dependency named like a stdlib module is skipped, not installed over Python.

enum34 ships a top-level `enum` that beats the stdlib one and breaks Python.
The check moves that dist aside with one warning and leaves a normal library
(and a namespace folder) alone.

Usage:  python tests/test_stdlib_shadow.py
"""
from __future__ import annotations

import contextlib
import io
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.cli import _quarantine_stdlib_shadows  # noqa: E402

FAILURES = []


def check(label, condition, detail=""):
    if condition:
        print(f"  ok  {label}")
    else:
        FAILURES.append(label)
        print(f"  FAIL  {label} {detail}")


def make_dist(root, name, version, tops, files):
    meta = root / f"{name}-{version}.dist-info"
    meta.mkdir()
    (meta / "METADATA").write_text(f"Name: {name}\nVersion: {version}\n", encoding="utf-8")
    (meta / "top_level.txt").write_text("\n".join(tops) + "\n", encoding="utf-8")
    for rel in files:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x = 1\n", encoding="utf-8")


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp) / "site-packages"
    root.mkdir()
    make_dist(root, "enum34", "1.1.10", ["enum"], ["enum/__init__.py"])
    make_dist(root, "requests", "2.0", ["requests"], ["requests/__init__.py"])
    make_dist(root, "nspkg", "1.0", ["email"], ["email/extra.py"])
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        moved = _quarantine_stdlib_shadows(root, owner="enum")
    print("enum shadow")
    check("enum34 reported", moved == [("enum34-1.1.10", "enum")], str(moved))
    check("enum folder gone", not (root / "enum").exists())
    check("enum34 dist-info gone", not (root / "enum34-1.1.10.dist-info").exists())
    check("moved to quarantine", (Path(tmp) / "quarantine" / "enum34-1.1.10.dist-info").is_dir())
    check("one warning naming library, dist, module",
          err.getvalue().count("\n") == 1 and "enum34" in err.getvalue() and "enum" in err.getvalue()
          and "مكتبة enum" in err.getvalue(), err.getvalue())
    print("normal library untouched")
    check("requests files stay", (root / "requests" / "__init__.py").is_file())
    check("requests dist-info stays", (root / "requests-2.0.dist-info").is_dir())
    check("namespace folder stays", (root / "email" / "extra.py").is_file())
    with contextlib.redirect_stderr(io.StringIO()):
        check("second run is a no-op", _quarantine_stdlib_shadows(root) == [])

if FAILURES:
    print(f"\n{len(FAILURES)} failed")
    sys.exit(1)
print("\nall passed")

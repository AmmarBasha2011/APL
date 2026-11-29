"""`apl install`, `apl uninstall`, `apl search` are the library commands without the middle word.

Usage:  python tests/test_cli_shortcuts.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
env = dict(os.environ, APL_HOME=tempfile.mkdtemp(prefix="aplshort"), APL_LIBRARY_SOURCE="http://127.0.0.1:9/")
failures = 0


def apl(*args):
    r = subprocess.run([sys.executable, str(ROOT / "apl.py"), *args], capture_output=True, text=True,
                       encoding="utf-8", env=env, timeout=60)
    return r.returncode, r.stdout + r.stderr


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + repr(detail)))
    failures += 0 if ok else 1


for short, long_ in (("install", "install"), ("ثبت", "install"), ("uninstall", "remove"), ("احذف", "remove")):
    a, b = apl(short), apl("library", long_)
    check(f"{short} behaves like library {long_} with no name", a == b, (a, b))
code, text = apl("install", "no-such-library-xyz")
check("install of an unknown library fails cleanly", code != 0 and "Traceback" not in text, text)
code, text = apl("help")
check("help lists the short form", code == 0 and "عمار ثبت" in text, text[-200:])
sys.exit(1 if failures else 0)

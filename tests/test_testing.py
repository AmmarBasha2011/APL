"""Check عمار اختبار (the built-in test runner) and the did-you-mean hints.

Usage:  python tests/test_testing.py
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APL = ROOT / "apl.py"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8", APL_NO_CACHE="1")
FAILURES = []


def run(cwd, *args):
    return subprocess.run([sys.executable, str(APL), *args], cwd=str(cwd),
                          capture_output=True, text=True, encoding="utf-8", env=ENV)


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        FAILURES.append(name)
        print(detail)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d / "اختبار_ناجح.apl").write_text(
            "دالة قسمة():\n    ارجع 1 / 0\n"
            "دالة اختبار_جمع():\n    تأكد_يساوي(2 + 3, 5)\n"
            "دالة اختبار_خطأ():\n    تأكد_خطأ(قسمة)\n", encoding="utf-8")
        r = run(d, "اختبار")
        check("passing suite exits 0", r.returncode == 0 and "2 نجح، 0 فشل" in r.stdout.replace("\u202b", "").replace("\u202c", ""), r.stdout + r.stderr)
        (d / "اختبار_فاشل.apl").write_text(
            "دالة اختبار_غلط():\n    تأكد_يساوي(1, 2)\n", encoding="utf-8")
        r = run(d, "اختبار")
        out = r.stdout.replace("\u202b", "").replace("\u202c", "")
        check("failing suite exits 1 and names the test", r.returncode == 1 and "اختبار_غلط" in out and "المتوقع 2" in out, out + r.stderr)
        r = run(d, "اختبار", "اختبار_ناجح.apl")
        check("a single file can be named", r.returncode == 0, r.stdout + r.stderr)
        (d / "فارغ").mkdir()
        r = run(d / "فارغ", "اختبار")
        check("no tests found is an error", r.returncode != 0)
        (d / "a.apl").write_text("المتغير ق = [1]\nق.apend(2)\n", encoding="utf-8")
        r = run(d, "شغل", "a.apl")
        check("attribute did-you-mean", "هل تقصد: append" in r.stderr, r.stderr)
        r = run(d, "شغلل", "a.apl")
        check("command did-you-mean", "هل تقصد: شغل" in r.stderr, r.stderr)
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())

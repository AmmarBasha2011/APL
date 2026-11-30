"""عمار فحص-أنواع: obvious type-hint mismatches are found before running; clean code is silent.

Usage:  python tests/test_typecheck.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
work = Path(tempfile.mkdtemp(prefix="apltypes"))
env = dict(os.environ, APL_HOME=str(work / "home"))
failures = 0


def apl(*args):
    r = subprocess.run([sys.executable, str(ROOT / "apl.py"), *args], capture_output=True, text=True,
                       encoding="utf-8", env=env, cwd=str(work), timeout=60)
    return r.returncode, r.stdout + r.stderr


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + repr(detail)[:400]))
    failures += 0 if ok else 1


(work / "bad.apl").write_text(
    "دالة جمع(أ: int, ب: int) -> int:\n"
    "    ارجع أ + ب\n"
    "دالة اسم(س) -> str:\n"
    "    ارجع 5\n"
    "المتغير ع: int = \"نص\"\n"
    "اطبع(جمع(\"س\", 2))\n"
    "اطبع(جمع(1, ب=\"x\"))\n", encoding="utf-8")
code, out = apl("فحص-أنواع", "bad.apl")
check("a bad file exits 1", code == 1, out)
check("wrong argument on line 6", "bad.apl:6:" in out and "المعامل أ" in out, out)
check("wrong keyword argument on line 7", "bad.apl:7:" in out and "المعامل ب" in out, out)
check("wrong return on line 4", "bad.apl:4:" in out and "اسم" in out, out)
check("wrong annotated assignment on line 5", "bad.apl:5:" in out, out)
check("count is reported", "4 تعارض" in out, out)

(work / "good.apl").write_text(
    "دالة جمع(أ: int, ب: float) -> float:\n"
    "    ارجع أ + ب\n"
    "دالة بدون(س):\n"
    "    ارجع س\n"
    "اطبع(جمع(1, 2))\n"
    "اطبع(بدون(\"أي حاجة\"))\n"
    "المتغير ك: list = [1, 2]\n", encoding="utf-8")
code, out = apl("types", "good.apl")
check("an int is accepted for float, unhinted code is skipped", code == 0 and "سليمة" in out, out)

(work / "broken.apl").write_text("اطبع(\n", encoding="utf-8")
code, out = apl("فحص-أنواع", "broken.apl")
check("a syntax error is reported, not a crash", code == 1 and "Traceback" not in out, out)
code, out = apl("فحص-أنواع")
check("no file is refused", code == 1, out)
sys.exit(1 if failures else 0)

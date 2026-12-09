"""Beginner mistakes give Arabic messages, and typos give a "هل تقصد" suggestion.

Usage:  python tests/test_arabic_errors.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
work = Path(tempfile.mkdtemp(prefix="aplerr"))
env = dict(os.environ, APL_HOME=str(work / "home"))
failures = 0

CASES = [
    ("typo in اطبع", 'اطبعع("مرحبا")\n', ["هل تقصد: اطبع"]),
    ("typo in own name", 'عدد_الطلاب = 3\nاطبع(عدد_الطلب)\n', ["هل تقصد: عدد_الطلاب"]),
    ("misspelled keyword", 'دلة س():\n  ارجع 1\n', ["هل تقصد: دالة"]),
    ("unclosed bracket", 'اطبع("مرحبا"\n', ["القوس '(' اتفتح ومااتقفلش"]),
    ("unclosed string", 'اطبع("مرحبا)\n', ["النص اتفتح بعلامة تنصيص ومااتقفلش"]),
    ("missing colon", 'لو 1 == 1\n  اطبع(1)\n', ["ناقص نقطتين"]),
    ("type names in Arabic", 'اطبع("a" + 1)\n', ["نص مع رقم_صحيح"]),
    ("wrong argument count", 'دالة ف(أ):\n  ارجع أ\nاطبع(ف(1,2))\n', ["بتاخد 1 قيمة بس"]),
    ("typo in a language builtin word", 'اطبع(طولل([1]))\n', ["هل تقصد: طول"]),
    ("typo in a standard module", 'استورد jsn\n', ["هل تقصد: json"]),
    ("ارفع بيطلع نفس خطأ raise", 'ارفع ValueError("س")\n', ["APL-ValueError", "خطأ في القيمة: س"]),
    ("ارفع من غير وسيط بيعيد نفس الخطأ", 'حاول:\n    ارفع ValueError("الأول")\nامسك مثل خطأ_ما:\n    ارفع\n', ["APL-ValueError", "خطأ في القيمة: الأول"]),
    ("typo in a name imported from a module", 'من json استورد dupms\n', ["هل تقصد: dumps"]),
]


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + detail[:300]))
    failures += 0 if ok else 1


for i, (name, src, needles) in enumerate(CASES):
    f = work / f"c{i}.apl"
    f.write_text(src, encoding="utf-8")
    r = subprocess.run([sys.executable, str(ROOT / "apl.py"), str(f)], capture_output=True, text=True,
                       encoding="utf-8", env=env, timeout=60)
    out = r.stdout + r.stderr
    check(name, r.returncode != 0 and all(n in out for n in needles) and "Traceback" not in out, out)
done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "مكتبة", "نزلل", "x"], capture_output=True,
                      text=True, encoding="utf-8", env=env, timeout=60)
check("typo in a library subcommand", "هل تقصد: " in done.stdout and "Traceback" not in done.stdout + done.stderr,
      done.stdout + done.stderr)
sys.exit(1 if failures else 0)

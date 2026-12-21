"""تقدّم الدروس: عدّاد لكل درس وأول مثال وقع، ورمز خروج يفشل الـCI.

`عمار درس شغّل` بيعدّي على كل مثال ويطبع سطر لكل واحد. الأمر ده بيعمل العكس:
سطر لكل درس (كام عدّى من كام، وأول مثال وقع)، ورمز خروج غير صفر لو أي درس فيه
مثال واقع — يعني يصلح للـCI، فأي درس بيتلخبط بيتفشل قبل ما قارئ يلاقيه.

Usage:  python tests/test_tutorial_progress.py
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from core import tutorials  # noqa: E402

failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:700]))
    failures += 0 if ok else 1


def lesson(work, number, title, examples):
    """درس مكتوب: كل مثال (كود، الناتج اللي الدرس بيقوله)."""
    parts = ["# الدرس %d: %s\n" % (number, title)]
    for code, expected in examples:
        parts += ["", "```apl", code, "```", "", "الناتج:", "", "```text", expected, "```"]
    path = work / ("%02d.md" % number)
    path.write_text("\n".join(parts) + "\n", encoding="utf-8")
    return path


def run_cli(work, *args):
    env = dict(os.environ, APL_TUTORIALS=str(work), PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "درس", "شغّل", *args],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env, timeout=240)
    return done.returncode, done.stdout + done.stderr


base = Path(tempfile.mkdtemp(prefix="apl-progress-"))

# 1. كل الدروس تمام: عدّاد كامل ورمز خروج 0.
good = base / "good"
good.mkdir()
lesson(good, 1, "أول برنامج", [('اطبع "أهلاً"', "أهلاً"), ("اطبع 2 + 3", "5")])
lesson(good, 2, "المتغيرات", [('المتغير س = 1\nاطبع س', "1")])
os.environ["APL_TUTORIALS"] = str(good)
rows = tutorials.progress()
check("سطر لكل درس", len(rows) == 2, [row.line() for row in rows])
check("العدّاد صح", [(row.total, row.passed) for row in rows] == [(2, 2), (1, 1)],
      [(row.total, row.passed) for row in rows])
check("العنوان بيتقرا من الملف", rows[1].title == "الدرس 2: المتغيرات", rows[1].title)
code, out = run_cli(good, "--تقدّم")
check("كله تمام = رمز خروج 0", code == 0, out[-400:])
check("الملخّص بيقول العدد", "3 من 3 مثال عدّى في 2 درس" in out, out[-400:])

# 2. درس فيه مثال واقع: العدّاد بيقول كام عدّى، وأول مثال وقع بيتسمّى.
broken = base / "broken"
broken.mkdir()
lesson(broken, 1, "أول برنامج", [('اطبع "أهلاً"', "أهلاً")])
lesson(broken, 2, "الشروط", [("اطبع 1", "1"), ("اطبع 2", "3")])
os.environ["APL_TUTORIALS"] = str(broken)
rows = tutorials.progress()
check("الدرس المكسور عدّاده ناقص", (rows[1].total, rows[1].passed) == (2, 1),
      (rows[1].total, rows[1].passed))
check("أول مثال واقع بيتسمّى", "المثال 2" in rows[1].first_failure, rows[1].first_failure)
code, out = run_cli(broken, "--تقدّم")
check("مثال واقع = رمز خروج 1", code == 1, (code, out[-400:]))
check("الأمر بيسمّي الدرس اللي فيه مشكلة", "دروس فيها أمثلة واقعة: 2" in out, out[-400:])
check("الأمر بيقول العدّاد الناقص", "2 من 3" in out, out[-400:])

# 3. التقدّم مش بيوقف عند أول درس مكسور: بيكمّل الباقي.
mixed = base / "mixed"
mixed.mkdir()
lesson(mixed, 1, "أول", [("اطبع 1", "2")])
lesson(mixed, 2, "تاني", [("اطبع 3", "3")])
lesson(mixed, 3, "تالت", [("اطبع 4", "4")])
os.environ["APL_TUTORIALS"] = str(mixed)
rows = tutorials.progress()
check("بيكمّل بعد درس مكسور", len(rows) == 3 and rows[2].ok, [row.line() for row in rows])

# 4. مجلد فاضي: رسالة واضحة مش تتبع بايثون.
empty = base / "empty"
empty.mkdir()
code, out = run_cli(empty, "--تقدّم")
check("مجلد فاضي بيقول كده", code != 0 and "مفيش دروس" in out, (code, out[-300:]))

os.environ.pop("APL_TUTORIALS", None)

if failures != 0:
    print("\n%d فشل" % failures)
    raise SystemExit(1)
print("\nكله نجح")

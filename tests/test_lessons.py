"""`عمار درس` lists the lessons and teaches one; every example really runs.

Usage:  python tests/test_lessons.py
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core.runner import lessons  # noqa: E402

failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:300]))
    failures += 0 if ok else 1


def apl(*args):
    r = subprocess.run([sys.executable, str(ROOT / "apl.py"), *args], capture_output=True, text=True,
                       encoding="utf-8", env=dict(os.environ), timeout=60)
    return r.returncode, r.stdout + r.stderr


check("there are 10 lessons", len(lessons.LESSONS) == 10)
for i, lesson in enumerate(lessons.LESSONS, 1):
    code, out = lessons.run_example(i)
    check("example %d runs (%s)" % (i, lesson["title"]), code == 0 and out.strip() and "Traceback" not in out, out)
    check("lesson %d has an exercise" % i, bool(lesson["exercise"]))

code, out = apl("درس")
check("the list shows every title", code == 0 and all(t in out for t in lessons.titles()), out)
code, out = apl("درس", "2")
check("lesson 2 shows text, real output and the next step",
      code == 0 and "المتغيرات والحساب" in out and "15" in out and "الدرس الجاي: عمار درس 3" in out, out)
code, out = apl("درس", "99")
check("a wrong number is refused", code == 1, out)
code, out = apl("lesson", "abc")
check("a non-number is refused", code == 1, out)
sys.exit(1 if failures else 0)

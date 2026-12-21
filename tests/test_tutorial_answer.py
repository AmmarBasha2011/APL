"""تصحيح حل المستخدم: مقارنة حله بناتج المثال، بالسطر والعمود.

`عمار درس شغّل 1 --حلّي حلي.apl` بيشغّل ملف المستخدم ويقارن ناتجه بالناتج
المتوقع في الدرس. الفحص ده بيغطي: المقارنة نفسها (أول حرف مختلف)، الأمر من
الطرفية في الحالتين، والأخطاء الواضحة (ملف مش موجود، درس مش موجود).

الفحص بيستخدم الدروس الحقيقية مش دروس مصنوعة: اللي بيتجرّب هو نفس اللي
المستخدم بيقراه.

Usage:  python tests/test_tutorial_answer.py
"""
from __future__ import annotations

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


# 1. المقارنة بالعمود.
check("نفس الناتج = تمام", tutorials.compare_with_column("5", "5")[0])
ok, line_no, column, _want, _have = tutorials.compare_with_column("5\n2.5", "5\n3.5")
check("السطر والعمود صح", not ok and (line_no, column) == (2, 1), (line_no, column))
want_ar, have_ar = "أهلاً بك", "أهلا بك"
ok, _line, column, _, _ = tutorials.compare_with_column(want_ar, have_ar)
first_diff = next((i for i, (a, b) in enumerate(zip(want_ar, have_ar), 1) if a != b), 0)
check("فرق في نص عربي بيقول العمود", not ok and column == first_diff, (column, first_diff))
ok, line_no, column, _, _ = tutorials.compare_with_column("5", "5\n6")
check("سطر زيادة بيقول سطره", not ok and line_no == 2 and column == 1, (line_no, column))

# 2. من الطرفية على الدرس الأول الحقيقي: مثاله الأول بيطبع "أهلا يا عالم".
base = Path(tempfile.mkdtemp(prefix="apl-answer-"))
right = base / "right.apl"
right.write_text('اطبع "أهلا يا عالم"\n', encoding="utf-8")
wrong = base / "wrong.apl"
wrong.write_text('اطبع "اهلا يا عالم"\n', encoding="utf-8")
second = base / "second.apl"
second.write_text("اطبع 2 + 3\nاطبع 10 / 4\n", encoding="utf-8")


def run_cli(*args):
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "درس", "شغّل", *args],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=240)
    return done.returncode, done.stdout + done.stderr


code, out = run_cli("1", "--حلّي", str(right))
check("حل صح = رمز خروج 0", code == 0, (code, out[-300:]))
check("حل صح بيقول إنه طابق", "طابق" in out, out[-300:])

code, out = run_cli("1", "--حلّي", str(wrong))
check("حل غلط = رمز خروج 1", code == 1, (code, out[-300:]))
check("حل غلط بيقول السطر", "أول سطر مختلف: 1" in out, out[-300:])
check("حل غلط بيقول العمود", "العمود: 1" in out, out[-300:])
check("حل غلط بيوري المتوقع واللي جه", "متوقع" in out and "وجالك" in out, out[-300:])

code, out = run_cli("1", "--حلّي", str(second), "--مثال", "2")
check("--مثال بيختار المثال التاني", code == 0, (code, out[-300:]))

code, out = run_cli("1", "--حلّي", str(base / "missing.apl"))
check("ملف مش موجود = رسالة واضحة", code != 0 and "مفيش ملف" in out, (code, out[-300:]))

code, out = run_cli("99", "--حلّي", str(right))
check("درس مش موجود = رسالة واضحة", code != 0 and "مش موجود" in out, (code, out[-300:]))

code, out = run_cli("1", "--مثال", "9", "--حلّي", str(right))
check("مثال مش موجود = رسالة واضحة", code != 0 and "فيه 2" in out, (code, out[-300:]))

if failures != 0:
    print("\n%d فشل" % failures)
    raise SystemExit(1)
print("\nكله نجح")

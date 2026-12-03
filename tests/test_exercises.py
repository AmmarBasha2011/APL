"""`عمار تمارين` والتمارين جوه الطرفية: كل تمرين بدايته بتنجح، والغلط بيتقال.

Usage:  python tests/test_exercises.py
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APL = ROOT / "apl.py"
sys.path.insert(0, str(ROOT))
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from core import exercises  # noqa: E402

work = Path(tempfile.mkdtemp(prefix="apl-exercises-"))
os.environ["APL_HOME"] = str(work / "home")
env = {**os.environ, "APL_HOME": str(work / "home"), "HOME": str(work / "home"),
       "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "PATH": "/usr/bin:/bin"}
FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:700]))
    if not condition:
        FAILURES.append(name)


def clean(text):
    for mark in "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f":
        text = text.replace(mark, "")
    return text


def run_cli(*args, stdin=None):
    return subprocess.run([sys.executable, str(APL), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, cwd=str(work),
                          input=stdin, timeout=180)


check("فيه 8 تمارين على الأقل", len(exercises.EXERCISES) >= 8, len(exercises.EXERCISES))
for number in range(1, len(exercises.EXERCISES) + 1):
    exercise = exercises.EXERCISES[number - 1]
    ok, message, output = exercises.check(number, exercise['starter'])
    check(f"بداية التمرين {number} ({exercise['title']}) بتنجح", ok, message + " | " + output)

ok, message, _ = exercises.check(2, 'اطبع(1)\n')
check("حل غلط: بيقول أول سطر مختلف", not ok and "السطر 1" in message and "35" in message, message)

ok, message, _ = exercises.check(1, 'اطبع(غير_موجود)\n')
check("برنامج واقع: رسالة واضحة", not ok and "وقع" in message, message)

check("التنضيف بيتجاهل علامات الاتجاه والمسافات",
      exercises.normalize("\u202b   أهلاً   \u202c\n\n") == ["أهلاً"],
      exercises.normalize("\u202b   أهلاً   \u202c\n\n"))

done = run_cli("تمارين")
check("القايمة بتعرض التمارين", done.returncode == 0 and "1. أول طباعة" in clean(done.stdout), clean(done.stdout))

done = run_cli("تمارين", "2")
check("عرض تمرين لوحده", done.returncode == 0 and "متغير وحساب" in clean(done.stdout), clean(done.stdout))

solution = work / "حل.apl"
solution.write_text('المتغير س = 7\nالمتغير ص = 5\nاطبع(س * ص)\nاطبع(س - ص)\n', encoding="utf-8")
done = run_cli("تمارين", "2", "--حل", str(solution))
check("الحل الصح بيرجع 0", done.returncode == 0 and "صح" in clean(done.stdout), clean(done.stdout + done.stderr))

bad = work / "غلط.apl"
bad.write_text('اطبع(1)\n', encoding="utf-8")
done = run_cli("تمارين", "2", "--حل", str(bad))
check("الحل الغلط بيرجع 1", done.returncode == 1 and "السطر 1" in clean(done.stdout), clean(done.stdout))

done = run_cli("تمارين", "1", stdin='اطبع("أنا بتعلم APL")\n')
check("الحل من الإدخال", done.returncode == 0 and "صح" in clean(done.stdout), clean(done.stdout))

done = run_cli("تمارين", "99")
check("رقم بره المدى", done.returncode == 2 and "من 1" in clean(done.stdout), clean(done.stdout))

done = run_cli("تمارين", "1", "--حل", str(work / "مفيش.apl"))
check("ملف حل مش موجود", done.returncode == 2 and "مفيش ملف" in clean(done.stdout), clean(done.stdout))

# جوه الطرفية
done = run_cli("طرفية", stdin="دروس\nدرس 2\nتمارين\nتمرين 1\nاطبع(\"أنا بتعلم APL\")\n\nخروج\n")
repl = clean(done.stdout)
check("دروس جوه الطرفية", "دروس APL القصيرة" in repl and "أول برنامج" in repl, repl[:800])
check("درس 2 جوه الطرفية بيشغّل المثال", "الناتج:" in repl and "15" in repl, repl[:1500])
check("تمارين جوه الطرفية", "تمارين عملية" in repl, repl[:1500])
check("تمرين جوه الطرفية بيتصحّح", "صح!" in repl and "جرّب اللي بعده" in repl, repl[-800:])

done = run_cli("مساعدة")
check("الأمر في المساعدة", "عمار تمارين" in clean(done.stdout), clean(done.stdout)[-800:])

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)

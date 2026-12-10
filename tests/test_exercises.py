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

# التمارين الواسعة والتلميح المتدرّج
titles = [exercise["title"] for exercise in exercises.EXERCISES]
check("فيه 12 تمرين", len(exercises.EXERCISES) == 12, len(exercises.EXERCISES))
check("فيه تمرين على الأصناف", any("صنف" in exercise["starter"] for exercise in exercises.EXERCISES), titles)
check("فيه تمرين على الملفات", any("اكتب(" in exercise["starter"] and "اقرأ(" in exercise["starter"]
                                  for exercise in exercises.EXERCISES), titles)
check("فيه تمرين على الاستيراد من ملف",
      any("استورد" in exercise["starter"] for exercise in exercises.EXERCISES), titles)
check("كل تمرين ليه تلميحين على الأقل",
      all(len(exercise.get("hint") or []) >= 2 for exercise in exercises.EXERCISES),
      [(exercise["title"], len(exercise.get("hint") or [])) for exercise in exercises.EXERCISES])
check("التلميحات مش مكرّرة ومش فاضية",
      all(len(set(exercise["hint"])) == len(exercise["hint"]) and all(h.strip() for h in exercise["hint"])
          for exercise in exercises.EXERCISES), titles)
first_hints = [exercise["hint"][0] for exercise in exercises.EXERCISES]
check("أول تلميح مش بيقول الحل",
      all(not any(len(answer) > 3 and answer in hint for answer in exercise["expected"])
          for exercise, hint in zip(exercises.EXERCISES, first_hints)), first_hints[:3])
check("التلميح الأخير فيه جزء كود محدّد",
      all(any(mark in exercise["hint"][-1] for mark in ("(", "=", ":", "\"", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9"))
          for exercise in exercises.EXERCISES),
      [(exercise["title"], exercise["hint"][-1]) for exercise in exercises.EXERCISES])

shown, total = exercises.hints(1)
check("hints() بيرجّع مستوى واحد افتراضيًا", len(shown) == 1 and total == len(exercises.EXERCISES[0]["hint"]), (shown, total))
shown, total = exercises.hints(1, 2)
check("hints(رقم, 2) بيرجّع مستويين", len(shown) == 2 and shown == exercises.EXERCISES[0]["hint"][:2], shown)
shown, total = exercises.hints(1, 99)
check("مستوى أكبر من المتاح بيتقصّر على الكل", len(shown) == total, (len(shown), total))

page = "\n".join(exercises.show(1))
check("صفحة التمرين بتقول أمر التلميح", "--تلميح" in page, page[-300:])

done = run_cli("تمارين", "1", "--تلميح")
first = clean(done.stdout)
check("عمار تمارين 1 --تلميح بيرجّع 0", done.returncode == 0, first[-400:])
check("التلميح الأول بس", "تلميح 1 من" in first and "تلميح 2 من" not in first, first[-400:])
check("بيقول إزاي يطلب مستوى أعمق", "--تلميح 2" in first, first[-400:])

done = run_cli("تمارين", "1", "--تلميح", "2")
two = clean(done.stdout)
check("المستوى التاني بيطلع", "تلميح 1 من" in two and "تلميح 2 من" in two, two[-400:])
all_hints = " ".join(exercises.hints(1, 99)[0])
starter_line = exercises.EXERCISES[0]["starter"].strip().splitlines()[0]
check("التلميحات نفسها مش فيها سطر البداية بحرفيته", starter_line not in all_hints, (starter_line, all_hints))

# التمرين اللي بيكتب ملف بيتشغّل في مجلد مؤقت، مش في مجلد الريبو.
before = set(Path.cwd().iterdir())
ok, message, _ = exercises.check(11, exercises.EXERCISES[10]["starter"])
after = set(Path.cwd().iterdir())
check("تمرين الملفات بيمشي", ok, message)
check("ومش بيسيب ملفات في مجلد الشغل", before == after, sorted(str(p) for p in after - before)[:3])

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)

"""`عمار مشروع من-وصف`: مشروع من وصف بالعربي، وبيقول بصراحة لما يخمّن.

Usage:  python tests/test_projectgen.py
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

from core.projectgen import create, name_from, parse  # noqa: E402

work = Path(tempfile.mkdtemp(prefix="apl-projectgen-"))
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


def run_cli(*args, cwd=None):
    return subprocess.run([sys.executable, str(APL), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, cwd=str(cwd or work), timeout=180)


cases = [
    ("بوت تلجرام بيرد على أسئلة العملاء", "bot"),
    ("خادم ويب صغير بيرجع JSON", "web"),
    ("أداة سطر أوامر لإدارة المهام", "cli"),
    ("أداة لمتابعة المصاريف من ملف CSV", "data"),
    ("لعبة تخمين الرقم", "game"),
    ("تقرير شهري من بيانات المبيعات", "data"),
]
for description, expected in cases:
    kind, features, _, notes = parse(description)
    check(f'"{description}" -> {expected}', kind == expected, (kind, notes))

kind, features, _, notes = parse("بوت بيرد على الأسئلة ويحفظ في قاعدة بيانات")
check("الميزات بتتفهم", "التخزين" in features, features)
kind, features, _, notes = parse("بوت وموقع في نفس الوقت")
check("وصف ملتبس: بيقول إنه اختار واحد", notes and "أكتر من نوع" in notes[0], notes)
kind, _, _, notes = parse("حاجة كويسة للشغل")
check("وصف مبهم: فاضي وبصراحة", kind == "blank" and "مش لاقي" in notes[0], (kind, notes))
check("الاسم بيتاخد من أول كلمة مفيدة", name_from("مشروع مصاريفي الجديد") == "مصاريفي",
      name_from("مشروع مصاريفي الجديد"))

folder, canonical, features, notes = create("بوت بيرد على أسئلة العملاء", work / "بوتي")
check("المشروع اتعمل بالنوع الصح", canonical == "bot", canonical)
check("الملفات موجودة", (folder / "main.apl").is_file() and (folder / "منطق.apl").is_file(),
      list(folder.iterdir()))
readme = (folder / "README.md").read_text(encoding="utf-8")
check("الوصف والخطة في README", "بوت بيرد على أسئلة العملاء" in readme and "## الخطوات" in readme, readme[-400:])
check("apl.toml و ci موجودين", (folder / "apl.toml").is_file() and
      (folder / ".github" / "workflows" / "ci.yml").is_file(), list(folder.iterdir()))

done = run_cli("اختبار", cwd=folder)
check("المشروع المتولّد بيعدّي اختباراته", done.returncode == 0 and "نجح" in clean(done.stdout),
      clean(done.stdout + done.stderr)[-500:])

done = run_cli("مشروع", "من-وصف", "أداة لمتابعة المصاريف من ملف CSV", "--اسم", "مصاريفي")
check("الأمر بيعمل المشروع", done.returncode == 0 and (work / "مصاريفي" / "main.apl").is_file(),
      clean(done.stdout + done.stderr)[-500:])
check("الأمر بيقول اللي فهمه", "فهمت" in clean(done.stdout), clean(done.stdout))

done = run_cli("مشروع", "من-وصف", "لعبة تخمين", "--اسم", "لعبتي", "--نوع", "ويب")
check("--نوع بيغيّر النوع", done.returncode == 0 and
      (work / "لعبتي" / "main.apl").read_text(encoding="utf-8").count("HTTPServer") > 0,
      clean(done.stdout))

done = run_cli("مشروع", "من-وصف", "لعبة تانية", "--اسم", "مصاريفي")
check("مجلد موجود وفيه ملفات: بيرفض", done.returncode == 1 and "موجود" in clean(done.stdout + done.stderr),
      clean(done.stdout + done.stderr))

done = run_cli("مشروع", "من-وصف")
check("بدون وصف: رسالة استخدام", done.returncode == 2 and "اكتب وصف" in clean(done.stdout), clean(done.stdout))

done = run_cli("مشروع", "كذا")
check("الاستخدام فيه الأمر", "من-وصف" in clean(done.stdout), clean(done.stdout))

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)

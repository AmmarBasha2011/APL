"""`عمار ويب` و`عمار شارك`: برنامج APL بيشتغل في المتصفح.

Usage:  python tests/test_webexport.py
"""
from __future__ import annotations

import html
import os
import re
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

from core.webexport import PYODIDE, build  # noqa: E402

work = Path(tempfile.mkdtemp(prefix="apl-web-"))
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


def run_cli(*args):
    return subprocess.run([sys.executable, str(APL), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, cwd=str(work), timeout=180)


PROGRAM = 'دالة جمع(أ, ب):\n    ارجع أ + ب\n\nاطبع("أهلاً من المتصفح")\nاطبع(جمع(2, 3))\n'
program = work / "برنامج.apl"
program.write_text(PROGRAM, encoding="utf-8")

page = build(program)
check("الصفحة HTML بالعربي", page.startswith("<!DOCTYPE html>") and 'dir="rtl"' in page, page[:120])
check("بتشتغل على الموبايل", 'name="viewport"' in page, page[:300])
check("بتحمّل Pyodide من نسخة مثبّتة", PYODIDE in page and "loadPyodide" in page, page[:400])
check("الكود العربي معروض", "دالة جمع(أ, ب)" in page, page[:600])
check("الناتج ليه مكان", 'id="out"' in page and "setStdout" in page, page[:600])

embedded = html.unescape(re.search(r'<script id="apl-python" type="text/plain">(.*?)</script>', page, re.S).group(1))
check("الـruntime مضمّن", "_apl_LazyMod" in embedded and "عدد_الأنوية" in embedded, embedded[:200])
check("كود البرنامج مضمّن", "def جمع" in embedded, embedded[-400:])

# الصفحة كبيرة: على ويندوز سطر الأوامر حده 32 ألف حرف (WinError 206)، فنكتبها ملف.
embedded_file = work / "embedded_run.py"
embedded_file.write_text(embedded, encoding="utf-8")
run = subprocess.run([sys.executable, str(embedded_file)], capture_output=True, text=True,
                     encoding="utf-8", errors="replace", env=env, cwd=str(work), timeout=120)
check("الكود المضمّن بيطبع زي البرنامج", run.returncode == 0 and "أهلاً من المتصفح" in clean(run.stdout)
      and "5" in clean(run.stdout), clean(run.stdout) + clean(run.stderr)[-400:])

tricky = work / "غريب.apl"
tricky.write_text('اطبع("<b>مش HTML</b>")\n', encoding="utf-8")
tricky_page = build(tricky)
check("الكود بيهرب HTML", "<b>مش HTML</b>" not in tricky_page.split('<script id="apl-python"')[0],
      tricky_page[:600])

done = run_cli("ويب", str(program), "--خرج", str(work / "خارج" / "صفحة.html"))
check("الأمر بيعمل الصفحة", done.returncode == 0 and (work / "خارج" / "صفحة.html").is_file(),
      done.stdout + done.stderr[-400:])
check("الأمر بيشرح حاجة النت", "نت" in done.stdout, done.stdout)

done = run_cli("ويب", str(program), "--pyodide", "https://example.com/pyodide/")
check("مكان Pyodide يتغيّر", done.returncode == 0 and
      "https://example.com/pyodide/" in (work / "برنامج.html").read_text(encoding="utf-8"),
      done.stdout + done.stderr[-300:])

done = run_cli("ويب", str(work / "مفيش.apl"))
check("ملف مش موجود", done.returncode == 2 and "مفيش ملف" in done.stdout, done.stdout)

done = run_cli("شارك", str(program))
check("شارك بيطلع لينك المتصفح", done.returncode == 0 and "playground/#code=" in done.stdout,
      done.stdout + done.stderr[-400:])
check("شارك بيعمل صفحة كمان", (work / "برنامج.html").is_file(), done.stdout)

long_program = work / "طويل.apl"
long_program.write_text("المتغير س = 1\n" * 3000, encoding="utf-8")
done = run_cli("شارك", str(long_program))
check("برنامج طويل: بيقول الحقيقة عن اللينك", done.returncode == 0 and "أطول" in done.stdout,
      done.stdout[-300:])

done = run_cli("مساعدة")
check("الأوامر في المساعدة", "عمار ويب" in done.stdout and "عمار شارك" in done.stdout, done.stdout[-900:])

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)

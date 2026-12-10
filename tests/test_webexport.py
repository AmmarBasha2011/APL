"""`عمار ويب` و`عمار شارك`: برنامج APL بيشتغل في المتصفح.

Usage:  python tests/test_webexport.py
"""
from __future__ import annotations

import html
import json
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

check("الكود في مربع تعديل", '<textarea id="src"' in page and "دالة جمع(أ, ب)" in page, page[:600])
check("فيه زرار يشغّل", 'id="run"' in page and "addEventListener('click', run)" in page, page[:600])
check("مفيش بايثون محسوب مسبقاً", 'id="apl-python"' not in page, page[:600])

bundle = json.loads(html.unescape(re.search(r'<script id="apl-modules" type="application/json">(.*?)</script>',
                                            page, re.S).group(1)))
check("المترجم نفسه مضمّن", 'core/runner/transpiler.py' in bundle and 'core/arabic.py' in bundle,
      sorted(bundle)[:20])
check("المضمّن هو ملفات الريبو", all(bundle[name] == (ROOT / name).read_text(encoding="utf-8")
                                     for name in bundle), "النسخة المضمّنة مختلفة عن الملفات")
check("الصفحة بتترجم وقت التشغيل", "from core.runner.compiler import transpile" in page
      and "prog.apl" in page, page[-1500:])

raw_runtime = re.search(r'<script id="apl-runtime" type="text/plain">(.*?)</script>', page, re.S).group(1)
raw_modules = re.search(r'<script id="apl-modules" type="application/json">(.*?)</script>', page, re.S).group(1)
check("النصوص المضمّنة مش مهربة HTML", "&#" not in raw_runtime and "&#" not in raw_modules,
      "جوه <script> المتصفح مش بيفكّ الـentities، فالكود بيوصل لبايثون وفيه &#x27;")

runtime_html = html.unescape(re.search(r'<script id="apl-runtime" type="text/plain">(.*?)</script>',
                                       page, re.S).group(1))
check("الـruntime مضمّن", "_apl_LazyMod" in runtime_html and "عدد_الأنوية" in runtime_html,
      runtime_html[:200])

# المضمّن لازم يكفي لوحده: بنفكّه في مجلد فاضي وبنترجم برنامج معدّل بيه، زي ما
# الصفحة بتعمل بالظبط. مفيش مسار تاني للمترجم غير المضمّن.
alone = work / "لوحده"
for name, text in bundle.items():
    target = alone / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
(alone / "runtime.py").write_text(runtime_html, encoding="utf-8")
(alone / "edited.apl").write_text('دالة ضرب(أ, ب):\n    ارجع أ * ب\n\nاطبع("نسخة معدّلة")\nاطبع(ضرب(6, 7))\n',
                                  encoding="utf-8")
(alone / "run_edit.py").write_text(
    "import sys\n"
    "from core.runner.compiler import transpile\n"
    "runtime = open('runtime.py', encoding='utf-8').read()\n"
    "code = runtime + chr(10) + transpile(open('edited.apl', encoding='utf-8').read())\n"
    "exec(compile(code, 'edited.apl', 'exec'), dict(__name__='__main__'))\n",
    encoding="utf-8")
edit = subprocess.run([sys.executable, "run_edit.py"], capture_output=True, text=True,
                      encoding="utf-8", errors="replace", env=env, cwd=str(alone), timeout=180)
check("تعديل الكود بيترجم وينفّذ بالمضمّن", edit.returncode == 0 and "نسخة معدّلة" in clean(edit.stdout)
      and "42" in clean(edit.stdout), clean(edit.stdout) + clean(edit.stderr)[-600:])

(alone / "edited.apl").write_text('اطبع(\n', encoding="utf-8")
broken = subprocess.run([sys.executable, "run_edit.py"], capture_output=True, text=True,
                        encoding="utf-8", errors="replace", env=env, cwd=str(alone), timeout=180)
# نفس المضمّن لازم يترجم كل ملفات اللغة اللي عندنا، مش برنامج واحد بس.
(alone / "corpus.py").write_text(
    "import glob, sys\n"
    "from core.runner.compiler import transpile\n"
    "bad = []\n"
    "for path in sorted(glob.glob(sys.argv[1] + '/*.apl')):\n"
    "    try:\n"
    "        transpile(open(path, encoding='utf-8').read())\n"
    "    except Exception as error:\n"
    "        bad.append(path.split('/')[-1] + ': ' + type(error).__name__)\n"
    "print('OK' if not bad else 'BAD ' + ', '.join(bad))\n",
    encoding="utf-8")
corpus = subprocess.run([sys.executable, "corpus.py", str(ROOT / "tests" / "cases")],
                        capture_output=True, text=True, encoding="utf-8", errors="replace",
                        env=env, cwd=str(alone), timeout=300)
check("المضمّن بيترجم كل ملفات tests/cases", corpus.returncode == 0 and "OK" in corpus.stdout,
      clean(corpus.stdout) + clean(corpus.stderr)[-600:])

check("غلط في التعديل بيبان كخطأ", broken.returncode != 0 and "edited.apl" in broken.stderr,
      broken.stdout + broken.stderr[-400:])

tricky = work / "غريب.apl"
tricky.write_text('اطبع("<b>مش HTML</b>")\n', encoding="utf-8")
tricky_page = build(tricky)
check("الكود بيهرب HTML", "<b>مش HTML</b>" not in tricky_page.split('<script id="apl-modules"')[0],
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

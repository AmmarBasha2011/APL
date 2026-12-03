"""`عمار دفتر`: خلايا بتشتغل بالترتيب في نفس المساحة، وتصدير للقراءة.

Usage:  python tests/test_notebook.py
"""
from __future__ import annotations

import json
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

from core.notebook import from_source, new_notebook, run, to_html, to_markdown  # noqa: E402

work = Path(tempfile.mkdtemp(prefix="apl-notebook-"))
env = {**os.environ, "APL_HOME": str(work / "home"), "HOME": str(work / "home"),
       "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "PATH": "/usr/bin:/bin"}
FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:700]))
    if not condition:
        FAILURES.append(name)


def clean(text):
    """رسائل عمار بتتحاط بعلامات اتجاه عربي؛ نشيلها قبل ما نقرا JSON."""
    for mark in "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f":
        text = text.replace(mark, "")
    return text


def run_cli(*args, cwd=None):
    return subprocess.run([sys.executable, str(APL), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, cwd=str(cwd or work), timeout=120)


book = new_notebook("تجربة", [
    {'نوع': 'نص', 'المصدر': '# تجربة'},
    {'نوع': 'كود', 'المصدر': 'المتغير س = 5'},
    {'نوع': 'كود', 'المصدر': 'اطبع(س * 2)'},
])
result = run(book)
check("الخلايا بتشتغل بالترتيب", result['ok'] and result['results'][-1]['output'].strip() == "10", result)
check("خلايا النص مش بتتشغل", result['code_cells'] == 2 and len(result['results']) == 2, result)

broken = new_notebook("خطأ", [
    {'نوع': 'كود', 'المصدر': 'اطبع(غير_موجود)'},
    {'نوع': 'كود', 'المصدر': 'اطبع(9)'},
])
result = run(broken)
check("أول خطأ بيوقف", not result['ok'] and len(result['results']) == 1, result)
check("الخطأ بيقول رقم الخلية", "خلية 1" in result['results'][0]['error'], result['results'][0]['error'])
check("الخطأ بالعربي", "خطأ" in result['results'][0]['error'], result['results'][0]['error'])

good = run(book)
markdown = to_markdown(book, good)
check("ماركداون فيه الكود", "```apl" in markdown and "المتغير س = 5" in markdown, markdown[:400])
check("ماركداون فيه الناتج", "10" in markdown, markdown[:400])
page = to_html(book, good)
check("html فيه اتجاه عربي", 'dir="rtl"' in page and "اطبع" in page, page[:300])
check("html فيه الناتج", 'class="out"' in page, page[:400])

source = from_source("المتغير ص = 1\nاطبع(ص)\n\nالمتغير ع = 2\nاطبع(ع)\n", "برنامج")
check("من-ملف بيقسم لخلايا", sum(1 for c in source['الخلايا'] if c['نوع'] == 'كود') == 2, source)

done = run_cli("دفتر", "جديد", "ج.aplnb")
check("جديد بيعمل ملف", done.returncode == 0 and (work / "ج.aplnb").is_file(), done.stdout + done.stderr)
done = run_cli("دفتر", "شغّل", "ج.aplnb")
check("تشغيل الدفتر الجديد", done.returncode == 0 and "10" in done.stdout, done.stdout + done.stderr)

data = json.loads((work / "ج.aplnb").read_text(encoding="utf-8"))
check("الملف JSON فيه الخلايا", data.get("apl_notebook") == 1 and data.get("الخلايا"), data)

bad = work / "مش_دفتر.aplnb"
bad.write_text("{}", encoding="utf-8")
done = run_cli("دفتر", "شغّل", str(bad))
check("ملف مش دفتر: رسالة واضحة", done.returncode == 2 and "الخلايا" in done.stdout + done.stderr,
      done.stdout + done.stderr)

done = run_cli("دفتر", "شغّل", str(work / "مفيش.aplnb"))
check("ملف مش موجود", done.returncode == 2, done.stdout + done.stderr)

done = run_cli("دفتر", "شغّل", "ج.aplnb", "--json")
check("json صالح", done.returncode == 0 and json.loads(clean(done.stdout))["ok"] is True, done.stdout[:300])

done = run_cli("دفتر", "حوّل", "ج.aplnb", "--إلى", "md")
check("تصدير md", done.returncode == 0 and (work / "ج.md").is_file(), done.stdout + done.stderr)
done = run_cli("دفتر", "حوّل", "ج.aplnb", "--إلى", "html")
check("تصدير html", done.returncode == 0 and (work / "ج.html").is_file(), done.stdout + done.stderr)

(work / "ب.apl").write_text("المتغير ص = 1\nاطبع(ص)\n\nالمتغير ع = 2\nاطبع(ع)\n", encoding="utf-8")
done = run_cli("دفتر", "من-ملف", "ب.apl", "-o", "ب.aplnb")
check("من-ملف بينشئ دفتر", done.returncode == 0 and (work / "ب.aplnb").is_file(), done.stdout + done.stderr)
done = run_cli("دفتر", "شغّل", "ب.aplnb")
check("الدفتر المحوّل بيشتغل", done.returncode == 0 and "2" in done.stdout, done.stdout + done.stderr)

done = run_cli("مساعدة")
check("الأمر في المساعدة", "عمار دفتر" in done.stdout, done.stdout[-800:])

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)

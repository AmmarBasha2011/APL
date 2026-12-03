"""مجلدات عربية ومسافات في المسارات: كل أمر لازم يشتغل.

الملفات العربية والمسافات في أسماء المجلدات شائعة على ويندوز، وأي أمر بيعتمد
على تقسيم النص بالمسافة أو على ترميز المسار بيكسر فيها.

Usage:  python tests/test_arabic_paths.py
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

FAILURES = []
base = Path(tempfile.mkdtemp(prefix="apl-arabic-"))
work = base / "مشروعي" / "مجلد فرعي"
work.mkdir(parents=True)
home = base / "بيت المستخدم"
env = {**os.environ, "APL_HOME": str(home), "HOME": str(home),
       "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "PATH": "/usr/bin:/bin"}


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
                          encoding="utf-8", errors="replace", env=env,
                          cwd=str(cwd or work), timeout=120)


program = work / "برنامج اختبار.apl"
program.write_text('دالة مربع(س):\n    ارجع س * س\n\nاطبع(مربع(5))\n', encoding="utf-8")
test_file = work / "اختبار_عربي.apl"
test_file.write_text('دالة اختبار_المربع():\n    تأكد_يساوي(مربع(4), 16)\n\nدالة مربع(س):\n    ارجع س * س\n',
                     encoding="utf-8")

done = run_cli("شغل", str(program))
text = clean(done.stdout + done.stderr)
check("تشغيل من مسار عربي بمسافات", done.returncode == 0 and "25" in text, text[:400])

done = run_cli("شغل", program.name)
check("تشغيل بمسار نسبي عربي", done.returncode == 0, clean(done.stdout + done.stderr)[:300])

done = run_cli("فحص", str(program))
check("فحص من مسار عربي", done.returncode == 0 and "سليم" in clean(done.stdout), clean(done.stdout)[:300])

done = run_cli("تنسيق", "--تحقق", str(work))
check("تنسيق --تحقق على مجلد عربي", done.returncode in (0, 1), clean(done.stdout + done.stderr)[:300])

out_html = base / "مخرج" / "صفحة عربية.html"
done = run_cli("ويب", str(program), "--خرج", str(out_html))
check("ويب --خرج في مسار عربي", done.returncode == 0 and out_html.is_file(), clean(done.stdout + done.stderr)[:300])

done = run_cli("شارك", str(program))
check("شارك من مسار عربي", done.returncode == 0 and "http" in clean(done.stdout), clean(done.stdout + done.stderr)[:300])

done = run_cli("اختبار", str(work))
text = clean(done.stdout + done.stderr)
check("اختبار بيلاقي الملف في مجلد عربي", done.returncode == 0 and "نجح 1" in text, text[:400])

project = base / "مشروع جديد عربي"
done = run_cli("مشروع", "جديد", "لعبة صغيرة", cwd=base)
text = clean(done.stdout + done.stderr)
check("مشروع جديد في مجلد عربي", done.returncode == 0, text[:400])
created = [p for p in base.rglob("*.apl")]
check("المشروع اتولد بملفات", len(created) >= 2, [str(p) for p in created][:5])

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)

"""عمار تغطية: عدّاد السطور، الدمج، والتقرير.

Usage:  python tests/test_coverage.py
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

from core import coverage  # noqa: E402

FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:700]))
    if not condition:
        FAILURES.append(name)


def clean(text):
    for mark in "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f":
        text = text.replace(mark, "")
    return text


work = Path(tempfile.mkdtemp(prefix="apl-cover-test-"))

# ---------- وحدات صافية ----------
sample = work / "عينة.py"
sample.write_text("x = 1\ny = 2\n\n\ndef f():\n    return x + y\n", encoding="utf-8")
lines = coverage.executable_lines(sample)
check("executable_lines بتلاقي سطور", {1, 2, 5, 6} <= lines, sorted(lines))
check("executable_lines مش بتعد السطر الفاضي", 3 not in lines and 4 not in lines, sorted(lines))
broken = work / "مكسور.py"
broken.write_text("def (:\n", encoding="utf-8")
check("ملف مكسور = مجموعة فاضية", coverage.executable_lines(broken) == set())

cover = work / "cov"
cover.mkdir()
(cover / "cover-1.json").write_text(json.dumps({str(sample): {"1": 3, "5": 1, "99": 2}}), encoding="utf-8")
(cover / "cover-2.json").write_text(json.dumps({str(sample): {"1": 2, "6": 1}}), encoding="utf-8")
(cover / "cover-3.json").write_text("مش JSON", encoding="utf-8")
counts = coverage.merge(cover)
merged = counts[str(sample.resolve())]
check("الدمج بيجمع العدّادات", merged.get(1) == 5 and merged.get(6) == 1, merged)
check("الدمج بيتجاهل ملف خربان", len(counts) == 1, counts)

rows = coverage.report(counts, scope=str(work), root=work)
check("التقرير فيه ملف واحد", len(rows) == 1, rows)
row = rows[0]
check("التغطية بتحسب السطور الحقيقية", row["covered"] == 3 and row["total"] == 4, row)
check("السطر اللي بره الكود مش بيتحسب", row["covered"] == 3, row)

check("النطاق بيرشّح", coverage.report(counts, scope=str(work / "مفيش"), root=work) == [])
covered, total, percent = coverage.totals(rows)
check("الإجمالي", (covered, total) == (3, 4) and 74 < percent < 76, (covered, total, percent))
text = coverage.render_text(rows, root=work)
check("التقرير النصي فيه النسبة", "75.0%" in text and "عينة.py" in text, text)
page = coverage.render_html(rows, counts, root=work)
check("HTML فيه الكود والسطور المغطاة", "<html" in page and 'class="hit"' in page and "عينة.py" in page, page[:200])

# ---------- من الطرفية ----------
env = {**os.environ, "APL_HOME": str(work / "home"), "HOME": str(work / "home"),
       "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "PATH": "/usr/bin:/bin"}


def run_cli(*args):
    return subprocess.run([sys.executable, str(APL), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, cwd=str(ROOT), timeout=180)


done = run_cli("تغطية", "--أمر", "python3 apl.py نسخة")
text = clean(done.stdout)
check("تغطية على أمر صغير = 0", done.returncode == 0, text + clean(done.stderr))
check("بيطلع جدول ونسبة", "الإجمالي" in text and "%" in text, text[-500:])
check("بيقيس ملفات core", "core/" in text, text[-500:])

report_file = work / "تقرير.html"
done = run_cli("تغطية", "--أمر", "python3 apl.py نسخة", "--خرج", str(report_file))
check("--خرج بيكتب ملف", done.returncode == 0 and report_file.is_file(), clean(done.stdout)[-300:])
if report_file.is_file():
    page = report_file.read_text(encoding="utf-8")
    check("الملف HTML كامل", "<html" in page and "</html>" in page and "hit" in page, page[:200])

done = run_cli("تغطية", "--أمر", "python3 apl.py نسخة", "--حد", "99")
check("--حد بيفشل لو التغطية أقل", done.returncode == 1, (done.returncode, clean(done.stderr)[-200:]))

done = run_cli("تغطية", "--خيار-غلط")
check("خيار غلط = 2", done.returncode == 2, done.returncode)

done = run_cli("تغطية", "--help")
check("--help شغال", done.returncode == 0 and "--خرج" in clean(done.stdout), done.stdout[:200])

done = run_cli("مساعدة")
check("تغطية مذكورة في المساعدة", "عمار تغطية" in clean(done.stdout), clean(done.stdout)[:300])

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)

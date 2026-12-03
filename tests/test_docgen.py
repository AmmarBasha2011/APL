"""`عمار وثّق`: توثيق من تعليقات الكود.

Usage:  python tests/test_docgen.py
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

from core.docgen import parse_source, render_markdown, scan  # noqa: E402

work = Path(tempfile.mkdtemp(prefix="apl-docgen-"))
env = {"APL_HOME": str(work / "home"), "PATH": "/usr/bin:/bin", "PYTHONIOENCODING": "utf-8",
       "PYTHONUTF8": "1", "HOME": str(work / "home")}
FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:700]))
    if not condition:
        FAILURES.append(name)


SOURCE = '''# منطق الحاسبة: دوال صغيرة.

# بترجع مجموع رقمين
دالة اجمع(أ, ب):
    ارجع أ + ب

دالة اطرح(أ, ب):
    # بتطرح ب من أ
    ارجع أ - ب

دالة_غير_متزامنة جلب(رابط):
    ارجع رابط

صنف حاسبة:
    # آلة حاسبة بتحفظ آخر نتيجة
    دالة_إنشاء(ذات):
        ذات.آخر = 0
    # بتحسب المجموع وتحفظه
    دالة زود(ذات, رقم):
        ذات.آخر = ذات.آخر + رقم
        ارجع ذات.آخر
'''

parsed = parse_source(SOURCE, "منطق.apl")
names = [f["name"] for f in parsed["functions"]]
check("الدوال كلها موجودة", names == ["اجمع", "اطرح", "جلب"], names)
check("شرح الملف", parsed["module"].startswith("منطق الحاسبة"), parsed["module"])
check("شرح فوق الدالة", parsed["functions"][0]["doc"] == "بترجع مجموع رقمين", parsed["functions"][0])
check("شرح جوه الدالة", parsed["functions"][1]["doc"] == "بتطرح ب من أ", parsed["functions"][1])
check("دالة من غير شرح", parsed["functions"][2]["doc"] == "", parsed["functions"][2])
check("دالة غير متزامنة", parsed["functions"][2]["kind"] == "async", parsed["functions"][2])
check("الوسائط من غير النجوم", parsed["functions"][0]["params"] == ["أ", "ب"], parsed["functions"][0]["params"])
cls = parsed["classes"][0]
check("الصنف وشرحه", cls["name"] == "حاسبة" and cls["doc"].startswith("آلة حاسبة"), cls)
check("الميثودز", [m["name"] for m in cls["methods"]] == ["إنشاء", "زود"], cls["methods"])
check("ذات مش وسيط", cls["methods"][1]["params"] == ["رقم"], cls["methods"][1]["params"])
check("شرح الميثود", cls["methods"][1]["doc"] == "بتحسب المجموع وتحفظه", cls["methods"][1])
check("الميثود مش شرح الصنف نفسه", cls["methods"][0]["doc"] == "", cls["methods"][0])

# ملفات مش APL أو مش موجودة
folder = work / "proj"
(folder / "فرعي").mkdir(parents=True, exist_ok=True)
(folder / "منطق.apl").write_text(SOURCE, encoding="utf-8")
(folder / "فرعي" / "أدوات.apl").write_text("دالة طول_نص(نص):\n    ارجع طول(نص)\n", encoding="utf-8")
(folder / "نotes.txt").write_text("مش كود", encoding="utf-8")
whole = scan(folder)
check("المجلد كله بيتقرأ", whole["counts"]["files"] == 2, whole["counts"])
check("المسار نسبي", sorted(f["path"] for f in whole["files"]) == ["فرعي/أدوات.apl", "منطق.apl"],
      [f["path"] for f in whole["files"]])
check("الناقص بيبان", whole["counts"]["undocumented"] == 3, whole["counts"])

markdown = render_markdown(whole, "حاسبة")
check("العنوان في الماركداون", markdown.startswith("# توثيق حاسبة"), markdown[:80])
check("جدول الملفات", "| `منطق.apl` |" in markdown, markdown[:600])
check("الدالة الناقصة مكتوبة صريحة", "_(من غير شرح)_" in markdown, "")
check("التوقيع بالعربي", "`دالة اجمع(أ, ب)`" in markdown, "")
check("دالة_إنشاء في التوثيق", "`دالة_إنشاء()`" in markdown, "")

# الأمر نفسه من الـ CLI
def run(*args, **kwargs):
    return subprocess.run([sys.executable, str(APL), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env={**os.environ, **env},
                          cwd=str(work), timeout=120, **kwargs)

out = work / "docs" / "API.md"
done = run("وثّق", str(folder), "--خرج", str(out), "--عنوان", "حاسبة")
check("الأمر بيرجع 0", done.returncode == 0, done.stderr[-500:])
check("الملف اتكتب", out.is_file() and out.stat().st_size > 200, done.stdout)
check("الرسالة فيها العدد", "2 ملف" in done.stdout, done.stdout)

done = run("docgen", str(folder), "--json")
try:
    data = json.loads(done.stdout)
except json.JSONDecodeError:
    data = {}
check("json صالح", isinstance(data, dict) and data.get("counts", {}).get("files") == 2, done.stdout[:400])
by_path = {f["path"]: f for f in data.get("files", [])}
check("json فيه الأصناف", bool(by_path.get("منطق.apl", {}).get("classes")), done.stdout[:300])

done = run("وثّق", str(work / "مفيش"))
check("مسار مش موجود", done.returncode == 2 and "مفيش مسار" in done.stdout, done.stdout + done.stderr[-300:])

done = run("وثّق", str(folder), "--خيار-غلط")
check("خيار مش معروف", done.returncode == 2 and "مش معروف" in done.stdout, done.stdout)

done = run("مساعدة")
check("الأمر في المساعدة", "عمار وثّق" in done.stdout, done.stdout[-800:])

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)

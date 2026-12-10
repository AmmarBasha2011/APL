"""عمار تغطية: عدّاد السطور، الدمج، والتقرير.

Usage:  python tests/test_coverage.py
"""
from __future__ import annotations

import json
import re
import os
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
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

# الصفحة دي بتتقري في متصفح، ومفيش فيها سكربت يتشغّل، فالتأكد إنها HTML سليم:
# كل تاج بيتقفل، وكل class مستخدم في الصفحة معرّف في الـstyle، فمفيش سطر
# بيتلوّن لوحده ولا تلوين بيضيع.
class _Balance(HTMLParser):
    VOID = {"br", "img", "meta", "link", "hr", "input"}

    def __init__(self):
        super().__init__()
        self.stack = []
        self.wrong = []

    def handle_starttag(self, tag, attrs):
        if tag not in self.VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if not self.stack or self.stack[-1] != tag:
            self.wrong.append(tag)
        else:
            self.stack.pop()


_parser = _Balance()
_parser.feed(page)
check("الصفحة HTML سليم: كل تاج بيتقفل", not _parser.wrong and not _parser.stack,
      (_parser.wrong, _parser.stack[:5]))
_style = page.split("<style>")[1].split("</style>")[0] if "<style>" in page else ""
_used = {cls for found in re.findall(r'class="([^"]*)"', page) for cls in found.split()}
check("كل class في الصفحة ليه تنسيق", all("." + cls in _style for cls in _used), sorted(_used))
check("السطور المتغطية والمتخطية في الصفحة", page.count('class="hit"') >= 3
      and 'class="miss"' in page, page.count('class="hit"'))

# ---------- الفروع ----------
branchy = work / "شرط.py"
branchy.write_text("def صنف(س):\n"
                   "    if س > 0:\n"
                   "        return \"كبير\"\n"
                   "    else:\n"
                   "        return \"صغير\"\n", encoding="utf-8")
edges = coverage.branch_edges(branchy)
check("branch_edges بتلاقي الشرط بناحيتين", len(edges.get(2, ())) == 2, edges)

arc_dir = work / "arcs"
arc_dir.mkdir()
(arc_dir / "cover-9.json").write_text(json.dumps({
    "lines": {str(branchy): {"2": 1, "3": 1}},
    "arcs": {str(branchy): {"2>3": 1}},
}), encoding="utf-8")
arc_counts = coverage.merge(arc_dir)
arc_map = coverage.merge_arcs(arc_dir)
resolved = str(branchy.resolve())
check("merge لسه بيقرا السطور من الشكل الجديد", arc_counts.get(resolved, {}).get(2) == 1, arc_counts)
check("merge_arcs بتقرا الفروع", arc_map.get(resolved, {}).get((2, 3)) == 1, arc_map)

branch_rows = coverage.report(arc_counts, scope=str(work), root=work, arcs=arc_map)
branch_row = [item for item in branch_rows if item["path"].name == "شرط.py"][0]
check("الفرع اللي مااتجربش بيتقال عليه ناقص",
      bool(branch_row["partial"]) and branch_row["partial"][0][0] == 2, branch_row)
check("الفرع التاني محسوب",
      branch_row["branches"] == 2 and branch_row["branches_covered"] == 1, branch_row)
branch_text = coverage.render_text(branch_rows, root=work)
check("التقرير النصي بيقول الفرع التاني ما اتجربش", "الفرع التاني ما اتجربش" in branch_text, branch_text)
branch_page = coverage.render_html(branch_rows, arc_counts, root=work)
check("HTML بيميّز السطر الناقص", 'class="partial"' in branch_page, branch_page[:300])

# ---------- من الطرفية ----------
env = {**os.environ, "APL_HOME": str(work / "home"), "HOME": str(work / "home"),
       "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "PATH": "/usr/bin:/bin"}


def run_cli(*args):
    return subprocess.run([sys.executable, str(APL), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, cwd=str(ROOT), timeout=180)


report_file = work / "تقرير.html"
done = run_cli("تغطية", "--أمر", "python3 apl.py نسخة", "--خرج", str(report_file))
text = clean(done.stdout)
check("تغطية على أمر صغير = 0", done.returncode == 0, text + clean(done.stderr))
check("بيطلع جدول ونسبة", "الإجمالي" in text and "%" in text, text[-500:])
check("بيقيس ملفات core", ("core/" in text or "core\\" in text), text[-500:])
check("--خرج بيكتب ملف", done.returncode == 0 and report_file.is_file(), text[-300:])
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

# ---------- الفروع من الطرفية: ملف APL وملف بايثون ----------
def cli_command(*parts):
    """أمر للـ--أمر بمسارات تشتغل على ويندوز كمان: سلاش عادي وبين علامات تنصيص."""
    return " ".join('"%s"' % str(part).replace("\\", "/") for part in parts)


one_side = work / "مشروع" / "فرع.apl"
one_side.parent.mkdir(parents=True, exist_ok=True)
one_side.write_text("المتغير س = 5\n"
                    "لو س > 3:\n"
                    "    اطبع(\"كبير\")\n"
                    "والا:\n"
                    "    اطبع(\"صغير\")\n", encoding="utf-8")
done = run_cli("تغطية", "--أمر", cli_command(sys.executable, APL, "شغل", one_side),
               "--مسار", str(one_side.parent))
text = clean(done.stdout)
check("ملف APL فيه لو/والا والفرع التاني مااتنفذش = ناقص",
      done.returncode == 0 and "فرع.apl:2" in text and "الفرع التاني ما اتجربش" in text,
      text[-900:] + clean(done.stderr)[-300:])
check("الفرع اللي مااتجربش هو سطر والا", "بيروح سطر 5" in text, text[-900:])

both = work / "الاتنين" / "فرع.apl"
both.parent.mkdir(parents=True, exist_ok=True)
both.write_text("دالة صنف(س):\n"
                "    لو س > 0:\n"
                "        ارجع \"كبير\"\n"
                "    والا:\n"
                "        ارجع \"صغير\"\n"
                "\n"
                "لكل ن في [-1, 5]:\n"
                "    اطبع(صنف(ن))\n", encoding="utf-8")
done = run_cli("تغطية", "--أمر", cli_command(sys.executable, APL, "شغل", both),
               "--مسار", str(both.parent))
text = clean(done.stdout)
check("لو الناحيتين اتجربوا مفيش فرع ناقص",
      done.returncode == 0 and "فروع ما اتجربتش" not in text, text[-900:])

py_branch = work / "بايثون" / "شرط.py"
py_branch.parent.mkdir(parents=True, exist_ok=True)
py_branch.write_text("def صنف(س):\n"
                     "    if س > 0:\n"
                     "        return \"كبير\"\n"
                     "    else:\n"
                     "        return \"صغير\"\n"
                     "\n"
                     "print(صنف(5))\n", encoding="utf-8")
done = run_cli("تغطية", "--أمر", cli_command(sys.executable, py_branch),
               "--مسار", str(py_branch.parent))
text = clean(done.stdout)
check("ملف بايثون فيه شرط بناحية واحدة = ناقص",
      done.returncode == 0 and "شرط.py:2" in text and "الفرع التاني ما اتجربش" in text,
      text[-900:] + clean(done.stderr)[-300:])

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)

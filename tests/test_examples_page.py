"""صفحة الأمثلة وملفات المجتمع.

Usage:  python tests/test_examples_page.py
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

from core import examples_page  # noqa: E402

FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:700]))
    if not condition:
        FAILURES.append(name)


work = Path(tempfile.mkdtemp(prefix="apl-examples-test-"))
home = work / "home"
(home / "examples").mkdir(parents=True)

items = [{"number": "1", "name": "جمع", "file": "1-add.apl", "summary": "مثال 1 — جمع رقمين"},
         {"number": "2", "name": "loop", "file": "2-loop.apl", "summary": "مثال 2 — تكرار"},
         {"number": "3", "name": "نص", "file": "3-text.apl", "summary": "مثال 3 — نصوص <خطر>"}]
(home / "examples-index.json").write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
(home / "examples" / "1-add.apl").write_text('اطبع(1 + 2)\n', encoding="utf-8")
(home / "examples" / "2-loop.apl").write_text('لكل ع في نطاق(3):\n    اطبع ع\n', encoding="utf-8")
(home / "examples" / "3-text.apl").write_text('اطبع("أهلاً")\n', encoding="utf-8")

# ---------- وحدات صافية ----------
one = examples_page.card(items[2], 'اطبع("أهلاً")')
check("البطاقة بتهرب HTML", "&lt;خطر&gt;" in one and "<خطر>" not in one, one[:300])
check("البطاقة فيها رابط GitHub", "github.com/AmmarBasha2011/APL-Examples/blob/main/examples/3-text.apl" in one, one[:300])
check("البطاقة فيها الكود", "اطبع" in one, one[:200])
plain = examples_page.card(items[0])
check("من غير كود مفيش pre", "<pre>" not in plain, plain[:200])

page = examples_page.build(items, {"1-add.apl": "اطبع(1 + 2)"})
check("الصفحة HTML كاملة", page.startswith("<!doctype html>") and "</html>" in page, page[:100])
check("الصفحة RTL", 'dir="rtl"' in page, page[:120])
check("الصفحة فيها عدد الأمثلة", "3 مثال" in page, page[:400])
check("الصفحة فيها خانة بحث", 'type="search"' in page, page[:400])
check("الصفحة فيها كل الأمثلة", all(item["name"] in page for item in items), page[:400])

# الصفحة مش نص بس: بنشغّل سكربتها في node على DOM مبني من نفس الماركب، ونتأكد
# إن البحث بيفلتر فعلاً. مقارنة النص لوحدها مش بتثبت إن الصفحة بتشتغل.
import shutil  # noqa: E402

if shutil.which("node"):
    built_page = work / "examples.html"
    built_page.write_text(page, encoding="utf-8")
    ran = subprocess.run(["node", str(ROOT / "tests" / "pages_dom_node.js"), "examples",
                          str(built_page), "جمع"], capture_output=True, text=True,
                         encoding="utf-8", errors="replace")
    try:
        result = json.loads(ran.stdout)
    except ValueError:
        result = {}
    check("سكربت الصفحة بيشتغل في node", ran.returncode == 0 and result.get("total") == 3,
          ran.stdout + ran.stderr[-400:])
    check("البحث بيفلتر البطاقات فعلاً", result.get("visible") == ["1 جمع مثال 1 — جمع رقمين 1-add.apl"]
          and "1 من 3" in result.get("count", ""), result)
else:
    print("SKIP  node not installed")

target = work / "out" / "examples.html"
written = examples_page.write(items, target, {"2-loop.apl": "لكل"})
check("write بيكتب الملف", written == target and target.is_file(), written)
check("الملف اللي اتكتب فيه الكود", "لكل" in target.read_text(encoding="utf-8"), "")

# ---------- من الطرفية ----------
env = {**os.environ, "APL_HOME": str(home), "HOME": str(home),
       "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "PATH": "/usr/bin:/bin"}


def run_cli(*args):
    return subprocess.run([sys.executable, str(APL), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, cwd=str(work), timeout=120)


out = work / "صفحة.html"
done = run_cli("أمثلة", "--ويب", "--خرج", str(out))
text = done.stdout + done.stderr
check("الصفحة من الطرفية = 0", done.returncode == 0 and out.is_file(), text[-400:])
if out.is_file():
    html_text = out.read_text(encoding="utf-8")
    check("كل الأمثلة في الصفحة", all(item["name"] in html_text for item in items), "")
    check("الكود نزل من الكاش", "اطبع(1 + 2)" in html_text, "")

out2 = work / "قليل.html"
run_cli("أمثلة", "--ويب", "--خرج", str(out2), "--عدد", "1")
html_text = out2.read_text(encoding="utf-8") if out2.is_file() else ""
check("--عدد بيحدد كود كام مثال", "اطبع(1 + 2)" in html_text and "لكل ع" not in html_text, html_text[:200])

out3 = work / "بدون-كود.html"
run_cli("أمثلة", "--ويب", "--خرج", str(out3), "--من-غير-كود")
html_text = out3.read_text(encoding="utf-8") if out3.is_file() else ""
check("--من-غير-كود مابينزّلش كود", "<pre>" not in html_text and "1-add.apl" in html_text, html_text[:200])

done = run_cli("أمثلة", "--ويب", "--خرج")
check("--خرج من غير مسار = 2", done.returncode == 2, (done.returncode, (done.stdout + done.stderr)[:200]))

done = run_cli("أمثلة", "--ويب", "--خرج", str(out), "--خيار-غلط")
check("خيار غلط = 2", done.returncode == 2, done.returncode)

done = run_cli("أمثلة", "--ويب", "--help")
check("--help شغال", done.returncode == 0 and "--خرج" in done.stdout, done.stdout[:200])

done = run_cli("مساعدة")
check("الأمثلة على الويب في المساعدة", "examples.html" in done.stdout, done.stdout[:300])

# ---------- ملفات المجتمع ----------
templates = ROOT / ".github" / "ISSUE_TEMPLATE"
check("قالب بلاغ موجود", (templates / "bug_report.md").is_file())
check("قالب اقتراح موجود", (templates / "feature_request.md").is_file())
config = templates / "config.yml"
check("ملف config.yml موجود", config.is_file(), list(templates.glob("*")))
if config.is_file():
    body = config.read_text(encoding="utf-8")
    check("config بيربط Discussions", "discussions" in body, body[:300])
    check("config بيربط سياسة الأمان", "SECURITY.md" in body, body[:300])
    check("البلاغات الفاضية متقفلة", "blank_issues_enabled: false" in body, body[:200])
check("CONTRIBUTING بالعربي", "المساهمة" in (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")[:200])

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)

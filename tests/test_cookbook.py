"""الوصفات: القايمة، التشغيل الحقيقي، والصفحة.

Usage:  python tests/test_cookbook.py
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

from core import cookbook  # noqa: E402

FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:700]))
    if not condition:
        FAILURES.append(name)


def clean(text):
    for mark in "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f":
        text = text.replace(mark, "")
    return text


work = Path(tempfile.mkdtemp(prefix="apl-cookbook-test-"))

items = cookbook.recipes()
check("الوصفات موجودة", len(items) >= 5, len(items))
check("كل وصفة ليها id وعنوان وكود", all(r.get("id") and r.get("title") and r.get("code") for r in items))
check("الأسماء مكررة؟", len({r["id"] for r in items}) == len(items))
check("find بالاسم", (cookbook.find(items[0]["id"]) or {}).get("id") == items[0]["id"])
check("find باسم مش موجود", cookbook.find("مفيش-وصفة-كده") is None)

text = cookbook.render_text(items)
check("القايمة فيها كل الوصفات", all(r["id"] in text for r in items), text[:300])

page = cookbook.build_page(items)
check("الصفحة HTML كاملة", page.startswith("<!doctype html>") and "</html>" in page, page[:80])
check("الصفحة RTL وفيها بحث", 'dir="rtl"' in page and 'type="search"' in page, page[:200])
from html import escape as _escape
check("الصفحة فيها كل الكود", all(_escape(r["code"].splitlines()[0]) in page for r in items), page[:300])
escaped = cookbook.build_page([{"id": "خطر", "title": "<b>", "summary": "", "code": "اطبع('<b>')"}])
check("الصفحة بتهرب HTML", "&lt;b&gt;" in escaped and "<b>" not in escaped.replace("<b>ال", ""), escaped[:400])

ok, output = cookbook.run_recipe(items[1])
check("وصفة بتشتغل فعلاً", ok, output[:400])
check("الوصفة بتطبع نتيجتها", "5050" in clean(output), output[:200])
bad = {"id": "مكسورة", "title": "مكسورة", "summary": "", "code": "اطبع(مش_موجود)\n"}
ok, output = cookbook.run_recipe(bad)
check("وصفة مكسورة بتفشل", not ok, output[:200])
results = cookbook.verify(items, say=None)
check("كل الوصفات بتعدي التحقق", all(ok for _name, ok, _out in results),
      [(name, out[:200]) for name, ok, out in results if not ok])

env = {**os.environ, "APL_HOME": str(work / "home"), "HOME": str(work / "home"),
       "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "PATH": "/usr/bin:/bin"}


def run_cli(*args, timeout=120):
    return subprocess.run([sys.executable, str(APL), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, cwd=str(work), timeout=timeout)


done = run_cli("وصفات")
text = clean(done.stdout)
check("قايمة الوصفات = 0", done.returncode == 0 and items[0]["id"] in text, text[:300])

done = run_cli("وصفات", items[0]["id"])
text = clean(done.stdout)
check("كود وصفة واحدة", done.returncode == 0 and items[0]["code"].splitlines()[0] in text, text[:300])

out = work / "cookbook.html"
done = run_cli("وصفات", "--خرج", str(out))
check("--خرج بيكتب الصفحة", done.returncode == 0 and out.is_file(), clean(done.stdout)[-200:])

done = run_cli("وصفات", "مفيش-وصفة-كده")
check("وصفة مش موجودة = 2", done.returncode == 2, done.returncode)

done = run_cli("وصفات", "--خيار-غلط")
check("خيار غلط = 2", done.returncode == 2, done.returncode)

done = run_cli("وصفات", "--help")
check("--help شغال", done.returncode == 0 and "--تحقق" in clean(done.stdout), done.stdout[:200])

done = run_cli("مساعدة")
check("الوصفات في المساعدة", "عمار وصفات" in clean(done.stdout), clean(done.stdout)[:300])

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)

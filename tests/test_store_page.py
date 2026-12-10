"""`عمار متجر --ويب`: صفحة المتجر كملف HTML واحد، بحث وتقييم من غير نت.

Usage:  python tests/test_store_page.py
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

from core.store_page import build, load_stars, stars_path  # noqa: E402

work = Path(tempfile.mkdtemp(prefix="apl-store-"))
# الكاش بيتقرا من APL_HOME بتاع العملية نفسها، فلازم يبقى مؤقت عشان الاختبار
# مايشوفش كاش من تشغيلة قديمة.
os.environ["APL_HOME"] = str(work / "home")
env = {**os.environ, "APL_HOME": str(work / "home"), "HOME": str(work / "home"),
       "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "PATH": "/usr/bin:/bin"}
FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:700]))
    if not condition:
        FAILURES.append(name)


ITEMS = [
    {'name': 'requests', 'repo': 'AmmarBasha2011/apl-requests', 'title': 'مكتبة requests', 'requires': 'requests'},
    {'name': 'pygments', 'repo': 'AmmarBasha2011/apl-pygments', 'title': 'مكتبة pygments للتلوين'},
]

page = build(ITEMS)
check("كل مكتبة ليها كارت", page.count('<article class="card"') == 2, page.count('<article'))
check("العنوان بالعربي والاتجاه RTL", 'dir="rtl"' in page and 'متجر مكتبات APL' in page, page[:200])
check("خانة بحث", 'id="q"' in page and 'placeholder="ابحث' in page, page[:400])
check("ترتيب بالاسم والنجوم", 'id="sort"' in page and 'value="stars"' in page, page[:400])
check("أمر التحميل العربي جاهز", 'عمار مكتبة تحميل requests' in page, page[:800])
check("رابط الريبو", 'https://github.com/AmmarBasha2011/apl-requests' in page, page[:800])
check("الاعتماديات معروضة", 'requests' in page and 'بايثون بس' in page, page[:800])
check("مفيش نجوم مزيّفة", 'class="stars"' not in page, page[:800])

# الصفحة مش نص بس: بنشغّل سكربتها في node على DOM مبني من نفس الماركب.
import shutil  # noqa: E402

if shutil.which("node"):
    node_page = work / "store.html"
    node_page.write_text(page, encoding="utf-8")
    harness = ["node", str(ROOT / "tests" / "pages_dom_node.js"), "store", str(node_page)]

    def run_page(*args):
        ran = subprocess.run(harness + list(args), capture_output=True, text=True,
                             encoding="utf-8", errors="replace")
        try:
            return ran.returncode, json.loads(ran.stdout)
        except ValueError:
            return ran.returncode, {"raw": ran.stdout + ran.stderr[-400:]}

    code, plain = run_page()
    check("سكربت المتجر بيشتغل في node", code == 0 and plain.get("total") == 2, plain)
    check("الترتيب الافتراضي بالاسم", plain.get("order") == ["pygments مكتبة pygments للتلوين",
                                                             "requests مكتبة requests"], plain)

    code, found = run_page("pyg")
    check("البحث بيفلتر البطاقات فعلاً", code == 0 and
          found.get("visible") == ["pygments مكتبة pygments للتلوين"], found)

    code, sorted_by_stars = run_page("", "stars")
    check("الترتيب بالنجوم بيعيد الترتيب فعلاً", code == 0 and
          sorted_by_stars.get("order", [None])[0] == "requests مكتبة requests", sorted_by_stars)
else:
    print("SKIP  node not installed")

rated = build(ITEMS, installed=['requests'], stars={'AmmarBasha2011/apl-requests': 7})
check("النجوم بتتعرض لما تكون موجودة", '★ 7' in rated, rated[:800])
check("المكتبة المثبتة عليها علامة", 'مثبتة' in rated, rated[:800])
check("العدد بيتحسب صح", '2 مكتبة، 1 منها بتقييم' in rated, rated[:400])

tricky = build([{'name': '<script>alert(1)</script>', 'repo': 'x/y', 'title': 'ت&ج'}])
check("المحتوى بيهرب HTML", '<script>alert(1)</script>' not in tricky and '&lt;script&gt;' in tricky, tricky[:600])

check("مفيش كاش نجوم في الأول", load_stars() == {}, load_stars())
stars_path().parent.mkdir(parents=True, exist_ok=True)
stars_path().write_text(json.dumps({'a/b': 3}), encoding="utf-8")
check("كاش النجوم بيتقرا", load_stars() == {'a/b': 3}, load_stars())


def run_cli(*args):
    return subprocess.run([sys.executable, str(APL), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, cwd=str(work), timeout=180)


out = work / "متجر" / "store.html"
done = run_cli("متجر", "--ويب", "--خرج", str(out))
check("الأمر بيعمل الصفحة", done.returncode == 0 and out.is_file(), done.stdout + done.stderr[-400:])
text = out.read_text(encoding="utf-8") if out.is_file() else ""
check("الصفحة فيها كل المكتبات", text.count('<article class="card"') >= 1000, text.count('<article'))
check("الصفحة بتوري العدد", "مكتبة" in done.stdout, done.stdout)

done = run_cli("مساعدة")
check("الأمر في المساعدة", "عمار متجر" in done.stdout, done.stdout[-800:])

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)

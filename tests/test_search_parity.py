"""The search page and `بحث-كلمة` rank the same (word re-rank in both), and
"قاعدة بيانات" puts sqlite3 first.

Usage:  python tests/test_search_parity.py
Live part (real index, 4,076 libraries): APL_TEST_INDEX=/path/to/index python tests/test_search_parity.py
"""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools")); sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"): _s.reconfigure(encoding="utf-8", errors="replace")
import build_word_index as ix, build_search_page as sp
from core import wordsearch as ws
F = []
def check(n, ok, d=""):
    print(("PASS  " if ok else "FAIL  ") + n + ("" if ok else "\n" + str(d)[:600]))
    if not ok: F.append(n)
def page_top(site, queries):
    r = subprocess.run(["node", str(ROOT / "tests" / "search_page_node.js"), str(site), *queries], capture_output=True, text=True, encoding="utf-8")
    return [json.loads(l)["top"] for l in r.stdout.splitlines() if l.startswith("{")], r.stderr
def cli_top(index, cache, q, n=5):
    return [l["n"] for _s, l, _w in ws.search(index, q, n, cache)]

if not shutil.which("node"):
    print("SKIP  node not installed"); sys.exit(0)
# small fixture: a big database-ish library with one matching word must not beat the
# library whose single word covers both typed tokens
base = Path(tempfile.mkdtemp()); words = base / "index" / "words"; words.mkdir(parents=True)
data = {"sqlite3": ["قاعدة_بيانات_افتح", "نفذ"], "bigdb": [f"جدول_{i}" for i in range(300)] + ["بيانات_ارسل", "قاعدة_اغلق"],
        "other": ["بيانات_احفظ"]}
for n, w in data.items(): (words / f"{n}.txt").write_text("\n".join(w), encoding="utf-8")
cat = [{"name": n, "repo": f"o/apl-{n}", "title": f"مكتبة {n} للغة APL"} for n in data]
libs, index, bad, no_words = ix.build(cat, words, offline=True); ix.write(base / "index", libs, index, bad, no_words)
site = base / "site"; sp.build(base / "index", site)
idx = ws.Index(base / "index")
qs = ["قاعدة بيانات", "بيانات", "افتح قاعدة"]
page, err = page_top(site, qs)
for q, p in zip(qs, page):
    check(f"page and CLI agree on «{q}» (fixture)", p[:3] == cli_top(idx, words, q, 3), (p, cli_top(idx, words, q, 3), err))
live = os.environ.get("APL_TEST_INDEX")
if live:
    idx = ws.Index(live); cache = Path(live) / "words"
    check("«قاعدة بيانات» puts sqlite3 first (CLI, real index)", cli_top(idx, cache, "قاعدة بيانات", 1) == ["sqlite3"], cli_top(idx, cache, "قاعدة بيانات"))
    site2 = Path(tempfile.mkdtemp()) / "site"; sp.build(live, site2)
    qs = ["قاعدة بيانات", "اقرأ ملف اكسل", "تشفير", "ضغط ملف"]
    page, err = page_top(site2, qs)
    check("«قاعدة بيانات» puts sqlite3 first (page, real index)", page and page[0][:1] == ["sqlite3"], page)
    for q, p in zip(qs, page):
        check(f"page and CLI agree on «{q}» (real index)", p == cli_top(idx, cache, q, 5), (p, cli_top(idx, cache, q, 5)))
    shutil.rmtree(site2.parent, ignore_errors=True)
else:
    print("SKIP  live checks (set APL_TEST_INDEX)")
print()
if F: print(f"{len(F)} فشل: " + ", ".join(F)); sys.exit(1)
print("كل فحوص التطابق نجحت")

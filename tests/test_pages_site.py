"""The one-shot Pages build: search/, lib/ and health/ come out of a catalog and a word cache.

Usage:  python tests/test_pages_site.py
"""
import json, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools")); sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"): _s.reconfigure(encoding="utf-8", errors="replace")
import build_pages_site as bp
F = []
def check(n, ok, d=""):
    print(("PASS  " if ok else "FAIL  ") + n + ("" if ok else "  " + str(d)[:300]))
    if not ok: F.append(n)
base = Path(tempfile.mkdtemp()); cache = base / "w"; cache.mkdir()
data = {"readxl": ["قراءة_اكسل", "كتابة_اكسل"], "zipper": ["ضغط_ملف"]}
for n, w in data.items(): (cache / f"{n}.txt").write_text("\n".join(w), encoding="utf-8")
cat = [{"name": n, "repo": f"o/apl-{n}", "title": f"مكتبة {n} للغة APL"} for n in data]
(base / "cat.json").write_text(json.dumps(cat, ensure_ascii=False), encoding="utf-8")
out = base / "site"
r = bp.build(out, base / "cat.json", cache=cache, offline=True, say=lambda *_: None)
check("two libraries and two library pages", r["libs"] == 2 and r["pages"] == 2, r)
check("search page and its index and words are there", (out / "search" / "index.html").is_file() and (out / "search" / "index" / "meta.json").is_file() and (out / "search" / "index" / "words" / "readxl.txt").is_file())
check("library pages and index", (out / "lib" / "readxl.html").is_file() and (out / "lib" / "index.html").is_file())
h = (out / "health" / "index.html").read_text(encoding="utf-8")
check("health page lists the libraries and says no history yet", "readxl" in h and "لسه مفيش سجل" in h, h[:400])
check("health page links to the other two", "../search/" in h and "../lib/" in h)
check("health page links to the word pages", "../word/" in h, h[:400])
w = out / "word"
check("one page per language word plus the index",
      (w / "index.html").is_file() and len(list(w.glob("*.html"))) == r["words"] + 1, r)
check("the catalogue is bigger than a hundred words", r["words"] > 100, r["words"])
page = (w / "اطبع.html")
check("a word page carries the word and the Python it becomes",
      page.is_file() and "اطبع" in page.read_text(encoding="utf-8") and "print" in page.read_text(encoding="utf-8"),
      page if page.is_file() else "missing")
print()
if F: print(f"{len(F)} فشل"); sys.exit(1)
print("كل فحوص بناء الصفحات نجحت")

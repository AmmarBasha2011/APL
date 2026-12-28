"""Search page and per-library pages (features 1 and 4).

Usage:  python tests/test_pages.py
"""
import json, shutil, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools")); sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"): _s.reconfigure(encoding="utf-8", errors="replace")
import build_word_index as ix, build_search_page as sp, build_library_pages as lp
F = []
def check(n, ok, d=""):
    print(("PASS  " if ok else "FAIL  ") + n + ("" if ok else "\n" + str(d)[:500]))
    if not ok: F.append(n)
base = Path(tempfile.mkdtemp()); words = base / "index" / "words"; words.mkdir(parents=True)
data = {"readxl": ["قراءة_اكسل", "كتابة_اكسل"], "zipper": ["ضغط_ملف"], "thin&x": []}
for n, w in data.items(): (words / f"{n}.txt").write_text("\n".join(w), encoding="utf-8")
cat = [{"name": "readxl", "repo": "o/apl-readxl", "title": "مكتبة readxl: قراءة إكسل"},
       {"name": "zipper", "repo": "o/apl-zipper", "title": "مكتبة zipper: ضغط"},
       {"name": "thin&x", "repo": "o/apl-thin", "title": "x"}]
libs, index, bad, no_words = ix.build(cat, words, offline=True); ix.write(base / "index", libs, index, bad, no_words)
site = base / "site"
sp.build(base / "index", site)
check("search page and index files are written", (site / "index.html").is_file() and (site / "index" / "meta.json").is_file())
page = (site / "index.html").read_text(encoding="utf-8")
check("synonym and domain tables are generated from Python, not copied", "قراءة" in page and "openpyxl" in page and "__SYN__" not in page)
if shutil.which("node"):
    r = subprocess.run(["node", str(ROOT / "tests" / "search_page_node.js"), str(site), "اقرأ اكسل", "ظظظظ"], capture_output=True, text=True, encoding="utf-8")
    out = [json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")]
    check("the page script runs in node and finds the library", r.returncode == 0 and out and out[0]["top"][:1] == ["readxl"], r.stdout + r.stderr)
    check("the page script returns nothing for nonsense", out and out[1]["top"] == [], out)
else:
    print("SKIP  node not installed")
pages = base / "lib"
n = lp.build(cat, words, pages, {"readxl": {"smoke": "not tested", "last_ok": None}, "zipper": {"smoke": "ok", "last_ok": "2026-12-01"}})
check("one page per library plus an index", n == 3 and (pages / "readxl.html").is_file() and (pages / "index.html").is_file())
p1 = (pages / "readxl.html").read_text(encoding="utf-8")
check("page has install command, count, repo link and words", "عمار ثبت readxl" in p1 and "<b>2</b>" in p1 and "github.com/o/apl-readxl" in p1 and "قراءة_اكسل" in p1, p1[:600])
check("no smoke history is explained, not shown as a failure", "لسه مفيش سجل" in p1)
check("a passing smoke shows its date", "2026-12-01" in (pages / "zipper.html").read_text(encoding="utf-8"))
p3 = (pages / "thin&x.html").read_text(encoding="utf-8")
check("names are HTML-escaped and an empty library is said so", "thin&x" not in p3.replace("thin&lt;&amp;&gt;", "") and "مفيش كلمات" in p3, p3[:400])
print()
if F: print(f"{len(F)} فشل: " + ", ".join(F)); sys.exit(1)
print("كل فحوص الصفحات نجحت")

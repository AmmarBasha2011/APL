"""Library examples (feature 7): each hand-written example runs and prints what the file says,
and the library page shows it. Needs the network (installs from GitHub).

Usage:  python tests/test_library_examples.py
"""
import sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools")); sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"): _s.reconfigure(encoding="utf-8", errors="replace")
import check_library_examples as ce, build_library_pages as lp
F = []
def check(n, ok, d=""):
    print(("PASS  " if ok else "FAIL  ") + n + ("" if ok else "  " + str(d)[:300]))
    if not ok: F.append(n)
ex = ce.load()
check("at least 10 examples", len(ex) >= 10, len(ex))
for lib, (ok, out, rc) in ce.run_all().items():
    check(f"{lib}: example runs and prints the expected output", ok, out)
page = lp.library_page({"name": "math", "repo": "o/apl-math", "title": "t"}, ["جذر"])
check("page shows the example and its output", "جذر(16)" in page and "1024" in page and "مثال شغّال" in page, page[:300])
check("a library without an example has no example block", "مثال شغّال" not in lp.library_page({"name": "zzz", "repo": "o/z", "title": "t"}, []))
print()
if F: print(f"{len(F)} فشل"); sys.exit(1)
print("كل فحوص الأمثلة نجحت")

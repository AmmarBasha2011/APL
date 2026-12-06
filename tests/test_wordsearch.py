"""core/wordsearch.py: query expansion, ranking and the command.

The first part is offline with a tiny index. The second part runs real queries
when APL_TEST_INDEX points at an index built by tools/build_word_index.py (with
a words/ cache); otherwise it is skipped and says so.

Usage:  python tests/test_wordsearch.py
"""
import json, os, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools")); sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"): _s.reconfigure(encoding="utf-8", errors="replace")
import build_word_index as ix
from core import wordsearch as ws
from core.arabic import normalize
F = []
def check(n, ok, d=""):
    print(("PASS  " if ok else "FAIL  ") + n + ("" if ok else "\n" + str(d)[:500]))
    if not ok: F.append(n)

v = ws.variants("الملفات")
check("the definite article and synonyms expand", normalize("ملف") in v or normalize("ملفات") in v, v)
check("read synonyms are shared", normalize("قراءة") in ws.variants("اقرأ"), ws.variants("اقرأ"))
check("an unknown word expands only to itself", ws.variants("زززز") == {"زززز"})
check("tokens drop punctuation", ws.tokens_of("اقرأ، ملف! x") == ["اقرأ", "ملف", "x"])

cache = Path(tempfile.mkdtemp()); (cache / "words").mkdir()
for name, words in {"readxl": ["قراءة_اكسل", "كتابة_اكسل"], "bigtool": ["قراءة_ملف", "كتابة_ملف", "اكسل_شيء"] + [f"حاجة_{i}" for i in range(3000)],
                    "zipper": ["ضغط_ملف"]}.items():
    (cache / "words" / f"{name}.txt").write_text("\n".join(words), encoding="utf-8")
cat = [{"name": n, "repo": f"o/apl-{n}", "title": t} for n, t in
       (("readxl", "مكتبة readxl: قراءة إكسل"), ("bigtool", "مكتبة bigtool للغة APL"), ("zipper", "مكتبة zipper: ضغط"))]
libs, index, bad = ix.build(cat, cache / "words", offline=True)
ix.write(cache, libs, index, bad)
idx = ws.Index(cache)
r = ws.search(idx, "اقرأ ملف اكسل", 3, cache / "words")
check("the small library that fits the sentence ranks first", r and r[0][1]["n"] == "readxl", r)
check("a query with nothing matching gives nothing", ws.search(idx, "ظظظظ", 3) == [])
check("best_words returns words that cover the tokens",
      ws.best_words(["قراءة_اكسل", "ضغط_ملف"], ["اقرأ", "اكسل"], 1) == ["قراءة_اكسل"])
check("every library named in DOMAIN looks like a plain name", all(n.replace("_", "").isalnum() for names in ws.DOMAIN.values() for n in names))

env = dict(os.environ, APL_INDEX=str(cache), PYTHONIOENCODING="utf-8")
run = subprocess.run([sys.executable, str(ROOT / "apl.py"), "بحث-كلمة", "اقرأ", "اكسل", "--بدون-نت"], capture_output=True, text=True, encoding="utf-8", env=env)
check("the command prints the library and a word", run.returncode == 0 and "readxl" in run.stdout and "قراءة_اكسل" in run.stdout, run.stdout + run.stderr)
env["APL_INDEX"] = str(Path(tempfile.mkdtemp()))
run = subprocess.run([sys.executable, str(ROOT / "apl.py"), "بحث-كلمة", "اقرأ"], capture_output=True, text=True, encoding="utf-8", env=env)
check("a missing index says how to build it", run.returncode == 1 and "build_word_index" in run.stdout, run.stdout + run.stderr)

live = os.environ.get("APL_TEST_INDEX")
if live and (Path(live) / "meta.json").is_file():
    big = ws.Index(live)
    def top(q, k): return [x[1]["n"] for x in ws.search(big, q, k, Path(live) / "words")]
    check("live: excel query finds an excel library in the top 3", {"openpyxl", "xlrd", "xlsxwriter", "xlwt"} & set(top("اقرأ ملف اكسل", 3)), top("اقرأ ملف اكسل", 3))
    check("live: http query puts requests in the top 2", "requests" in top("ارسل طلب http", 2), top("ارسل طلب http", 2))
    check("live: zip query finds a zip library in the top 4", {"zipfile36", "zipp", "archive"} & set(top("ضغط ملف", 4)), top("ضغط ملف", 4))
else:
    print("SKIP  live queries (set APL_TEST_INDEX to an index with a words/ cache)")
print()
if F: print(f"{len(F)} فشل: " + ", ".join(F)); sys.exit(1)
print("كل فحوص بحث الكلمات نجحت")

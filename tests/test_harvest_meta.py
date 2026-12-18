"""The catalog harvest reads real data and never guesses.

Usage:  python tests/test_harvest_meta.py

No network here: the checks cover the parts that decide what a library's row
says, using the shapes the real repos have.
"""
import json
import sys
from pathlib import Path

# Windows consoles default to a legacy code page, and every check name here is
# Arabic: without this the reporter crashes before it can report.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import harvest_library_meta as harvest  # noqa: E402
from harvest_library_meta import (  # noqa: E402
    CATEGORIES, UNCATEGORISED, category_from, count_plain_words, count_words,
    has_ci, has_tests, repo_for)

failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:300]))
    failures += 0 if ok else 1


# --- categories -------------------------------------------------------------
check("twelve categories, no duplicates",
      len(CATEGORIES) == 12 and len({name for name, _ in CATEGORIES}) == 12,
      [name for name, _ in CATEGORIES])
check("a data-science classifier lands in علم البيانات",
      category_from(["Programming Language :: Python :: 3",
                     "Topic :: Scientific/Engineering :: Artificial Intelligence"])
      == "علم البيانات")
check("a web classifier lands in ويب",
      category_from(["Framework :: Flask", "Topic :: Internet :: WWW/HTTP"]) == "ويب")
check("a database classifier lands in قواعد بيانات",
      category_from(["Topic :: Database", "Database :: Engines/Servers"]) == "قواعد بيانات")
check("nothing recognisable is غير مصنّف",
      category_from(["License :: OSI Approved :: MIT License"]) == UNCATEGORISED)
check("no classifiers and no keywords is غير مصنّف", category_from([]) == UNCATEGORISED)
check("keywords stand in when PyPI has no classifiers",
      category_from([], keywords=["plotting", "charts"]) == "رسومات")
check("the title is the last resort",
      category_from([], [], "numpy for data analysis") == "تحليل بيانات")

# --- word counting ----------------------------------------------------------
SOURCE = '''
from .base import *

TABLE_FUNCS = {"اطبع": "print", "اقرأ": "read", "س": "x"}
_FUNCS = {"abc": "abc"}
CONSTANTS = {"صحيح": True, "خطأ": False}
METHODS = {"إم_دي_أنالسيس_اناليسيس_مسد_ينستين": "msd"}
PROPS = {"طول": "len"}
_NOT_A_TABLE = {"مش": "not counted"}
not_a_dict = 3
'''
check("counts the words the tables define", count_words(SOURCE) == 7, count_words(SOURCE))
check("counts only the plain Arabic ones separately",
      count_plain_words(SOURCE) == 6, count_plain_words(SOURCE))
check("a file that will not parse counts as zero", count_words("def broken(:") == 0)

# --- tests and CI detection -------------------------------------------------
check("a tests directory means tests", has_tests(["tests", "README.md"]))
check("a test file at the root means tests", has_tests(["test_apl.py", "README.md"]))
check("no tests directory and no test file means no tests",
      not has_tests(["README.md", "LICENSE", "bigquery_funcs.py"]))
check("a .github directory means CI", has_ci([".github", "README.md"]))
check("no workflow file means no CI", not has_ci(["README.md", "tests"]))
check("the real bigquery root has no tests", not has_tests(["LICENSE", "README.md",
                                                           "apl-library.json", "bigquery_funcs.py"]))
check("the real numpy root has CI", has_ci([".github", "LICENSE", "README.md", "__pycache__",
                                            "apl-library.json", "numpy_funcs.py"]))

# --- the repo comes from the row, not from the name --------------------------
# صفين زي اللي في الكتالوج: اسم الموديول مش زي آخر الريبو. الصف الأول بحروف
# كبيرة، والتاني زي ما هو مكتوب. اشتقاق الريبو من الاسم بيروح لمكان تاني،
# والصف بيسقط من غير ما حد ياخد باله.
PYBAMBOO = {"name": "PyBambooHR", "repo": "AmmarBasha2011/apl-pybamboohr-py",
            "title": "BambooHR بالعربي"}
MYPYLLANT = {"name": "myPyllant", "repo": "AmmarBasha2011/apl-pyllant",
             "title": "Pyllant بالعربي"}

check("a row keeps its own repo when the module name has capitals",
      repo_for(PYBAMBOO) == "AmmarBasha2011/apl-pybamboohr-py", repo_for(PYBAMBOO))
check("a row keeps its own repo when the module name is written as is",
      repo_for(MYPYLLANT) == "AmmarBasha2011/apl-pyllant", repo_for(MYPYLLANT))
check("a row with no repo falls back to the name it is derived from",
      repo_for({"name": "csv"}) == "AmmarBasha2011/apl-csv", repo_for({"name": "csv"}))

# والقراءة نفسها: كل ملف بيطلبه الـharvest لازم يكون في ريبو الصف.
urls = []
real_raw = harvest.raw_text
harvest.raw_text = lambda url, *a, **k: urls.append(url) or None
try:
    for row in (PYBAMBOO, MYPYLLANT):
        del urls[:]
        harvest.harvest_one(row, {}, harvest.Limiter(1000), {}, {})
        wrong = [url for url in urls
                 if "/" + row["repo"] + "/" not in url]
        check(f"the harvest of {row['name']} reads its own repo",
              urls and not wrong, wrong[:3])
finally:
    harvest.raw_text = real_raw

# والـGraphQL كمان: نفس الريبو، مش المشتق من الاسم.
queries = []
real_request = harvest.urllib.request.Request
real_open = harvest.urllib.request.urlopen
harvest.urllib.request.Request = lambda url, data=None, headers=None: (
    queries.append(json.loads(data.decode("utf-8"))["query"]) or
    real_request(url, data=data, headers=headers))


class _Reply:
    def __init__(self, body):
        self._body = body

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False


harvest.urllib.request.urlopen = lambda request, timeout=60: _Reply(b'{"data": {}}')
try:
    harvest.graphql_page("t", [PYBAMBOO, MYPYLLANT], harvest.Limiter(1000))
finally:
    harvest.urllib.request.Request = real_request
    harvest.urllib.request.urlopen = real_open
query = queries[0] if queries else ""
check("the repository query names the row's repo",
      'name:"apl-pybamboohr-py"' in query and 'name:"apl-pyllant"' in query, query[:300])

# --- the harvest file, when it is there -------------------------------------
meta = ROOT / "data" / "library_meta.json"
if meta.is_file():
    data = json.loads(meta.read_text(encoding="utf-8"))
    catalog = json.loads((ROOT / "data" / "libraries.json").read_text(encoding="utf-8"))
    names = {entry["name"] for entry in catalog}
    check("every harvested row is a catalog entry", set(data) <= names,
          list(set(data) - names)[:5])
    bad_category = [name for name, row in data.items()
                    if row.get("category") not in {c for c, _ in CATEGORIES} | {UNCATEGORISED}]
    check("every category is one of the twelve", not bad_category, bad_category[:5])
    no_license = [name for name, row in data.items() if not row.get("license")]
    check("every row carries a licence", not no_license, no_license[:5])
    missing_words = [name for name, row in data.items() if row.get("words") is None]
    check("every row carries a word count", not missing_words, missing_words[:5])
    # الصفوف اللي جت من غير توكن بتقرا الملفات العامة بس، فمفيش عندها آخر دفع
    # ولا نجوم. دي بتقول عن نفسها `source: raw` بدل ما تبدو صفوف ناقصة.
    bad_dates = [name for name, row in data.items()
                 if row.get("source") != "raw"
                 and not (row.get("pushed_at") or "").startswith("20")]
    check("every row read through GitHub carries a last update date",
          not bad_dates, bad_dates[:5])
    raw_rows = [name for name, row in data.items() if row.get("source") == "raw"]
    silent = [name for name in raw_rows if data[name].get("pushed_at")]
    check("rows read without a token say so", not silent, silent[:5])
else:
    print("SKIP  data/library_meta.json is not there yet")

print()
print("all checks passed" if failures == 0 else f"{failures} check(s) failed")
sys.exit(1 if failures else 0)

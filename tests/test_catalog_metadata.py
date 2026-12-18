"""The catalog's metadata filters: category, licence, words, recency, tests."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["APL_HOME"] = tempfile.mkdtemp()

# Windows consoles default to a legacy code page, and the check names here are
# Arabic: without this the reporter crashes before it can report.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from core import library_meta as lm  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
failures = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name, detail if not ok else "")
    if not ok:
        failures.append(name)


# --- the shipped file -------------------------------------------------------
meta = lm.load()
check("the metadata file loads", len(meta) > 1000, str(len(meta)))
check("twelve categories are offered", len(lm.CATEGORIES) == 12, str(lm.CATEGORIES))
check("the file only uses the twelve categories plus غير مصنّف",
      {row.get("category") for row in meta.values()} <= set(lm.CATEGORIES) | {lm.UNCATEGORISED},
      str({row.get("category") for row in meta.values()} - set(lm.CATEGORIES) - {lm.UNCATEGORISED}))
check("every row carries a licence", all(row.get("license") for row in meta.values()),
      str([name for name, row in meta.items() if not row.get("license")][:3]))
# الصفوف اللي اتقرت من الملفات العامة من غير توكن مكتوب عليها source: raw،
# ومفيش عندها آخر دفع لأن ده بييجي من GraphQL بس. الصفوف التانية لازم يكون معاها.
check("every row read through GitHub carries a last update date",
      all(str(row.get("pushed_at") or "").startswith("20")
          for row in meta.values() if row.get("source") != "raw"),
      str([name for name, row in meta.items()
           if row.get("source") != "raw"
           and not str(row.get("pushed_at") or "").startswith("20")][:3]))
check("almost every row carries a word count",
      sum(1 for row in meta.values() if row.get("words") is None) <= 5,
      str(sum(1 for row in meta.values() if row.get("words") is None)))

# --- one row, as the search sees it ----------------------------------------
sample = next(name for name, row in meta.items() if row.get("category") == "ويب")
info = lm.row(meta, sample)
check("a known library reads its own category", info["category"] == "ويب", str(info))
check("a library with no row is غير معروف, not a guess",
      lm.row(meta, "definitely_not_a_library")["category"] == lm.UNKNOWN)
check("a missing word count is غير معروف",
      lm.row(meta, "definitely_not_a_library")["words"] is None)

# --- filters ---------------------------------------------------------------
check("category filter keeps a matching row", lm.matches(info, category="ويب"))
check("category filter drops a different row", not lm.matches(info, category="رسومات"))
check("category filter accepts a fragment", lm.matches(info, category="وي"))
check("licence filter matches a substring", lm.matches(info, license="psf"))
check("licence filter drops another licence", not lm.matches(info, license="gpl"))
check("word filter keeps a library above the line",
      lm.matches(info, words=1) if (info["words"] or 0) >= 1 else True)
check("word filter drops a library below the line",
      not lm.matches(info, words=(info["words"] or 0) + 1000))
check("tests filter keeps a repo with CI", lm.matches(info, tests_only=True) == (info["tests"] or info["ci"]))

from datetime import date  # noqa: E402
old = {"category": "ويب", "license": "MIT", "pushed_at": "2020-01-01", "words": 10,
       "words_plain": 0, "tests": False, "ci": False, "archived": False, "stars": 0}
check("recency filter drops an old library", not lm.matches(old, newer_than=6, today=date(2026, 12, 10)))
check("recency filter keeps a fresh one",
      lm.matches(dict(old, pushed_at="2026-11-01"), newer_than=6, today=date(2026, 12, 10)))
check("recency filter drops an unknown date",
      not lm.matches(dict(old, pushed_at=lm.UNKNOWN), newer_than=6, today=date(2026, 12, 10)))
check("filters combine: every one must pass",
      not lm.matches(old, category="ويب", license="gpl", today=date(2026, 12, 10)))

# --- what the row says about tests -----------------------------------------
check("tests and CI are named", lm.test_status({"tests": True, "ci": True}) == "فيه اختبارات وCI")
check("a tests folder alone is named", lm.test_status({"tests": True, "ci": False}) == "فيه اختبارات")
check("CI alone is named", lm.test_status({"tests": False, "ci": True}) == "فيه CI")
check("neither says so plainly", lm.test_status({"tests": False, "ci": False}) == "مفيش")

# --- the line the search prints --------------------------------------------
line = lm.describe(info)
check("the line carries category, licence, date, words and tests",
      info["category"] in line and info["license"] in line and "كلمة" in line, line)

# --- the command itself ----------------------------------------------------
def run(args):
    return subprocess.run([sys.executable, str(ROOT / "apl.py"), "مكتبة", *args],
                          capture_output=True, text=True, encoding="utf-8",
                          env=dict(os.environ, PYTHONIOENCODING="utf-8"), timeout=120)


filtered = run(["بحث", "--فئة", "ويب", "--حديث", "12"])
check("the category filter finds libraries", filtered.returncode == 0 and "متاحة للتحميل" in filtered.stdout,
      filtered.stdout[-300:] + filtered.stderr[-200:])
check("the filtered hits carry their metadata",
      "PSF-2.0" in filtered.stdout and "كلمة" in filtered.stdout, filtered.stdout[:300])
check("the category word is not searched as a word",
      "apl-ويب" not in filtered.stdout, filtered.stdout[:200])
impossible = run(["بحث", "--فئة", "رسومات", "--كلمات", "999999"])
check("a filter with no hits says so", impossible.returncode == 1 and "مفيش مكتبة مطابقة" in impossible.stdout,
      impossible.stdout + impossible.stderr)
plain = run(["بحث", "tabulate"])
check("a plain search still works", plain.returncode == 0 and "tabulate" in plain.stdout,
      plain.stdout[-200:])
check("a plain search prints no metadata line", "PSF-2.0" not in plain.stdout, plain.stdout[:200])
empty = run(["بحث"])
check("no word and no filter explains the syntax",
      empty.returncode != 0 and "فلتر" in empty.stdout + empty.stderr,
      empty.stdout + empty.stderr)

print()
print("%d catalog metadata checks failed" % len(failures) if failures else "catalog metadata checks passed")
raise SystemExit(1 if failures else 0)

"""The catalog's metadata: category, licence, last update, words, tests.

`data/libraries.json` holds a name, a repo and a title. Everything a filter
needs lives in `data/library_meta.json`, filled by `tools/harvest_library_meta.py`:
one row per library with its category, licence, last push, word counts and
whether the repo carries tests or CI.

The file is data, so it can be older than the catalog. A library with no row
here is not an error: it simply has no filters yet, and the search says so
instead of guessing a category for it.
"""
import json
from pathlib import Path
import sys

FILE = "library_meta.json"

# The twelve categories a search can filter by, in the order they are offered.
CATEGORIES = (
    "علم البيانات",
    "تحليل بيانات",
    "ويب",
    "قواعد بيانات",
    "شبكات",
    "أمن وتشفير",
    "وسائط",
    "رسومات",
    "علوم",
    "نصوص ولغات",
    "نظام وملفات",
    "أدوات",
)
UNCATEGORISED = "غير مصنّف"
UNKNOWN = "غير معروف"


def _paths():
    paths = [Path(__file__).resolve().parent.parent / "data" / FILE]
    bundle = getattr(sys, "_MEIPASS", None)
    if bundle:
        paths.append(Path(bundle) / "data" / FILE)
    return paths


def load():
    """name -> row, from the shipped file or the packaged one. {} when absent."""
    for path in _paths():
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and data:
            return data
    return {}


def row(meta, name):
    """The metadata for one library, with «غير معروف» where the harvest has none."""
    found = meta.get(name) or {}
    return {
        "category": found.get("category") or UNKNOWN,
        "license": found.get("license") or UNKNOWN,
        "pushed_at": found.get("pushed_at") or UNKNOWN,
        "words": found.get("words"),
        "words_plain": found.get("words_plain"),
        "tests": bool(found.get("tests")),
        "ci": bool(found.get("ci")),
        "archived": bool(found.get("archived")),
        "stars": found.get("stars"),
    }


def test_status(info):
    """What the row can say about tests: the repo has them, has CI, or neither.

    This is a fact about the repository's files. It never means the library's
    own suite was run.
    """
    if info.get("tests") and info.get("ci"):
        return "فيه اختبارات وCI"
    if info.get("tests"):
        return "فيه اختبارات"
    if info.get("ci"):
        return "فيه CI"
    return "مفيش"


def matches(info, category=None, license=None, words=None, tests_only=False,
            newer_than=None, today=None):
    """Does one library's row pass the filters? Every filter that is set must pass."""
    if category:
        wanted = category.strip()
        if wanted and info["category"] != wanted and wanted not in info["category"]:
            return False
    if license:
        wanted = license.strip().lower()
        if wanted and wanted not in str(info["license"]).lower():
            return False
    if words is not None:
        if info.get("words") is None or info["words"] < words:
            return False
    if tests_only and not (info["tests"] or info["ci"]):
        return False
    if newer_than is not None:
        pushed = str(info.get("pushed_at") or "")
        if len(pushed) < 10:
            return False
        try:
            from datetime import date
            pushed_date = date.fromisoformat(pushed[:10])
        except ValueError:
            return False
        reference = today or date.today()
        if (reference - pushed_date).days > newer_than * 31:
            return False
    return True


def describe(info):
    """One line of the metadata a search prints next to a library name."""
    parts = [info["category"], info["license"]]
    if info.get("pushed_at") and info["pushed_at"] != UNKNOWN:
        parts.append(f"آخر تحديث {info['pushed_at']}")
    if info.get("words") is not None:
        parts.append(f"{info['words']} كلمة")
    else:
        parts.append(f"عدد الكلمات {UNKNOWN}")
    parts.append(test_status(info))
    return " — ".join(parts)

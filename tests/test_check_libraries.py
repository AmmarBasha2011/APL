"""tools/check_libraries.py keeps the catalogue and the word map honest.

Usage:  python tests/test_check_libraries.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "check_libraries.py"
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

import check_libraries as tool  # noqa: E402

FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:600]))
    if not condition:
        FAILURES.append(name)


def run_tool(*args):
    return subprocess.run([sys.executable, str(TOOL)] + list(args), capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=300)


def with_files(catalog, words):
    """Run the checks against temporary files instead of the repo's own."""
    work = Path(tempfile.mkdtemp(prefix="aplcheck-test"))
    cat = work / "libraries.json"
    cat.write_text(json.dumps(catalog, ensure_ascii=False), encoding="utf-8")
    wrd = work / "library_words.json"
    wrd.write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
    saved = tool.CATALOG, tool.WORDS
    tool.CATALOG, tool.WORDS = cat, wrd
    try:
        return tool.check(quiet=True)
    finally:
        tool.CATALOG, tool.WORDS = saved


# 1. The repository as it is now is clean.
result = run_tool()
check("the repo passes", result.returncode == 0, result.stdout + result.stderr)
check("it reports the catalogue size", "مكتبة" in result.stdout, result.stdout)

# 2. The machine-readable form parses.
result = run_tool("--json")
data = json.loads(result.stdout) if result.returncode == 0 else {}
check("--json gives errors, warnings and facts",
      isinstance(data.get("errors"), list) and isinstance(data.get("facts"), list), result.stdout[:300])
check("--json reports no errors on the repo", data.get("errors") == [], data.get("errors"))

# 3. A duplicated name and a wrong repo are errors.
errors, _warnings, _facts = with_files(
    [{"name": "demo", "repo": "AmmarBasha2011/apl-demo", "title": "مكتبة تجريبية"},
     {"name": "Demo", "repo": "someone/other", "title": "مكتبة تانية"}],
    {"أضف": "demo"})
check("a duplicated name is an error", any("مكرر" in e for e in errors), errors)
check("a wrong repo is an error", any("مستودع" in e for e in errors), errors)

# 4. A word pointing at a library that is not in the catalogue is an error.
errors, _warnings, _facts = with_files(
    [{"name": "demo", "repo": "AmmarBasha2011/apl-demo", "title": "مكتبة تجريبية"}],
    {"أضف": "ghost"})
check("a word from an unknown library is an error", any("ghost" in e for e in errors), errors)

# 5. A library word that equals a language word is an error.
errors, _warnings, _facts = with_files(
    [{"name": "demo", "repo": "AmmarBasha2011/apl-demo", "title": "مكتبة تجريبية"}],
    {"ادخل": "demo"})
check("a library word that is a language word is an error",
      any("اللغة" in e and "ادخل" in e for e in errors), errors)

# 6. A word map that is not a map is refused instead of crashing.
errors, _warnings, _facts = with_files(
    [{"name": "demo", "repo": "AmmarBasha2011/apl-demo", "title": "مكتبة تجريبية"}], ["أضف"])
check("a broken word map is reported", any("قاموس" in e for e in errors), errors)

# 7. A missing file is reported, not raised.
saved = tool.CATALOG
tool.CATALOG = Path(tempfile.mkdtemp()) / "nope.json"
try:
    errors, _warnings, _facts = tool.check(quiet=True)
finally:
    tool.CATALOG = saved
check("a missing catalogue is reported", any("مفيش" in e for e in errors), errors)

# 8. A library word is no longer mangled by the keyword من.
from core.runner.transpiler import transpile_line  # noqa: E402

check("من() is still isinstance", "isinstance(" in transpile_line('لو من(س, صحيح):'),
      transpile_line('لو من(س, صحيح):'))
check("a name ending in من is left alone", "آisinstance" not in transpile_line('اطبع آمن("س")'),
      transpile_line('اطبع آمن("س")'))

# نفس الفكرة لكلمات الإدخال/الإخراج: "اطلب" كلمة مكتبة requests، وجواها "طلب"
# اللي بتتقابل لـ_apl_fetch. قبل كده كانت بتطلع "ا_apl_fetch" واسم مش معرّف.
library_call = transpile_line('رد = اطلب("get", "u")')
check("a library word ending in طلب is left alone", "_apl_fetch" not in library_call, library_call)
check("طلب() itself is still fetch", "_apl_fetch(" in transpile_line('رد = طلب("u")'),
      transpile_line('رد = طلب("u")'))
check("اقرأ() is still read", "_apl_read(" in transpile_line('س = اقرأ("f")'),
      transpile_line('س = اقرأ("f")'))
check("ادخل() is still input", "input(" in transpile_line('س = ادخل("؟ ")'),
      transpile_line('س = ادخل("؟ ")'))

print()
if FAILURES:
    print(f"{len(FAILURES)} فشل: " + ", ".join(FAILURES))
    sys.exit(1)
print("كل فحوص المكتبات نجحت")

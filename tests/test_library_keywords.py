"""A library's keyword-argument words translate, and only before "=".

A library declares <PREFIX>KWARGS = {"وحدة": "unit"}: the word is a keyword
argument name, not a function, so it must translate in `افعل(وحدة=3)` and must
never be turned into a call.

Usage:  python tests/test_library_keywords.py
"""
import os
import sys
import tempfile
from pathlib import Path

home = tempfile.mkdtemp(prefix="aplibs")
(Path(home) / "tinylib_funcs.py").write_text('''
TL_FUNCS = {"افعل": "tl.do"}
TL_PATTERN = r"(?<![\\w.\\u0600-\\u06FF])(افعل)\\s*\\("
TL_KWARGS = {"وحدة": "unit", "بلا": "no"}
''', encoding="utf-8")
os.environ["APL_LIBRARIES"] = home
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.libraries import registry  # noqa: E402
registry.refresh()
from core.runner.execution import diagnostic, library_word_owner  # noqa: E402
from core.runner.transpiler import transpile_line  # noqa: E402

fails = []


def check(program, want, what):
    got = transpile_line(program)
    if got != want:
        fails.append(f"{what}: got {got!r}, want {want!r}")


def ok(condition, what):
    if not condition:
        fails.append(what)


check("س = افعل(وحدة=3, بلا=1)", "س = tl.do(unit=3, no=1)", "keyword words translate")
check("س = وحدة", "س = وحدة", "a word with no = after it is left alone")
check("س = وحدة + 1", "س = وحدة + 1", "a word in an expression is left alone")
check("افعل(وحدة = 3)", "tl.do(unit = 3)", "spaces around = are fine")
check('اطبع("وحدة=3")', 'print("وحدة=3")', "a word inside a string is untouched")

# The error hint must not tell the user to call a keyword argument.
owner = library_word_owner("وحدة")
ok(owner is not None and owner[2] == "TL_KWARGS", "the owning table is reported")
error = NameError("name 'وحدة' is not defined")
error.name = "وحدة"
hint = diagnostic(error, source="س = وحدة")
ok("وحدة=" in hint, "the hint shows the keyword form")
ok("تناديها بأقواس" not in hint, "the hint does not ask for a call")

for line in fails:
    print("FAIL  " + line)
if not fails:
    print("PASS  library keyword-argument words translate")
sys.exit(1 if fails else 0)

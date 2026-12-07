"""A library word used as a class base must translate.

`صنف اختبار_جمع(حالة_اختبار):` used to become `class اختبار_جمع(حالة_اختبار):`
and die with "unknown name", because a library's call pattern only matches
`word(` and a base name is written bare.

Usage:  python tests/test_class_base.py
"""
import os
import sys
import tempfile
from pathlib import Path

home = tempfile.mkdtemp(prefix="aplibs")
(Path(home) / "tinylib_funcs.py").write_text('''
TL_FUNCS = {"أساس": "tinylib.Base", "افعل": "tl.do"}
TL_PATTERN = r"(?<![\\w.\\u0600-\\u06FF])(أساس|افعل)\\s*\\("
''', encoding="utf-8")
os.environ["APL_LIBRARIES"] = home
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.libraries import registry  # noqa: E402
registry.refresh()
from core.runner import inline_replacer  # noqa: E402
from core.runner.transpiler import transpile_line  # noqa: E402

fails = []


def check(program, want, what):
    got = transpile_line(program)
    if got != want:
        fails.append(f"{what}: got {got!r}, want {want!r}")


check("صنف اختبار_جمع(أساس):", "class اختبار_جمع(tinylib.Base):", "base word")
check("قاعدة سجل(أساس):", "class سجل(tinylib.Base):", "قاعدة base word")
check("صنف حيوان:", "class حيوان:", "no base stays a plain class")
check("صنف ابن(مكتبة.أساس):", "class ابن(مكتبة.أساس):", "dotted base is left alone")
check("صنف اثنان(أساس, أساس):", "class اثنان(tinylib.Base, tinylib.Base):", "two bases")
check("س = افعل(1)", "س = tl.do(1)", "the call form still translates")

# A name the program itself defines is never rewritten, even when a library
# exports the same spelling.
inline_replacer.USER_NAMES.add("أساس")
try:
    check("صنف محلي(أساس):", "class محلي(أساس):", "a user-defined base name stays")
finally:
    inline_replacer.USER_NAMES.discard("أساس")

for line in fails:
    print("FAIL  " + line)
if not fails:
    print("PASS  a library word translates as a class base")
sys.exit(1 if fails else 0)

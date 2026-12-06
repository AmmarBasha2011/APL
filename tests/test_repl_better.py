"""REPL: did-you-mean, open brackets continue, Tab completes language words and session names.

Usage:  python tests/test_repl_better.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core.runner.interactive import completions, hint, needs_more  # noqa: E402

env = dict(os.environ, APL_HOME=tempfile.mkdtemp(prefix="aplrepl"))
failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + repr(detail)))
    failures += 0 if ok else 1


def repl(text):
    r = subprocess.run([sys.executable, str(ROOT / "apl.py"), "repl"], input=text, capture_output=True,
                       text=True, encoding="utf-8", env=env, timeout=60)
    return r.stdout + r.stderr


out = repl("المتغير مجموع_كلي = 5\nاطبع(مجموع_كلى)\n")
check("a misspelled name gets a suggestion", "هل تقصد: مجموع_كلي؟" in out, out)
out = repl("x = [1, 2]\nاطبع(x.apend)\n")
check("a misspelled attribute gets a suggestion", "هل تقصد: append؟" in out, out)
out = repl("x = [1,\n2,\n3]\nاطبع(sum(x))\n")
check("an open bracket keeps reading until it closes", "\n6" in out or "6\n" in out, out)
out = repl("دالة ج(س):\n    ارجع س+1\n\nاطبع(ج(1))\n")
check("a block still ends at a blank line", "2" in out and "Error" not in out, out)

ns = {"مجموع_كلي": 1, "_hidden": 2}
# Tab offers the session's own names, the language words and the installed library words
# (core/runner/interactive.py:HELP says so), so the check is that the session name is there
# and nothing private or unrelated slips in.
got = completions("مج", ns)
check("Tab completes session names", "مجموع_كلي" in got and not any(n.startswith("_") for n in got), got)
check("Tab completes language words", "طالما" in completions("ط", ns))
check("private names are not offered", completions("_h", ns) == [])
check("dotted names are left to rlcompleter", completions("os.pa", ns) is None)
check("needs_more: open bracket", needs_more("f(1,") and not needs_more("f(1)"))
check("needs_more: brackets inside strings and comments do not count",
      not needs_more('"a(" + "b"') and not needs_more("x = 1  # (") and needs_more('"""abc'))
check("hint is empty for other errors", hint(ValueError("x"), ns) == "")
sys.exit(1 if failures else 0)

"""The VS Code grammar must be generated and its regexes escaped once.

The first published grammar had every backslash doubled, so no pattern matched
and .apl files showed uncoloured. Usage:  python tests/test_grammar.py
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
GRAMMAR = ROOT / "editors/vscode/syntaxes/apl.tmLanguage.json"
failures = 0


def check(name, ok):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name)
    failures += 0 if ok else 1


def regexes(node):
    if isinstance(node, dict):
        for k, v in node.items():
            if k in ("match", "begin", "end") and isinstance(v, str):
                yield v
            else:
                yield from regexes(v)
    elif isinstance(node, list):
        for v in node:
            yield from regexes(v)


g = json.loads(GRAMMAR.read_text(encoding="utf-8"))
rx = list(regexes(g))
check("grammar has patterns", len(rx) > 20)
check("no doubled backslash before a class letter", not any(re.search(r"\\\\[wdsp]", r) for r in rx))
for r in rx:
    try:
        re.compile(r.replace(r"\p{L}", "a").replace(r"\p{M}", "a").replace(r"\p{N}", "0"))
    except re.error as e:
        check("regex compiles: " + r[:40] + " " + str(e), False)
words = " ".join(rx)
for w in ["دالة", "لو", "طالما", "استورد", "صواب", "اطبع", "ذات", "دالة_إنشاء", "تقسيم", "ارفع"]:
    check("covers " + w, w in words)
# --check compares without writing: running the writer here used to rewrite the
# file and then compare it with itself, so the first run reported the drift and
# left the fixed file behind, and every later run passed.
before = GRAMMAR.read_text(encoding="utf-8")
proc = subprocess.run([sys.executable, str(ROOT / "tools/build_grammar.py"), "--check"],
                      capture_output=True, text=True)
check("committed grammar equals generator output", proc.returncode == 0)
check("the check did not rewrite the committed grammar", GRAMMAR.read_text(encoding="utf-8") == before)
sys.exit(1 if failures else 0)

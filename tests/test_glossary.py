"""tools/build_glossary.py: the glossary matches the real transpiler.

Usage:  python tests/test_glossary.py
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "build_glossary.py"
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

import build_glossary as tool  # noqa: E402

FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:600]))
    if not condition:
        FAILURES.append(name)


def run_tool(*args):
    return subprocess.run([sys.executable, str(TOOL)] + list(args), capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=300)


# 1. Every statement word translates the way the table claims.
check("every statement word matches the transpiler", tool.verify_statements() == [],
      tool.verify_statements())

# 2. The generated page has a row per term and every section is non-empty.
sections, problems = tool.build()
check("no problems while building", problems == [], problems)
total = sum(len(rows) for _t, _n, rows in sections)
check("the glossary has well over 100 terms", total > 100, total)
check("every section has rows", all(rows for _t, _n, rows in sections),
      [(t, len(r)) for t, _n, r in sections])
check("the glossary covers the language keywords",
      any(a == "لو" for a, _p in sections[0][2]) and any(a == "طالما" for a, _p in sections[0][2]),
      sections[0][2][:5])

# 3. The Markdown has a table per section and the error table too.
markdown = tool.as_markdown(sections, problems)
check("the page starts with a heading", markdown.startswith("# "), markdown[:60])
check("the page has one table header per section",
      markdown.count("| العربي | بايثون |") == len(sections),
      markdown.count("| العربي | بايثون |"))
check("the page lists the explained errors", "الأخطاء الشائعة" in markdown, markdown[-500:])
check("a pipe inside a cell is escaped", "\\|" in markdown or all("|" not in p for _a, p in sections[0][2]),
      "no pipe found")

# 4. --check passes on the repo and --json parses.
result = run_tool("--check")
check("--check exits 0", result.returncode == 0, result.stdout + result.stderr)
check("--check reports the term count", "مصطلح" in result.stdout, result.stdout)
result = run_tool("--json")
data = json.loads(result.stdout) if result.returncode == 0 else {}
check("--json parses", isinstance(data.get("sections"), list), result.stdout[:300])
check("--json counts the terms", data.get("total") == total, data.get("total"))

# 5. A word that the transpiler stops honouring is caught, not printed.
saved = tool.STATEMENTS
tool.STATEMENTS = saved + [("كلمة_مش_موجودة", "nothing", "اطبع 1", "xyz_مش_موجود")]
try:
    broken = tool.verify_statements()
finally:
    tool.STATEMENTS = saved
check("a wrong row is reported", len(broken) == 1, broken)

# 6. --out writes the page where it is told to.
import tempfile  # noqa: E402

target = Path(tempfile.mkdtemp(prefix="aplglossary")) / "docs" / "المصطلحات.md"
result = run_tool("--out", str(target))
check("--out writes the file", target.is_file() and result.returncode == 0, result.stdout + result.stderr)
check("the written file is the same page", target.read_text(encoding="utf-8").startswith("# المصطلحات"),
      target.read_text(encoding="utf-8")[:80] if target.is_file() else "missing")

print()
if FAILURES:
    print(f"{len(FAILURES)} فشل: " + ", ".join(FAILURES))
    sys.exit(1)
print("كل فحوص المصطلحات نجحت")

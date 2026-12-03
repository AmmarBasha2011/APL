"""`عمار قياس` gives machine-readable results and can compare with the last run.

Usage:  python tests/test_bench.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APL = ROOT / "apl.py"
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

work = Path(tempfile.mkdtemp(prefix="apl-bench-"))
env = dict(os.environ, APL_HOME=str(work / "home"), PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:600]))
    if not condition:
        FAILURES.append(name)


def run(*args):
    return subprocess.run([sys.executable, str(APL), "قياس", "--cli", "1"] + list(args),
                          capture_output=True, text=True, encoding="utf-8", env=env, timeout=600)


# 1. --json is real JSON for a program to read, with every test and the summary.
first = run("--json")
check("--json exits clean", first.returncode == 0, first.stdout[-500:] + first.stderr[-500:])
try:
    data = json.loads(first.stdout)
except ValueError as error:
    data = None
    check("--json output parses", False, f"{error}: {first.stdout[:200]!r}")
if data:
    check("--json output parses", True)
    check("every test is in the JSON", len(data.get("tests") or []) >= 25, len(data.get("tests") or []))
    check("the JSON has a summary", "overall" in (data.get("summary") or {}), data.get("summary"))
    row = (data.get("tests") or [{}])[0]
    check("each test carries APL and Python times",
          {"id", "apl", "py", "ratio", "ok"} <= set(row), row)
    check("no test failed", (data.get("summary") or {}).get("failed") == 0, data.get("summary"))

# 2. --قارن compares with the run that was just saved.
second = run("--json", "--قارن")
try:
    compared = json.loads(second.stdout)
except ValueError:
    compared = None
check("--قارن still prints JSON", isinstance(compared, dict), second.stdout[:200])
if compared:
    check("the comparison names the previous run", bool(compared.get("previous_when")), compared.get("previous_when"))
    check("the comparison lists per-test changes", isinstance(compared.get("changes"), list), compared.get("changes"))

# 3. The text report shows the comparison section.
text = run("--قارن")
check("the text report has a comparison", "المقارنة بآخر قياس" in text.stdout, text.stdout[-400:])

print()
if FAILURES:
    print(f"{len(FAILURES)} فشل: " + ", ".join(FAILURES))
    sys.exit(1)
print("كل فحوص القياس نجحت")

#!/usr/bin/env python3
"""Run every tests/test_*.py one by one and list the failures (works on any OS)."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
failed = []
for test in sorted((ROOT / "tests").glob("test_*.py")):
    result = subprocess.run([sys.executable, str(test)], cwd=str(ROOT),
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
    status = "ok  " if result.returncode == 0 else "FAIL"
    print(f"{status} {test.name}")
    if result.returncode != 0:
        failed.append(test.name)
        text = result.stdout + result.stderr
        # Every failing check first (a long run of PASS lines used to push the
        # one FAIL line out of the tail), then the tail for tracebacks.
        lines = text.splitlines()
        for number, line in enumerate(lines):
            if line.lstrip("\u202b\u202c ").startswith("FAIL"):
                print("\n".join(lines[number:number + 4]))
        print(text[-1500:])
print(f"\n{len(failed)} failing of the test files" if failed else "\nall test files passed")
sys.exit(1 if failed else 0)

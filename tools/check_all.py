#!/usr/bin/env python3
"""Everything the post-merge workflow runs, in one command.

A change is finished when this passes. It runs exactly what
.github/workflows/tests.yml runs, in the same order:

    1. tests/run_tests.py   - the .apl cases and the extra checkers
    2. tools/run_all_tests.py - every tests/test_*.py on its own

The suite is long, so progress is kept in a small state file and the next run
carries on from where the last one stopped:

    python tools/check_all.py            # run, or continue a stopped run
    python tools/check_all.py --restart  # forget progress and start over
    python tools/check_all.py --status   # what is done, what is left

Exit code is 0 only when every part passed.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE = Path(tempfile.gettempdir()) / "apl-check-all.json"
PY_EXE = sys.executable


def load() -> dict:
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"done": [], "failed": {}}


def save(state: dict) -> None:
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def run(step: str, command: list[str]) -> bool:
    print(f"\n=== {step}")
    sys.stdout.flush()
    result = subprocess.run(command, cwd=str(ROOT))
    return result.returncode == 0


def main(argv: list[str]) -> int:
    if "--restart" in argv and STATE.exists():
        STATE.unlink()
    state = load()
    if "--status" in argv:
        tests = sorted(p.name for p in (ROOT / "tests").glob("test_*.py"))
        left = [t for t in tests if t not in state["done"]]
        print(f"done: {len(state['done'])} of {len(tests) + 1} parts")
        if left:
            print("left:", ", ".join(left[:12]) + (" ..." if len(left) > 12 else ""))
        if state["failed"]:
            print("failed:", ", ".join(sorted(state["failed"])))
        return 0

    if "run_tests.py" not in state["done"]:
        if run("tests/run_tests.py", [PY_EXE, "tests/run_tests.py", "-v"]):
            state["done"].append("run_tests.py")
            state["failed"].pop("run_tests.py", None)
        else:
            state["failed"]["run_tests.py"] = "see output above"
            save(state)
            print("\nFAILED: tests/run_tests.py")
            return 1
        save(state)

    for test in sorted((ROOT / "tests").glob("test_*.py")):
        if test.name in state["done"]:
            continue
        ok = run(f"tests/{test.name}", [PY_EXE, str(test)])
        if ok:
            state["done"].append(test.name)
            state["failed"].pop(test.name, None)
        else:
            state["failed"][test.name] = "see output above"
        save(state)
        if not ok:
            print(f"\nFAILED: tests/{test.name}")
            return 1

    save(state)
    print(f"\nall {len(state['done'])} parts passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

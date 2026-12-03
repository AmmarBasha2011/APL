"""Installing several libraries at once runs pip once, and skips what is already there.

Usage:  python tests/test_install_batch.py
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

work = Path(tempfile.mkdtemp(prefix="apl-batch-"))
libraries = work / "libraries"
libraries.mkdir()
log = work / "pip.log"
stub = work / "pip_stub.py"
stub.write_text(
    "import json, os, sys\n"
    "with open(os.environ['APL_PIP_LOG'], 'a', encoding='utf-8') as handle:\n"
    "    handle.write(json.dumps(sys.argv[1:]) + '\\n')\n",
    encoding="utf-8")
env = dict(os.environ, APL_HOME=str(work / "home"), APL_LIBRARIES=str(libraries),
           APL_PIP_LOG=str(log), APL_PIP_CMD=f"{sys.executable} {stub}", PYTHONIOENCODING="utf-8",
           PYTHONUTF8="1")

FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:800]))
    if not condition:
        FAILURES.append(name)


def library(name, requires):
    folder = work / f"src-{name}"
    folder.mkdir()
    (folder / "apl-library.json").write_text(json.dumps({
        "name": name, "version": "1.0.0", "title": f"مكتبة {name} تجريبية",
        "entry": f"{name}_funcs.py", "requires": requires,
    }, ensure_ascii=False), encoding="utf-8")
    (folder / f"{name}_funcs.py").write_text(
        "FUNCS = {'أضف_" + name + "': 'print'}\n", encoding="utf-8")
    return str(folder)


def pip_runs():
    if not log.is_file():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def run(*args):
    return subprocess.run([sys.executable, str(APL)] + list(args), capture_output=True, text=True,
                          encoding="utf-8", env=env, timeout=300)


first = library("batcha", ["pip"])          # already importable
second = library("batchb", ["apltestpkg"])  # not installed anywhere

# 1. One command, two libraries: pip runs once, with both packages in it.
result = run("مكتبة", "تحميل", first, second)
check("installs both libraries", result.returncode == 0, result.stdout + result.stderr)
check("both folders are in place", (libraries / "batcha").is_dir() and (libraries / "batchb").is_dir(),
      result.stdout + result.stderr)
runs = pip_runs()
check("pip runs exactly once for the batch", len(runs) == 1, runs)
check("the single pip run carries both packages",
      len(runs) == 1 and "pip" in runs[0] and "apltestpkg" in runs[0], runs)
check("it reports a summary", "خلصنا" in result.stdout, result.stdout)

# 2. Running it again does no work for the library whose packages are there.
log.write_text("", encoding="utf-8")
again = run("مكتبة", "تحميل", first)
check("an installed library is skipped", "متسطبة بالفعل" in again.stdout, again.stdout)
check("skipping runs no pip at all", pip_runs() == [], pip_runs())

# 3. --تحديث still reinstalls it, and then pip runs again.
log.write_text("", encoding="utf-8")
forced = run("مكتبة", "تحميل", first, "--تحديث")
check("--تحديث reinstalls", "تم تثبيت مكتبة batcha" in forced.stdout, forced.stdout)
check("--تحديث runs pip", len(pip_runs()) == 1, pip_runs())

# 4. --بدون-اعتمادات installs no Python packages at all.
log.write_text("", encoding="utf-8")
nodeps = run("مكتبة", "تحميل", second, "--بدون-اعتمادات")
check("--بدون-اعتمادات installs the library", nodeps.returncode == 0 and "تم تثبيت مكتبة batchb" in nodeps.stdout,
      nodeps.stdout + nodeps.stderr)
check("--بدون-اعتمادات runs no pip", pip_runs() == [], pip_runs())

# 5. A failing library in the batch does not stop the others, and the exit code says so.
log.write_text("", encoding="utf-8")
third = library("batchc", [])
mixed = run("مكتبة", "تحميل", str(work / "nope"), third)
check("a bad path in the batch fails the command", mixed.returncode != 0, mixed.stdout + mixed.stderr)
check("the good one is still installed", "تم تثبيت مكتبة batchc" in mixed.stdout, mixed.stdout)
check("the summary names the failure", "فشل" in mixed.stdout, mixed.stdout)

print()
if FAILURES:
    print(f"{len(FAILURES)} فشل: " + ", ".join(FAILURES))
    sys.exit(1)
print("كل فحوص التثبيت بالجملة نجحت")

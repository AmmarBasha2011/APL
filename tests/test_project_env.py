"""Project environments: `عمار مشروع بيئة` gives a project its own libraries.

With an environment, library installs and the lockfile inside the project
belong to the project (.apl/libraries and .apl/lock.json), and runs from the
project see them - the machine-wide folder stays untouched.

Usage:  python tests/test_project_env.py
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

FAILURES = []
CHECKS = []


def check(name, condition, detail=""):
    CHECKS.append(name)
    if condition:
        print("PASS  " + name)
    else:
        FAILURES.append(name)
        print("FAIL  " + name + ("\n" + detail if detail else ""))


def clean(text: str) -> str:
    return text.replace("‫", "").replace("‬", "").replace("‏", "")


def main() -> int:
    work = Path(tempfile.mkdtemp(prefix="apl-env-test-"))
    home = work / "userhome"
    home.mkdir()
    env = dict(os.environ, APL_HOME=str(work / "apl-home"), HOME=str(home), USERPROFILE=str(home))

    def run(args, cwd):
        return subprocess.run([sys.executable, str(APL), *args], cwd=str(cwd), env=env,
                              capture_output=True, text=True, encoding="utf-8", timeout=60)

    # A tiny library to install.
    libsrc = work / "tinylib"
    libsrc.mkdir()
    (libsrc / "apl-library.json").write_text(json.dumps({
        "name": "tinylib", "version": "1.0.0", "title": "مكتبة صغيرة",
        "entry": "tinylib_funcs.py", "requires": [],
    }), encoding="utf-8")
    (libsrc / "tinylib_funcs.py").write_text(
        '"""Tiny test library."""\n'
        'TINYLIB_FUNCS = {"ضعف": "_apl_tinylib.tinylib_double"}\n'
        'TINYLIB_PATTERN = r"(?<!\\w)(ضعف)\\s*\\("\n'
        'IMPORT_NAME = "tinylib"\n'
        'IMPORT_CHECK = r"_apl_tinylib\\."\n'
        'IMPORT_STATEMENT = ("from core.libraries import registry as _apl_reg; "\n'
        '                    "_apl_tinylib = _apl_reg.module(next(e for e in _apl_reg.entries() "\n'
        '                    "if e[\'module\'] == \'tinylib_funcs\'))")\n'
        'def tinylib_double(x):\n'
        '    return x * 2\n',
        encoding="utf-8")

    run(["مشروع", "جديد", "مشروعي"], work)
    folder = work / "مشروعي"

    made = run(["مشروع", "بيئة"], folder)
    env_lib = folder / ".apl" / "libraries"
    check("عمار مشروع بيئة creates .apl/libraries", env_lib.is_dir(),
          clean(made.stdout + made.stderr))
    check(".gitignore ignores the environment",
          ".apl/" in (folder / ".gitignore").read_text(encoding="utf-8"))

    again = run(["مشروع", "بيئة"], folder)
    check("making the environment twice is fine",
          again.returncode == 0 and "موجودة" in clean(again.stdout), clean(again.stdout + again.stderr))

    installed = run(["مكتبة", "تحميل", str(libsrc)], folder)
    check("installing inside the project lands in the project environment",
          (env_lib / "tinylib" / "tinylib_funcs.py").is_file(),
          clean(installed.stdout + installed.stderr))
    check("the machine-wide folder stays untouched",
          not (home / ".apl" / "libraries" / "tinylib").exists())

    (folder / "main.apl").write_text('اطبع(ضعف(21))\n', encoding="utf-8")
    ran = run(["مشروع", "تشغيل"], folder)
    check("the project runs with its own library",
          ran.returncode == 0 and "42" in clean(ran.stdout), clean(ran.stdout + ran.stderr))

    locked = run(["مكتبة", "قفل"], folder)
    lock = folder / ".apl" / "lock.json"
    check("the lockfile belongs to the project",
          lock.is_file() and "tinylib" in lock.read_text(encoding="utf-8"),
          clean(locked.stdout + locked.stderr))
    check("no project lock leaked into the machine-wide home",
          not (home / ".apl" / "lock.json").exists()
          or "tinylib" not in (home / ".apl" / "lock.json").read_text(encoding="utf-8"))

    # A project without an environment keeps using the machine-wide folder.
    plain = work / "عادي"
    plain.mkdir()
    (plain / "apl.toml").write_text('name = "عادي"\nentry = "main.apl"\nlibraries = []\n',
                                    encoding="utf-8")
    (plain / "main.apl").write_text('اطبع("عادي")\n', encoding="utf-8")
    run(["مكتبة", "تحميل", str(libsrc)], plain)
    check("a project without an environment installs machine-wide",
          (home / ".apl" / "libraries" / "tinylib" / "tinylib_funcs.py").is_file()
          and not (plain / ".apl" / "libraries" / "tinylib").exists())

    print()
    total = len(CHECKS)
    print(f"{total - len(FAILURES)}/{total} project-environment checks passed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())

"""عمار مشروع جديد adds a starter test and a GitHub Actions workflow; `مشروع ci` adds it later.

Usage:  python tests/test_project_ci.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
work = Path(tempfile.mkdtemp(prefix="aplci"))
env = dict(os.environ, APL_HOME=str(work / "home"))
failures = 0


def apl(*args, cwd=work):
    r = subprocess.run([sys.executable, str(ROOT / "apl.py"), *args], capture_output=True, text=True,
                       encoding="utf-8", env=env, cwd=str(cwd), timeout=120)
    return r.returncode, r.stdout + r.stderr


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + repr(detail)))
    failures += 0 if ok else 1


code, text = apl("project", "new", "demo")
demo = work / "demo"
workflow = demo / ".github" / "workflows" / "ci.yml"
check("new project creates the workflow", code == 0 and workflow.is_file(), text)
body = workflow.read_text(encoding="utf-8") if workflow.is_file() else ""
for needle in ("actions/checkout@v4", "repository: AmmarBasha2011/APL", "apl.py test", "apl.py lint main.apl"):
    check(f"workflow has {needle}", needle in body, body)
check("indentation is spaces only (valid YAML)", "\t" not in body)
code, text = apl("test", cwd=demo)
check("the starter test passes, so CI starts green", code == 0, text)
code, text = apl("lint", "main.apl", cwd=demo)
check("the starter program has no lint findings", code == 0, text)

old = work / "old"
old.mkdir()
code, text = apl("project", "ci", cwd=old)
check("`project ci` adds the workflow to an existing folder", code == 0 and (old / ".github/workflows/ci.yml").is_file(), text)
code, text = apl("project", "ci", cwd=old)
check("it never overwrites an existing workflow", code != 0 and "موجود" in text, text)
sys.exit(1 if failures else 0)

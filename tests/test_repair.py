"""APL Repair: checks run, fixes only touch APL's own files.

Usage:  python tests/test_repair.py
"""
import os
import sys
import tempfile
from pathlib import Path

home = tempfile.mkdtemp(prefix="aplrepair")
os.environ["APL_HOME"] = home
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import repair  # noqa: E402
from core import library_catalog  # noqa: E402

failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + repr(detail)))
    failures += 0 if ok else 1


results = {c.key: c for c in repair.run_checks()}
check("every check ran", set(results) >= {"python", "packages", "libraries", "catalog", "cache", "path"}, list(results))
check("missing packages folder is a warning with a fix", results["packages"].status == "warn" and results["packages"].fix)
report = repair.apply_fixes(list(results.values()), only={"packages"})
check("fix creates the folder", report and report[0][1] and (Path(home) / "site-packages").is_dir(), report)
library_catalog.cache_path().write_text("{not json", encoding="utf-8")
broken = repair._catalog()
check("corrupt catalog is found", broken.status == "warn" and broken.fix, broken)
broken.fix()
check("fix removes only the catalog file", not library_catalog.cache_path().exists() and (Path(home) / "site-packages").is_dir())
check("cli lists the checks", repair.main([]) in (0, 1))
sys.exit(1 if failures else 0)

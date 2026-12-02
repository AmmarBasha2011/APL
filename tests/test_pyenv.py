"""Check APL's own Python environment (core/pyenv.py), without the network.

Usage:  python tests/test_pyenv.py
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core import pyenv  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name)
    if not ok:
        FAILURES.append(name)
        print(detail)


def main():
    check("default Python is 3.11", pyenv.DEFAULT_PYTHON == "3.11")
    assets = [{"name": n} for n in (
        "cpython-3.11.9+20260101-x86_64-pc-windows-msvc-install_only.tar.gz",
        "cpython-3.11.10+20261124-x86_64-pc-windows-msvc-install_only.tar.gz",
        "cpython-3.11.10+20261124-x86_64-pc-windows-msvc-freethreaded-install_only.tar.gz",
        "cpython-3.11.10+20261124-x86_64-pc-windows-msvc-install_only_stripped.tar.gz",
        "cpython-3.110.1+20261124-x86_64-pc-windows-msvc-install_only.tar.gz",
        "cpython-3.12.16+20261124-x86_64-pc-windows-msvc-install_only.tar.gz")]
    best = pyenv.pick_asset(assets, "3.11", "x86_64-pc-windows-msvc")
    check("newest 3.11 patch, plain build only", best and best["name"].startswith("cpython-3.11.10+")
          and "freethreaded" not in best["name"] and "stripped" not in best["name"], str(best))
    check("no asset for another platform", pyenv.pick_asset(assets, "3.11", "aarch64-apple-darwin") is None)
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["APL_HOME"] = tmp
        check("site dir lives under APL_HOME", pyenv.site_dir() == Path(tmp) / "site-packages")
        pyenv.activate()
        check("a missing site dir is not added to sys.path", str(pyenv.site_dir()) not in sys.path)
        pyenv.site_dir().mkdir()
        pyenv.activate()
        check("the site dir is added once it exists", str(pyenv.site_dir()) in sys.path)
        os.environ["APL_PYTHON"] = "/custom/python"
        check("APL_PYTHON overrides the search", str(pyenv.find_python()) == str(Path("/custom/python")))
        del os.environ["APL_PYTHON"]
        os.environ["PYTHONPATH"] = "/somewhere"
        check("outside PYTHONPATH is not passed on", "PYTHONPATH" not in pyenv.clean_env())
        del os.environ["PYTHONPATH"]
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())

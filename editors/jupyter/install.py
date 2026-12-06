#!/usr/bin/env python3
"""Install the APL kernel for the current user (or a given prefix).

    python editors/jupyter/install.py [--prefix DIR]

Needs `pip install ipykernel`. After it, Jupyter lists "APL (عمار)".
"""
import json, os, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent


def spec():
    return {"argv": [sys.executable, "-m", "apl_kernel", "-f", "{connection_file}"],
            "display_name": "APL (عمار)", "language": "apl",
            "env": {"APL_HOME": str(ROOT), "PYTHONPATH": str(HERE)}}


def main(argv):
    from jupyter_client.kernelspec import KernelSpecManager
    prefix = argv[argv.index("--prefix") + 1] if "--prefix" in argv else None
    folder = Path(tempfile.mkdtemp()) / "apl"
    folder.mkdir()
    (folder / "kernel.json").write_text(json.dumps(spec(), ensure_ascii=False, indent=1), encoding="utf-8")
    dest = KernelSpecManager().install_kernel_spec(str(folder), "apl", user=prefix is None, prefix=prefix)
    print(f"اتثبّت النواة في {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

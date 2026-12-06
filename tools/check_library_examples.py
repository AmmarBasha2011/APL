#!/usr/bin/env python3
"""Run the hand-written library examples (tools/library_examples.json) for real.

    python tools/check_library_examples.py [--offline]

Installs each library into a temporary APL home (needs the network, one GitHub
fetch per library), runs its example and compares the output with the expected
text. These are the only per-library examples that were actually executed:
there is no generic way to write a meaningful call for 4,000 libraries, so the
library pages show an example only for the ones listed here.
"""
import json, os, re, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
MARKS = re.compile("[\u202a-\u202e]")

def load():
    return json.loads((ROOT / "tools" / "library_examples.json").read_text(encoding="utf-8"))

def run_all(only=None):
    home = tempfile.mkdtemp(prefix="aplex-"); env = dict(os.environ, APL_HOME=home, PYTHONIOENCODING="utf-8")
    results = {}
    for lib, item in load().items():
        if only and lib not in only: continue
        inst = subprocess.run([sys.executable, str(ROOT / "apl.py"), "ثبت", lib], capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)
        f = Path(home) / "case.apl"; f.write_text(item["code"], encoding="utf-8")
        r = subprocess.run([sys.executable, str(ROOT / "apl.py"), str(f)], capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
        out = "\n".join(l.strip() for l in MARKS.sub("", r.stdout).strip().splitlines())
        results[lib] = (r.returncode == 0 and out == item["expect"], out if r.returncode == 0 else (r.stdout + r.stderr)[-300:], inst.returncode)
    return results

def main(argv):
    bad = 0
    for lib, (ok, out, rc) in run_all().items():
        print(("PASS  " if ok else "FAIL  ") + lib + ("" if ok else f"  got: {out!r} (install rc {rc})")); bad += not ok
    return 1 if bad else 0

if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"): s.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main(sys.argv[1:]))

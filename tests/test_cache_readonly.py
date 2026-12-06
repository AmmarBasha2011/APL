"""A program in a folder APL cannot write to (a read-only mount, a Docker volume owned by
another user) still runs: the transpile cache is skipped instead of crashing the run.

Usage:  python tests/test_cache_readonly.py
"""
import os, stat, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"): _s.reconfigure(encoding="utf-8", errors="replace")
if os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0):
    print("SKIP  needs a non-root user on a POSIX system"); sys.exit(0)
folder = Path(tempfile.mkdtemp(prefix="aplro-"))
(folder / "hello.apl").write_text('اطبع "تمام"\n', encoding="utf-8")
folder.chmod(stat.S_IRUSR | stat.S_IXUSR)
try:
    r = subprocess.run([sys.executable, str(ROOT / "apl.py"), str(folder / "hello.apl")], capture_output=True, text=True, encoding="utf-8", timeout=60)
finally:
    folder.chmod(stat.S_IRWXU)
out = "".join(c for c in r.stdout if not "\u202a" <= c <= "\u202e").strip()
ok = r.returncode == 0 and out == "تمام"
print(("PASS  " if ok else "FAIL  ") + "a program in a read-only folder runs" + ("" if ok else "\n" + (r.stdout + r.stderr)[-400:]))
sys.exit(0 if ok else 1)

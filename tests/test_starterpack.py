"""حزمة البداية: عشرة أمثلة وكلها بتشتغل.

Usage:  python tests/test_starterpack.py
"""
import subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")
FAILURES = []
def check(n, ok, d=""):
    print(("PASS  " if ok else "FAIL  ") + n + ("" if ok else "\n" + str(d)[:500]))
    if not ok: FAILURES.append(n)
d = Path(tempfile.mkdtemp()) / "pack"
r = subprocess.run([sys.executable, str(ROOT / "apl.py"), "حزمة-بداية", str(d)], capture_output=True, text=True, encoding="utf-8")
check("the command creates the pack", r.returncode == 0 and (d / "README.md").is_file(), r.stdout + r.stderr)
files = sorted(d.glob("*.apl"))
check("there are ten examples", len(files) == 10, len(files))
check("the README lists every example", all(f.name in (d / "README.md").read_text(encoding="utf-8") for f in files))
home = tempfile.mkdtemp()
for f in files:
    run = subprocess.run([sys.executable, str(ROOT / "apl.py"), "شغل", str(f)], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", timeout=120, input="",
                         env={"APL_HOME": home, "PATH": "/usr/bin:/bin", "PYTHONIOENCODING": "utf-8"})
    check(f"{f.name} runs", run.returncode == 0 and run.stdout.strip() != "", run.stdout + run.stderr)
print()
if FAILURES:
    print(f"{len(FAILURES)} فشل: " + ", ".join(FAILURES)); sys.exit(1)
print("كل فحوص حزمة البداية نجحت")

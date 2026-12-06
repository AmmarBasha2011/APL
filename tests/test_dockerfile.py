"""Dockerfile: no docker here, so check what it copies and replay its steps.

The real build runs in .github/workflows/docker.yml. This test proves the files
the image copies are enough to run APL: it copies exactly those paths to a clean
folder and runs a program from it.

Usage:  python tests/test_dockerfile.py
"""
import re, shutil, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")
F = []
def check(n, ok, d=""):
    print(("PASS  " if ok else "FAIL  ") + n + ("" if ok else "\n" + str(d)[:500]))
    if not ok: F.append(n)
text = (ROOT / "Dockerfile").read_text(encoding="utf-8")
copies = re.findall(r"^COPY\s+(\S+)\s+\S+", text, re.M)
check("every COPY source exists", all((ROOT / c).exists() for c in copies), copies)
check("runs as a non-root user", re.search(r"^USER\s+apl", text, re.M) is not None)
check("does not pip install anything", "pip install" not in text)
check("workflow does not push", "push" not in (ROOT / ".github/workflows/docker.yml").read_text(encoding="utf-8").replace("pull_request", ""))
d = Path(tempfile.mkdtemp())
for c in copies:
    src = ROOT / c
    (shutil.copytree if src.is_dir() else shutil.copy)(src, d / c)
work = Path(tempfile.mkdtemp()); (work / "hello.apl").write_text('اطبع "أهلاً من Docker"\n', encoding="utf-8")
env = {"APL_HOME": str(work / "h"), "PATH": "/usr/bin:/bin", "PYTHONIOENCODING": "utf-8"}
r = subprocess.run([sys.executable, str(d / "apl.py"), "شغل", "hello.apl"], cwd=work, capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)
check("the copied files alone run a program", re.sub("[\u202a-\u202e\u2066-\u2069]", "", r.stdout).strip() == "أهلاً من Docker", r.stdout + r.stderr)
r = subprocess.run([sys.executable, str(d / "apl.py"), "نسخة"], cwd=work, capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
check("version prints", r.returncode == 0 and r.stdout.strip(), r.stdout + r.stderr)
print()
if F: print(f"{len(F)} فشل: " + ", ".join(F)); sys.exit(1)
print("كل فحوص Dockerfile نجحت")

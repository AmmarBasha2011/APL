"""Tutorial series (feature 18): every lesson's code runs, its output is the real output,
and the committed docs/tutorials files are current. Needs the network (installs math).

Usage:  python tests/test_tutorials.py
"""
import re, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"): _s.reconfigure(encoding="utf-8", errors="replace")
F = []
def check(n, ok, d=""):
    print(("PASS  " if ok else "FAIL  ") + n + ("" if ok else "  " + str(d)[:300]))
    if not ok: F.append(n)
r = subprocess.run([sys.executable, str(ROOT / "tools" / "build_tutorials.py"), "--check"], capture_output=True, text=True, encoding="utf-8")
check("committed tutorial files match a fresh run of every block", r.returncode == 0, r.stdout + r.stderr)
docs = ROOT / "docs" / "tutorials"
lessons = sorted(p for p in docs.glob("[0-9][0-9].md"))
check("nine lessons plus an index", len(lessons) == 9 and (docs / "README.md").is_file(), len(lessons))
for p in lessons:
    t = p.read_text(encoding="utf-8")
    check(f"{p.name}: has code and output blocks", t.count("```apl") >= 1 and t.count("```apl") == t.count("```text"))
links = re.findall(r"\]\(([0-9]{2}\.md)\)", "".join(p.read_text(encoding="utf-8") for p in lessons) + (docs / "README.md").read_text(encoding="utf-8"))
check("every lesson link points at a real file", all((docs / l).is_file() for l in links), links)
import base64
links = re.findall(r"\]\((https://ammarbasha2011\.github\.io/APL/playground/#code=([A-Za-z0-9_-]+)&run=1)\)", "".join(p.read_text(encoding="utf-8") for p in lessons))
def dec(b): return base64.urlsafe_b64decode(b + "=" * (-len(b) % 4)).decode("utf-8")
codes = re.findall(r"```apl\n(.*?)\n```", "".join(p.read_text(encoding="utf-8") for p in lessons), re.S)
check("playground links exist for language-only blocks", len(links) >= 10, len(links))
check("every playground link decodes to a code block of the lessons", all(dec(b).rstrip("\n") in codes for _u, b in links))
check("blocks that import a library have no playground link (browser has no libraries)", not any("استورد" in dec(b) for _u, b in links))
print()
if F: print(f"{len(F)} فشل"); sys.exit(1)
print("كل فحوص الدروس نجحت")

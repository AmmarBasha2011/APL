"""The documented direction-mark snippet matches what APL really prints.

Usage:  python tests/test_bidi_doc.py
"""
import re, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
d = Path(tempfile.mkdtemp()); (d / "a.apl").write_text('اطبع "أهلاً من Docker"\n', encoding="utf-8")
r = subprocess.run([sys.executable, str(ROOT / "apl.py"), "شغل", "a.apl"], cwd=d, capture_output=True, text=True,
                   encoding="utf-8", env={"APL_HOME": str(d / "h"), "PATH": "/usr/bin:/bin", "PYTHONIOENCODING": "utf-8"})
out = r.stdout
doc = (ROOT / "docs" / "خصائص-معروفة.md").read_text(encoding="utf-8")
ok = []
ok.append(("output is wrapped in U+202B/U+202C", out.startswith("\u202b") and out.rstrip("\n").endswith("\u202c")))
ok.append(("raw comparison fails as documented", out.strip() != "أهلاً من Docker"))
snippet = re.search(r'clean = (re\.sub\(.*\))\n', doc).group(1)
clean = eval(snippet.replace("output", "out"), {"re": re, "out": out})
ok.append(("the documented snippet gives clean text", clean == "أهلاً من Docker"))
for n, c in ok: print(("PASS  " if c else "FAIL  ") + n)
sys.exit(0 if all(c for _n, c in ok) else 1)

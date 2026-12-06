"""tools/prepublish_check.py and the weekly report workflow.

Usage:  python tests/test_prepublish.py
"""
import json, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools")); sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"): _s.reconfigure(encoding="utf-8", errors="replace")
import prepublish_check as pc
F = []
def check(n, ok, d=""):
    print(("PASS  " if ok else "FAIL  ") + n + ("" if ok else "\n" + str(d)[:500]))
    if not ok: F.append(n)
def lib(cfg=None, code='DEMO_FUNCS = {"قراءة_ملف": "x"}\n', readme=True, lic=True):
    d = Path(tempfile.mkdtemp())
    base = {"name": "demo", "version": "1.0.0", "title": "مكتبة demo للغة APL", "entry": "demo_funcs.py", "license": "MIT"}
    base.update(cfg or {})
    (d / "apl-library.json").write_text(json.dumps(base), encoding="utf-8")
    if code is not None: (d / "demo_funcs.py").write_text(code, encoding="utf-8")
    if readme: (d / "README.md").write_text("x")
    if lic: (d / "LICENSE").write_text("x")
    return d
e, w, f = pc.check(lib()); check("a good library passes", e == [], e)
e, *_ = pc.check(lib({"name": "bad-name"})); check("hyphen in name fails", any("شرطة" in x for x in e), e)
e, *_ = pc.check(lib({"name": "x(1)"})); check("bracket in name fails", any("قوس" in x for x in e), e)
e, *_ = pc.check(lib({"version": ""})); check("missing field fails", any("version" in x for x in e), e)
e, *_ = pc.check(lib(code="def (")); check("unparsable entry fails", any("مش بيترجم" in x for x in e), e)
e, *_ = pc.check(lib(code="X = 1\n")); check("no word table fails", any("جدول" in x for x in e), e)
e, *_ = pc.check(lib(code='D_FUNCS = {"اطبع": "print"}\n')); e2 = [x for x in e if "اللغة" in x]
check("a language word fails", len(e2) == 1, e)
e, *_ = pc.check(lib(readme=False, lic=False)); check("README and LICENSE are required", sum("مش موجود" in x for x in e) == 2, e)
e, *_ = pc.check(Path(tempfile.mkdtemp())); check("empty folder fails cleanly", any("apl-library.json" in x for x in e), e)
r = subprocess.run([sys.executable, str(ROOT / "tools" / "prepublish_check.py"), str(lib()), "--json"], capture_output=True, text=True, encoding="utf-8")
check("--json works and exits 0", r.returncode == 0 and json.loads(r.stdout)["errors"] == [], r.stdout + r.stderr)
wf = (ROOT / ".github/workflows/health-report.yml").read_text(encoding="utf-8")
check("weekly workflow is scheduled", "schedule:" in wf and "cron:" in wf)
check("weekly workflow only reads (contents: read, no push or commit)", "contents: read" in wf and "git push" not in wf and "git commit" not in wf)
try:
    import yaml; yaml.safe_load(wf); check("workflow yaml parses", True)
except ImportError:
    check("workflow yaml parses (skipped, no pyyaml)", True)
print()
if F: print(f"{len(F)} فشل: " + ", ".join(F)); sys.exit(1)
print("كل فحوص الفحص قبل النشر نجحت")

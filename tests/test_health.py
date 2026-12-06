"""tools/build_health.py: word counts, thin libraries and last smoke date.

Usage:  python tests/test_health.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")
import build_health as h  # noqa: E402

FAILURES = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "\n" + str(detail)[:500]))
    if not ok:
        FAILURES.append(name)


src = 'A_FUNCS = {"أ": "a", "ب": "b"}\nA_CONSTS = {"ج": "c"}\nOTHER = {"x": 1}\nA_METHODS = {}\n'
check("rows of the word tables are counted, other dicts are not", h.count_rows(src) == 3, h.count_rows(src))
check("a broken file counts as unknown", h.count_rows("def (") is None)

catalog = [{"name": n, "repo": f"o/apl-{n}", "title": "t"} for n in ("big", "tiny", "zero", "gone")]
counts = {"big": 500, "tiny": 3, "zero": 0, "gone": None}
state = {"big": {"ok": True, "status": "ok", "at": "2026-12-01"},
         "tiny": {"ok": False, "status": "fail", "detail": "import", "at": "2026-12-02"}}
t = h.rows(catalog, counts, state)
check("thinnest first, unknown last", [r["name"] for r in t] == ["zero", "tiny", "big", "gone"], [r["name"] for r in t])
s = h.summary(t)
check("thin and zero are counted", s["thin"] == 2 and s["zero"] == 1, s)
check("unknown count is kept apart from thin", s["unknown"] == 1, s)
check("smoke tallies", (s["smoke_ok"], s["smoke_failed"], s["not_tested"]) == (1, 1, 2), s)
by = {r["name"]: r for r in t}
check("last ok date only for a passing smoke", by["big"]["last_ok"] == "2026-12-01" and by["tiny"]["last_ok"] is None, by)
md = h.as_markdown(t)
check("the thin section lists thin libraries only", "`tiny` | 3" in md.split("## كل المكتبات")[0]
      and "`big`" not in md.split("## كل المكتبات")[0], md[:400])
check("an empty date says there is no record, not a dash", "لسه مفيش سجل" in md and "| — |" not in md, md[:900])

d = Path(tempfile.mkdtemp())
(d / "c.json").write_text(json.dumps(catalog), encoding="utf-8")
(d / "n.json").write_text(json.dumps(counts), encoding="utf-8")
(d / "s.json").write_text(json.dumps(state), encoding="utf-8")
r = subprocess.run([sys.executable, str(ROOT / "tools" / "build_health.py"), "--catalog", str(d / "c.json"),
                    "--counts", str(d / "n.json"), "--state", str(d / "s.json"), "--json"],
                   capture_output=True, text=True, encoding="utf-8")
check("--json works end to end", r.returncode == 0 and json.loads(r.stdout)["summary"]["thin"] == 2, r.stdout + r.stderr)
r = subprocess.run([sys.executable, str(ROOT / "tools" / "build_health.py"), "--catalog", str(d / "c.json"),
                    "--out", str(d / "h.md")], capture_output=True, text=True, encoding="utf-8")
check("works with no counts and no state", r.returncode == 0 and (d / "h.md").is_file(), r.stdout + r.stderr)
print()
if FAILURES:
    print(f"{len(FAILURES)} فشل: " + ", ".join(FAILURES)); sys.exit(1)
print("كل فحوص صفحة الصحة نجحت")

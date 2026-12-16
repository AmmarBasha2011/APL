"""tools/catalog_deps_scan.py: تحليل الـrequires، وحدود الفحص، ومسار "ما كملش".

Usage:  python tests/test_catalog_deps_scan.py
"""
import io
import json
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import catalog_deps_scan as scan  # noqa: E402

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

F = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "\n" + str(detail)[:400]))
    if not ok:
        F.append(name)


# --- parse_requirement
check("plain name", scan.parse_requirement("chromadb") == ("chromadb", None))
check("extras are dropped", scan.parse_requirement("chromadb[fast]>=0.4") == ("chromadb", None))
check("exact pin is kept", scan.parse_requirement("pymongo==4.6.1") == ("pymongo", "4.6.1"))
check("pin with extras", scan.parse_requirement("uamqp[pg]==1.6.0") == ("uamqp", "1.6.0"))
check("empty entry is ignored", scan.parse_requirement("") is None)
check("specifier without a pin stays name-only", scan.parse_requirement("requests>=2,<3") == ("requests", None))

# --- report: the scope has to be stated, not implied
rows = [{"name": "a", "repo": "o/apl-a", "title": "t"}, {"name": "b", "repo": "o/apl-b", "title": "t"}]
requirements = {("chromadb", None): {"o/apl-a"}, ("pymongo", "4.6.1"): {"o/apl-b"}}
lines = scan.report(rows, 2, requirements, {}, {}, {"chromadb": {"GHSA-1", "GHSA-2"}}, None)
text = "\n".join(lines)
check("report says what is not covered", "التبعيات غير المباشرة" in text and "الإصدار" in text)
check("report counts declared distributions", "حزم معلنة: 2" in text)
check("report counts packages with advisories", "حزم ليها تنبيهات معروفة: 1 من 2" in text)
check("report counts advisories", "إجمالي التنبيهات: 2" in text)

work = Path(tempfile.mkdtemp(prefix="apldeps"))
catalog = work / "libraries.json"
catalog.write_text(json.dumps(rows), encoding="utf-8")
known = work / "known.json"
known.write_text(json.dumps({"known_missing": []}), encoding="utf-8")


def run(**overrides):
    argv = ["--catalog", str(catalog), "--known", str(known), "--summary", str(work / "summary.md")]
    with mock.patch.object(scan, "collect", return_value=overrides.get("collect", (requirements, {}, {}))), \
         mock.patch.object(scan, "ask_osv", return_value=overrides.get("osv", ({}, None))):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = scan.main(argv)
    return code, buffer.getvalue()


# --- the three outcomes
code, text = run()
check("a complete scan passes even with advisories", code == 0, text[-400:])

code, text = run(osv=({}, "OSV batch 3 failed: HTTP 429"))
check("an OSV failure fails the job instead of passing", code == 2, text[-400:])
check("an OSV failure is named in the output", "HTTP 429" in text and "ما كملش" in text, text[-600:])

code, text = run(collect=(requirements, {"o/apl-b": "HTTP 404"}, {}))
check("a missing manifest fails the job", code == 2, text[-400:])
check("a missing manifest is named", "o/apl-b" in text, text[-600:])

known.write_text(json.dumps({"known_missing": [{"repo": "o/apl-b", "reason": "اتشال عن قصد"}]}), encoding="utf-8")
code, text = run(collect=(requirements, {"o/apl-b": "HTTP 404"}, {}))
check("a manifest recorded as removed does not fail the job", code == 0, text[-400:])

check("the step summary is written", (work / "summary.md").exists()
      and "ثغرات حزم الكتالوج" in (work / "summary.md").read_text(encoding="utf-8"))

print()
if F:
    print(f"{len(F)} فشل: " + ", ".join(F))
    sys.exit(1)
print("كل فحوص فحص ثغرات الكتالوج نجحت")

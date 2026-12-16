"""tools/catalog_deps_scan.py: تحليل الـrequires، حدود الفحص، ومسار "ما كملش".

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

# --- the queries: one per distribution, version-scoped and by name
versions = {"chromadb": ("chromadb", "1.5.9"), "pymongo": ("pymongo", "4.20.3")}
check("versioned query carries the version",
      {"package": {"name": "chromadb", "ecosystem": "PyPI"}, "version": "1.5.9"}
      in scan.versioned_queries(versions))
check("named query has no version",
      all("version" not in query for query in scan.named_queries(versions)))

# --- report: the scope has to be stated, not implied
rows = [{"name": "a", "repo": "o/apl-a", "title": "t"}, {"name": "b", "repo": "o/apl-b", "title": "t"}]
requirements = {("chromadb", None): {"o/apl-a"}, ("pymongo", None): {"o/apl-b"}}
lines = scan.report(rows, 2, requirements, {}, {}, versions, set(), {},
                    {"chromadb": {"GHSA-1", "GHSA-2"}}, {"chromadb": {"GHSA-1", "GHSA-2"}, "pymongo": {"GHSA-3"}},
                    [])
text = "\n".join(lines)
check("report says what is not covered", "التبعيات غير المباشرة" in text and "الإصدارات القديمة" in text)
check("report counts declared distributions", "حزم معلنة: 2" in text)
check("report gives the today number first", "2 تنبيه على آخر إصدار، في 1 حزمة" in text, text)
check("report keeps the all-versions figure as the comparison", "في كل الإصدارات: 3" in text, text)
check("report names distributions PyPI does not have",
      "حزم مش موجودة على PyPI" in "\n".join(scan.report(rows, 2, requirements, {}, {}, {}, {"ghost"}, {},
                                                       {}, {}, [])))

work = Path(tempfile.mkdtemp(prefix="apldeps"))
catalog = work / "libraries.json"
catalog.write_text(json.dumps(rows), encoding="utf-8")
known = work / "known.json"
known.write_text(json.dumps({"known_missing": []}), encoding="utf-8")


def run(**overrides):
    argv = ["--catalog", str(catalog), "--known", str(known), "--summary", str(work / "summary.md")]
    patches = [
        mock.patch.object(scan, "collect", return_value=overrides.get("collect", (requirements, {}, {}))),
        mock.patch.object(scan, "resolve_latest", return_value=overrides.get("resolve", (versions, set(), {}))),
        mock.patch.object(scan, "ask_osv", side_effect=overrides.get("osv", [({}, None), ({}, None)])),
    ]
    for patch in patches:
        patch.start()
    try:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = scan.main(argv)
    finally:
        for patch in patches:
            patch.stop()
    return code, buffer.getvalue()


# --- the outcomes
code, text = run()
check("a complete scan passes even with advisories", code == 0, text[-400:])

code, text = run(osv=[({}, "OSV batch 3 failed: HTTP 429"), ({}, None)])
check("an OSV failure fails the job instead of passing", code == 2, text[-400:])
check("an OSV failure is named in the output", "HTTP 429" in text and "ما كملش" in text, text[-600:])

code, text = run(resolve=(versions, set(), {"ghost": "network: URLError"}))
check("a PyPI failure fails the job", code == 2, text[-400:])
check("a PyPI failure is named", "ghost" in text, text[-600:])

code, text = run(resolve=(versions, {"ghost"}, {}))
check("a distribution PyPI does not have is reported, not failed", code == 0, text[-400:])
check("an absent distribution is named", "ghost" in text, text[-800:])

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

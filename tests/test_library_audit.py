"""تدقيق ثغرات الحزم: حزمة فيها ثغرة معروفة لازم تبان في التقرير.

الفاحص في CI بيفحص ريبو APL نفسه؛ الأمر ده بيفحص الحزم اللي جت مع المكتبات
المسطّبة على الجهاز. الاختبار بيستخدم عيّنة ثابتة (رد OSV جاهز ونسخ مكتوبة
في ملف) عشان مايحتاجش نت ولا قاعدة ثغرات حقيقية.

Usage:  python tests/test_library_audit.py
"""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from support import clean_text, utf8_streams  # noqa: E402

utf8_streams()

FAILURES = []
CHECKS = []


def check(name, condition, detail=""):
    CHECKS.append(name)
    if condition:
        print("PASS  " + name)
    else:
        FAILURES.append(name)
        print("FAIL  " + name + ("\n" + clean_text(detail) if detail else ""))


def make_library(folder: Path, name: str, requires: list):
    """A library folder exactly as the package manager installs it."""
    target = folder / name
    target.mkdir(parents=True)
    meta = {"name": name, "version": "1.0.0", "title": "مكتبة تجريبية",
            "entry": f"{name}_funcs.py", "requires": requires, "libraries": []}
    (target / "apl-library.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    (target / f"{name}_funcs.py").write_text('"""Demo library."""\n', encoding="utf-8")


def main():
    from core import library_audit

    work = Path(tempfile.mkdtemp(prefix="apl-audit-"))
    libraries = work / "libraries"
    make_library(libraries, "weblib", ["requests", "urllib3"])
    make_library(libraries, "tablelib", ["tabulate", "os", "json"])
    os.environ["APL_LIBRARIES"] = str(libraries)
    os.environ["APL_HOME"] = str(work / "home")

    # --- the fixed sample ------------------------------------------------
    versions = work / "versions.json"
    versions.write_text(json.dumps({"requests": "2.0.0", "urllib3": "1.24", "tabulate": "0.9.0"}),
                        encoding="utf-8")
    os.environ["APL_AUDIT_VERSIONS"] = str(versions)

    fixtures = work / "osv.json"
    # إجابة لكل حزمة، زي ما OSV بترجّع إجابة لكل سؤال: العيّنة بتتحط بالاسم
    # مش بترتيب، فالاختبار مايعتمدش على ترتيب الحزم.
    fixtures.write_text(json.dumps({
        library_audit.OSV_URL: {"by_package": {
            "requests": {"vulns": [{"id": "GHSA-xxxx-xxxx-xxxx", "aliases": ["CVE-2018-18074"],
                                    "summary": "Requests sends the Authorization header on redirect"}]},
            "urllib3": {"vulns": [{"id": "GHSA-yyyy-yyyy-yyyy", "aliases": [],
                                   "summary": "urllib3 certificate verification bypass"}]},
            "tabulate": {},
        }}
    }), encoding="utf-8")
    os.environ["APL_OSV_FIXTURES"] = str(fixtures)

    try:
        # --- which packages, and who pulled them -------------------------
        per_library = library_audit.libraries()
        check("libraries reads what each installed library requires",
              per_library.get("weblib") == ["requests", "urllib3"], json.dumps(per_library))
        wanted = library_audit.specs(per_library)
        check("specs names the pip packages", "requests" in wanted and "urllib3" in wanted,
              json.dumps(wanted))
        check("specs remembers which library pulled each package",
              wanted.get("requests") == ["weblib"], json.dumps(wanted))
        check("specs drops the standard library", "os" not in wanted and "json" not in wanted,
              json.dumps(wanted))

        # --- the report --------------------------------------------------
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            code = library_audit.main([])
        text = clean_text(out.getvalue())
        check("the audit runs", code == 0, text)
        check("a package with a known vulnerability shows up in the report",
              "GHSA-xxxx-xxxx-xxxx" in text and "requests 2.0.0" in text, text)
        check("the report names the CVE alias", "CVE-2018-18074" in text, text)
        check("the report names the library that pulled the package",
              "جت مع: weblib" in text, text)
        check("a second vulnerable package is reported too",
              "GHSA-yyyy-yyyy-yyyy" in text, text)
        check("a clean package is not reported as vulnerable",
              "tabulate" not in text, text)
        check("the report says a vulnerability is in the package, not proof of an exploit",
              "مش معناها إن برنامجك بيستغلها" in text, text)
        check("the report points at the update command", "عمار مكتبة تحقق" in text, text)

        # --- one library only --------------------------------------------
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            code = library_audit.main(["tablelib"])
        text = clean_text(out.getvalue())
        check("a single library can be audited alone",
              code == 0 and "weblib" not in text and "GHSA" not in text, text)

        # --- a package that is not installed -----------------------------
        versions.write_text(json.dumps({"requests": "2.0.0"}), encoding="utf-8")
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            code = library_audit.main([])
        text = clean_text(out.getvalue())
        check("a package that is not installed is named, not guessed",
              code == 0 and "مش مسطّبة" in text and "urllib3" in text, text)

        # --- machine output ----------------------------------------------
        versions.write_text(json.dumps({"requests": "2.0.0", "urllib3": "1.24",
                                        "tabulate": "0.9.0"}), encoding="utf-8")
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            code = library_audit.main(["--json"])
        payload = json.loads(out.getvalue() or "{}")
        rows = {row["package"]: row for row in payload.get("packages") or []}
        check("--json reports the same finding",
              payload.get("vulnerable") == 2
              and rows.get("requests", {}).get("vulns", [{}])[0].get("id") == "GHSA-xxxx-xxxx-xxxx",
              out.getvalue())

        # --- strict mode -------------------------------------------------
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            strict_code = library_audit.main(["--صارم"])
        check("--صارم exits 1 when something is vulnerable", strict_code == 1, str(strict_code))

        # --- no network --------------------------------------------------
        os.environ.pop("APL_OSV_FIXTURES", None)
        os.environ["APL_OSV_URL"] = "http://127.0.0.1:1/v1/querybatch"
        real_url = library_audit.OSV_URL
        library_audit.OSV_URL = "http://127.0.0.1:1/v1/querybatch"
        err = io.StringIO()
        try:
            with redirect_stdout(io.StringIO()), redirect_stderr(err):
                code = library_audit.main([])
        finally:
            library_audit.OSV_URL = real_url
            os.environ.pop("APL_OSV_URL", None)
        check("a network failure says so instead of pretending everything is clean",
              code == 1 and "مش قادر أكلّم قاعدة الثغرات" in clean_text(err.getvalue()),
              err.getvalue())

        # --- nothing installed -------------------------------------------
        empty = work / "empty"
        empty.mkdir()
        os.environ["APL_LIBRARIES"] = str(empty)
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            code = library_audit.main([])
        check("no installed libraries is said plainly",
              code == 1 and "مفيش مكتبات مسطّبة" in clean_text(err.getvalue()), err.getvalue())
    finally:
        for name in ("APL_LIBRARIES", "APL_HOME", "APL_AUDIT_VERSIONS", "APL_OSV_FIXTURES"):
            os.environ.pop(name, None)

    print()
    print(f"{len(CHECKS) - len(FAILURES)}/{len(CHECKS)} library audit checks passed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())

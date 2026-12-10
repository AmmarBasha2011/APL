"""تدقيق ثغرات الحزم: الحزم اللي جت مع المكتبات المثبتة، وفيها ثغرة معروفة ولا لأ.

فاحص الثغرات في CI (`.github/workflows/osv-scanner.yml`) بيفحص ريبو APL نفسه.
الأمر ده بيفحص اللي بيتسطّب على جهاز المستخدم: بيقرا `requires` بتاع كل مكتبة
مثبتة، بيحوّلها لأسماء pip زي ما التسطيب بيعمل، بيشوف النسخة المسطّبة فعلاً،
وبيسأل قاعدة OSV (api.osv.dev) على كل (حزمة، نسخة).

الفحص بيحكي عن حزم، مش عن كود المستخدم: وجود ثغرة في حزمة معناه إن الحزمة دي
فيها مشكلة معروفة، مش إن برنامج المستخدم بيستغلها. الرسالة بتقول كده عشان
الحدود تبقى واضحة.

الاختبارات بتشتغل من غير نت: `APL_OSV_FIXTURES` ملف فيه الرد الجاهز، و
`APL_AUDIT_VERSIONS` ملف فيه النسخ بدل ما يتقرا من الجهاز.
"""
from __future__ import annotations

import importlib.metadata
import json
import os
import sys
import urllib.request
from pathlib import Path

OSV_URL = "https://api.osv.dev/v1/querybatch"
MAX_PER_QUERY = 1000

HELP = """عمار مكتبة ثغرات — حزم Python اللي جت مع المكتبات المثبتة، وفيها ثغرة معروفة ولا لأ

  عمار مكتبة ثغرات                 كل المكتبات المثبتة
  عمار مكتبة ثغرات <اسم مكتبة>      مكتبة واحدة
  --json                           مخرَج للبرامج
  --صارم                           خروج بكود 1 لو فيه ثغرة (للاستخدام في CI)

الفحص بيسأل قاعدة OSV العامة (api.osv.dev) على كل حزمة بنسختها.
وجود ثغرة معناه إن الحزمة فيها مشكلة معروفة، مش إن برنامجك بيستغلها.
"""


def home():
    """مجلد إعدادات APL: المكتبات المسطّبة وقفلها."""
    override = os.environ.get("APL_HOME")
    if override:
        return Path(override)
    return Path.home() / ".apl"


def libraries(home_path=None, only=None):
    """المكتبات المثبتة و`requires` بتاعها: {اسم المكتبة: [حزم]}."""
    from core.libraries.registry import library_home
    folder = Path(home_path or library_home())
    found = {}
    for config in sorted(folder.glob("*/apl-library.json")):
        name = config.parent.name
        if only and name != only:
            continue
        try:
            meta = json.loads(config.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        found[name] = list(meta.get("requires") or [])
    return found


def specs(per_library):
    """{اسم pip: [المكتبات اللي جابت الحزمة]} من `requires` كل مكتبة."""
    from core.pipnames import pip_requirements
    wanted = {}
    for library, requires in (per_library or {}).items():
        for spec in pip_requirements(requires):
            name = _package_name(spec)
            if not name:
                continue
            wanted.setdefault(name, [])
            if library not in wanted[name]:
                wanted[name].append(library)
    return {name: sorted(items) for name, items in sorted(wanted.items())}


def _package_name(spec):
    """اسم الحزمة من غير إصدار ولا extras: `requests>=2` -> `requests`."""
    text = str(spec or "").strip()
    for mark in ("==", ">=", "<=", "~=", "!=", ">", "<", "[", ";", " "):
        text = text.split(mark)[0]
    return text.strip()


def installed_versions():
    """{اسم الحزمة: النسخة المسطّبة}، أو من ملف عيّنة لو `APL_AUDIT_VERSIONS` متظبّط."""
    fixtures = os.environ.get("APL_AUDIT_VERSIONS")
    if fixtures:
        try:
            data = json.loads(Path(fixtures).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return {str(name).lower(): str(version) for name, version in (data or {}).items()}
    return {}


def version_of(name):
    """النسخة المسطّبة من الحزمة، أو None لو مش مسطّبة."""
    sample = installed_versions()
    if sample:
        return sample.get(name.lower())
    try:
        return importlib.metadata.version(name)
    except Exception:  # noqa: BLE001 - حزمة مش مسطّبة مش خطأ
        return None


def _fixtures():
    return os.environ.get("APL_OSV_FIXTURES") or ""


def query(queries, timeout=20):
    """اسأل OSV على مجموعة (حزمة، نسخة). بيرجّع قايمة نتايج بنفس الترتيب.

    الاختبارات بتحط `APL_OSV_FIXTURES` بملف {url: رد} بدل ما تكلّم الشبكة.
    """
    if not queries:
        return []
    payload = json.dumps({"queries": queries}).encode("utf-8")
    fixtures = _fixtures()
    if fixtures:
        try:
            data = json.loads(Path(fixtures).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise ValueError(f"ملف الإجابات مش مقروء: {fixtures}")
        if OSV_URL not in data:
            raise LookupError(f"مفيش إجابة لـ{OSV_URL}")
        entry = data[OSV_URL] or {}
        if "by_package" in entry:
            # عيّنة ثابتة بشكل تاني: إجابة لكل حزمة. بنرجّعها بترتيب السؤال
            # نفسه، زي ما OSV بيعمل، عشان الاختبار مايعتمدش على ترتيب ثابت.
            table = entry.get("by_package") or {}
            return [table.get(query["package"]["name"], {}) for query in queries]
        return list(entry.get("results") or [])
    request = urllib.request.Request(
        OSV_URL, data=payload,
        headers={"Content-Type": "application/json", "User-Agent": "APL-library-audit"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = json.loads(response.read().decode("utf-8"))
    return list((body or {}).get("results") or [])


def audit(per_library, only=None):
    """قايمة نتايج: {package, version, libraries, vulns} لكل حزمة مسطّبة."""
    wanted = specs(per_library)
    rows, queries, order = [], [], []
    for name, pulled_by in wanted.items():
        version = version_of(name)
        if not version:
            rows.append({"package": name, "version": None, "libraries": pulled_by, "vulns": [],
                         "note": "مش مسطّبة"})
            continue
        order.append({"package": name, "version": version, "libraries": pulled_by})
        queries.append({"package": {"name": name, "ecosystem": "PyPI"}, "version": version})
    results = query(queries) if queries else []
    for item, result in zip(order, results):
        vulns = []
        for found in (result or {}).get("vulns") or []:
            vulns.append({"id": found.get("id") or "",
                          "aliases": list(found.get("aliases") or []),
                          "summary": (found.get("summary") or "").strip()})
        rows.append({**item, "vulns": vulns})
    return rows


def main(argv):
    args = list(argv)
    if any(item in ("-h", "--help", "مساعدة") for item in args):
        print(HELP)
        return 0
    as_json = "--json" in args
    strict = "--صارم" in args or "--strict" in args
    plain = [item for item in args if not item.startswith("-")]
    only = plain[0] if plain else None
    per_library = libraries(only=only)
    if not per_library:
        message = (f'مفيش مكتبة اسمها {only} مسطّبة.' if only
                   else 'مفيش مكتبات مسطّبة. نزّل مكتبة الأول: عمار مكتبة تحميل <اسم>')
        print(message, file=sys.stderr)
        return 1
    try:
        rows = audit(per_library, only=only)
    except (OSError, ValueError, LookupError) as error:
        print(f'مش قادر أكلّم قاعدة الثغرات ({OSV_URL}): {error}', file=sys.stderr)
        print('  لو مفيش نت: جرّب تاني لما النت يرجع.', file=sys.stderr)
        return 1
    found = [row for row in rows if row.get("vulns")]
    missing = [row for row in rows if row.get("version") is None]
    if as_json:
        print(json.dumps({"checked": len(rows), "vulnerable": len(found),
                          "packages": rows}, ensure_ascii=False, indent=2))
    else:
        _print_report(rows, found, missing, len(per_library))
    if strict and found:
        return 1
    return 0


def _print_report(rows, found, missing, library_count):
    print(f'اتفحصت {len(rows)} حزمة جت مع {library_count} مكتبة مسطّبة، من قاعدة OSV.')
    if not found:
        print('مفيش ثغرات معروفة في الحزم دي.')
    else:
        print()
        print(f'ثغرات معروفة ({sum(len(row["vulns"]) for row in found)}):')
        for row in found:
            for vuln in row["vulns"]:
                extra = ''
                if vuln["aliases"]:
                    extra = ' (' + '، '.join(vuln["aliases"]) + ')'
                print(f'  {row["package"]} {row["version"]} — {vuln["id"]}{extra}')
                if vuln["summary"]:
                    print(f'      {vuln["summary"]}')
                print('      جت مع: ' + '، '.join(row["libraries"]))
    if missing:
        print()
        print('حزم مش مسطّبة عندك، فمش ممكن تتفحص: ' + '، '.join(row["package"] for row in missing))
    print()
    print('الثغرة في الحزمة مش معناها إن برنامجك بيستغلها: دي مشكلة معروفة في الحزمة نفسها.')
    if found:
        print('أمر التحديث: عمار مكتبة تحقق <اسم المكتبة>')


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

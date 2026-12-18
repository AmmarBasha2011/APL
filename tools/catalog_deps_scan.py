#!/usr/bin/env python3
"""فحص ثغرات الحزم اللي الكتالوج بيعتمد عليها.

كل صف في data/libraries.json بيشاور على ريبو ملف المكتبة (apl-<name>)، والحزم
اللي بيتطلب تثبيتها مكتوبة في apl-library.json جوه الريبو ده (المفتاح requires).
السكربت بيقرأ الكتالوج، بيجيب requires بتاع كل مكتبة، وبياخد آخر إصدار من كل حزمة
على PyPI، وبيسأل OSV عن الإصدارات دي تحديدًا. وبيسأل كمان بالاسم من غير إصدار
عشان يفضل عارف إجمالي التنبيهات المعروفة على الحزم دي.

اللي الفحص ده بيشوفه:
  - الحزم المعلنة صريح في requires، وآخر إصدار من كل واحدة على PyPI.
اللي مش بيشوفه:
  - التبعيات غير المباشرة (اللي الحزم دي نفسها بتجرها). مش مغطاة هنا.
  - الكود نفسه، ولا إذا كان الوورد العربي بيستخدم الحزمة بشكل آمن.
  - الكتالوج مش بيثبّت إصدارات، فـ"آخر إصدار" هو اللي مستخدم هيثبته النهاردة؛
    لو مكتبة اتثبتت قبل كده عند حد بإصدار قديم، الفحص ده مش بيقوله.

الفحص تقرير مش بوابة على التنبيهات: كتالوج فيه 7643 حزمة هيلاقي آلاف التنبيهات
المعروفة، وبوابات على كده بتبقى حمرا على طول ومحدش بيقراها. اللي بيفشّل الـjob
هو إن الفحص نفسه ما كملش: OSV رفض أو عمل rate limit، أو PyPI ما رضيش يرد، أو
ملف مكتبة ما اتقراش، أو مكتبة ملفها مش موجود. ساعتها بيخرج بكود 2 وبيسرد الأسماء،
عشان ما يعدّيش بصمت كإنه نجح.

    python tools/catalog_deps_scan.py [--limit N] [--jobs N]
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = "https://raw.githubusercontent.com/{repo}/main/apl-library.json"
PYPI = "https://pypi.org/pypi/{name}/json"
PYPI_VERSION = "https://pypi.org/pypi/{name}/{version}/json"
SIMPLE = "https://pypi.org/simple/{name}/"
OSV_BATCH = "https://api.osv.dev/v1/querybatch"
OSV_VULN = "https://api.osv.dev/v1/vulns/{id}"
OSV_CHUNK = 1000
UA = "apl-catalog-deps-scan/1.1"
TOP = 30

FIXTURES = os.environ.get("APL_DEPS_FIXTURES")
_FIXTURES = None


def fixture(url):
    """الرد المسجّل لـurl من ملف APL_DEPS_FIXTURES، أو None لو مفيش.

    الفحص بيسأل PyPI وOSV على الشبكة، والاختبار لازم يشغّله من غير شبكة. الملف
    JSON من url لرد، والمفتاح "*" بيرد على أي url مش مسجّل (فمفيش نداء شبكة
    بيعدّي بالغلط). في التشغيل العادي المتغير مش موجود، والسلوك زي ما هو.
    """
    global _FIXTURES
    if not FIXTURES:
        return None
    if _FIXTURES is None:
        _FIXTURES = json.loads(Path(FIXTURES).read_text(encoding="utf-8"))
    if url in _FIXTURES:
        return _FIXTURES[url]
    return _FIXTURES.get("*")


SPEC = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:\[[^\]]*\])?\s*(.*)$")
PIN = re.compile(r"==\s*([0-9][^\s,;]*)")


def parse_requirement(text):
    """'chromadb[fast]>=0.4' -> ('chromadb', None); 'pymongo==4.6.1' -> ('pymongo', '4.6.1')."""
    found = SPEC.match(text or "")
    if not found:
        return None
    name, rest = found.group(1), found.group(2) or ""
    pinned = PIN.search(rest)
    return name, (pinned.group(1) if pinned else None)


def fetch_json(url, timeout, retries=3, retry_on=(429, 500, 502, 503, 504)):
    """Return (payload, None) or (None, reason). Retries the codes that mean 'ask again'."""
    recorded = fixture(url)
    if recorded is not None:
        return recorded, None
    for attempt in range(retries):
        request = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:  # nosec B310 - fixed https:// endpoint
                return json.loads(response.read().decode("utf-8")), None
        except urllib.error.HTTPError as error:
            if error.code in retry_on and attempt < retries - 1:
                time.sleep(2 ** attempt * 3)
                continue
            return None, f"HTTP {error.code}"
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            if attempt < retries - 1:
                time.sleep(2 ** attempt * 3)
                continue
            return None, f"network: {error.__class__.__name__}"
        except ValueError:
            return None, "not JSON"
    return None, "gave up"


def collect(rows, jobs, timeout, limit=None):
    """Fetch every wrapper manifest. Returns (requirements, missing, unreadable)."""
    wanted = rows[:limit] if limit else rows
    requirements = {}
    missing = {}
    unreadable = {}

    def one(row):
        repo = row["repo"]
        payload, reason = fetch_json(RAW.format(repo=repo), timeout)
        if payload is None:
            return repo, None, reason
        requires = payload.get("requires")
        if not isinstance(requires, list):
            return repo, None, "no requires list"
        return repo, requires, None

    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        for repo, requires, reason in pool.map(one, wanted):
            if reason is None:
                for entry in requires:
                    parsed = parse_requirement(entry)
                    if parsed:
                        requirements.setdefault(parsed, set()).add(repo)
            elif reason.startswith("HTTP 404"):
                missing[repo] = reason
            else:
                unreadable[repo] = reason
    return requirements, missing, unreadable


def simple_index_files(name, timeout):
    """عدد ملفات الإصدارات في فهرس PyPI البسيط، أو None لو المشروع مش موجود.

    لازم كده لأن PyPI بيرجع 404 من JSON لمشاريع موجودة أصلًا بس مفيهاش ملفات
    (زي b3-prosaic-runtime)، ولو اعتمدنا على JSON بس هنقول "مش موجودة" وهي
    موجودة. الفرق مهم: "مش موجودة" تقرير، و"موجودة ومفيش ملفات" فحص ما كملش.
    """
    recorded = fixture(SIMPLE.format(name=name))
    if isinstance(recorded, str):
        return recorded.count("href=")
    request = urllib.request.Request(SIMPLE.format(name=name), headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # nosec B310 - fixed https:// simple index
            body = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return None if error.code == 404 else -1
    except (urllib.error.URLError, TimeoutError, OSError):
        return -1
    return body.count("href=")


def resolve_latest(requirements, jobs, timeout):
    """آخر إصدار لكل حزمة على PyPI.

    Returns (versions, absent, unusable, failed). versions maps declared name ->
    (canonical name, version); absent is the set of names PyPI does not have at
    all; unusable maps a name to why PyPI answered but nothing is installable
    (a broken catalog row, reported but not a scan failure); failed maps a name
    to a network or API problem, which is a scan failure.
    """
    names = sorted({name for name, _ in requirements})
    versions = {}
    absent = set()
    unusable = {}
    failed = {}

    def one(name):
        payload, reason = fetch_json(PYPI.format(name=name), timeout)
        if payload is None:
            if reason == "HTTP 404":
                files = simple_index_files(name, timeout)
                if files is None:
                    return name, None, "absent"
                if files <= 0:
                    return name, None, "unusable: no release files on PyPI"
                return name, None, "unusable: PyPI lists files but the JSON API answers 404"
            return name, None, reason
        info = payload.get("info") or {}
        version = info.get("version")
        if not version:
            return name, None, "no version in the PyPI answer"
        return name, (info.get("name") or name, version), None

    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        for name, resolved, reason in pool.map(one, names):
            if resolved is None:
                if reason == "absent":
                    absent.add(name)
                elif reason.startswith("unusable: "):
                    unusable[name] = reason.split(": ", 1)[1]
                else:
                    failed[name] = reason
            else:
                versions[name] = resolved
    return versions, absent, unusable, failed


def ask_osv(queries, timeout):
    """Query OSV in batches of 1000. Returns (advisories, error)."""
    advisories = {}
    for start in range(0, len(queries), OSV_CHUNK):
        chunk = queries[start:start + OSV_CHUNK]
        body = json.dumps({"queries": chunk}).encode("utf-8")
        recorded = fixture(OSV_BATCH)
        payload = recorded if isinstance(recorded, dict) else None
        for attempt in range(4):
            if payload is not None:
                break
            request = urllib.request.Request(
                OSV_BATCH, data=body, headers={"Content-Type": "application/json", "User-Agent": UA}
            )
            try:
                with urllib.request.urlopen(request, timeout=timeout * 3) as response:  # nosec B310 - fixed https:// OSV endpoint
                    payload = json.loads(response.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as error:
                if error.code in (429, 500, 502, 503, 504) and attempt < 3:
                    time.sleep(2 ** attempt * 5)
                    continue
                return advisories, f"OSV batch {start // OSV_CHUNK} failed: HTTP {error.code}"
            except (urllib.error.URLError, TimeoutError, OSError) as error:
                if attempt < 3:
                    time.sleep(2 ** attempt * 5)
                    continue
                return advisories, f"OSV batch {start // OSV_CHUNK} failed: {error.__class__.__name__}"
            except ValueError:
                return advisories, f"OSV batch {start // OSV_CHUNK} returned invalid JSON"
        if payload is None:
            return advisories, f"OSV batch {start // OSV_CHUNK} failed"

        for query, result in zip(chunk, payload.get("results", [])):
            for vuln in result.get("vulns", []) or []:
                package = query["package"]["name"]
                advisories.setdefault(package, set()).add(vuln.get("id", "?"))
    return advisories, None


def versioned_queries(versions):
    return [{"package": {"name": canonical, "ecosystem": "PyPI"}, "version": version}
            for canonical, version in sorted(versions.values())]


def named_queries(versions):
    return [{"package": {"name": canonical, "ecosystem": "PyPI"}}
            for canonical, _ in sorted(versions.values())]


def version_key(value):
    return [int(part) if str(part).isdigit() else 0 for part in re.split(r"[.\-+]", str(value))[:4]]


def advisory_fixed_versions(ids, timeout):
    """الإصدارات المصلّحة اللي التنبيه نفسه بيقولها، لـPyPI بس."""
    def one(vid):
        payload, _ = fetch_json(OSV_VULN.format(id=vid), timeout)
        fixed = set()
        if payload:
            for affected in payload.get("affected", []):
                if (affected.get("package") or {}).get("ecosystem") != "PyPI":
                    continue
                for entry in affected.get("ranges", []):
                    for event in entry.get("events", []):
                        candidate = event.get("fixed")
                        if candidate and re.match(r"^\d", str(candidate)):
                            fixed.add(str(candidate))
        return vid, sorted(fixed)

    ids = sorted(ids)
    if not ids:
        return {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(12, len(ids))) as pool:
        return dict(pool.map(one, ids))


def fix_status(current, versions, fixed_by_id, timeout):
    """لكل حزمة فيها تنبيه على آخر إصدار: فيه إصلاح ينفع يتثبّت؟

    بيفرّق بين تلات حالات، لأن الفرق بينهم هو اللي بيوقّع اللي بيقرأ التقرير في
    ساعة بحث عن ترقية مش موجودة:
      installable  — إصدار مصلّح أحدث من الحالي وموجود فعلاً على PyPI
      named-missing — التنبيه بيسمّي إصدار مصلّح، والإصدار ده مش على PyPI
      none          — مفيش إصدار مصلّح معلن
    """
    by_canonical = {canonical: version for canonical, version in versions.values()}
    status = {}
    for package, ids in current.items():
        now = by_canonical.get(package)
        candidates = sorted({fix for vid in ids for fix in fixed_by_id.get(vid, [])},
                            key=version_key, reverse=True)
        newer = [fix for fix in candidates if now and version_key(fix) > version_key(now)]
        if not newer:
            status[package] = ("none", None)
            continue
        for candidate in newer:
            payload, _ = fetch_json(PYPI_VERSION.format(name=package, version=candidate), timeout)
            if payload is not None:
                status[package] = ("installable", candidate)
                break
        else:
            status[package] = ("named-missing", newer[0])
    return status


def load_known(path):
    """مكتبات اتشالت من الكتالوج عن قصد، فملفها مش موجود."""
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {item["repo"]: item.get("reason", "") for item in data.get("known_missing", [])}


def report(rows, read_ok, requirements, missing, unreadable, versions, absent, failed,
           current, all_versions, errors, fixes=None, unusable=None):
    lines = ["## ثغرات حزم الكتالوج", ""]
    lines.append("الفحص بيشوف: الحزم المعلنة صريح في requires لكل مكتبة في الكتالوج، "
                 "وبيسأل عن آخر إصدار من كل حزمة على PyPI.")
    lines.append("الفحص مش بيشوف: التبعيات غير المباشرة، ولا الكود، ولا الإصدارات القديمة "
                 "اللي حد يكون ثبّتها قبل كده.")
    lines.append("")
    lines.append(f"- صفوف الكتالوج: {len(rows)}")
    lines.append(f"- ملفات مكتبات اتقرأت: {read_ok}")
    lines.append(f"- حزم معلنة: {len(requirements)}")
    lines.append(f"- آخر إصدار اتحدد من PyPI: {len(versions)}")
    if absent:
        lines.append(f"- حزم مش موجودة على PyPI خالص: {len(absent)}")
    if errors:
        for message in errors:
            lines.append(f"- ما كملش: {message}")
    lines.append("")
    if current is not None:
        lines.append(f"**النهاردة:** {sum(len(ids) for ids in current.values())} تنبيه "
                     f"على آخر إصدار، في {len(current)} حزمة من {len(versions)}.")
    if all_versions is not None:
        lines.append(f"وللمقارنة، إجمالي التنبيهات المعروفة على الحزم دي في كل الإصدارات: "
                     f"{sum(len(ids) for ids in all_versions.values())} في {len(all_versions)} حزمة.")
    if fixes:
        installable = sorted(name for name, (kind, _) in fixes.items() if kind == "installable")
        named_missing = sorted((name, fix) for name, (kind, fix) in fixes.items() if kind == "named-missing")
        none_published = sorted(name for name, (kind, _) in fixes.items() if kind == "none")
        lines.append("")
        lines.append("**حالة الإصلاح لكل تنبيه على آخر إصدار:**")
        lines.append(f"- إصلاح أحدث موجود على PyPI: {len(installable)}"
                     + (f" - {', '.join(installable)}" if installable else ""))
        lines.append(f"- التنبيه بيسمّي إصدار مصلّح مش منشور على PyPI: {len(named_missing)}"
                     + (" - " + ", ".join(f"{name} {fix}" for name, fix in named_missing) if named_missing else ""))
        lines.append(f"- مفيش إصدار مصلّح معلن: {len(none_published)}")
        if not installable:
            lines.append("")
            lines.append("مفيش ترقية بتشيل أي تنبيه من دول: الإصلاح إما يستبدل المكتبة أو يبقى مقبول بقرار.")

    if unreadable:
        lines += ["", "### مكتبات ملفها ما اتقراش"]
        for repo, reason in sorted(unreadable.items()):
            lines.append(f"- {repo}: {reason}")
    if missing:
        lines += ["", "### مكتبات ملفها مش موجود (404)"]
        for repo, reason in sorted(missing.items()):
            lines.append(f"- {repo}: {reason}")
    if absent:
        lines += ["", "### حزم معلنة ومش موجودة على PyPI"]
        for name in sorted(absent):
            lines.append(f"- {name}")
    if unusable:
        # جملة واحدة مقسومة على سطرين: بتتجمّع في متغير عشان CodeQL ما يقراهاش
        # كـlist فيها فاصلة ناقصة (py/implicit-string-concatenation-in-list).
        unusable_note = (
            "الحزم دي مش هتتثبت، والصف بتاعها في الكتالوج محتاج قرار. "
            "الفحص نفسه كمل، فده تقرير مش فشل."
        )
        lines += ["", "### حزم معلنة على PyPI ومفيش لها ملفات تتنزّل", unusable_note]
        for name, reason in sorted(unusable.items()):
            lines.append(f"- {name}: {reason}")
    if failed:
        lines += ["", "### حزم ما اتسألش عنها PyPI"]
        for name, reason in sorted(failed.items()):
            lines.append(f"- {name}: {reason}")

    if current:
        lines += ["", f"### أكتر {TOP} حزمة فيها تنبيهات على آخر إصدار", "",
                  "| الحزمة | آخر إصدار | تنبيهات | الإصلاح |", "| --- | --- | --- | --- |"]
        ranked = sorted(current.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:TOP]
        by_canonical = {canonical: version for canonical, version in versions.values()}
        labels = {"installable": "يتثبّت", "named-missing": "مذكور ومش منشور", "none": "مفيش"}
        for package, ids in ranked:
            version = by_canonical.get(package, "?")
            kind, fix = (fixes or {}).get(package, ("none", None))
            label = labels.get(kind, kind) + (f" ({fix})" if kind == "installable" and fix else "")
            lines.append(f"| {package} | {version} | {len(ids)} | {label} |")
        lines += ["", "القايمة الكاملة (حزمة ← معرّفات التنبيهات) في اللوج بتاع الـjob."]
    return lines


def main(argv=None):
    # كونسول ويندوز بترميز cp1252 بيرمي UnicodeEncodeError على أول سطر عربي في
    # التقرير، والفحص بيكمل شغله ويموت على الطباعة. نفس الحل اللي باقي أدوات
    # الريبو بتستخدمه.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="فحص ثغرات حزم الكتالوج المعلنة.")
    parser.add_argument("--catalog", default=str(ROOT / "data/libraries.json"))
    parser.add_argument("--known", default=str(ROOT / "tools/catalog_deps_known.json"))
    parser.add_argument("--jobs", type=int, default=12)
    parser.add_argument("--timeout", type=float, default=20.0)
    parser.add_argument("--limit", type=int, default=0, help="اقتصر على أول N مكتبة (للتجربة)")
    parser.add_argument("--summary", default=os.environ.get("GITHUB_STEP_SUMMARY", ""))
    args = parser.parse_args(argv)

    rows = json.loads(Path(args.catalog).read_text(encoding="utf-8"))
    known_missing = load_known(Path(args.known))
    total = args.limit or len(rows)

    requirements, missing, unreadable = collect(rows, args.jobs, args.timeout, args.limit or None)
    read_ok = total - len(missing) - len(unreadable)
    print(f"catalog: {len(rows)} rows")
    print(f"manifests read: {read_ok} of {total}")
    print(f"declared distributions: {len(requirements)} "
          f"({sum(1 for _, v in requirements if v)} pinned, "
          f"{sum(1 for _, v in requirements if not v)} by name only)")

    versions, absent, unusable, failed = resolve_latest(requirements, args.jobs, args.timeout)
    print(f"latest versions from PyPI: {len(versions)} (absent {len(absent)}, "
          f"no files {len(unusable)}, unasked {len(failed)})")

    current = all_versions = None
    errors = []
    if versions:
        current, error = ask_osv(versioned_queries(versions), args.timeout)
        if error:
            errors.append(error)
            current = None
        all_versions, error = ask_osv(named_queries(versions), args.timeout)
        if error:
            errors.append(error)
            all_versions = None
    for message in errors:
        print(f"ERROR {message}")

    fixes = {}
    if current:
        fixed_by_id = advisory_fixed_versions({vid for ids in current.values() for vid in ids}, args.timeout)
        fixes = fix_status(current, versions, fixed_by_id, args.timeout)

    lines = report(rows, read_ok, requirements, missing, unreadable, versions, absent, failed,
                   current, all_versions, errors, fixes, unusable)
    print()
    print("\n".join(lines))
    if current:
        print()
        for package in sorted(current):
            print(f"{package}: {', '.join(sorted(current[package]))}")
    if args.summary:
        Path(args.summary).write_text("\n".join(lines) + "\n", encoding="utf-8")

    problems = list(errors)
    if unreadable:
        problems.append(f"{len(unreadable)} مكتبة ملفها ما اتقراش")
    unknown = {repo: reason for repo, reason in missing.items() if repo not in known_missing}
    if unknown:
        problems.append(f"{len(unknown)} مكتبة ملفها مش موجود ومش في السجل")
    if failed:
        problems.append(f"{len(failed)} حزمة PyPI ما رضيش يسأل عنها")

    print()
    if problems:
        print("FAIL " + "; ".join(problems))
        return 2
    print("OK الفحص كمل")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

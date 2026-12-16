#!/usr/bin/env python3
"""فحص ثغرات الحزم اللي الكتالوج بيعتمد عليها.

كل صف في data/libraries.json بيشاور على ريبو ملف المكتبة (apl-<name>)، والحزم
اللي بيتطلب تثبيتها مكتوبة في apl-library.json جوه الريبو ده (المفتاح requires).
السكربت بيقرأ الكتالوج، بيجيب requires بتاع كل مكتبة، وبيسأل OSV عن الحزم دي.

اللي الفحص ده بيشوفه:
  - الحزم المعلنة صريح في requires، لكل مكتبة في الكتالوج.
اللي مش بيشوفه:
  - التبعيات غير المباشرة (اللي الحزم دي نفسها بتجرها). مش مغطاة هنا.
  - الكود نفسه، ولا إذا كان الوورد العربي بيستخدم الحزمة بشكل آمن.
  - الإصدار: كل الـrequires في الكتالوج بالاسم من غير تثبيت، فالسؤال بيتبعت
    بالاسم، والتنبيه معناه "الحزمة دي ليها تنبيه معروف"، مش "الإصدار اللي
    المستخدم هيثبته فيه الثغرة".

الفحص تقرير مش بوابة على التنبيهات: كتالوج فيه 7643 حزمة هيلاقي آلاف التنبيهات
المعروفة، وبوابات على كده بتبقى حمرا على طول ومحدش بيقراها. اللي بيفشّل الـjob
هو إن الفحص نفسه ما كملش: OSV رفض أو عمل rate limit، أو ملف مكتبة ما اتقراش،
أو مكتبة ملفها مش موجود. ساعتها بيخرج بكود 2 وبيسرد الأسماء، عشان ما يعدّيش
بصمت كإنه نجح.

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
OSV_BATCH = "https://api.osv.dev/v1/querybatch"
OSV_CHUNK = 1000
UA = "apl-catalog-deps-scan/1.0"
TOP = 30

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


def fetch_json(url, timeout):
    """Return (payload, None) or (None, reason)."""
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8")), None
    except urllib.error.HTTPError as error:
        return None, f"HTTP {error.code}"
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        return None, f"network: {error.__class__.__name__}"
    except ValueError:
        return None, "not JSON"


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


def ask_osv(requirements, timeout):
    """Query OSV for every declared distribution. Returns (advisories, error)."""
    queries = []
    for (name, version) in sorted(requirements):
        query = {"package": {"name": name, "ecosystem": "PyPI"}}
        if version:
            query["version"] = version
        queries.append(query)

    advisories = {}
    for start in range(0, len(queries), OSV_CHUNK):
        chunk = queries[start:start + OSV_CHUNK]
        body = json.dumps({"queries": chunk}).encode("utf-8")
        payload = None
        for attempt in range(4):
            request = urllib.request.Request(
                OSV_BATCH, data=body, headers={"Content-Type": "application/json", "User-Agent": UA}
            )
            try:
                with urllib.request.urlopen(request, timeout=timeout * 3) as response:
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


def load_known(path):
    """مكتبات اتشالت من الكتالوج عن قصد، فملفها مش موجود."""
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {item["repo"]: item.get("reason", "") for item in data.get("known_missing", [])}


def report(rows, read_ok, requirements, missing, unreadable, advisories, osv_error):
    lines = ["## ثغرات حزم الكتالوج", ""]
    lines.append("الفحص بيشوف: الحزم المعلنة صريح في requires لكل مكتبة في الكتالوج.")
    lines.append("الفحص مش بيشوف: التبعيات غير المباشرة، ولا الكود، ولا الإصدار — كل الـrequires "
                 "بالاسم من غير تثبيت، فالتنبيه معناه إن الحزمة ليها تنبيه معروف، مش إن الإصدار "
                 "اللي المستخدم هيثبته فيه الثغرة.")
    lines.append("")
    lines.append(f"- صفوف الكتالوج: {len(rows)}")
    lines.append(f"- ملفات مكتبات اتقرأت: {read_ok}")
    lines.append(f"- حزم معلنة: {len(requirements)}")
    if osv_error:
        lines.append("- نتيجة OSV: الفحص ما كملش")
    else:
        lines.append(f"- حزم ليها تنبيهات معروفة: {len(advisories)} من {len(requirements)}")
        lines.append(f"- إجمالي التنبيهات: {sum(len(ids) for ids in advisories.values())}")

    if unreadable:
        lines += ["", "### مكتبات ملفها ما اتقراش"]
        for repo, reason in sorted(unreadable.items()):
            lines.append(f"- {repo}: {reason}")
    if missing:
        lines += ["", "### مكتبات ملفها مش موجود (404)"]
        for repo, reason in sorted(missing.items()):
            lines.append(f"- {repo}: {reason}")

    if advisories and not osv_error:
        lines += ["", f"### أكتر {TOP} حزمة بالتنبيهات", "",
                  "| الحزمة | تنبيهات |", "| --- | --- |"]
        for package, ids in sorted(advisories.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:TOP]:
            lines.append(f"| {package} | {len(ids)} |")
        lines += ["", "القايمة الكاملة (حزمة ← معرّفات التنبيهات) في اللوج بتاع الـjob."]
    return lines


def main(argv=None):
    parser = argparse.ArgumentParser(description="فحص ثغرات حزم الكتالوج المعلنة.")
    parser.add_argument("--catalog", default=str(ROOT / "data/libraries.json"))
    parser.add_argument("--known", default=str(ROOT / "tools/catalog_deps_known.json"))
    parser.add_argument("--jobs", type=int, default=16)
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

    advisories, osv_error = ask_osv(requirements, args.timeout)
    if osv_error:
        print(f"ERROR {osv_error}")

    lines = report(rows, read_ok, requirements, missing, unreadable, advisories, osv_error)
    print()
    print("\n".join(lines))
    if advisories and not osv_error:
        print()
        for package in sorted(advisories):
            print(f"{package}: {', '.join(sorted(advisories[package]))}")
    if args.summary:
        Path(args.summary).write_text("\n".join(lines) + "\n", encoding="utf-8")

    problems = []
    if osv_error:
        problems.append(osv_error)
    if unreadable:
        problems.append(f"{len(unreadable)} مكتبة ملفها ما اتقراش")
    unknown = {repo: reason for repo, reason in missing.items() if repo not in known_missing}
    if unknown:
        problems.append(f"{len(unknown)} مكتبة ملفها مش موجود ومش في السجل")

    print()
    if problems:
        print("FAIL " + "; ".join(problems))
        return 2
    print("OK الفحص كمل")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

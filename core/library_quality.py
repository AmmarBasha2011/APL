"""جودة المكتبات: كل مكتبة في الكتالوج ووراها إيه فعلاً.

لكل مكتبة بنسأل GitHub عن الريبو بتاعها: الترخيص، النجوم، آخر تحديث، مؤرشفة
ولا لأ، وفيها README واختبارات وCI ولا لأ. النتيجة جدول واحد بيوريك أي
مكتبة جاهزة للاستخدام وأي واحدة محتاجة شغل.

حدود حقيقية: GitHub من غير تسجيل دخول بيسمح بـ60 طلب في الساعة، وإحنا
بنسأل طلبين لكل مكتبة. عشان كده الافتراضي المكتبات المثبتة عندك، والنتيجة
بتتخزن في الكاش، و`--الكل` على 1036 مكتبة محتاج توكن (GITHUB_TOKEN).
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from core.homedir import home as _user_home

API = "https://api.github.com/repos/"
PYPI = "https://pypi.org/pypi/{}/json"
CACHE_TTL = 86400  # يوم: الجودة مش بتتغير كل ساعة
ERROR_TTL = 600  # فشل الشبكة أو حد الطلبات مش حقيقة دايمة: نعيد المحاولة بعد 10 دقايق
SAVE_EVERY = 25  # نحفظ الكاش كل شوية عشان الفحص الطويل مايضيعش لو اتقطع


class RateLimited(Exception):
    """GitHub رفض الطلب لأننا عدّينا حد الطلبات."""


def home():
    return Path(os.environ.get("APL_HOME") or (_user_home() / ".apl"))


def cache_path():
    return _user_home() / "library-quality.json"


def _fixtures():
    """مسار ملف فيه إجابات جاهزة (للاختبار من غير نت)."""
    return os.environ.get("APL_QUALITY_FIXTURES") or ""


def get_json(url, timeout=10):
    """JSON من عنوان. الاختبارات بتحط APL_QUALITY_FIXTURES بملف {url: رد}."""
    fixtures = _fixtures()
    if fixtures:
        try:
            data = json.loads(Path(fixtures).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise ValueError(f"ملف الإجابات مش مقروء: {fixtures}")
        if url not in data:
            raise LookupError(f"مفيش إجابة لـ{url}")
        return data[url]
    headers = {"User-Agent": "APL-library-quality", "Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("APL_GITHUB_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        if error.code not in (403, 429):
            raise
        reset = (error.headers or {}).get("X-RateLimit-Reset") if error.headers else None
        wait = ""
        if reset and str(reset).isdigit():
            minutes = max(1, int((int(reset) - time.time()) // 60))
            wait = f" جرّب تاني بعد حوالي {minutes} دقيقة."
        raise RateLimited(
            "GitHub رفض الطلب: تجاوز حد الطلبات." + wait
            + " حط GITHUB_TOKEN عشان الحد يبقى 5000 في الساعة بدل 60.") from error


def _names(contents):
    """أسماء الملفات/المجلدات في جذر الريبو، بحروف صغيرة."""
    found = set()
    for item in contents if isinstance(contents, list) else []:
        if isinstance(item, dict) and item.get("name"):
            found.add(str(item["name"]).lower())
    return found


def assess(name, repo, meta=None, contents=None, error=None):
    """تقييم مكتبة من رد GitHub. بيرجع dict فيه الحالة والدرجة."""
    row = {"name": name, "repo": repo, "stars": 0, "license": "", "updated": "",
           "archived": False, "readme": False, "tests": False, "ci": False,
           "upstream_version": "", "upstream_date": "", "upstream_license": "",
           "grade": "؟", "error": error or ""}
    if error or not isinstance(meta, dict):
        return row
    row["stars"] = int(meta.get("stargazers_count") or 0)
    license_info = meta.get("license") or {}
    row["license"] = (license_info.get("spdx_id") or license_info.get("name") or "") if isinstance(license_info, dict) else ""
    row["updated"] = str(meta.get("pushed_at") or "")[:10]
    row["archived"] = bool(meta.get("archived"))
    names = _names(contents)
    row["readme"] = any(n.startswith("readme") for n in names)
    row["tests"] = any(n in ("tests", "test", "اختبارات") for n in names)
    row["ci"] = ".github" in names or ".gitlab-ci.yml" in names
    score = 0
    score += 30 if row["readme"] else 0
    score += 25 if row["tests"] else 0
    score += 20 if row["license"] and row["license"] != "NOASSERTION" else 0
    score += 15 if row["ci"] else 0
    if row["updated"]:
        try:
            age_days = (time.time() - time.mktime(time.strptime(row["updated"], "%Y-%m-%d"))) / 86400
            score += 10 if age_days < 365 else (5 if age_days < 730 else 0)
        except ValueError:
            # مقصود: الخطأ هنا مش مؤثر، فبنكمّل من غير ما نوقف البرنامج.
            pass
    if row["archived"]:
        score = min(score, 40)
    row["score"] = score
    row["grade"] = "أ" if score >= 85 else ("ب" if score >= 60 else ("ج" if score >= 35 else "د"))
    return row


def check(name, repo, cache=None, refresh=False, with_upstream=False):
    """تقييم مكتبة واحدة، بالكاش لو موجود."""
    cache = cache if cache is not None else {}
    entry = cache.get(repo)
    if not refresh and entry and time.time() - entry.get("_at", 0) < entry.get("_ttl", CACHE_TTL):
        return entry["row"]
    try:
        meta = get_json(API + repo)
        contents = get_json(API + repo + "/contents/")
        row = assess(name, repo, meta, contents)
    except LookupError as error:
        row = assess(name, repo, error=str(error))
    except (OSError, ValueError) as error:
        row = assess(name, repo, error=str(error))
    if with_upstream:
        source = upstream(name, cache=cache, refresh=refresh)
        row["upstream_version"] = source["version"]
        row["upstream_date"] = source["date"]
        row["upstream_license"] = source["license"]
    # الفشل بيتخزن بصلاحية قصيرة: عشان مكتبة فشلت بسبب الشبكة تتحاول تاني قريب.
    ttl = ERROR_TTL if row.get("error") else CACHE_TTL
    cache[repo] = {"_at": time.time(), "_ttl": ttl, "row": row}
    return row


def upstream(name, cache=None, refresh=False):
    """بيانات الحزمة الأصلية على PyPI: آخر نسخة، تاريخها، ترخيصها.

    الدرجة في التقرير بتقيس ريبو المكتبة عندنا (README، اختبارات، CI). المكتبة
    الحقيقية اللي بنلفها ليها عمر وناس بتحافظ عليها، فبنوريها جنب الدرجة عشان
    التقرير مايبقاش مضلّل: مكتبة ملفوفة من غير اختبارات عندنا مش معناها إن
    المكتبة نفسها ضعيفة.
    """
    cache = cache if cache is not None else {}
    key = "pypi:" + name.lower()
    entry = cache.get(key)
    if not refresh and entry and time.time() - entry.get("_at", 0) < entry.get("_ttl", CACHE_TTL):
        return entry["row"]
    row = {"version": "", "date": "", "license": "", "url": "", "error": ""}
    try:
        data = get_json(PYPI.format(name))
    except LookupError as error:
        row["error"] = str(error)
        data = None
    except (OSError, ValueError) as error:
        row["error"] = str(error)
        data = None
    if isinstance(data, dict):
        info = data.get("info") if isinstance(data.get("info"), dict) else {}
        row["version"] = str(info.get("version") or "")
        # PyPI الجديد بيحط الترخيص في license_expression، والقديم في license.
        row["license"] = str(info.get("license") or info.get("license_expression") or "")
        row["url"] = str(info.get("project_url") or info.get("home_page") or "")
        releases = data.get("releases") if isinstance(data.get("releases"), dict) else {}
        dates = [files[0].get("upload_time_iso_8601") or files[0].get("upload_time")
                 for version, files in releases.items()
                 if isinstance(files, list) and files and isinstance(files[0], dict)]
        dates = [d for d in dates if d]
        row["date"] = max(dates)[:10] if dates else ""
    ttl = ERROR_TTL if row.get("error") else CACHE_TTL
    cache[key] = {"_at": time.time(), "_ttl": ttl, "row": row}
    return row


def load_cache():
    try:
        data = json.loads(cache_path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_cache(cache):
    try:
        cache_path().parent.mkdir(parents=True, exist_ok=True)
        cache_path().write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    except OSError:
        # مقصود: الخطأ هنا مش مؤثر، فبنكمّل من غير ما نوقف البرنامج.
        pass


def installed_names():
    from core.apps import store
    try:
        return sorted(store.installed())
    except Exception:  # noqa: BLE001 - مكتبات مثبتة مش شرط
        return []


def pick(names, everything=False, limit=10):
    """أي مكتبات نفحصها: الأسماء المطلوبة، أو المثبتة، أو أول N من الكتالوج."""
    from core import library_catalog
    catalogue = library_catalog.load(refresh=False) or library_catalog.shipped()
    by_name = {item["name"]: item for item in catalogue if isinstance(item, dict) and item.get("name")}
    wanted = [name for name in names if name in by_name]
    missing = [name for name in names if name not in by_name]
    if not names:
        installed = [name for name in installed_names() if name in by_name]
        wanted = installed or [item["name"] for item in catalogue[:limit]]
    if everything:
        wanted = [item["name"] for item in catalogue]
    return [(by_name[name]["name"], by_name[name].get("repo") or "") for name in wanted], missing


def render_text(rows, limit=30):
    lines = ["  %-24s %-6s %-12s %-6s %-4s %-14s %s" % ("المكتبة", "الدرجة", "الترخيص", "نجوم", "آخر", "المنبع", "ناقص")]
    for row in rows[:limit]:
        missing = [label for key, label in (("readme", "README"), ("tests", "اختبارات"),
                                            ("ci", "CI")) if not row.get(key)]
        if row.get("error"):
            missing = ["تعذر الفحص"]
        source = row.get("upstream_version") or ""
        if source and row.get("upstream_date"):
            source += " " + str(row["upstream_date"])[2:7]
        lines.append("  %-24s %-6s %-12s %-6d %-4s %-14s %s" % (
            row["name"][:24], row["grade"], (row["license"] or "؟")[:12], row["stars"],
            (row["updated"] or "؟")[2:], (source or "؟")[:14], "، ".join(missing) or "كامل"))
    if len(rows) > limit:
        lines.append("  ... و%d مكتبة كمان (شوف --خرج)" % (len(rows) - limit))
    return "\n".join(lines)


#: صف عناوين التقرير. سطر واحد عشان يبان واضح إنه جدول أعمدة، مش نص ملزوق.
HEADER_ROW = (
    "<tr><th>المكتبة</th><th>الدرجة</th><th>الترخيص</th><th>نجوم</th><th>آخر تحديث</th>"
    "<th>المنبع (PyPI)</th><th>آخر إصدار للمنبع</th><th>ناقص</th><th>الريبو</th></tr>"
)


def render_html(rows, title="جودة مكتبات APL"):
    from html import escape
    parts = ["<!doctype html>", '<html lang="ar" dir="rtl"><head><meta charset="utf-8">',
             f"<title>{escape(title)}</title>",
             "<style>" + ("body{font-family:system-ui,sans-serif;background:#111;color:#eee;padding:24px}"
                          "table{border-collapse:collapse;width:100%}"
                          "td,th{padding:6px 10px;border-bottom:1px solid #333;text-align:right}"
                          ".a{color:#7ee787}.b{color:#e3b341}.c{color:#ffa657}.d{color:#ff7b72}")
             + "</style></head><body>",
             f"<h1>{escape(title)}</h1>", "<table>", HEADER_ROW]
    for row in rows:
        cls = {"أ": "a", "ب": "b", "ج": "c", "د": "d"}.get(row["grade"], "")
        missing = [label for key, label in (("readme", "README"), ("tests", "اختبارات"), ("ci", "CI")) if not row.get(key)]
        parts.append("<tr><td>%s</td><td class='%s'>%s</td><td>%s</td><td>%d</td><td>%s</td>"
                     "<td>%s</td><td>%s</td><td>%s</td>"
                     "<td><a href='https://github.com/%s'>%s</a></td></tr>" % (
                         escape(row["name"]), cls, escape(row["grade"]), escape(row["license"] or "؟"),
                         row["stars"], escape(row["updated"] or "؟"),
                         escape(row.get("upstream_version") or "؟"),
                         escape(row.get("upstream_date") or "؟"),
                         escape("، ".join(missing) or ("تعذر الفحص" if row.get("error") else "كامل")),
                         escape(row["repo"]), escape(row["repo"])))
    parts.append("</table></body></html>")
    return "\n".join(parts)


HELP = """عمار مكتبة جودة — كل مكتبة ووراها إيه فعلاً

  عمار مكتبة جودة                 المكتبات المثبتة عندك (أو أول 10 لو مفيش)
  عمار مكتبة جودة PyPDF2 numpy    مكتبات معيّنة
  عمار مكتبة جودة --الكل          كل الكتالوج (محتاج توكن GitHub)
  عمار مكتبة جودة --عدد 25        أول 25 مكتبة من الكتالوج
  عمار مكتبة جودة --خرج جودة.html تقرير صفحة واحدة
  عمار مكتبة جودة --منبع          زوّد آخر نسخة للكتبة الأصلية من PyPI
  عمار مكتبة جودة --json          مخرَج للبرامج
  عمار مكتبة جودة --تحديث         يتجاهل الكاش

بيسأل GitHub عن: الترخيص، النجوم، آخر تحديث، مؤرشفة، README، اختبارات، CI.
وبيسأل PyPI عن المكتبة الأصلية: آخر نسخة وتاريخها. الدرجة عن ريبو المكتبة عندنا،
مش عن المكتبة الأصلية، فمكتبة ملفوفة من غير اختبارات عندنا مش معناها إن المكتبة
نفسها ضعيفة.
من غير تسجيل دخول GitHub بيسمح بـ60 طلب/ساعة (طلبين لكل مكتبة)، فخد بالك
من --الكل. النتيجة بتتخزن يوم في ~/.apl/library-quality.json.

الفحص الطويل بيتحفظ كل 25 مكتبة، فلو الشبكة قطعت أو وصلت لحد الطلبات،
التشغيل الجاي بيكمّل من مكانه بدل ما يبدأ من الأول. الفشل نفسه بيتخزن
10 دقايق بس، عشان مكتبة فشلت بسبب الشبكة تتحاول تاني على طول.
"""


def main(argv):
    args = list(argv)
    if any(a in ("-h", "--help", "مساعدة") for a in args):
        print(HELP)
        return 0
    names, everything, limit, out, as_json, refresh = [], False, 10, None, False, False
    with_upstream = False
    index = 0
    while index < len(args):
        arg = args[index]
        if arg in ("--الكل", "--all"):
            everything = True
            index += 1
            continue
        if arg in ("--عدد", "--limit") and index + 1 < len(args):
            try:
                limit = max(1, int(args[index + 1]))
            except ValueError:
                print(f"عدد مش رقم: {args[index + 1]}", file=__import__("sys").stderr)
                return 2
            index += 2
            continue
        if arg in ("--خرج", "--out", "-o") and index + 1 < len(args):
            out = args[index + 1]
            index += 2
            continue
        if arg in ("--json",):
            as_json = True
            index += 1
            continue
        if arg in ("--تحديث", "--refresh"):
            refresh = True
            index += 1
            continue
        if arg in ("--منبع", "--upstream"):
            with_upstream = True
            index += 1
            continue
        if arg.startswith("-"):
            print(f"خيار مش معروف: {arg}\n{HELP}", file=__import__("sys").stderr)
            return 2
        names.append(arg)
        index += 1
    targets, missing = pick(names, everything=everything, limit=limit)
    for name in missing:
        print(f"مفيش مكتبة اسمها {name} في الكتالوج.", file=__import__("sys").stderr)
    if not targets:
        print("مفيش مكتبات نفحصها.", file=__import__("sys").stderr)
        return 2
    # المنبع بيتسأل افتراضيًا للمكتبات المثبتة أو المسمّاة، ولازم --منبع مع --الكل.
    include_upstream = with_upstream or not everything
    cache = load_cache()
    rows = []
    stopped = ""
    for number, (name, repo) in enumerate(targets, 1):
        if not repo:
            rows.append(assess(name, "", error="مفيش ريبو في الكتالوج"))
            continue
        try:
            rows.append(check(name, repo, cache=cache, refresh=refresh, with_upstream=include_upstream))
        except RateLimited as error:
            stopped = str(error)
            break
        if number % SAVE_EVERY == 0:
            save_cache(cache)
    save_cache(cache)
    rows.sort(key=lambda row: (-row.get("score", 0), row["name"]))
    failed = [row for row in rows if row.get("error")]
    if as_json:
        print(json.dumps({"libraries": rows, "checked": len(rows), "failed": len(failed),
                          "stopped": stopped}, ensure_ascii=True, indent=2))
    else:
        print(render_text(rows))
        if failed:
            print(f"\n  {len(failed)} مكتبة تعذر فحصها (شبكة أو ريبو مش موجود).")
    if out:
        target = Path(out)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render_html(rows), encoding="utf-8")
        print(f"التقرير اتكتب: {target}")
    if stopped:
        print(f"\n  وقفنا عند {len(rows)} مكتبة من {len(targets)}: {stopped}")
        print(f"  اللي خلص اتخزن في الكاش، فالتشغيل الجاي بيكمّل من عند {len(rows) + 1}.")
        return 1
    return 0 if not failed else 1


if __name__ == "__main__":
    import sys
    raise SystemExit(main(sys.argv[1:]))

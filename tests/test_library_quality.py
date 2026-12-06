"""جودة المكتبات: التقييم، الكاش، والتقرير.

Usage:  python tests/test_library_quality.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APL = ROOT / "apl.py"
sys.path.insert(0, str(ROOT))
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from core import library_quality as lq  # noqa: E402

FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:700]))
    if not condition:
        FAILURES.append(name)


def clean(text):
    for mark in "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f":
        text = text.replace(mark, "")
    return text


work = Path(tempfile.mkdtemp(prefix="apl-quality-test-"))
# الاختبارات لازم تكون معزولة: مكتبات مثبتة عند المستخدم بتغيّر الافتراضي.
os.environ["APL_HOME"] = str(work / "home")
os.environ["HOME"] = str(work / "home")
# ويندوز: بيت بايثون هو USERPROFILE، ومن غيره مكتبة مثبتة على الجهاز بتظهر هنا.
os.environ["USERPROFILE"] = str(work / "home")

# ---------- التقييم ----------
meta = {"stargazers_count": 40, "license": {"spdx_id": "MIT"}, "pushed_at": "2026-11-01T09:00:00Z"}
contents = [{"name": "README.md"}, {"name": "tests"}, {"name": ".github"}, {"name": "apl-library.json"}]
row = lq.assess("مكتبة", "a/b", meta, contents)
check("مكتبة كاملة = درجة أ", row["grade"] == "أ" and row["score"] >= 85, row)
check("التقييم بيقرا الترخيص", row["license"] == "MIT", row)
check("التقييم بيقرا النجوم", row["stars"] == 40, row)
check("README واختبارات وCI", row["readme"] and row["tests"] and row["ci"], row)
check("آخر تحديث 10 حروف", row["updated"] == "2026-11-01", row)

bare = lq.assess("فاضية", "a/b", {"pushed_at": "2020-01-01T00:00:00Z"}, [{"name": "كود.apl"}])
check("مكتبة من غير حاجة = درجة د", bare["grade"] == "د", bare)
check("من غير ترخيص", bare["license"] == "", bare)
check("NOASSERTION مش ترخيص", lq.assess("x", "a/b", {"license": {"spdx_id": "NOASSERTION"}}, [])["score"]
      < lq.assess("y", "a/b", {"license": {"spdx_id": "MIT"}}, [])["score"])
archived = lq.assess("قديمة", "a/b", {"license": {"spdx_id": "MIT"}, "archived": True, "pushed_at": "2026-01-01T00:00:00Z"}, contents)
check("المؤرشفة درجتها بتنزل", archived["archived"] and archived["score"] <= 40, archived)
broken = lq.assess("ناقصة", "a/b", error="مفيش شبكة")
check("تعذر الفحص = علامة استفهام", broken["grade"] == "؟" and broken["error"], broken)

# ---------- الاختيار ----------
targets, missing = lq.pick(["PyPDF2"], everything=False)
check("اختيار اسم موجود", targets and targets[0][0] == "PyPDF2", targets)
check("اسم مش موجود بيترجع", missing == ["PyPDF2"] or missing == [], missing)
targets, missing = lq.pick(["مفيش-مكتبة-كده"], everything=False)
check("اسم مش موجود = في الناقص", missing == ["مفيش-مكتبة-كده"] and targets == [], (targets, missing))
targets, _ = lq.pick([], everything=False, limit=3)
check("الافتراضي أول 3 من الكتالوج", len(targets) == 3, targets)
check("كل مكتبة ليها ريبو", all(repo for _name, repo in targets), targets)

rows = [lq.assess("أ", "a/b", meta, contents), bare]
text = lq.render_text(rows)
check("الجدول فيه الأسماء والدرجات", "أ" in text and "د" in text and "المكتبة" in text, text)
page = lq.render_html(rows)
check("الصفحة HTML", "<html" in page and "a/b" in page and "الترخيص" in page, page[:200])

# ---------- من الطرفية ----------
fixtures = {
    "https://api.github.com/repos/AmmarBasha2011/apl-PyPDF2": meta,
    "https://api.github.com/repos/AmmarBasha2011/apl-PyPDF2/contents/": contents,
    "https://pypi.org/pypi/PyPDF2/json": {
        "info": {"version": "3.0.1", "license": "BSD-3-Clause",
                 "project_url": "https://pypi.org/project/PyPDF2/"},
        "releases": {"3.0.1": [{"upload_time_iso_8601": "2022-12-31T10:00:00Z"}],
                     "2.0.0": [{"upload_time_iso_8601": "2021-01-02T10:00:00Z"}]},
    },
}
fixture_file = work / "fixtures.json"
fixture_file.write_text(json.dumps(fixtures, ensure_ascii=False), encoding="utf-8")
env = {**os.environ, "APL_HOME": str(work / "home"), "HOME": str(work / "home"),
           # Windows: Python's home is USERPROFILE, and without it a library installed
           # by another test leaks into this one.
           "USERPROFILE": str(work / "home"),
       "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "PATH": "/usr/bin:/bin",
       "APL_QUALITY_FIXTURES": str(fixture_file)}


def run_cli(*args):
    return subprocess.run([sys.executable, str(APL), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, cwd=str(work), timeout=120)


done = run_cli("مكتبة", "جودة", "PyPDF2")
text = clean(done.stdout + done.stderr)
check("فحص مكتبة = 0", done.returncode == 0, text)
check("بيوري المكتبة", "PyPDF2" in text and "أ" in text, text)
cache_file = work / "home" / "library-quality.json"
check("النتيجة اتخزنت في الكاش", cache_file.is_file(), list((work / "home").glob("*")) if (work / "home").exists() else "")

# من غير ملف إجابات: لازم يشتغل من الكاش
env["APL_QUALITY_FIXTURES"] = str(work / "مفيش.json")
done = run_cli("مكتبة", "جودة", "PyPDF2")
text = clean(done.stdout + done.stderr)
check("الكاش بيمنع الطلب التاني", done.returncode == 0 and "PyPDF2" in text, text)

env["APL_QUALITY_FIXTURES"] = str(fixture_file)
done = run_cli("مكتبة", "جودة", "PyPDF2", "--json")
try:
    data = json.loads(done.stdout)
except json.JSONDecodeError:
    data = None
check("--json مخرَج صالح", isinstance(data, dict) and data["libraries"][0]["name"] == "PyPDF2", done.stdout[:300])

page_file = work / "جودة.html"
done = run_cli("مكتبة", "جودة", "PyPDF2", "--خرج", str(page_file))
check("--خرج بيكتب صفحة", done.returncode == 0 and page_file.is_file(), clean(done.stdout)[-200:])

# ---------- المنبع (PyPI) ----------
os.environ["APL_QUALITY_FIXTURES"] = str(fixture_file)
source = lq.upstream("PyPDF2")
check("المنبع: آخر نسخة", source["version"] == "3.0.1", source)
check("المنبع: تاريخ آخر إصدار", source["date"] == "2022-12-31", source)
check("المنبع: الترخيص", source["license"] == "BSD-3-Clause", source)
check("المنبع بيتخزن في الكاش", "pypi:pypdf2" in lq.load_cache(), list(lq.load_cache())[:5])
missing_source = lq.upstream("مفيش-حزمة-كده")
check("منبع مش موجود = خطأ وعلامة استفهام", missing_source["error"] and not missing_source["version"], missing_source)

done = run_cli("مكتبة", "جودة", "PyPDF2")
text = clean(done.stdout + done.stderr)
check("الجدول بيوري المنبع", "المنبع" in text and "3.0.1" in text, text)

run_cli("مكتبة", "جودة", "PyPDF2", "--خرج", str(page_file))
page = page_file.read_text(encoding="utf-8")
check("الصفحة فيها عمود المنبع", "المنبع" in page and "3.0.1" in page, page[:200])

done = run_cli("مكتبة", "جودة", "مفيش-مكتبة-كده")
check("مكتبة مش موجودة = 2", done.returncode == 2, clean(done.stderr)[:200])

done = run_cli("مكتبة", "جودة", "--خيار-غلط")
check("خيار غلط = 2", done.returncode == 2, done.returncode)

done = run_cli("مكتبة", "جودة", "--help")
check("--help شغال", done.returncode == 0 and "--خرج" in clean(done.stdout), done.stdout[:200])

done = run_cli("مكتبة")
check("مساعدة المكتبة بتذكر جودة", "جودة" in clean(done.stdout), clean(done.stdout)[:400])

# ---------- الفشل والكاش ----------
# مكتبة فشل فحصها لازم تتخزن بصلاحية قصيرة، والنجاح بصلاحية يوم.
env["APL_QUALITY_FIXTURES"] = str(work / "مفيش.json")
done = run_cli("مكتبة", "جودة", "numpy")
cached = json.loads(cache_file.read_text(encoding="utf-8"))
numpy_repo = next((repo for repo in cached if "numpy" in repo.lower()), "")
entry = cached.get(numpy_repo, {})
check("الفشل بيتخزن بصلاحية قصيرة", entry.get("_ttl") == lq.ERROR_TTL, entry)
pypdf_entry = cached.get("AmmarBasha2011/apl-PyPDF2", {})
check("النجاح بيتخزن بصلاحية يوم", pypdf_entry.get("_ttl") == lq.CACHE_TTL, pypdf_entry)

# 403 من GitHub = RateLimited برسالة مفهومة، مش "ريبو مش موجود".
import urllib.error  # noqa: E402
import urllib.request  # noqa: E402

real_urlopen = urllib.request.urlopen


def fake_403(*_args, **_kwargs):
    raise urllib.error.HTTPError("https://api.github.com/repos/a/b", 403, "rate limit exceeded",
                                 {"X-RateLimit-Reset": str(int(time.time()) + 1800)}, None)


os.environ.pop("APL_QUALITY_FIXTURES", None)
urllib.request.urlopen = fake_403
try:
    try:
        lq.get_json(lq.API + "a/b")
        raised = None
    except lq.RateLimited as error:
        raised = str(error)
finally:
    urllib.request.urlopen = real_urlopen
check("403 بيقول تجاوز حد الطلبات", raised is not None and "حد الطلبات" in raised and "GITHUB_TOKEN" in raised, raised)

# قطع في نص الفحص: اللي خلص بيتحفظ، والرسالة بتقول هنكمّل منين.
real_get = lq.get_json


def half_broken(url, timeout=10):
    if "numpy" in url:
        raise lq.RateLimited("تجاوز حد الطلبات (تجربة).")
    return contents if url.endswith("/contents/") else meta


lq.get_json = half_broken
cache_file.unlink(missing_ok=True)  # نبدأ من غير كاش عشان الفحص يوصل للشبكة
import contextlib  # noqa: E402
import io  # noqa: E402
buffer = io.StringIO()
try:
    with contextlib.redirect_stdout(buffer):
        code = lq.main(["PyPDF2", "numpy"])
finally:
    lq.get_json = real_get
output = clean(buffer.getvalue())
check("حد الطلبات = كود 1", code == 1, code)
check("بيقول هنكمّل منين", "وقفنا" in output and "بيكمّل" in output, output[-400:])
saved = json.loads(cache_file.read_text(encoding="utf-8"))
check("اللي خلص اتحفظ قبل التوقف", len(saved) >= 1, len(saved))

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)

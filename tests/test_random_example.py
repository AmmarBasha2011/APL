"""عمار مثال-عشوائي: مثال واحد للتمرين اليومي.

القائمة بتتستبدل بقائمة وهمية، فالاختبارات مش محتاجة شبكة.

Usage:  python tests/test_random_example.py
"""
from __future__ import annotations

import datetime
import io
import json
import os
import subprocess
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

try:  # على main الملف مش موجود، وكل فحص بيتحسب فشل لوحده بدل ما السويت تقف
    from core import random_example  # noqa: E402
except Exception as _import_error:  # noqa: BLE001
    random_example = None

failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:300]))
    failures += 0 if ok else 1


def attempt(name, thunk):
    try:
        ok, detail = thunk()
    except Exception as exc:
        ok, detail = False, "%s: %s" % (type(exc).__name__, exc)
    check(name, ok, detail)


def clean(text):
    for mark in ("\u202a", "\u202b", "\u202c", "\u200e", "\u200f", "\u061c"):
        text = text.replace(mark, "")
    return text


ITEMS = [{"number": "%03d" % n, "name": "example-%d" % n,
          "file": "%03d-example.apl" % n,
          "summary": "مثال %d" % n + (" مصفوفة" if n % 7 == 0 else "")}
         for n in range(1, 201)]


def run(*args, loader=None):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = random_example.main(list(args),
                                   محمّل=loader or (lambda: [dict(item) for item in ITEMS]))
    return code, clean(out.getvalue()), clean(err.getvalue())


# --- اختيار ---
def c_same_seed():
    أول = random_example.اختَر(ITEMS, 7)
    تاني = random_example.اختَر(ITEMS, 7)
    return (أول == تاني, (أول, تاني))


def c_seeds_differ():
    مختار = {random_example.اختَر(ITEMS, بذرة)["number"] for بذرة in range(30)}
    return (len(مختار) > 1, sorted(مختار)[:5])


def c_empty():
    return (random_example.اختَر([], 1) is None, "مرجّعش None")


def c_from_list():
    م = random_example.اختَر(ITEMS, 3)
    return (م in ITEMS, م)


# --- تصفية ---
def c_filter_name():
    نتيجة = random_example.تصفية(ITEMS, "example-7")
    return (نتيجة and all("example-7" in item["name"] for item in نتيجة), len(نتيجة))


def c_filter_summary():
    نتيجة = random_example.تصفية(ITEMS, "مصفوفة")
    return (len(نتيجة) == 28 and all("مصفوفة" in item["summary"] for item in نتيجة),
            len(نتيجة))


def c_filter_number():
    نتيجة = random_example.تصفية(ITEMS, "123")
    return ([item["number"] for item in نتيجة] == ["123"], نتيجة)


def c_filter_empty_word():
    return (len(random_example.تصفية(ITEMS, "")) == len(ITEMS), "الكل مش مرجّع")


def c_filter_nothing():
    return (random_example.تصفية(ITEMS, "زلزال") == [], "لقى حاجة مش موجودة")


# --- بذرة اليوم ---
def c_daily_same_day():
    يوم = datetime.date(2026, 12, 12)
    return (random_example.بذرة_اليوم(يوم) == 20261212, random_example.بذرة_اليوم(يوم))


def c_daily_changes():
    أول = random_example.بذرة_اليوم(datetime.date(2026, 12, 12))
    تاني = random_example.بذرة_اليوم(datetime.date(2026, 12, 13))
    return (أول != تاني, (أول, تاني))


# --- الأمر ---
def c_cli_seed_twice():
    كود1, خرج1, _ = run("--بذرة", "7")
    كود2, خرج2, _ = run("--بذرة", "7")
    return (كود1 == 0 and خرج1 == خرج2 and "مثال عشوائي" in خرج1, (كود1, خرج1))


def c_cli_seed_matches_function():
    _, خرج, _ = run("--بذرة", "11")
    المتوقع = random_example.اختَر(ITEMS, 11)
    return (المتوقع["number"] in خرج and المتوقع["name"] in خرج, خرج)


def c_cli_daily_stable():
    كود1, خرج1, _ = run("--يومي")
    كود2, خرج2, _ = run("--يومي")
    المتوقع = random_example.اختَر(ITEMS, random_example.بذرة_اليوم())
    return (كود1 == 0 and خرج1 == خرج2 and "مثال اليوم" in خرج1
            and المتوقع["number"] in خرج1, (خرج1, خرج2))


def c_cli_next_steps():
    _, خرج, _ = run("--بذرة", "5")
    الرقم = random_example.اختَر(ITEMS, 5)["number"]
    return ("عمار مثال جرب " + الرقم in خرج and "عمار مثال حمل " + الرقم in خرج, خرج)


def c_cli_search_narrows():
    مختار = set()
    for بذرة in range(40):
        _, خرج, _ = run("--بحث", "مصفوفة", "--بذرة", str(بذرة))
        مختار.add(خرج.splitlines()[0].split(".")[0].split(":")[1].strip())
    return (مختار and all(int(رقم) % 7 == 0 for رقم in مختار), sorted(مختار))


def c_cli_bad_seed():
    كود, _, خطأ = run("--بذرة", "كلام")
    return (كود == 2 and "--بذرة" in خطأ and "رقم" in خطأ, (كود, خطأ))


def c_cli_both_flags():
    كود, _, خطأ = run("--يومي", "--بذرة", "3")
    return (كود == 2 and "--يومي" in خطأ, (كود, خطأ))


def c_cli_no_match():
    كود, _, خطأ = run("--بحث", "زلزال")
    return (كود == 1 and "زلزال" in خطأ, (كود, خطأ))


def c_cli_index_fails():
    def عطل():
        raise RuntimeError("تعذر جلب قائمة الأمثلة: الشبكة مقطوعة")
    كود, _, خطأ = run(loader=عطل)
    return (كود == 1 and "تعذر جلب" in خطأ, (كود, خطأ))


def c_cli_unknown_flag():
    كود, _, خطأ = run("--عشوائي")
    return (كود == 2 and "--عشوائي" in خطأ, (كود, خطأ))


attempt("اختَر: نفس البذرة = نفس المثال", c_same_seed)
attempt("اختَر: بذور مختلفة بتدي أمثلة مختلفة", c_seeds_differ)
attempt("اختَر: قائمة فاضية بترجّع None", c_empty)
attempt("اختَر: بيرجّع عنصر من القائمة", c_from_list)
attempt("تصفية: بالاسم", c_filter_name)
attempt("تصفية: بالوصف", c_filter_summary)
attempt("تصفية: بالرقم", c_filter_number)
attempt("تصفية: كلمة فاضية = الكل", c_filter_empty_word)
attempt("تصفية: كلمة مش موجودة = فاضي", c_filter_nothing)
attempt("بذرة_اليوم: رقم اليوم", c_daily_same_day)
attempt("بذرة_اليوم: بتتغيّر مع اليوم", c_daily_changes)
attempt("الأمر: --بذرة 7 مرتين بيدي نفس الخرج", c_cli_seed_twice)
attempt("الأمر: --بذرة بتختار نفس مثال الدالة", c_cli_seed_matches_function)
attempt("الأمر: --يومي ثابت طول اليوم", c_cli_daily_stable)
attempt("الأمر: بيقول خطوتين بالرقم الصح", c_cli_next_steps)
attempt("الأمر: --بحث بيضيّق الاختيار", c_cli_search_narrows)
attempt("الأمر: --بذرة مش رقم", c_cli_bad_seed)
attempt("الأمر: --يومي و--بذرة مع بعض", c_cli_both_flags)
attempt("الأمر: --بحث مش موجود", c_cli_no_match)
attempt("الأمر: القائمة مش جاية", c_cli_index_fails)
attempt("الأمر: خيار مش معروف", c_cli_unknown_flag)


# --- من غير شبكة: الأمر الحقيقي بقائمة محفوظة ---
def c_real_command():
    work = Path(tempfile.mkdtemp(prefix="apl-random-example-"))
    home = work / "home"
    # APL_LIBRARIES بتحدد مكان الكاش بنفسها، فمش معتمدين على HOME
    # (على ويندوز Path.home() بيقرا USERPROFILE مش HOME).
    libs = work / "libs"
    cache = libs / "libraries"
    cache.mkdir(parents=True, exist_ok=True)
    (libs / "examples-index.json").write_text(json.dumps(ITEMS, ensure_ascii=False),
                                              encoding="utf-8")
    env = dict(os.environ, APL_HOME=str(home), HOME=str(home),
               APL_LIBRARIES=str(cache),
               PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "مثال-عشوائي", "--بذرة", "9"],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env, timeout=120)
    خرج = clean(done.stdout)
    المتوقع = random_example.اختَر(ITEMS, 9)
    return (done.returncode == 0 and المتوقع["number"] in خرج, (done.returncode, خرج, done.stderr[-300:]))


attempt("من غير شبكة: apl.py مثال-عشوائي", c_real_command)

print()
print("كل اختبارات المثال العشوائي نجحت" if not failures else "%d اختبار فشل" % failures)
sys.exit(1 if failures else 0)

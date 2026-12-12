"""رتّب_عربي: ترتيب عربي بيقارن الحروف بأصلها.

Usage:  python tests/test_arabic_sort.py
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

try:
    from core.runner.runtime import _RUNTIME
    _ns: dict = {}
    exec(compile(_RUNTIME, "<runtime>", "exec"), _ns)
    مفتاح_عربي = _ns.get("مفتاح_عربي")
    رتّب_عربي = _ns.get("رتّب_عربي")
except Exception as _import_error:  # noqa: BLE001
    مفتاح_عربي = None
    رتّب_عربي = None

failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:400]))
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


# --- المفتاح ---
def c_tashkeel():
    return (مفتاح_عربي("مُحَمَّد") == مفتاح_عربي("محمد") == "محمد",
            (مفتاح_عربي("مُحَمَّد"), مفتاح_عربي("محمد")))


def c_tatweel():
    return (مفتاح_عربي("محـــمد") == مفتاح_عربي("محمد"), مفتاح_عربي("محـــمد"))


def c_alef_forms():
    أشكال = ["أحمد", "إحمد", "آحمد", "ٱحمد", "احمد"]
    مفاتيح = {مفتاح_عربي(شكل) for شكل in أشكال}
    return (len(مفاتيح) == 1 and مفاتيح.pop() == "احمد", مفاتيح)


def c_taa_marbuta():
    return (مفتاح_عربي("فاطمة") == مفتاح_عربي("فاطمه"), مفتاح_عربي("فاطمة"))


def c_alef_maqsura():
    return (مفتاح_عربي("مصطفى") == مفتاح_عربي("مصطفي"), مفتاح_عربي("مصطفى"))


def c_hamza_waw():
    return (مفتاح_عربي("مسؤول") == مفتاح_عربي("مسوول"), مفتاح_عربي("مسؤول"))


def c_hamza_ya():
    return (مفتاح_عربي("سئل") == مفتاح_عربي("سيل"), مفتاح_عربي("سئل"))


def c_arabic_digits():
    return (مفتاح_عربي("٠١٢٣٤٥٦٧٨٩") == "0123456789", مفتاح_عربي("٠١٢٣"))


def c_latin_case():
    return (مفتاح_عربي("Ali") == مفتاح_عربي("ali") == "ali", مفتاح_عربي("Ali"))


def c_plain_word():
    """كلمة عادية من غير أي حاجة تتغيّر بتفضل زي ما هي."""
    return (مفتاح_عربي("بكر") == "بكر", مفتاح_عربي("بكر"))


# --- الترتيب ---
def c_sort_names():
    النتيجة = رتّب_عربي(["بكر", "أحمد", "إيمان", "آدم", "تمارة", "ثابت"])
    return (النتيجة == ["أحمد", "آدم", "إيمان", "بكر", "تمارة", "ثابت"], النتيجة)


def c_sort_vs_plain():
    """الترتيب العادي بيقدّم المشكّل لأن حركته أصغر من أي حرف؛ العربي بيشيلها."""
    عادي = sorted(["محمد", "مُحَمَّد", "محمود"])
    عربي = رتّب_عربي(["محمد", "مُحَمَّد", "محمود"])
    return (عادي != عربي and عربي[0] == "محمد" and عربي[-1] == "محمود", (عادي, عربي))


def c_sort_tashkeel_same():
    النتيجة = رتّب_عربي(["محمد", "مُحَمَّد", "محمود"])
    return (النتيجة[0] in ("محمد", "مُحَمَّد") and النتيجة[-1] == "محمود"
            and len(النتيجة) == 3, النتيجة)


def c_sort_stable():
    """المتشابهين في المفتاح بيفضلوا بترتيبهم الأصلي (ترتيب مستقر)."""
    النتيجة = رتّب_عربي(["فاطمه", "فاطمة", "فاطمه"])
    return (النتيجة == ["فاطمه", "فاطمة", "فاطمه"], النتيجة)


def c_sort_new_list():
    الأصل = ["بكر", "أحمد"]
    النتيجة = رتّب_عربي(الأصل)
    return (النتيجة is not الأصل and الأصل == ["بكر", "أحمد"], (الأصل, النتيجة))


def c_sort_empty():
    return (رتّب_عربي([]) == [], رتّب_عربي([]))


def c_sort_with_key():
    """المفتاح المخصّص هو اللي بيرتّب: ترتيب الدرجات مختلف عن ترتيب الأسماء."""
    طلبة = [{"الدرجة": 1, "الاسم": "بكر"}, {"الدرجة": 3, "الاسم": "أحمد"},
            {"الدرجة": 2, "الاسم": "إيمان"}]
    النتيجة = رتّب_عربي(طلبة, مفتاح=lambda ط: ط["الاسم"])
    بالدرجة = رتّب_عربي(طلبة, مفتاح=lambda ط: str(ط["الدرجة"]))
    return ([ط["الاسم"] for ط in النتيجة] == ["أحمد", "إيمان", "بكر"]
            and [ط["الاسم"] for ط in بالدرجة] == ["بكر", "إيمان", "أحمد"],
            (النتيجة, بالدرجة))


def c_sort_numbers_as_text():
    النتيجة = رتّب_عربي(["١٠", "٢", "1", "02"])
    return (النتيجة == ["02", "1", "٢", "١٠"] or النتيجة == ["02", "1", "١٠", "٢"],
            النتيجة)


# --- من APL ---
def run_apl(source):
    work = Path(tempfile.mkdtemp(prefix="apl-sort-"))
    path = work / "برنامج.apl"
    path.write_text(source, encoding="utf-8")
    env = dict(os.environ, APL_HOME=str(work / "home"), PYTHONIOENCODING="utf-8",
               PYTHONUTF8="1")
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "شغل", str(path)],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env, timeout=120)
    return done.returncode, clean(done.stdout), clean(done.stderr)


def c_apl_sorts():
    code, out, err = run_apl(
        'أسماء = ["بكر", "أحمد", "إيمان", "آدم"]\n'
        'لكل اسم في رتّب_عربي(أسماء):\n'
        '    اطبع(اسم)\n')
    أسطر = [سطر.strip() for سطر in out.splitlines() if سطر.strip()]
    return (code == 0 and أسطر == ["أحمد", "آدم", "إيمان", "بكر"], (code, أسطر, err))


def c_apl_key():
    code, out, err = run_apl(
        'اطبع(مفتاح_عربي("مُحَمَّد") == مفتاح_عربي("محمد"))\n'
        'اطبع(مفتاح_عربي("أحمد"))\n')
    return (code == 0 and "True" in out and "احمد" in out, (code, out, err))


attempt("المفتاح: التشكيل بيتشال", c_tashkeel)
attempt("المفتاح: التطويل بيتشال", c_tatweel)
attempt("المفتاح: صور الألف كلها ا", c_alef_forms)
attempt("المفتاح: التاء المربوطة زي الهاء", c_taa_marbuta)
attempt("المفتاح: الألف المقصورة زي الياء", c_alef_maqsura)
attempt("المفتاح: الهمزة على واو", c_hamza_waw)
attempt("المفتاح: الهمزة على ياء", c_hamza_ya)
attempt("المفتاح: الأرقام الهندية لاتينية", c_arabic_digits)
attempt("المفتاح: اللاتيني من غير حالة", c_latin_case)
attempt("المفتاح: كلمة عادية زي ما هي", c_plain_word)
attempt("الترتيب: قايمة أسماء", c_sort_names)
attempt("الترتيب: مختلف عن الترتيب العادي", c_sort_vs_plain)
attempt("الترتيب: التشكيل مش بيفرّق", c_sort_tashkeel_same)
attempt("الترتيب: مستقر للمتشابهين", c_sort_stable)
attempt("الترتيب: قايمة جديدة والأصل ما بيتغيّرش", c_sort_new_list)
attempt("الترتيب: قايمة فاضية", c_sort_empty)
attempt("الترتيب: مفتاح مخصّص", c_sort_with_key)
attempt("الترتيب: أرقام كنصوص", c_sort_numbers_as_text)
attempt("من APL: رتّب_عربي بيرتّب", c_apl_sorts)
attempt("من APL: مفتاح_عربي", c_apl_key)

print()
print("كل اختبارات الترتيب العربي نجحت" if not failures else "%d اختبار فشل" % failures)
sys.exit(1 if failures else 0)

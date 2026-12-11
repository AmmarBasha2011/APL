"""مدقّق همزات وإملاء عربي: بيلاقي الأخطاء الشائعة وبيصلّح اللي شكله محسوم.

Usage:  python tests/test_spell_check.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core.runner.runtime import _RUNTIME  # noqa: E402

work = Path(tempfile.mkdtemp(prefix="aplspell"))
env = dict(os.environ, APL_HOME=str(work / "home"), PYTHONIOENCODING="utf-8",
           PYTHONUTF8="1")
failures = 0


def clean(text):
    for mark in ("\u202a", "\u202b", "\u202c", "\u200e", "\u200f"):
        text = text.replace(mark, "")
    return text


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:400]))
    failures += 0 if ok else 1


def run(src):
    path = work / "case.apl"
    path.write_text(src, encoding="utf-8")
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), str(path)],
                          capture_output=True, text=True, encoding="utf-8",
                          env=env, timeout=120)
    return done.returncode, clean(done.stdout), clean(done.stderr)


namespace = {}
exec(compile(_RUNTIME, "<runtime>", "exec"), namespace)
تدقيق = namespace.get("تدقيق")
فيه_أخطاء = namespace.get("فيه_أخطاء")
صحّح = namespace.get("صحّح")
_Apl_SPELL = namespace.get("_Apl_SPELL")


def safe(fn, *args):
    return None if fn is None else fn(*args)


def اقتراحات(نص):
    لقايا = safe(تدقيق, نص) or []
    return [خ.get("الاقتراح") for خ in لقايا]


def اسباب(نص):
    لقايا = safe(تدقيق, نص) or []
    return [خ.get("السبب") for خ in لقايا]


check("«إسم» بتتبلّغ", اقتراحات("إسم") == ["اسم"], safe(تدقيق, "إسم"))
check("«اسم» سليمة", safe(تدقيق, "اسم") == [], safe(تدقيق, "اسم"))
check("«انشاء الله» بتتصحح لـ«إن شاء الله»",
      اقتراحات("انشاء الله") == ["إن شاء الله"], safe(تدقيق, "انشاء الله"))
check("«إن شاء الله» سليمة", safe(تدقيق, "إن شاء الله") == [],
      safe(تدقيق, "إن شاء الله"))
check("«مسئول» بتتصحح لـ«مسؤول»", اقتراحات("مسئول") == ["مسؤول"])
check("«شئ» بتتصحح لـ«شيء»", اقتراحات("شئ") == ["شيء"])
check("«الذى» بتتصحح لـ«الذي»", اقتراحات("الذى") == ["الذي"])
check("«هاذا» بتتصحح لـ«هذا»", اقتراحات("هاذا") == ["هذا"])
check("«إستخدام» بتتصحح لـ«استخدام»", اقتراحات("إستخدام") == ["استخدام"])
check("«إسماعيل» مش بتتبلّغ (الكلمة جوه كلمة أطول)",
      safe(تدقيق, "إسماعيل") == [], safe(تدقيق, "إسماعيل"))
check("«إسمه» بتتصحح لـ«اسمه» مش «اسمهه»", اقتراحات("إسمه") == ["اسمه"],
      safe(تدقيق, "إسمه"))
check("الكلمة المكررة بتتبلّغ", "كلمة مكررة" in اسباب("رحت في في البيت"),
      safe(تدقيق, "رحت في في البيت"))
check("«في البيت» سليمة", safe(تدقيق, "في البيت") == [], safe(تدقيق, "في البيت"))
check("المسافة قبل الفاصلة بتتبلّغ", اقتراحات("مرحبا ، يا صاحبي") == ["،"],
      safe(تدقيق, "مرحبا ، يا صاحبي"))
check("نص سليم مافيهوش أخطاء", safe(تدقيق, "الطالب بيقرا الدرس كل يوم.") == [],
      safe(تدقيق, "الطالب بيقرا الدرس كل يوم."))
check("النص الفاضي مافيهوش أخطاء", safe(تدقيق, "") == [], safe(تدقيق, ""))
check("فيه_أخطاء على «إسم»", safe(فيه_أخطاء, "إسم") is True,
      safe(فيه_أخطاء, "إسم"))
check("فيه_أخطاء على «اسم»", safe(فيه_أخطاء, "اسم") is False,
      safe(فيه_أخطاء, "اسم"))
check("صحّح بترجّع النص مصحّح", safe(صحّح, "الذى إسمه") == "الذي اسمه",
      safe(صحّح, "الذى إسمه"))
check("صحّح على نص سليم بترجّعه زي ما هو",
      safe(صحّح, "الطالب بيقرا") == "الطالب بيقرا", safe(صحّح, "الطالب بيقرا"))
مواضع = [خ.get("الموضع") for خ in (safe(تدقيق, "هاذا الذى") or [])]
check("المواضع مرتبة بالترتيب", مواضع == sorted(مواضع) and len(مواضع) == 2, مواضع)
check("كل اقتراح مختلف عن الغلط",
      bool(_Apl_SPELL) and all(صح != غلط for غلط, (صح, _) in _Apl_SPELL.items()),
      list(_Apl_SPELL or {})[:3])

code, out, err = run('لو فيه_أخطاء("إسم"):\n'
                     '    اطبع("فيه أخطاء")\n')
check("برنامج APL بيبلّغ عن الخطأ", out.strip() == "فيه أخطاء", out + err)
code, out, err = run('اطبع(صحّح("الذى إسمه"))\n')
check("برنامج APL بيصلّح", out.strip() == "الذي اسمه", out + err)
code, out, err = run('اطبع(فيه_أخطاء("اسم"))\n')
check("برنامج APL على نص سليم", out.strip() == "False", out + err)

print()
print("كل اختبارات مدقّق الإملاء نجحت" if not failures else "%d اختبار فشل" % failures)
sys.exit(1 if failures else 0)

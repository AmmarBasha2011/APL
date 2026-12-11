"""تشكيل تلقائي: بتحط حركات على الكلمات اللي في قاموسها وبس، والحروف ما بتتغيّرش.

Usage:  python tests/test_tashkeel.py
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

work = Path(tempfile.mkdtemp(prefix="apltashkeel"))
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
                          errors="replace", env=env, timeout=120)
    return done.returncode, clean(done.stdout), clean(done.stderr)


namespace = {}
exec(compile(_RUNTIME, "<runtime>", "exec"), namespace)
شكّل = namespace.get("شكّل")
فيه_تشكيل = namespace.get("فيه_تشكيل")
من_غير_تشكيل = namespace.get("من_غير_تشكيل")
_Apl_TASHKEEL_KALIMAT = namespace.get("_Apl_TASHKEEL_KALIMAT")
_Apl_HARAKAT = namespace.get("_Apl_TASHKEEL") or "ًٌٍَُِّْٰ"


def safe(fn, *args):
    return None if fn is None else fn(*args)


def حركات(نص):
    return [حرف for حرف in (نص or "") if حرف in _Apl_HARAKAT]


def من_غير_حركات(نص):
    return "".join(حرف for حرف in (نص or "") if حرف not in _Apl_HARAKAT)


check("الدوال التلاتة موجودة",
      شكّل is not None and فيه_تشكيل is not None and من_غير_تشكيل is not None,
      (شكّل, فيه_تشكيل, من_غير_تشكيل))
check("القاموس موجود وفيه 120 كلمة على الأقل",
      bool(_Apl_TASHKEEL_KALIMAT) and len(_Apl_TASHKEEL_KALIMAT) >= 120,
      len(_Apl_TASHKEEL_KALIMAT or {}))

check("«من البيت» بتتشكّل", safe(شكّل, "من البيت") == "مِنْ الْبَيْت",
      safe(شكّل, "من البيت"))
check("«والكتاب على الطريق» بتتشكّل",
      safe(شكّل, "والكتاب على الطريق") == "وَالْكِتَاب عَلَى الْطَرِيق",
      safe(شكّل, "والكتاب على الطريق"))
check("«فبيت» بتاخد فتحة على الفاء", safe(شكّل, "فبيت") == "فَبَيْت",
      safe(شكّل, "فبيت"))
check("الكلمة المش في القاموس بتفضل زي ما هي", safe(شكّل, "كتب") == "كتب",
      safe(شكّل, "كتب"))
check("واو لوحدها ما بتتغيّرش", safe(شكّل, "و") == "و", safe(شكّل, "و"))
check("«الآن» مش بتتشكّل مرتين", safe(شكّل, "الآن") == "الْآنَ",
      safe(شكّل, "الآن"))

جملة = "الطالب بيقرا الكتاب في المدرسة كل يوم."
check("الحروف ما بتتغيّرش في جملة",
      من_غير_حركات(safe(شكّل, جملة)) == جملة, safe(شكّل, جملة))
جملة2 = "3 ملفات Python و12 صورة في الفولدر"
check("الحروف ما بتتغيّرش مع أرقام ولاتيني",
      من_غير_حركات(safe(شكّل, جملة2)) == جملة2, safe(شكّل, جملة2))
check("الأرقام واللاتيني ما اتغيّروش", "3" in (safe(شكّل, جملة2) or "") and
      "Python" in (safe(شكّل, جملة2) or ""), safe(شكّل, جملة2))
check("علامات الترقيم بتفضل في مكانها",
      (safe(شكّل, جملة) or "").endswith("."), safe(شكّل, جملة))
مرة = safe(شكّل, "من البيت")
check("النص المشكّل ما بيتغيّرش تاني", safe(شكّل, مرة) == مرة, safe(شكّل, مرة))
check("كلمة مشكّلة جوه نص مشكّل بتفضل زي ما هي",
      safe(شكّل, "مِنْ كتاب") == "مِنْ كِتَاب", safe(شكّل, "مِنْ كتاب"))
check("النص الفاضي بيرجع فاضي", safe(شكّل, "") == "", safe(شكّل, ""))
check("نص إنجليزي بالكامل بيرجع زي ما هو",
      safe(شكّل, "hello world") == "hello world", safe(شكّل, "hello world"))

check("من_غير_تشكيل بتشيل الحركات", safe(من_غير_تشكيل, "مُحَمَّد") == "محمد",
      safe(من_غير_تشكيل, "مُحَمَّد"))
check("من_غير_تشكيل بتسيب التطويل",
      safe(من_غير_تشكيل, "مُحـــمَّد") == "محـــمد",
      safe(من_غير_تشكيل, "مُحـــمَّد"))
check("من_غير_تشكيل على نص من غير حركات بترجّعه زي ما هو",
      safe(من_غير_تشكيل, "الكتاب") == "الكتاب", safe(من_غير_تشكيل, "الكتاب"))
check("فيه_تشكيل بـTrue على نص مشكّل", safe(فيه_تشكيل, "مِنْ") is True,
      safe(فيه_تشكيل, "مِنْ"))
check("فيه_تشكيل بـFalse على نص من غير حركات", safe(فيه_تشكيل, "من") is False,
      safe(فيه_تشكيل, "من"))

عينة = ['كتاب', 'مدرسة', 'كبير', 'ساعة', 'طريق', 'يوم', 'معلم', 'جميل',
        'بحر', 'قهوة', 'بيت', 'الله']
عينة_غلط = [ك for ك in عينة
             if safe(شكّل, ك) != (_Apl_TASHKEEL_KALIMAT or {}).get(ك)]
check("كل كلمة في العينة بتتشكّل زي القاموس", عينة_غلط == [], عينة_غلط[:5])

مفاتيح_نضيفة = [ك for ك in (_Apl_TASHKEEL_KALIMAT or {}) if حركات(ك)]
check("مفاتيح القاموس كلها من غير حركات", مفاتيح_نضيفة == [], مفاتيح_نضيفة[:5])
حروف_متطابقة = [ك for ك, ق in (_Apl_TASHKEEL_KALIMAT or {}).items()
                if من_غير_حركات(ق) != ك]
check("كل قيمة في القاموس ليها نفس حروف مفتاحها", حروف_متطابقة == [],
      حروف_متطابقة[:5])
قيم_من_غير_حركات = [ك for ك, ق in (_Apl_TASHKEEL_KALIMAT or {}).items() if not حركات(ق)]
check("كل قيمة في القاموس فيها حركة", قيم_من_غير_حركات == [],
      قيم_من_غير_حركات[:5])

code, out, err = run('اطبع(شكّل("من البيت الكبير"))\n')
check("برنامج APL بيطبع النص المشكّل", out.strip() == "مِنْ الْبَيْت الْكَبِير",
      out + err)
code, out, err = run('اطبع(فيه_تشكيل(شكّل("كتاب")))\n')
check("برنامج APL: الناتج فيه تشكيل", out.strip() == "True", out + err)
code, out, err = run('اطبع(من_غير_تشكيل("كِتَاب"))\n')
check("برنامج APL بيشيل التشكيل", out.strip() == "كتاب", out + err)

print()
print("كل اختبارات التشكيل التلقائي نجحت" if not failures else "%d اختبار فشل" % failures)
sys.exit(1 if failures else 0)

"""تطبيع النص العربي للبحث: التشكيل وأ/إ/آ وى/ي وة/ه قبل المقارنة.

Usage:  python tests/test_text_normalize.py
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

work = Path(tempfile.mkdtemp(prefix="aplnorm"))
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
تطبيع = namespace.get("تطبيع")
نفس_النص = namespace.get("نفس_النص")
فيه_عربي = namespace.get("فيه_عربي")


def safe(fn, *args):
    return None if fn is None else fn(*args)


def raises(fn, *args):
    if fn is None:
        return False
    try:
        fn(*args)
    except ValueError:
        return True
    except Exception:
        return False
    return False


check("التشكيل بيتشال", safe(تطبيع, "مُحَمَّد") == "محمد", safe(تطبيع, "مُحَمَّد"))
check("الألف بأشكالها بتتوحّد", safe(تطبيع, "أحمد") == "احمد"
      and safe(تطبيع, "إسلام") == "اسلام" and safe(تطبيع, "آمن") == "امن",
      [safe(تطبيع, w) for w in ("أحمد", "إسلام", "آمن")])
check("الألف الخنجرية ٱ بتتوحّد", safe(تطبيع, "ٱلله") == "الله", safe(تطبيع, "ٱلله"))
check("الألف المقصورة ى بتبقى ي", safe(تطبيع, "مصطفى") == "مصطفي", safe(تطبيع, "مصطفى"))
check("التاء المربوطة ة بتبقى ه", safe(تطبيع, "مدرسة") == "مدرسه", safe(تطبيع, "مدرسة"))
check("التطويل ـ بيتشال", safe(تطبيع, "محـــمد") == "محمد", safe(تطبيع, "محـــمد"))
check("المسافات الزيادة بتتجمّع", safe(تطبيع, "  أحمد   علي ") == "احمد علي",
      safe(تطبيع, "  أحمد   علي "))
check("اللاتيني زي ما هو", safe(تطبيع, "Hello World") == "Hello World")
check("النص الفاضي بيفضل فاضي", safe(تطبيع, "") == "")
check("الرقم بيتحول لنص زي ما هو", safe(تطبيع, 125) == "125")
check("المقارنة بتتجاهل التشكيل", safe(نفس_النص, "مُحَمَّد", "محمد") is True)
check("المقارنة بتتجاهل الهمزة", safe(نفس_النص, "أحمد", "احمد") is True)
check("المقارنة بتتجاهل ة/ه", safe(نفس_النص, "مدرسة", "مدرسه") is True)
check("المقارنة بترجع False لكلمتين مختلفين", safe(نفس_النص, "خالد", "وليد") is False)
check("البحث بيلاقي مع التشكيل", safe(فيه_عربي, "مُحَمَّد علي", "محمد") is True)
check("البحث بيلاقي مع ة/ه", safe(فيه_عربي, "مدرسة الأمل", "مدرسه") is True)
check("البحث بيرجع False لو مش موجود", safe(فيه_عربي, "أحمد", "محمود") is False)
check("البحث بكلمة فاضية بيرمي خطأ", raises(فيه_عربي, "أحمد", "   "))

# --- البرنامج نفسه ---------------------------------------------------------
code, out, err = run('اطبع(تطبيع("مُحَمَّد"))\n')
check("برنامج APL بيطبّع", out.strip() == "محمد", out + err)
code, out, err = run('اطبع(نفس_النص("أحمد", "احمد"))\n')
check("برنامج APL بيقارن", out.strip() == "True", out + err)
code, out, err = run('لو فيه_عربي("مدرسة الأمل", "مدرسه"):\n'
                     '    اطبع("لقيتها")\n')
check("البحث جوه شرط APL", out.strip() == "لقيتها", out + err)
code, out, err = run('كلمات = ["مدرسة", "كتاب", "قلم"]\n'
                     'لكل ك في كلمات:\n'
                     '    لو فيه_عربي(ك, "مدرسه"):\n'
                     '        اطبع(ك)\n')
check("البحث جوه قايمة كلمات", out.strip() == "مدرسة", out + err)

print()
print("كل اختبارات تطبيع النص نجحت" if not failures else "%d اختبار فشل" % failures)
sys.exit(1 if failures else 0)

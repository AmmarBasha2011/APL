"""تعداد: قيم ثابتة مسمّاة، والأعضاء بأسمائها العربية.

Usage:  python tests/test_enum.py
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

work = Path(tempfile.mkdtemp(prefix="aplenum"))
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
تعداد = namespace.get("تعداد")


def safe(*args):
    # على main قبل الميزة الدالة مش موجودة، فالاختبار بيفشل واحد واحد.
    return None if تعداد is None else تعداد(*args)


def raises(*args):
    if تعداد is None:
        return False
    try:
        تعداد(*args)
    except ValueError:
        return True
    except Exception:
        return False
    return False


الحالة = safe("الحالة", "نشط، معطل")
check("تعداد بيرجع صنف", isinstance(الحالة, type), type(الحالة))
check("العضو اسمه عربي", getattr(getattr(الحالة, "نشط", None), "name", None) == "نشط",
      الحالة)
check("الترقيم بيبدأ من 1 بترتيب الكتابة",
      getattr(getattr(الحالة, "نشط", None), "value", None) == 1
      and getattr(getattr(الحالة, "معطل", None), "value", None) == 2, الحالة)
check("أسماء() بترجع الأسماء بترتيبها",
      الحالة is not None and الحالة.أسماء() == ["نشط", "معطل"],
      None if الحالة is None else الحالة.أسماء())
check("قيم() بترجع الأرقام بترتيبها",
      الحالة is not None and الحالة.قيم() == [1, 2],
      None if الحالة is None else الحالة.قيم())
check("فيه() بتعرف الموجود",
      الحالة is not None and الحالة.فيه("نشط") is True)
check("فيه() بترفض اللي مش موجود",
      الحالة is not None and الحالة.فيه("موقوف") is False)
check("من_الاسم() بترجع العضو",
      الحالة is not None and الحالة.من_الاسم("معطل") is الحالة.معطل)
check("الأعضاء بيتقارنوا ببعض",
      الحالة is not None and الحالة.نشط == الحالة.نشط and الحالة.نشط != الحالة.معطل)
check("العضو مش نص عادي", الحالة is not None and الحالة.نشط != "نشط")
مسافات = safe("الحالة", "  نشط , معطل  ")
check("المسافات حوالين الأسماء بتتشال",
      مسافات is not None and مسافات.أسماء() == ["نشط", "معطل"],
      None if مسافات is None else مسافات.أسماء())
لاتيني = safe("الحالة", "نشط, pending")
check("أسماء لاتينية بتنفع كمان",
      لاتيني is not None and لاتيني.أسماء() == ["نشط", "pending"])
واحد = safe("الحالة", "نشط")
check("عضو واحد يكفي", واحد is not None and واحد.قيم() == [1])
رفض = False
if الحالة is not None:
    try:
        الحالة.من_الاسم("موقوف")
    except ValueError as خطأ:
        رفض = "موقوف" in str(خطأ) and "نشط" in str(خطأ)
check("خطأ من_الاسم بيقول الأسماء المتاحة", رفض)
check("تعداد بترفض قايمة فاضية", raises("الحالة", "   "))
check("تعداد بترفض اسم مش صالح", raises("123", "نشط"))

# --- البرنامج نفسه: تعداد متوصّل باللغة -------------------------------------
code, out, err = run('الحالة = تعداد("الحالة", "نشط، معطل")\n'
                     'اطبع(الحالة.نشط.name)\n'
                     'اطبع(الحالة.معطل.value)\n'
                     'اطبع(الحالة.أسماء())\n')
lines = [line.strip() for line in out.strip().splitlines()]
check("برنامج APL بيطبع اسم العضو", lines[:1] == ["نشط"], out + err)
check("برنامج APL بيطبع رقم العضو", lines[1:2] == ["2"], out + err)
check("برنامج APL بيطبع الأسماء", lines[2:3] == ["['نشط', 'معطل']"], out + err)

code, out, err = run('الحالة = تعداد("الحالة", "نشط، معطل")\n'
                     'لو الحالة.من_الاسم("معطل") == الحالة.معطل:\n'
                     '    اطبع("تمام")\n')
check("المقارنة جوه شرط APL", out.strip() == "تمام", out + err)

code, out, err = run('الحالة = تعداد("الحالة", "نشط، معطل")\n'
                     'اطبع(الحالة.من_الاسم("موقوف"))\n')
text = out + err
check("خطأ الأعضاء بيطلع بالعربي جوه البرنامج",
      code != 0 and "موقوف" in text and "نشط" in text, text[:300])

print()
print("كل اختبارات التعداد نجحت" if not failures else "%d اختبار فشل" % failures)
sys.exit(1 if failures else 0)

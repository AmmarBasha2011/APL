"""عمار نظّف-كود: حذف الاستيرادات والمتغيرات اللي مش مستخدمة.

Usage:  python tests/test_clean_code.py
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
from core.cli import COMMANDS, _command  # noqa: E402

work = Path(tempfile.mkdtemp(prefix="aplclean"))
env = dict(os.environ, APL_HOME=str(work / "home"), PYTHONIOENCODING="utf-8",
           PYTHONUTF8="1")
failures = 0


def clean(text):
    for mark in ("\u202a", "\u202b", "\u202c", "\u200e", "\u200f", "\u061c"):
        text = text.replace(mark, "")
    return text


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:400]))
    failures += 0 if ok else 1


def write(name, text):
    path = work / name
    path.write_text(text, encoding="utf-8")
    return path


def run(*args):
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), *args],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env, timeout=120)
    return done.returncode, clean(done.stdout), clean(done.stderr)


def clean_code(path, *extra):
    return run("نظّف-كود", str(path), *extra)


def lint(path):
    return run("فحص-الجودة", str(path))


def execute(path):
    return run(str(path))


# --- الأمر متسجّل ---------------------------------------------------------
check("نظّف-كود متسجّل", _command("نظّف-كود") == "clean-code", _command("نظّف-كود"))
check("clean-code في الأوامر", "clean-code" in COMMANDS, "clean-code")

# --- استيراد مش مستخدم ----------------------------------------------------
p = write("استيراد.apl", "استورد json\nس = 1\nاطبع(س)\n")
code, out, err = lint(p)
check("قبل: الفحص بيلاقي الاستيراد", "unused-import" in out, out)
code, out, err = clean_code(p)
check("استيراد: كود الخروج صفر", code == 0, (code, out, err))
check("استيراد: السطر اتشال", "استورد json" not in p.read_text(encoding="utf-8"), p.read_text(encoding="utf-8"))
check("استيراد: قال إيه اللي اتشال", "استيراد مش مستخدم" in out and "json" in out, out)
code, out, err = lint(p)
check("بعد: الفحص نضيف", "ملاحظات" in out and "unused-import" not in out, out)
code, out, err = execute(p)
check("بعد: البرنامج لسه بيشتغل", code == 0 and "1" in out, (code, out, err))

# --- --جرّب ---------------------------------------------------------------
q = write("جرّب.apl", "استورد json\nاطبع(1)\n")
قبل = q.read_text(encoding="utf-8")
code, out, err = clean_code(q, "--جرّب")
check("--جرّب: كود صفر", code == 0, (code, out, err))
check("--جرّب: قال إن مفيش كتابة", "مفيش حاجة اتكتبت" in out, out)
check("--جرّب: الملف ما اتغيّرش", q.read_text(encoding="utf-8") == قبل, q.read_text(encoding="utf-8"))

# --- متغير مش مقروء -------------------------------------------------------
r = write("متغير.apl", "دالة تجربة():\n    س = 5\n    ارجع 1\n\nاطبع(تجربة())\n")
code, out, err = clean_code(r)
check("متغير: اتشال", code == 0 and "س = 5" not in r.read_text(encoding="utf-8"),
      (code, out, r.read_text(encoding="utf-8")))
code, out, err = execute(r)
check("متغير: البرنامج لسه بيرجع 1", code == 0 and "1" in out, (code, out, err))

# --- تحذيرات تانية بتتساب زي ما هي ---------------------------------------
w = write("غير-قابل.apl", "استورد json\nدالة ت():\n    ارجع 1\n    اطبع(9)\n\nاطبع(ت())\n")
code, out, err = clean_code(w)
نص = w.read_text(encoding="utf-8")
check("تحذير تاني: الاستيراد اتشال", code == 0 and "استورد json" not in نص, (code, out, نص))
check("تحذير تاني: سطر بعد ارجع فضل", "اطبع(9)" in نص, نص)
code, out, err = lint(w)
check("تحذير تاني: التحذير لسه موجود", "unreachable" in out, out)

# --- سطر فيه أكتر من جملة ما بيتشالش -------------------------------------
x = write("جملتين.apl", "دالة ت():\n    س = 1; ص = 2\n    ارجع س\n\nاطبع(ت())\n")
قبل = x.read_text(encoding="utf-8")
code, out, err = clean_code(x)
check("جملتين: وقف من غير كتابة", "مفيش حاجة تتشال" in out, (code, out, err))
check("جملتين: الملف زي ما هو", x.read_text(encoding="utf-8") == قبل, x.read_text(encoding="utf-8"))
code, out, err = execute(x)
check("جملتين: البرنامج لسه بيشتغل", code == 0 and "1" in out, (code, out, err))

# --- سلسلة: الحذف بيعمل تحذير جديد فبيوقف ---------------------------------
s = write("سلسلة.apl", "دالة تجربة():\n    س = 5\n    ص = س\n    ارجع 1\n\nاطبع(تجربة())\n")
قبل = s.read_text(encoding="utf-8")
code, out, err = clean_code(s)
check("سلسلة: كود الخروج واحد", code == 1, (code, out, err))
check("سلسلة: قال إن فيه تحذير جديد", "تحذير جديد" in err, err)
check("سلسلة: الملف ما اتغيّرش", s.read_text(encoding="utf-8") == قبل, s.read_text(encoding="utf-8"))

# --- --خرج ---------------------------------------------------------------
t = write("أصل.apl", "استورد json\nاطبع(2)\n")
هدف = work / "نسخة.apl"
code, out, err = clean_code(t, "--خرج", str(هدف))
check("--خرج: اتكتب في الملف التاني", code == 0 and هدف.exists(), (code, out, err))
check("--خرج: الأصل ما اتغيّرش", "استورد json" in t.read_text(encoding="utf-8"), t.read_text(encoding="utf-8"))
check("--خرج: النسخة نضيفة", "استورد json" not in هدف.read_text(encoding="utf-8"),
      هدف.read_text(encoding="utf-8"))

# --- ملف نضيف -------------------------------------------------------------
u = write("نضيف.apl", "اطبع(3)\n")
code, out, err = clean_code(u)
check("نضيف: مفيش حاجة تتشال", code == 0 and "مفيش حاجة تتشال" in out, out)
check("نضيف: الملف زي ما هو", u.read_text(encoding="utf-8") == "اطبع(3)\n", u.read_text(encoding="utf-8"))

# --- أخطاء المدخلات -------------------------------------------------------
code, out, err = clean_code(work / "مش-موجود.apl")
check("ملف مش موجود: كود 2", code == 2, (code, out, err))
code, out, err = clean_code(work / "مش-موجود.apl", "--مش-خيار")
check("خيار مش معروف: كود 2", code == 2, (code, out, err))
v = write("صياغة.apl", "دالة ناقصة(\n")
code, out, err = clean_code(v)
check("خطأ صياغة: كود 2", code == 2, (code, out, err))
check("خطأ صياغة: الملف ما اتغيّرش", v.read_text(encoding="utf-8") == "دالة ناقصة(\n", v.read_text(encoding="utf-8"))

print()
print("كل اختبارات نظّف-كود نجحت" if not failures else "%d اختبار فشل" % failures)
sys.exit(1 if failures else 0)

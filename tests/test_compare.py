"""عمار قارن: مقارنة ناتج برنامجين أو ملفين سطر بسطر.

Usage:  python tests/test_compare.py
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

work = Path(tempfile.mkdtemp(prefix="aplcmp"))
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


def write(name, text):
    path = work / name
    path.write_text(text, encoding="utf-8")
    return str(path)


def compare(*args):
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "قارن", *args],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env, timeout=120)
    return done.returncode, clean(done.stdout), clean(done.stderr)


# --- الأمر متسجّل ---------------------------------------------------------
check("قارن متسجّل كأمر", _command("قارن") == "compare", _command("قارن"))
check("compare في قايمة الأوامر", "compare" in COMMANDS, "compare")

# --- برنامجين زي بعض ------------------------------------------------------
أ = write("أ.apl", "اطبع(1)\nاطبع(2)\n")
ب = write("ب.apl", "اطبع(1)\nاطبع(2)\n")
code, out, err = compare(أ, ب)
check("زي بعض: كود الخروج صفر", code == 0, (code, out, err))
check("زي بعض: بيقول مفيش فرق", "مفيش فرق" in out, out)
check("زي بعض: بيعرض عدد السطور", "2" in out, out)

# --- فرق في سطر -----------------------------------------------------------
ج = write("ج.apl", "اطبع(1)\nاطبع(3)\n")
code, out, err = compare(أ, ج)
check("فرق: كود الخروج واحد", code == 1, (code, out, err))
check("فرق: رقم السطر مظبوط", "سطر 2" in out, out)
check("فرق: بيعرض القديم", "قديم: 2" in out, out)
check("فرق: بيعرض الجديد", "جديد: 3" in out, out)
check("فرق: العدد في الملخص", "فرق في 1 سطر من 2" in out, out)

# --- --ملخص ---------------------------------------------------------------
code, out, err = compare(أ, ج, "--ملخص")
check("--ملخص: كود الخروج لسه واحد", code == 1, (code, out, err))
check("--ملخص: مفيش تفاصيل السطور", "قديم:" not in out and "سطر 2" not in out, out)
check("--ملخص: العدد موجود", "فرق في 1 سطر" in out, out)

# --- ملفين نص -------------------------------------------------------------
ن1 = write("ن1.txt", "سطر أول\nسطر تاني\n")
ن2 = write("ن2.txt", "سطر أول\nسطر تالت\n")
code, out, err = compare(ن1, ن2)
check("نص: الفرق بينهم بيتلقط", code == 1 and "سطر تاني" in out and "سطر تالت" in out, out)
ن3 = write("ن3.txt", "سطر أول\nسطر تاني\n")
code, out, err = compare(ن1, ن3)
check("نص: زي بعض بصفر", code == 0 and "مفيش فرق" in out, out)

# --- سطر زايد وسطر ناقص ---------------------------------------------------
زيادة = write("زيادة.txt", "أ\nب\nج\n")
ناقص = write("ناقص.txt", "أ\nب\n")
code, out, err = compare(ناقص, زيادة)
check("سطر زايد: بيتعدّ", code == 1 and "فرق في 1 سطر من 3" in out, out)
check("سطر زايد: بيعرض الجديد بس", "جديد: ج" in out and "قديم: ج" not in out, out)
code, out, err = compare(زيادة, ناقص)
check("سطر ناقص: بيعرض القديم بس", code == 1 and "قديم: ج" in out and "جديد: ج" not in out, out)

# --- عربي في الخرج --------------------------------------------------------
ع1 = write("ع1.txt", "السلام عليكم\nإزيك\n")
ع2 = write("ع2.txt", "السلام عليكم\nإزيك يا صاحبي\n")
code, out, err = compare(ع1, ع2)
check("عربي: النص بيتعرض زي ما هو", "إزيك يا صاحبي" in out, out)

# --- أخطاء ---------------------------------------------------------------
code, out, err = compare(str(work / "مش-موجود.apl"), ب)
check("ملف مش موجود: كود 2", code == 2, (code, out, err))
check("ملف مش موجود: رسالة عربية", "مش موجود" in err, err)
خطأ = write("خطأ.apl", "اطبع(1/0)\n")
code, out, err = compare(خطأ, ب)
check("برنامج بيرمي خطأ: كود 2", code == 2, (code, out, err))
check("برنامج بيرمي خطأ: بيقول وقف بخطأ", "وقف بخطأ" in err, err)
code, out, err = compare(أ)
check("مسار واحد: كود 2", code == 2, (code, out, err))
code, out, err = compare(أ, ب, "--مش-خيار")
check("خيار مش معروف: كود 2", code == 2, (code, out, err))

# --- --سياق ---------------------------------------------------------------
طويل1 = write("طويل1.txt", "\n".join("س%d" % i for i in range(1, 11)) + "\n")
طويل2 = write("طويل2.txt", "\n".join("س%d" % i if i != 5 else "مختلف" for i in range(1, 11)) + "\n")
code, out, err = compare(طويل1, طويل2, "--سياق", "2")
check("--سياق: بيحطّ فاصل حوالين الفرق", "…" in out, out)
check("--سياق: الفرق نفسه موجود", "مختلف" in out, out)

# --- --help ---------------------------------------------------------------
code, out, err = compare("--help")
check("--help: كود صفر وفيه الاسم", code == 0 and "عمار قارن" in out, out)

print()
print("كل اختبارات عمار قارن نجحت" if not failures else "%d اختبار فشل" % failures)
sys.exit(1 if failures else 0)

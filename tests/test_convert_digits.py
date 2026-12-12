"""عمار تحويل-أرقام: تحويل ملف بين الأرقام الهندية واللاتينية.

Usage:  python tests/test_convert_digits.py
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

work = Path(tempfile.mkdtemp(prefix="apldigits"))
env = dict(os.environ, APL_HOME=str(work / "home"), PYTHONIOENCODING="utf-8",
           PYTHONUTF8="1")
failures = 0


def clean(text):
    for mark in ("\u202a", "\u202b", "\u202c", "\u200e", "\u200f", "\u061c"):
        text = text.replace(mark, "")
    return text


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:300]))
    failures += 0 if ok else 1


def write(name, text):
    path = work / name
    path.write_text(text, encoding="utf-8")
    return path


def convert(*args):
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "تحويل-أرقام", *args],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env, timeout=120)
    return done.returncode, clean(done.stdout), clean(done.stderr)


def run(path):
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), str(path)],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env, timeout=120)
    return done.returncode, clean(done.stdout), clean(done.stderr)


# --- الأمر متسجّل ---------------------------------------------------------
check("تحويل-أرقام متسجّل", _command("تحويل-أرقام") == "convert-digits", _command("تحويل-أرقام"))
check("convert-digits في الأوامر", "convert-digits" in COMMANDS, "convert-digits")

# --- الكود بيتحوّل والنصوص لأ --------------------------------------------
p = write("كود.apl", 'س = 125\nاطبع("رقم 125 جوه نص")  # تعليق 125\n')
code, out, err = convert(str(p), "--إلى-هندية")
نص = p.read_text(encoding="utf-8")
check("إلى هندية: كود الخروج صفر", code == 0, (code, out, err))
check("إلى هندية: الرقم في الكود اتحوّل", "س = ١٢٥" in نص, نص)
check("إلى هندية: النص ما اتلمسش", '"رقم 125 جوه نص"' in نص, نص)
check("إلى هندية: التعليق ما اتلمسش", "# تعليق 125" in نص, نص)
check("إلى هندية: العدد مطبوع", "3" in out and "هندية" in out, out)
code, out, err = run(p)
check("إلى هندية: البرنامج لسه بيشتغل", code == 0, (code, out, err))

code, out, err = convert(str(p), "--إلى-لاتينية")
نص = p.read_text(encoding="utf-8")
check("إلى لاتينية: رجع زي الأول", "س = 125" in نص and '"رقم 125 جوه نص"' in نص, نص)

# --- نص متعدد الأسطر ------------------------------------------------------
q = write("متعدد.apl", 'ن = """سطر 9\nرقم 42"""\nس = 7\n')
code, out, err = convert(str(q), "--إلى-هندية")
نص = q.read_text(encoding="utf-8")
check("متعدد: النص المتعدد ما اتلمسش", "سطر 9" in نص and "رقم 42" in نص, نص)
check("متعدد: الكود اتحوّل", "س = ٧" in نص, نص)

# --- نص متعدد جواه علامات تنصيص -----------------------------------------
q2 = write("متعدد-جوه.apl", 'ن = """قال "أهلاً 9 مرات"""\nس = 8\n')
code, out, err = convert(str(q2), "--إلى-هندية")
نص = q2.read_text(encoding="utf-8")
check("متعدد جوه تنصيص واحد: الرقم ما اتلمسش", "9 مرات" in نص, نص)
check("متعدد جواه تنصيص: الكود اتحوّل", "س = ٨" in نص, نص)

# --- الذهاب والعودة -------------------------------------------------------
r = write("دورة.apl", 'س = 123\nاطبع("456")\n# 789\nص = 0\n')
الأصل = r.read_text(encoding="utf-8")
convert(str(r), "--إلى-هندية")
convert(str(r), "--إلى-لاتينية")
check("الذهاب والعودة بيرجّع الملف زي ما كان", r.read_text(encoding="utf-8") == الأصل,
      r.read_text(encoding="utf-8"))

# --- --جرّب و--خرج -------------------------------------------------------
s = write("جرّب.apl", 'س = 5\n')
قبل = s.read_text(encoding="utf-8")
code, out, err = convert(str(s), "--إلى-هندية", "--جرّب")
check("--جرّب: مفيش كتابة", s.read_text(encoding="utf-8") == قبل, s.read_text(encoding="utf-8"))
check("--جرّب: قال إن مفيش كتابة", "مفيش حاجة اتكتبت" in out, out)
هدف = work / "نسخة.apl"
code, out, err = convert(str(s), "--إلى-هندية", "--خرج", str(هدف))
check("--خرج: النسخة اتحوّلت", code == 0 and "س = ٥" in هدف.read_text(encoding="utf-8"),
      (code, out, هدف.read_text(encoding="utf-8") if هدف.exists() else ""))
check("--خرج: الأصل ما اتغيّرش", s.read_text(encoding="utf-8") == قبل, s.read_text(encoding="utf-8"))

# --- ملف مفيهوش أرقام ----------------------------------------------------
t = write("فاضي.apl", 'اطبع("أ")\n')
code, out, err = convert(str(t), "--إلى-هندية")
check("ملف بلا أرقام: صفر ومفيش تغيير", code == 0 and "مفيش أرقام" in out, out)

# --- أخطاء المدخلات -------------------------------------------------------
code, out, err = convert(str(work / "مش-موجود.apl"), "--إلى-هندية")
check("ملف مش موجود: 2", code == 2, (code, out, err))
code, out, err = convert(str(t))
check("من غير اتجاه: 2", code == 2, (code, out, err))
code, out, err = convert(str(t), "--إلى-هندية", "--مش-خيار")
check("خيار غلط: 2", code == 2, (code, out, err))
code, out, err = convert("--help")
check("--help: صفر وفيه الاسم", code == 0 and "عمار تحويل-أرقام" in out, out)

print()
print("كل اختبارات تحويل الأرقام نجحت" if not failures else "%d اختبار فشل" % failures)
sys.exit(1 if failures else 0)

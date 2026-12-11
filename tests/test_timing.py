"""توقيت: قياس زمن كتلة كود وطباعته بالعربي.

Usage:  python tests/test_timing.py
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

work = Path(tempfile.mkdtemp(prefix="apltime"))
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


def run(src):
    path = work / "case.apl"
    path.write_text(src, encoding="utf-8")
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), str(path)],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env, timeout=120)
    return done.returncode, clean(done.stdout), clean(done.stderr)


namespace = {}
exec(compile(_RUNTIME, "<runtime>", "exec"), namespace)
مدة = namespace.get("مدة")
توقيت = namespace.get("توقيت")


def safe(fn, *args, **kwargs):
    return None if fn is None else fn(*args, **kwargs)


# --- الدوال موجودة --------------------------------------------------------
check("مدة وتوقيت موجودين", مدة is not None and توقيت is not None, (مدة, توقيت))

# --- مدة ------------------------------------------------------------------
for قيمة, متوقع in [(0.42, "420 مللي ثانية"), (65, "دقيقة و5 ثواني"),
                    (125, "دقيقتين و5 ثواني"), (60, "دقيقة"),
                    (3725, "ساعة ودقيقتين و5 ثواني"), (0, "0 ثانية"),
                    (1, "ثانية"), (2, "ثانيتين"), (12, "12 ثانية"),
                    (3600, "ساعة")]:
    got = safe(مدة, قيمة)
    check("مدة(%s) = «%s»" % (قيمة, متوقع), got == متوقع, got)
check("مدة بتقبل نص رقمي", safe(مدة, "65") == "دقيقة و5 ثواني", safe(مدة, "65"))

# --- مدير السياق ----------------------------------------------------------
كائن = safe(توقيت)
check("توقيت بيرجّع مدير سياق", hasattr(كائن, "__enter__") and hasattr(كائن, "__exit__"), كائن)
try:
    كائن.__enter__()
    كائن.__exit__(None, None, None)
except Exception as خطأ:  # مدير السياق المكسور يتسجّل فشل مش يوقف الاختبارات
    print("  (مدير السياق رمى:", خطأ, ")")
check("الثواني بتتسجّل بعد الخروج", isinstance(كائن.الثواني, float) and كائن.الثواني >= 0, كائن.الثواني)

# --- من APL ---------------------------------------------------------------
code, out, err = run('مع توقيت() كـ ت:\n'
                     '    س = 0\n'
                     '    لكل ع في نطاق(1000):\n'
                     '        س = س + ع\n'
                     '\n'
                     'اطبع(س)\n')
check("APL: البرنامج خلص بصفر", code == 0, (code, out, err))
check("APL: طباعة الوقت بالعربي", "الوقت:" in out, out)
check("APL: مفيش كلمة إنجليزية في سطر الوقت",
      all(word not in out for word in ("seconds", "ms", "elapsed")), out)
check("APL: خرج البرنامج نفسه موجود", "499500" in out, out)

code, out, err = run('مع توقيت("الحلقة") كـ ت:\n'
                     '    مجموع = 0\n'
                     '    لكل ع في نطاق(10):\n'
                     '        مجموع = مجموع + ع\n')
check("APL: الاسم بيظهر في السطر", "الوقت (الحلقة):" in out, out)

code, out, err = run('مع توقيت(هادئ=True) كـ ت:\n'
                     '    س = 1\n'
                     '\n'
                     'اطبع("س =", س)\n')
check("هادئ: مفيش طباعة وقت", "الوقت" not in out, out)
check("هادئ: البرنامج نفسه شغال", "س = 1" in out, out)

code, out, err = run('دالة حساب():\n'
                     '    مع توقيت() كـ ت:\n'
                     '        ارجع 7\n'
                     '\n'
                     'اطبع(حساب())\n')
check("جوه دالة: الوقت بيتطبع والرجوع شغال", code == 0 and "الوقت:" in out and "7" in out,
      (code, out, err))

code, out, err = run('اطبع(مدة(90))\n')
check("مدة من APL", "دقيقة و30 ثانية" in out, out)

print()
print("كل اختبارات التوقيت نجحت" if not failures else "%d اختبار فشل" % failures)
sys.exit(1 if failures else 0)

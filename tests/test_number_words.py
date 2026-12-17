"""الأرقام بالحروف والعكس: بالحروف(125) -> «مئة وخمسة وعشرون» و«بالأرقام» بترجّعها.

Usage:  python tests/test_number_words.py
"""
import os
import re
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

work = Path(tempfile.mkdtemp(prefix="aplnum"))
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


# --- الحروف في الاتجاه الواحد ----------------------------------------------
namespace = {}
exec(compile(_RUNTIME, "<runtime>", "exec"), namespace)
بالحروف = namespace.get("بالحروف")
بالأرقام = namespace.get("بالأرقام")


def safe(fn, *args):
    # على main قبل الميزة الدوال مش موجودة، فالاختبار بيفشل واحد واحد
    # بدل ما يقف كله على KeyError.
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

FORWARD = [
    (0, "صفر"),
    (1, "واحد"),
    (2, "اثنان"),
    (11, "أحد عشر"),
    (12, "اثنا عشر"),
    (20, "عشرون"),
    (21, "واحد وعشرون"),
    (100, "مئة"),
    (125, "مئة وخمسة وعشرون"),
    (200, "مئتان"),
    (300, "ثلاثمئة"),
    (999, "تسعمئة وتسعة وتسعون"),
    (1000, "ألف"),
    (2000, "ألفان"),
    (3000, "ثلاثة آلاف"),
    (11000, "أحد عشر ألفًا"),
    (125000, "مئة وخمسة وعشرون ألفًا"),
    (500000, "خمسمئة ألف"),
    (1000000, "مليون"),
    (2000000, "مليونان"),
    (3500000, "ثلاثة ملايين وخمسمئة ألف"),
    (-5, "سالب خمسة"),
    (1000000000, "مليار"),
]
for number, want in FORWARD:
    got = safe(بالحروف, number)
    check("بالحروف(%s)" % number, got == want, got)

# --- والعكس: من النص للرقم -------------------------------------------------
BACKWARD = [
    ("مئة وخمسة وعشرون", 125),
    ("ألفان", 2000),
    ("ثلاثة آلاف", 3000),
    ("سالب خمسة", -5),
    ("مائة", 100),
    ("مئة و خمسة", 105),
    ("42", 42),
    ("خمسمئة ألف", 500000),
]
for text, want in BACKWARD:
    got = safe(بالأرقام, text)
    check("بالأرقام(«%s»)" % text, got == want, got)

check("الرحلة رايحة جاية 1234567",
      safe(بالأرقام, safe(بالحروف, 1234567)) == 1234567, safe(بالحروف, 1234567))
كل_الأرقام = bool(بالحروف and بالأرقام) and all(
    بالأرقام(بالحروف(n)) == n for n in range(0, 3001))
check("كل رقم من 0 لـ3000 بيرجع زي ما هو", كل_الأرقام)

# --- الكسور: نص ونصف وربع وثلاثة أرباع، والباقي «فاصلة» + الجزء العشري -----
FRACTIONS = [
    (12.5, "اثنا عشر ونصف"),
    (0.5, "نصف"),
    (3.25, "ثلاثة وربع"),
    (0.75, "ثلاثة أرباع"),
    (3.14, "ثلاثة فاصلة أربعة عشر"),
    (-2.5, "سالب اثنان ونصف"),
]
for number, want in FRACTIONS:
    got = safe(بالحروف, number)
    check("بالحروف(%s)" % number, got == want, got)

FRACTIONS_BACK = [
    ("اثنا عشر ونصف", 12.5),
    ("نصف", 0.5),
    ("ثلاثة وربع", 3.25),
    ("ثلاثة أرباع", 0.75),
    ("ثلاثة فاصلة أربعة عشر", 3.14),
    ("سالب اثنان ونصف", -2.5),
]
for text, want in FRACTIONS_BACK:
    got = safe(بالأرقام, text)
    check("بالأرقام(«%s»)" % text, got == want, got)

check("الكسر رايح جاي", all(
    safe(بالأرقام, safe(بالحروف, n)) == n for n in (0.5, 1.25, 2.75, 3.14, 12.5, -2.5)))
check("بالأرقام بترفض نص مش رقم", raises(بالأرقام, "كلام فاضي"))
check("بالحروف بترفض رقم أكبر من تريليون", raises(بالحروف, 10 ** 12))

# --- البرنامج نفسه: الدالتين متوصّلين باللغة ------------------------------
code, out, err = run('اطبع(بالحروف(125))\nاطبع(بالأرقام("مئة وخمسة وعشرون"))\n')
lines = [line.strip() for line in out.strip().splitlines()]
check("برنامج APL بيطبع بالحروف", lines[:1] == ["مئة وخمسة وعشرون"], out + err)
check("برنامج APL بيطبع بالأرقام", lines[1:2] == ["125"], out + err)

code, out, err = run('اطبع(بالحروف(٣٥٠٠٠٠٠))\n')
check("بالحروف بتاخد الأرقام الهندية كمان",
      out.strip() == "ثلاثة ملايين وخمسمئة ألف", out + err)

print()
# --- عدد_ومعدود بالسالب: «سالب 3 كتب» مش «-3 كتاب» -------------------------
NEGATIVE_COUNTS = [
    ((-3, "كتاب"), "سالب 3 كتب"),
    ((-2, "كتاب"), "سالب كتابين"),
    ((-11, "كتاب"), "سالب 11 كتابًا"),
    ((-0.5, "كوباية"), "سالب نصف كوباية"),
]
for args, want in NEGATIVE_COUNTS:
    got = safe(namespace.get("عدد_ومعدود"), *args)
    check("عدد_ومعدود(%s, «%s») سالب" % args, got == want, got)
check("عدد_ومعدود الموجب زي ما هو",
      safe(namespace.get("عدد_ومعدود"), 3, "كتاب") == "3 كتب")

# --- عدد_ومعدود مع الكسور: «كتاب ونصف» مش «1.5 كتاب» -----------------------
COUNTS = [
    ((1.5, "كتاب"), "كتاب ونصف"),
    ((0.5, "كوباية"), "نصف كوباية"),
    ((2.5, "ساعة"), "ساعتين ونصف"),
    ((3.5, "كتاب"), "3 كتب ونصف"),
    ((0.25, "ساعة"), "ربع ساعة"),
    ((1.75, "يوم"), "يوم وثلاثة أرباع"),
    ((1.2, "كتاب"), "1.2 كتاب"),
]
for args, want in COUNTS:
    got = safe(namespace.get("عدد_ومعدود"), *args)
    check("عدد_ومعدود(%s, «%s»)" % args, got == want, got)

print("كل الاختبارات نجحت" if not failures else "%d اختبار فشل" % failures)
sys.exit(1 if failures else 0)

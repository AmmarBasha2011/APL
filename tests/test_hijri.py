"""التواريخ الهجرية: تحويل وطباعة وحساب بين الميلادي والهجري.

Usage:  python tests/test_hijri.py
"""
import datetime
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
work = Path(tempfile.mkdtemp(prefix="aplhijri"))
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


# --- تحويل معروف في الاتجاهين ------------------------------------------------
CASES = [
    ("ميلادي لهجري: 11 مارس 2024 أول رمضان 1445",
     'اطبع(هجري("2024-03-11"))\n', "1 رمضان 1445 هـ"),
    ("ميلادي لهجري: 1 يناير 2000",
     'اطبع(هجري("2000-01-01"))\n', "24 رمضان 1420 هـ"),
    ("هجري لميلادي: 1 رمضان 1445",
     'اطبع(ميلادي("1445-09-01"))\n', "2024-03-11"),
    ("آخر يوم في السنة الهجرية 1445",
     'اطبع(هجري("2024-07-07"))\n', "30 ذو الحجة 1445 هـ"),
    ("أول يوم في السنة الهجرية 1446",
     'اطبع(هجري("2024-07-08"))\n', "1 محرم 1446 هـ"),
    ("سنة هجرية كبيسة: 1445 فيها 355 يوم",
     'اطبع(هجري("2024-07-07") - هجري("2023-07-19") + 1)\n', "355"),
    ("سنة مش كبيسة: 1446 فيها 354 يوم",
     'اطبع(هجري("2025-06-26") - هجري("2024-07-08") + 1)\n', "354"),
    # الحساب
    ("زيادة 30 يوم على أول رمضان = أول شوال",
     'اطبع(هجري("2024-03-11") + 30)\n', "1 شوال 1445 هـ"),
    ("ناقص يوم = آخر شعبان",
     'اطبع(هجري("2024-03-11") - 1)\n', "29 شعبان 1445 هـ"),
    ("الفرق بين تاريخين بالأيام",
     'اطبع(هجري("2024-04-11") - هجري("2024-03-11"))\n', "31"),
    ("المقارنة بين تاريخين",
     'اطبع(هجري("2024-03-11") < هجري("2024-04-11"))\n', "True"),
    # الطباعة والخصائص
    ("الطباعة بالشكل الرقمي",
     'اطبع(هجري("2024-03-11").رقمي())\n', "1445-09-01"),
    ("السنة والشهر واليوم خصائص",
     'هـ = هجري("2024-03-11")\nاطبع(هـ.سنة, هـ.شهر, هـ.يوم)\n', "1445 9 1"),
    ("الرجوع لميلادي من الكائن نفسه",
     'اطبع(هجري("2026-12-11").ميلادي())\n', "2026-12-11"),
    ("من كائن تاريخ بايثون",
     'استورد datetime\nاطبع(هجري(datetime.date(2024, 3, 11)))\n', "1 رمضان 1445 هـ"),
    ("تاريخ_هجري بيتعمل من سنة وشهر ويوم",
     'اطبع(تاريخ_هجري(1445, 9, 1))\n', "1 رمضان 1445 هـ"),
    ("هجري() من غير وسيط بياخد النهارده",
     'اطبع("هـ" في نص(هجري()))\n', "True"),
]

for name, src, expected in CASES:
    code, out, err = run(src)
    check(name, code == 0 and expected in out,
          f"expected {expected!r}, got {out!r} {err[:200]!r}")

# --- الرفض برسالة عربية مفهومة -----------------------------------------------
BAD = [
    ("تاريخ ميلادي مش مفهوم",
     'اطبع(هجري("مش تاريخ"))\n', "سنة-شهر-يوم"),
    ("تاريخ هجري مش مفهوم",
     'اطبع(ميلادي("31-9-1445"))\n', "سنة-شهر-يوم"),
    ("يوم مش موجود في الشهر",
     'اطبع(تاريخ_هجري(1445, 9, 31))\n', "30 يوم"),
    ("شهر بره المدى",
     'اطبع(تاريخ_هجري(1445, 13, 1))\n', "من 1 لـ12"),
    ("نوع غلط",
     'اطبع(ميلادي(2024))\n', "تاريخ هجري"),
]
for name, src, expected in BAD:
    code, out, err = run(src)
    text = out + err
    check(name, code != 0 and expected in text, f"expected {expected!r}, got {text[:300]!r}")

# --- دورة كاملة على 200 سنة: كل يوم ميلادي يرجع نفسه --------------------------
from core.runner.runtime import _RUNTIME  # noqa: E402

ns = {}
exec(_RUNTIME, ns)
هجري, ميلادي = ns.get("هجري"), ns.get("ميلادي")
check("هجري() و ميلادي() موجودين في الرانتايم", هجري is not None and ميلادي is not None,
      sorted(k for k in ns if k in ("هجري", "ميلادي", "تاريخ_هجري")))
if هجري is None or ميلادي is None:
    print()
    print(f"{failures} فشل")
    raise SystemExit(1)
wrong = []
day = datetime.date(1900, 1, 1)
stop = datetime.date(2100, 12, 31)
while day <= stop:
    back = ميلادي(هجري(day))
    if back != day:
        wrong.append((day, back))
        if len(wrong) > 5:
            break
    day += datetime.timedelta(days=1)
check("كل يوم من 1900 لـ2100 بيرجع نفسه بعد التحويل والعكس", not wrong, wrong)

# الترتيب: تواريخ متزايدة ميلاديًا لازم تفضل متزايدة هجريًا
ordered = [هجري(datetime.date(2024, 1, 1) + datetime.timedelta(days=37 * i)) for i in range(60)]
check("الترتيب محفوظ بين التاريخين", all(a < b for a, b in zip(ordered, ordered[1:])), ordered[:3])

# حدود السنة الهجرية: طول كل شهر 29 أو 30، والسنة 354 أو 355
lengths = [ns["_طول_شهر_هجري"](1445, m) for m in range(1, 13)]
check("طول الشهر الهجري 29 أو 30", set(lengths) <= {29, 30}, lengths)
check("طول السنة الهجرية 354 أو 355", sum(lengths) in (354, 355), sum(lengths))

print()
print("كل فحوص التواريخ الهجرية نجحت" if failures == 0 else f"{failures} فشل")
raise SystemExit(1 if failures else 0)

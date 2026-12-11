"""صنف بيانات: حقول ومقارنة وطباعة جاهزة من غير كود زيادة.

Usage:  python tests/test_data_class.py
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
from core.runner.transpiler import transpile_line  # noqa: E402

work = Path(tempfile.mkdtemp(prefix="apldc"))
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


def lines(out):
    return [line.strip() for line in out.strip().splitlines()]


# --- الترجمة نفسها ---------------------------------------------------------
try:
    header = transpile_line("صنف بيانات شخص(الاسم: نص, العمر: صحيح = 0):")
except SyntaxError:
    header = ""
check("الترجمة بتطلع @dataclass", "@_apl_dataclass" in header, header)
check("الاسم العربي بيفضل زي ما هو", "class شخص:" in header, header)
check("كلمة النوع بتتحوّل",
      "@_apl_dataclass" in header and "الاسم: str" in header, header)
check("القيمة الافتراضية بتفضل",
      "@_apl_dataclass" in header and "العمر: int = 0" in header, header)
try:
    بلا_نوع = transpile_line("صنف بيانات شخص(الاسم):")
    رفض = False
except SyntaxError as خطأ:
    رفض = "محتاج نوع" in str(خطأ) and "الاسم" in str(خطأ)
    بلا_نوع = ""
check("الحقل بلا نوع بيترفض برسالة عربي", رفض, بلا_نوع)
try:
    فاضي = transpile_line("صنف بيانات فارغ:")
    فاضي_تمام = "@_apl_dataclass" in فاضي and "class فارغ:" in فاضي and "pass" in فاضي
except SyntaxError:
    فاضي_تمام = False
check("صنف بيانات بلا حقول بيتترجم", فاضي_تمام)
عادي = transpile_line("صنف شخص:")
check("الصنف العادي زي ما هو", عادي.strip() == "class شخص:", عادي)

# --- البرنامج نفسه ---------------------------------------------------------
BASE = ('صنف بيانات شخص(الاسم: نص, العمر: صحيح = 0):\n'
        '    دالة تحيات(ذات):\n'
        '        ارجع "أنا " + ذات.الاسم\n'
        '\n'
        'س = شخص("علي", 30)\n')

code, out, err = run(BASE + 'اطبع(س.الاسم)\nاطبع(س.العمر)\n')
got = lines(out)
check("الحقول بتتقرا", got[:2] == ["علي", "30"], out + err)
code, out, err = run(BASE + 'اطبع(س)\n')
check("الطباعة جاهزة من غير كود",
      "شخص(الاسم='علي', العمر=30)" in out, out + err)
code, out, err = run(BASE + 'اطبع(س == شخص("علي", 30))\n')
check("المقارنة جاهزة: نفس القيم = متساويين", lines(out)[:1] == ["True"], out + err)
code, out, err = run(BASE + 'اطبع(س == شخص("علي", 31))\n')
check("المقارنة: قيم مختلفة = مش متساويين", lines(out)[:1] == ["False"], out + err)
code, out, err = run(BASE + 'اطبع(شخص("علي").العمر)\n')
check("القيمة الافتراضية بتتطبق", lines(out)[:1] == ["0"], out + err)
code, out, err = run(BASE + 'اطبع(س.تحيات())\n')
check("الدوال جوه الجسم شغالة", lines(out)[:1] == ["أنا علي"], out + err)
code, out, err = run(BASE + 'اطبع(شخص.__annotations__["العمر"])\n')
check("النوع الحقيقي int مش نص", lines(out)[:1] == ["<class 'int'>"], out + err)
code, out, err = run('صنف بيانات نقطة(س: float, ص: float):\n'
                     '    تمرير\n'
                     'اطبع(نقطة(1.5, 2.5))\n')
check("أنواع لاتينية بتتنفع كمان", "نقطة(س=1.5, ص=2.5)" in out, out + err)
code, out, err = run('صنف بيانات شخص(الاسم: نص, اللقب: نص = "بدون"):\n'
                     '    تمرير\n'
                     'اطبع(شخص("علي").اللقب)\n')
check("افتراضي نصي", lines(out)[:1] == ["بدون"], out + err)
code, out, err = run('صنف بيانات فارغ:\n'
                     '    تمرير\n'
                     'اطبع(فارغ())\n')
check("صنف بيانات بلا حقول بيشتغل", lines(out)[:1] == ["فارغ()"], out + err)
code, out, err = run('صنف بيانات أ(س: صحيح):\n'
                     '    تمرير\n'
                     'صنف بيانات ب(س: صحيح):\n'
                     '    تمرير\n'
                     'اطبع(أ(1) == ب(1))\n')
check("صنفين مختلفين بنفس القيم مش متساويين", lines(out)[:1] == ["False"], out + err)
code, out, err = run('صنف بيانات شخص(الاسم: نص):\n'
                     '    تمرير\n'
                     'ناس = [شخص("علي"), شخص("منى")]\n'
                     'اطبع(ناس[1].الاسم)\n')
check("بيشتغل جوه قايمة", lines(out)[:1] == ["منى"], out + err)
code, out, err = run('صنف بيانات شخص(الاسم):\n'
                     '    تمرير\n')
check("برنامج بحقل بلا نوع بيفشل بالعربي",
      code != 0 and "محتاج نوع" in (out + err), (out + err)[:300])

print()
print("كل اختبارات صنف البيانات نجحت" if not failures else "%d اختبار فشل" % failures)
sys.exit(1 if failures else 0)

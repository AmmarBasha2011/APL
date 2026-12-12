"""سوبر: الكلمة العربية لـsuper في الأصناف.

Usage:  python tests/test_super_word.py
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
work = Path(tempfile.mkdtemp(prefix="aplsuper"))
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


def run(src, mode=None):
    path = work / "case.apl"
    path.write_text(src, encoding="utf-8")
    cmd = [sys.executable, str(ROOT / "apl.py")]
    if mode:
        cmd.append(mode)
    cmd.append(str(path))
    done = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env, timeout=120)
    return done.returncode, clean(done.stdout), clean(done.stderr)


أساس = ('صنف أ():\n'
        '    دالة ترحيب(ذات):\n'
        '        ارجع "أ"\n'
        '\n')

# --- الترجمة --------------------------------------------------------------
code, out, err = run(أساس + 'صنف ب(أ):\n'
                     '    دالة ترحيب(ذات):\n'
                     '        ارجع سوبر().ترحيب()\n', mode="ترجمة")
check("سوبر() بتتحوّل لـsuper(", "super()" in out, out[-400:])
check("مفيش سوبر في الكود المترجم", "سوبر" not in out, out[-400:])

code, out, err = run(أساس + 'صنف ب(أ):\n'
                     '    دالة ترحيب(ذات):\n'
                     '        ارجع super().ترحيب()\n', mode="ترجمة")
check("super() الإنجليزية لسه بتتحوّل زي ما هي", "super()" in out, out[-400:])

# --- التشغيل --------------------------------------------------------------
code, out, err = run(أساس + 'صنف ب(أ):\n'
                     '    دالة ترحيب(ذات):\n'
                     '        ارجع سوبر().ترحيب() + "ب"\n'
                     '\n'
                     'اطبع(ب().ترحيب())\n')
check("سوبر(): البرنامج بيشتغل", code == 0, (code, out, err))
check("سوبر(): بترجّع ناتج الأب", "أب" in out, out)

code, out, err = run(أساس + 'صنف ب(أ):\n'
                     '    دالة ترحيب(ذات):\n'
                     '        ارجع super().ترحيب() + "ب"\n'
                     '\n'
                     'اطبع(ب().ترحيب())\n')
check("super(): نفس الناتج", code == 0 and "أب" in out, (code, out, err))

# --- وسائط ووراثة متعددة --------------------------------------------------
code, out, err = run('صنف أ():\n'
                     '    دالة جمع(ذات, س):\n'
                     '        ارجع س + 1\n'
                     '\n'
                     'صنف ب(أ):\n'
                     '    دالة جمع(ذات, س):\n'
                     '        ارجع سوبر().جمع(س) * 2\n'
                     '\n'
                     'اطبع(ب().جمع(3))\n')
check("سوبر() بتنقل الوسائط", code == 0 and "8" in out, (code, out, err))

code, out, err = run('صنف أ():\n'
                     '    دالة اسم(ذات):\n'
                     '        ارجع "أ"\n'
                     '\n'
                     'صنف ج():\n'
                     '    دالة اسم(ذات):\n'
                     '        ارجع "ج"\n'
                     '\n'
                     'صنف د(أ, ج):\n'
                     '    دالة اسم(ذات):\n'
                     '        ارجع سوبر().اسم() + "د"\n'
                     '\n'
                     'اطبع(د().اسم())\n')
check("وراثة متعددة: سوبر() بتروح للأول", code == 0 and "أد" in out, (code, out, err))

# --- كلمة أطول فيها سوبر ما تتغيّرش ---------------------------------------
code, out, err = run('سوبرمان = 5\nاطبع(سوبرمان)\n')
check("سوبرمان مش بتتحوّل", code == 0 and "5" in out, (code, out, err))
code, out, err = run('سوبرمان = 5\nاطبع(سوبرمان)\n', mode="ترجمة")
check("سوبرمان زي ما هي في الترجمة", "سوبرمان" in out, out[-300:])

# --- بره صنف --------------------------------------------------------------
code, out, err = run('اطبع(سوبر())\n')
check("سوبر() بره صنف بترمي خطأ زي بايثون", code != 0, (code, out, err))

print()
print("كل اختبارات سوبر نجحت" if not failures else "%d اختبار فشل" % failures)
sys.exit(1 if failures else 0)

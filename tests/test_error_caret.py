"""السهم في رسالة الخطأ بيقع تحت العمود اللي فيه الغلط.

Usage:  python tests/test_error_caret.py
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
work = Path(tempfile.mkdtemp(prefix="aplcaret"))
env = dict(os.environ, APL_HOME=str(work / "home"), PYTHONIOENCODING="utf-8",
           PYTHONUTF8="1")
failures = 0
العلامات = ("\u202a", "\u202b", "\u202c", "\u200e", "\u200f", "\u061c")


def clean(text):
    for mark in العلامات:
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
    out = clean(done.stdout) + clean(done.stderr)
    column = None
    match = re.search(r"APL-\w+: .*?:(\d+):(\d+)", out)
    if match:
        column = int(match.group(2))
    caret = None
    for line in out.splitlines():
        if line.strip() == "^":
            caret = line.index("^")
            break
    return column, caret, out


# --- السهم على العملية اللي رميت -----------------------------------------
عمود, سهم, خرج = run("س = 5\nص = 0\nاطبع(س / ص)\n")
check("قسمة على صفر: العمود على /", عمود == 8, خرج)
check("قسمة على صفر: السهم في نفس العمود", سهم == 7, خرج)

عمود, سهم, خرج = run("ص = 0\nاطبع(5 % ص)\n")
check("باقي القسمة: العمود على %", عمود == 8, خرج)

# --- الاستدلال بيفشل بهدوء لما يبقى فيه أكتر من مرشّح ---------------------
عمود, سهم, خرج = run("س = 0\nاطبع(1 / س, 2 / س)\n")
check("قسمتين في سطر: السهم بيرجع لأول السطر", عمود == 1 and سهم == 0, خرج)

عمود, سهم, خرج = run("ق = [1, 2]\nاطبع(ق[0], ق[5])\n")
check("قوسين فهرسة: السهم بيرجع لأول السطر", عمود == 1, خرج)

عمود, سهم, خرج = run("اطبع(ص + ص)\n")
check("اسم متكرر: السهم بيرجع لأول السطر", عمود == 1, خرج)

عمود, سهم, خرج = run('اطبع("س" + 1)\n')
check("خطأ نوع من غير مرشّح: أول السطر", عمود == 1, خرج)

# --- الأسماء --------------------------------------------------------------
عمود, سهم, خرج = run("س = 1\nاطبع(ص + 1)\n")
check("اسم غير معروف: العمود على الاسم", عمود == 6 and سهم == 5, خرج)

عمود, سهم, خرج = run('اطبع(ق + قق)\n')
check("اسم جزء من اسم أطول: السهم على الاسم نفسه", عمود == 6, خرج)

عمود, سهم, خرج = run('ن = "نص"\nاطبع(ن.غير_موجود)\n')
check("خاصية غير موجودة: العمود على النقطة", عمود == 7, خرج)

عمود, سهم, خرج = run("ق = [1, 2]\nاطبع(ق[5])\n")
check("فهرس خارج النطاق: العمود على القوس", عمود == 7, خرج)

# --- النصوص والتعليقات مش كود --------------------------------------------
عمود, سهم, خرج = run('ص = 0\nاطبع("أ/ب", 1 / ص)\n')
check("شرطة جوه نص ما بتاخدش السهم", عمود == 15, خرج)

عمود, سهم, خرج = run('ق = [1, 2]\nاطبع("1/2", ق[5])\n')
check("شرطة جوه نص مع خطأ فهرسة: السهم على القوس", عمود == 14, خرج)

عمود, سهم, خرج = run("ص = 0\nاطبع(1 / ص)  # أ/ب\n")
check("شرطة جوه تعليق ما بتاخدش السهم", عمود == 8, خرج)

# --- السهم دايماً تحت السطر المطبوع --------------------------------------
عمود, سهم, خرج = run("س = 5\nص = 0\nاطبع(س / ص)\n")
سطر_الكود = [line for line in خرج.splitlines() if "اطبع" in line]
check("السطر العربي نفسه مطبوع", bool(سطر_الكود), خرج)
check("السهم جاي بعد السطر", خرج.splitlines().index(سطر_الكود[0]) <
      [i for i, line in enumerate(خرج.splitlines()) if line.strip() == "^"][0], خرج)

print()
print("كل اختبارات سهم الخطأ نجحت" if not failures else "%d اختبار فشل" % failures)
sys.exit(1 if failures else 0)

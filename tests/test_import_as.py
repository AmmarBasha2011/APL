"""استورد "ملف.apl" مثل اسم: الأسماء بتوصل بالبادئة، مش بتتناثر في المساحة.

Usage:  python tests/test_import_as.py
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

FAILURES = []
work = Path(tempfile.mkdtemp(prefix="apl-import-as-"))
BIDI = "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f"

HELPER = '''دالة مربع(س):
    ارجع س * س


دالة ضعف(س):
    ارجع مربع(س) + مربع(س)


المتغير ثابت = 7
'''


def plain(text):
    for mark in BIDI:
        text = text.replace(mark, "")
    return text


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:600]))
    if not condition:
        FAILURES.append(name)


def run(source, helper=HELPER):
    folder = Path(tempfile.mkdtemp(prefix="apl-import-as-case-"))
    if helper is not None:
        (folder / "مساعد.apl").write_text(helper, encoding="utf-8")
    program = folder / "برنامج.apl"
    program.write_text(source, encoding="utf-8")
    env = dict(os.environ, APL_HOME=str(work / "home"), PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    return subprocess.run([sys.executable, str(ROOT / "apl.py"), str(program)], capture_output=True,
                          text=True, encoding="utf-8", cwd=str(folder), env=env, timeout=90)


# --- الاستيراد باسم: الأسماء بتوصل بالبادئة ---------------------------------
with_name = run('استورد "مساعد.apl" مثل مس\nاطبع(مس.مربع(5))\nاطبع(مس.ضعف(3))\nاطبع(مس.ثابت)\n')
check("الاستيراد باسم بيشتغل", with_name.returncode == 0, plain(with_name.stdout) + plain(with_name.stderr))
check("دالة من الملف بتتنادى بالبادئة", "25" in plain(with_name.stdout), plain(with_name.stdout))
check("دالة بتنادي دالة تانية جوه نفس الملف", "18" in plain(with_name.stdout), plain(with_name.stdout))
check("متغير من الملف بيوصل بالبادئة", "7" in plain(with_name.stdout), plain(with_name.stdout))

# --- الاسم المجرّد ما بيدخلش المساحة ---------------------------------------
leak = run('استورد "مساعد.apl" مثل مس\nاطبع(مربع(5))\n')
check("الاسم المجرّد مش متعرّف بعد الاستيراد باسم",
      leak.returncode != 0 and "NameError" in plain(leak.stderr), plain(leak.stderr)[:400])

caught = run('استورد "مساعد.apl" مثل مس\nحاول:\n    اطبع(مربع(5))\nامسك NameError مثل خطأ_ما:\n    اطبع("مش مسرّب")\n')
check("الاسم المجرّد بيترصد كـ NameError جوه حاول", "مش مسرّب" in plain(caught.stdout), plain(caught.stdout))

# --- «كـ» نفس معنى «مثل» ---------------------------------------------------
with_k = run('استورد "مساعد.apl" كـ م2\nاطبع(م2.مربع(6))\n')
check("«كـ» بتشتغل زي «مثل»", with_k.returncode == 0 and "36" in plain(with_k.stdout),
      plain(with_k.stdout) + plain(with_k.stderr))

# --- الاستيراد القديم من غير اسم لسه بيدخّل الأسماء زي الأول ----------------
old = run('استورد "مساعد.apl"\nاطبع(مربع(4))\n')
check("الاستيراد القديم من غير اسم لسه بيدخّل الأسماء", old.returncode == 0 and "16" in plain(old.stdout),
      plain(old.stdout) + plain(old.stderr))

# --- ملف مش موجود بيقول اسمه -------------------------------------------------
missing = run('استورد "مش-موجود.apl" مثل مس\nاطبع(1)\n', helper=None)
check("ملف مش موجود بيطلع خطأ باسم الملف",
      missing.returncode != 0 and "مش-موجود.apl" in plain(missing.stderr), plain(missing.stderr)[:400])

# --- «امسك مثل خطأ» ما اتأثرش -------------------------------------------------
catch = run('حاول:\n    اطبع(1 / 0)\nامسك ZeroDivisionError مثل خطأ_ما:\n    اطبع("امسكنا")\n')
check("«امسك مثل» لسه شغالة زي الأول", "امسكنا" in plain(catch.stdout), plain(catch.stdout) + plain(catch.stderr))

print()
if FAILURES:
    print(f"{len(FAILURES)} فشل: " + ", ".join(FAILURES))
    sys.exit(1)
print("كل فحوص الاستيراد باسم نجحت")

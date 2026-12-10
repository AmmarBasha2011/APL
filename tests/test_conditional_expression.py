"""الشرط كتعبير: "أ لو شرط والا ب" بيدي نفس نتيجة a if cond else b.

Usage:  python tests/test_conditional_expression.py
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
work = Path(tempfile.mkdtemp(prefix="apl-ternary-"))
BIDI = "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f"


def plain(text):
    for mark in BIDI:
        text = text.replace(mark, "")
    return text


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:600]))
    if not condition:
        FAILURES.append(name)


def run(source):
    folder = Path(tempfile.mkdtemp(prefix="apl-ternary-case-"))
    program = folder / "برنامج.apl"
    program.write_text(source, encoding="utf-8")
    env = dict(os.environ, APL_HOME=str(work / "home"), PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    return subprocess.run([sys.executable, str(ROOT / "apl.py"), str(program)], capture_output=True,
                          text=True, encoding="utf-8", cwd=str(folder), env=env, timeout=90)


def lines(result):
    return [line.strip() for line in plain(result.stdout).splitlines() if line.strip()]


# --- الأربع حالات اللي في القايمة -------------------------------------------
result = run('''المتغير س = 7
اطبع("كبير" لو س > 5 والا "صغير")
اطبع("كبير" لو س < 5 والا "صغير")
اطبع(("أ" لو س > 5 والا "ب") لو س < 5 والا "ج")
اطبع("د" لو س > 5 والا "هـ" لو س < 5 والا "و")
اطبع(طول("د" لو س > 5 والا "هـ"))
''')
check("التعبير العربي بيشتغل", result.returncode == 0, plain(result.stdout) + plain(result.stderr))
got = lines(result)
check("حالة صح", got[:1] == ["كبير"], got)
check("حالة غلط", got[1:2] == ["صغير"], got)
check("متداخل جوه أقواس", got[2:3] == ["ج"], got)
check("متداخل من غير أقواس (الشرط التاني هو اللي بيحدد)", got[3:4] == ["د"], got)
check("جوه نداء دالة", got[4:5] == ["1"], got)

# --- نفس النتيجة بالشكل البايثون -------------------------------------------
python_form = run('المتغير س = 7\nاطبع("كبير" if س > 5 else "صغير")\nاطبع("كبير" if س < 5 else "صغير")\n')
check("نفس نتيجة a if cond else b", lines(python_form)[:2] == got[:2], lines(python_form))

# --- «إذا» و«وإلا» بيشتغلوا برضه ---------------------------------------------
both = run('المتغير س = 3\nاطبع("كبير" إذا س > 5 وإلا "صغير")\nاطبع("كبير" لو س > 5 وإلا "صغير")\n')
check("«إذا ... وإلا» شغالة", lines(both)[:1] == ["صغير"], str(lines(both)) + plain(both.stderr))
check("«لو ... وإلا» شغالة", lines(both)[1:2] == ["صغير"], lines(both))

# --- اللي مش المفروض يتأثر -------------------------------------------------
regressions = run('''المتغير س = 7
لو س > 5:
    اطبع("جملة شرط عادية")
والا:
    اطبع("مش هيتنفذ")
اطبع([ع لكل ع في [1, 2, 3, 4] لو ع > 2])
اطبع("ب لو ج والا د")
''')
check("جملة لو/والا العادية لسه شغالة",
      regressions.returncode == 0 and "جملة شرط عادية" in lines(regressions), plain(regressions.stderr)[:400])
check("فلترة القوايم بـ«لو» لسه شغالة", "[3, 4]" in lines(regressions), lines(regressions))
check("نص فيه «لو ... والا» ما اتغيرش", "ب لو ج والا د" in lines(regressions), lines(regressions))

print()
if FAILURES:
    print(f"{len(FAILURES)} فشل: " + ", ".join(FAILURES))
    sys.exit(1)
print("كل فحوص الشرط كتعبير نجحت")

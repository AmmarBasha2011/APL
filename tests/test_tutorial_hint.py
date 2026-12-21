"""تلميح المثال: كلام الدرس نفسه عن المثال، مش الفرق بس.

`عمار درس شغّل 1 --تلميح` بيقول المثال بيعلم إيه بكلام الدرس، وأول كلمة فيه.
ومع `--حلّي` بيطبع التلميح بعد ما يوري الفرق، عشان اللي بيحل يعرف يبص فين.

Usage:  python tests/test_tutorial_hint.py
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from core import tutorials  # noqa: E402

failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:700]))
    failures += 0 if ok else 1


def clean(text):
    for mark in "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f":
        text = text.replace(mark, "")
    return text


# 1. التلميح بياخد شرح الدرس نفسه، مش كلام من عندنا.
first = tutorials.hint(1, 1)
check("التلميح فيه شرح الدرس", "اطبع" in first["intro"], first)
check("التلميح بيسمّي أول كلمة", first["word"] == "اطبع", first["word"])
third = tutorials.hint(3, 1)
check("شرح الدرس التالت", "قرار" in third["intro"], third["intro"])
check("الكلمة من غير نقطتين", not third["word"].endswith(":"), third["word"])

# 2. المثال اللي مش موجود بيقول كده.
try:
    tutorials.hint(1, 99)
    raised = None
except IndexError as error:
    raised = str(error)
check("مثال مش موجود بيرمي برسالة", raised is not None and "فيه" in raised, raised)

# 3. الفقرة اللي قبل المثال بتتجمع سطر واحد من غير سطور فاضية.
check("المقدمة مش فيها سطور فاضية", "\n" not in first["intro"], first["intro"])


def run_cli(*args):
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "درس", "شغّل", *args],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=240)
    return done.returncode, clean(done.stdout + done.stderr)


code, out = run_cli("1", "--تلميح")
check("--تلميح بيرجع 0", code == 0, (code, out[-300:]))
check("--تلميح بيطبع كلام الدرس", "بتعرض أي حاجة على الشاشة" in out, out[-400:])
check("--تلميح بيسمّي الكلمة", "اطبع" in out, out[-400:])

wrong = Path(ROOT) / "tests" / "_hint_wrong.apl"
wrong.write_text('اطبع "اهلا يا عالم"\n', encoding="utf-8")
try:
    code, out = run_cli("1", "--حلّي", str(wrong), "--تلميح")
    check("مع --حلّي الغلط بيرجع 1", code == 1, (code, out[-300:]))
    check("بيعرض الفرق والتلميح مع بعض",
          "لسه فيه فرق" in out and "تلميح" in out, out[-400:])
finally:
    wrong.unlink(missing_ok=True)

code, out = run_cli("99", "--تلميح")
check("درس مش موجود = رسالة واضحة", code != 0 and "مش موجود" in out, (code, out[-300:]))

if failures != 0:
    print("\n%d فشل" % failures)
    raise SystemExit(1)
print("\nكله نجح")

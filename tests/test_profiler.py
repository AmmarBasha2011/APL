"""عمار بروفايل: the report names the slowest APL line.

Usage:  python tests/test_profiler.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")
work = Path(tempfile.mkdtemp(prefix="aplprof"))
env = dict(os.environ, APL_HOME=str(work / "home"))
failures = 0


def clean(text):
    """Drop the bidi marks the console adds, so a substring check sees the words."""
    for mark in "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f":
        text = text.replace(mark, "")
    return text


def apl(*args):
    r = subprocess.run([sys.executable, str(ROOT / "apl.py"), *args], capture_output=True, text=True,
                       encoding="utf-8", env=env, cwd=str(work), timeout=120)
    return r.returncode, clean(r.stdout + r.stderr)


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + repr(detail)))
    failures += 0 if ok else 1


def first_row(text):
    rows = [line for line in text.splitlines() if line.strip().startswith("1 ")]
    return rows[0].split() if rows else []


(work / "loop.apl").write_text(
    "المتغير مجموع = 0\n"
    "لكل س في range(150000):\n"
    "    مجموع = مجموع + س * 2\n"
    "اطبع(مجموع)\n", encoding="utf-8")
code, text = apl("profile", "loop.apl")
row = first_row(text)
check("runs the program and prints its output", code == 0 and "22499850000" in text, text)
check("the loop body is the slowest line (line 3)", row[:2] == ["1", "3"], row)
check("hits are counted", "150000" in " ".join(row), row)

# Time spent inside a function is charged to the function's lines, not to the caller.
(work / "calls.apl").write_text(
    "دالة ثقيلة():\n"
    "    المتغير ن = 0\n"
    "    لكل س في range(120000):\n"
    "        ن = ن + س\n"
    "    ارجع ن\n"
    "المتغير ناتج = ثقيلة()\n"
    "اطبع(ناتج)\n", encoding="utf-8")
code, text = apl("profile", "calls.apl", "--top", "3")
row = first_row(text)
check("a call line is not charged for the callee's body", row[:2] == ["1", "4"] or row[:2] == ["1", "3"], row)
check("--top limits the rows", len(__import__("re").findall(r"(?m)^\s*\d+\s+\d+\s+\d+\.\d+", text)) == 3, text)

(work / "bad.apl").write_text("اطبع(غير_معرف)\n", encoding="utf-8")
code, text = apl("profile", "bad.apl")
check("an error is reported in Arabic, no traceback", code == 1 and "Traceback" not in text, text)
(work / "big.apl").write_text(
    "المتغير م = {}\n"
    "لكل س في نطاق(20000):\n"
    "    م[س] = س * 2\n"
    "المتغير نص = \"\"\n"
    "لكل س في نطاق(3000):\n"
    "    نص = نص + \"ابجد\"\n"
    "اطبع(طول(م))\n", encoding="utf-8")
code, text = apl("profile", "big.apl", "--ذاكرة")
check("memory mode runs the program", code == 0 and "20000" in text, text)
big = [line for line in text.splitlines() if line.strip().startswith("1 ") and "dict" in line]
check("the big dict is the biggest live object", bool(big) and "20000" in big[0], text)
check("the report names the variable that holds it", bool(big) and "م" in big[0], text)
check("the line that ate the memory is blamed", "م[س] = س * 2" in text, text)
check("peak memory is reported", "أعلى ذاكرة وقت التشغيل" in text, text)
code, text = apl("profile", "big.apl", "--memory", "--top", "2")
check("--memory is the same as --ذاكرة", code == 0 and "أكبر الكائنات الحية (أعلى 2)" in text, text)

(work / "plain.apl").write_text("اطبع(1 + 1)\n", encoding="utf-8")
code, text = apl("profile", "plain.apl", "--ذاكرة")
check("a program with no variables still reports", code == 0 and "أكبر الكائنات الحية (أعلى 0)" in text, text)

code, text = apl("profile")
check("no file is an error", code != 0 and "حدد الملف" in text, text)
sys.exit(1 if failures else 0)

"""عدد_ومعدود: the number and the counted noun, in the shape Arabic wants.

Usage:  python tests/test_arabic_grammar.py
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
work = Path(tempfile.mkdtemp(prefix="aplgrammar"))
env = dict(os.environ, APL_HOME=str(work / "home"), PYTHONIOENCODING="utf-8")
failures = 0


def clean(text):
    for mark in ("\u202a", "\u202b", "\u202c", "\u200e", "\u200f"):
        text = text.replace(mark, "")
    return text


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:300]))
    failures += 0 if ok else 1


CASES = [
    # the list's own two
    ("3 كتب", 'اطبع(عدد_ومعدود(3, "كتاب"))\n', "3 كتب"),
    ("كتاب واحد", 'اطبع(عدد_ومعدود(1, "كتاب"))\n', "كتاب واحد"),
    # one, with a feminine noun
    ("مكتبة واحدة", 'اطبع(عدد_ومعدود(1, "مكتبة", مؤنث=True))\n', "مكتبة واحدة"),
    # two is the dual, not the plural
    ("كتابين", 'اطبع(عدد_ومعدود(2, "كتاب"))\n', "كتابين"),
    ("مكتبتين", 'اطبع(عدد_ومعدود(2, "مكتبة"))\n', "مكتبتين"),
    # none
    ("مفيش كتاب", 'اطبع(عدد_ومعدود(0, "كتاب"))\n', "مفيش كتاب"),
    # 3 to 10 take the plural
    ("7 أقلام", 'اطبع(عدد_ومعدود(7, "قلم"))\n', "7 أقلام"),
    ("10 كتب", 'اطبع(عدد_ومعدود(10, "كتاب"))\n', "10 كتب"),
    # a feminine singular gets its sound plural
    ("5 زجاجات", 'اطبع(عدد_ومعدود(5, "زجاجة"))\n', "5 زجاجات"),
    # 11 to 99 take the singular, accusative
    ("11 كتابًا", 'اطبع(عدد_ومعدود(11, "كتاب"))\n', "11 كتابًا"),
    ("25 طالبًا", 'اطبع(عدد_ومعدود(25, "طالب"))\n', "25 طالبًا"),
    # a word ending in ة keeps its shape from 11 up
    ("11 مكتبة", 'اطبع(عدد_ومعدود(11, "مكتبة"))\n', "11 مكتبة"),
    # 100 and up take the singular
    ("100 كتاب", 'اطبع(عدد_ومعدود(100, "كتاب"))\n', "100 كتاب"),
    # a caller who knows the right plural passes it
    ("3 أسفار", 'اطبع(عدد_ومعدود(3, "كتاب", "أسفار"))\n', "3 أسفار"),
    # a number that is not a whole number keeps the singular
    # الكسور بقت بالكلام: «كيلوين ونصف» بدل «2.5 كيلو».
    ("2.5 كيلو", 'اطبع(عدد_ومعدود(2.5, "كيلو"))\n', "كيلوين ونصف"),
    # it reads its number from a variable, like any other call
    ("from a variable", 'ن = 4\nاطبع(عدد_ومعدود(ن, "بيت"))\n', "4 بيوت"),
    # a word nobody listed falls back to its own shape rather than a wrong plural
    ("unknown word keeps its shape", 'اطبع(عدد_ومعدود(5, "كوبري"))\n', "5 كوبري"),
]

for name, src, expected in CASES:
    path = work / "case.apl"
    path.write_text(src, encoding="utf-8")
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), str(path)],
                          capture_output=True, text=True, encoding="utf-8",
                          env=env, timeout=120)
    out = clean(done.stdout)
    check(name, done.returncode == 0 and expected in out,
          f"expected {expected!r}, got {out!r} {clean(done.stderr)[:200]!r}")

print()
print("all checks passed" if failures == 0 else f"{failures} check(s) failed")
sys.exit(1 if failures else 0)

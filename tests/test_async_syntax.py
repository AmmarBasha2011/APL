"""Arabic async syntax: دالة_غير_متزامنة (async def) and ترقب (await).

Usage:  python tests/test_async_syntax.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
work = Path(tempfile.mkdtemp(prefix="aplasync"))
env = dict(os.environ, APL_HOME=str(work / "home"))
failures = 0

CASES = [
    ("async def runs", '''دالة_غير_متزامنة رئيسي():
    اطبع("مرحبا")

import asyncio
asyncio.run(رئيسي())
''', ["مرحبا"]),
    ("await returns a value", '''دالة_غير_متزامنة جيب():
    ارجع 42

دالة_غير_متزامنة رئيسي():
    س = ترقب جيب()
    اطبع(س)

import asyncio
asyncio.run(رئيسي())
''', ["42"]),
    ("await as a statement", '''دالة_غير_متزامنة رئيسي():
    اطبع("أ")
    ترقب asyncio.sleep(0)
    اطبع("ب")

import asyncio
asyncio.run(رئيسي())
''', ["أ", "ب"]),
    ("two tasks run", '''import asyncio

دالة_غير_متزامنة عامل(اسم):
    ترقب asyncio.sleep(0.01)
    اطبع(اسم)

دالة_غير_متزامنة رئيسي():
    م1 = asyncio.create_task(عامل("أ"))
    م2 = asyncio.create_task(عامل("ب"))
    ترقب م1
    ترقب م2

asyncio.run(رئيسي())
''', ["أ", "ب"]),
    ("type hints in the signature", '''دالة_غير_متزامنة جمع(أ: صحيح, ب: صحيح) -> صحيح:
    ارجع أ + ب

دالة_غير_متزامنة رئيسي():
    اطبع(ترقب جمع(2, 3))

import asyncio
asyncio.run(رئيسي())
''', ["5"]),
    ("async name shadowing a builtin word", '''دالة_غير_متزامنة نطاق():
    ارجع 7

دالة_غير_متزامنة رئيسي():
    اطبع(ترقب نطاق())

import asyncio
asyncio.run(رئيسي())
''', ["7"]),
    ("parameter shadowing a builtin word", '''دالة_غير_متزامنة كم(طول):
    ارجع طول + 1

دالة_غير_متزامنة رئيسي():
    اطبع(ترقب كم(4))

import asyncio
asyncio.run(رئيسي())
''', ["5"]),
]


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + detail[:300]))
    failures += 0 if ok else 1


for i, (name, src, needles) in enumerate(CASES):
    f = work / f"c{i}.apl"
    f.write_text(src, encoding="utf-8")
    r = subprocess.run([sys.executable, str(ROOT / "apl.py"), str(f)], capture_output=True, text=True,
                       encoding="utf-8", env=env, timeout=60)
    out = r.stdout + r.stderr
    check(name, r.returncode == 0 and all(n in out for n in needles), out)
sys.exit(1 if failures else 0)

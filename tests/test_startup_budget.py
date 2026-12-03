"""ميزانية بدء التشغيل: عمار لازم يفتح بسرعة، ومن غير مكتبات تقيلة.

قياس على لينكس: `عمار نسخة` حوالي 0.03 ثانية، وبرنامج صغير 0.03 ثانية. السقوف
هنا واسعة عن قصد (سيرفرات CI أبطأ بكتير)، فالفشل معناه تراجع حقيقي مش اهتزاز.

Usage:  python tests/test_startup_budget.py
"""
from __future__ import annotations

import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APL = ROOT / "apl.py"
sys.path.insert(0, str(ROOT))
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

FAILURES = []
work = Path(tempfile.mkdtemp(prefix="apl-startup-test-"))
env = {**os.environ, "APL_HOME": str(work / "home"), "HOME": str(work / "home"),
       "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}

#: السقوف بالثواني — أوسع من الواقع بمرتين لخمس مرات.
BUDGETS = {"نسخة": 1.0, "مساعدة": 1.0, "برنامج": 2.0}

#: مكتبات تقيلة ممنوع تتحمّل عشان أمر بسيط يشتغل.
HEAVY = ("tkinter", "numpy", "pandas", "matplotlib", "PIL", "sqlite3", "asyncio")


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:700]))
    if not condition:
        FAILURES.append(name)


def bench(args, runs=5):
    times = []
    for _ in range(runs):
        start = time.perf_counter()
        subprocess.run([sys.executable, str(APL), *args], capture_output=True, env=env,
                       cwd=str(work), timeout=120)
        times.append(time.perf_counter() - start)
    return statistics.median(times)


program = work / "سريع.apl"
program.write_text('اطبع(1 + 1)\n', encoding="utf-8")

for label, args in (("نسخة", ["نسخة"]), ("مساعدة", ["مساعدة"]), ("برنامج", ["شغل", str(program)])):
    seconds = bench(args)
    print(f"  {label}: {seconds * 1000:.0f} ms")
    check(f"{label} جوه الميزانية ({BUDGETS[label]} ثانية)", seconds < BUDGETS[label], seconds)

probe = work / "probe.py"
probe.write_text(
    "import sys, json\n"
    "sys.path.insert(0, %r)\n"
    "from core.cli import main\n"
    "main(['نسخة'])\n"
    "heavy = [name for name in %r if name in sys.modules]\n"
    "print(json.dumps(heavy))\n" % (str(ROOT), HEAVY), encoding="utf-8")
done = subprocess.run([sys.executable, str(probe)], capture_output=True, text=True, env=env,
                      cwd=str(work), timeout=120)
loaded = None
for line in reversed((done.stdout or "").strip().splitlines()):
    try:
        loaded = json.loads(line)
        break
    except ValueError:
        continue
check("الفحص نفسه اشتغل", loaded is not None, (done.stdout or "")[-300:] + (done.stderr or "")[-300:])
check("مفيش مكتبات تقيلة بعد أمر بسيط", loaded == [], loaded)

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)

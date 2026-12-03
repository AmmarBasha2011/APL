"""كل أمر لازم --help يشتغل: مساعدة ورمز خروج 0، من غير traceback ومن غير تعليق.

الفكرة: `عمار مثال --help` كان بيفتح سيرفر ويعلّق، و`عمار بلاغ --help` كان
بيبدأ بلاغ حقيقي، و`عمار متجر --help` كان بيحاول يفتح نافذة. الاختبار ده
بيمنع رجوعهم.

Usage:  python tests/test_help_flags.py
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APL = ROOT / "apl.py"
sys.path.insert(0, str(ROOT))
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from core.cli import ALIASES  # noqa: E402

FAILURES = []
work = Path(tempfile.mkdtemp(prefix="apl-help-test-"))
env = {**os.environ, "APL_HOME": str(work / "home"), "HOME": str(work / "home"),
       "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "PATH": "/usr/bin:/bin"}


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:700]))
    if not condition:
        FAILURES.append(name)


def clean(text):
    for mark in "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f":
        text = text.replace(mark, "")
    return text


commands = sorted(set(ALIASES.values()))
broken = []
for command in commands:
    try:
        done = subprocess.run([sys.executable, str(APL), command, "--help"], capture_output=True,
                              text=True, encoding="utf-8", errors="replace", env=env,
                              cwd=str(work), timeout=15, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        broken.append((command, "TIMEOUT"))
        continue
    output = (done.stdout or "") + (done.stderr or "")
    if done.returncode != 0 or "Traceback" in output or not clean(output).strip():
        broken.append((command, done.returncode, clean(output).strip().splitlines()[-1][:120]
                       if clean(output).strip() else ""))
check(f"كل الأوامر ({len(commands)}) بترد على --help برمز 0", not broken, broken)

for command in ("example", "report", "app-store", "app-games", "test", "types", "build"):
    try:
        done = subprocess.run([sys.executable, str(APL), command, "--help"], capture_output=True,
                              text=True, encoding="utf-8", errors="replace", env=env,
                              cwd=str(work), timeout=15, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        check(f"{command} --help مابيعلّقش", False, "TIMEOUT")
        continue
    text = clean(done.stdout)
    check(f"{command} --help بيوري مساعدة", done.returncode == 0 and "عمار" in text, (done.returncode, text[:200]))
    check(f"{command} --help مابيشغّلش سيرفر", "http://127.0.0.1" not in text, text[:200])

done = subprocess.run([sys.executable, str(APL), "مساعدة"], capture_output=True, text=True,
                      encoding="utf-8", errors="replace", env=env, cwd=str(work), timeout=60)
check("عمار مساعدة لسه شغالة", done.returncode == 0 and "عمار نسخة" in clean(done.stdout),
      clean(done.stdout)[:200])

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)

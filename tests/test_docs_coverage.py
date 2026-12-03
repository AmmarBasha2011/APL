"""كل أمر لازم يكون مذكور في المساعدة وفي README.

الفكرة: أمر جديد بيتضاف وبيشتغل، لكن محدش بيعرف بيه لأنه مش في المساعدة ولا
في الجدول. الاختبار ده بيفشل في الحالة دي، فالتوثيق بيمشي مع الكود.

Usage:  python tests/test_docs_coverage.py
"""
from __future__ import annotations

import os
import re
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
work = Path(tempfile.mkdtemp(prefix="apl-docs-test-"))
env = {**os.environ, "APL_HOME": str(work / "home"), "HOME": str(work / "home"),
       "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "PATH": "/usr/bin:/bin"}


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:900]))
    if not condition:
        FAILURES.append(name)


def clean(text):
    for mark in "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f":
        text = text.replace(mark, "")
    return text


by_command = {}
for alias, command in ALIASES.items():
    by_command.setdefault(command, []).append(alias)

help_text = clean(subprocess.run([sys.executable, str(APL), "مساعدة"], capture_output=True,
                                 text=True, encoding="utf-8", errors="replace",
                                 env=env, cwd=str(work), timeout=90).stdout)
readme = (ROOT / "README.md").read_text(encoding="utf-8")
check("المساعدة فيها أوامر", "عمار شغل" in help_text, help_text[:200])
check("README فيه جدول", "|" in readme, readme[:200])

missing_help = [(command, aliases[:3]) for command, aliases in sorted(by_command.items())
                if not any(alias in help_text for alias in aliases)]
check(f"كل الأوامر ({len(by_command)}) مذكورة في المساعدة", not missing_help, missing_help)

missing_readme = [(command, aliases[:3]) for command, aliases in sorted(by_command.items())
                  if not any(alias in readme for alias in aliases)]
check(f"كل الأوامر ({len(by_command)}) مذكورة في README", not missing_readme, missing_readme)

windows = sorted(command for command in by_command if command.startswith("app-"))
missing_windows = [command for command in windows
                   if not any(alias in help_text for alias in by_command[command])]
check(f"كل النوافذ ({len(windows)}) في قسم النوافذ", not missing_windows, missing_windows)
check("في قسم اسمه النوافذ", "النوافذ" in help_text, help_text[-600:])

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)

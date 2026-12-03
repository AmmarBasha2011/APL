"""ملفات فيها BOM أو سطور ويندوز: لازم تشتغل زي أي ملف عادي.

Notepad على ويندوز بيكتب BOM في أول الملف، وده كان بيطلع
"invalid non-printable character U+FEFF" بدل ما البرنامج يشتغل.

Usage:  python tests/test_bom.py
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

from core.runner.source import read_source  # noqa: E402

FAILURES = []
work = Path(tempfile.mkdtemp(prefix="apl-bom-test-"))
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


def run_cli(*args):
    return subprocess.run([sys.executable, str(APL), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, cwd=str(work), timeout=120)


bom = work / "بوم.apl"
bom.write_bytes('\ufeffاطبع("أهلاً")\r\nاطبع("تاني")\r\n'.encode("utf-8"))
plain = work / "عادي.apl"
plain.write_text('اطبع("أهلاً")\n', encoding="utf-8")

check("read_source بيشيل BOM", read_source(bom) == 'اطبع("أهلاً")\nاطبع("تاني")\n', repr(read_source(bom)))
check("read_source بيوحّد السطور", "\r" not in read_source(bom))
check("read_source على ملف عادي", read_source(plain) == 'اطبع("أهلاً")\n', repr(read_source(plain)))

done = run_cli("شغل", str(bom))
text = clean(done.stdout + done.stderr)
check("ملف BOM بيشتغل", done.returncode == 0 and "أهلاً" in text and "تاني" in text, text[:400])
check("مفيش خطأ U+FEFF", "FEFF" not in text, text[:200])

done = run_cli("فحص", str(bom))
text = clean(done.stdout + done.stderr)
check("فحص ملف BOM = سليم", done.returncode == 0 and "سليم" in text, text[:300])
check("مفيش تنبيه مسافات كاذب", "مسافات زيادة" not in text, text[:300])

done = run_cli("تنسيق", str(bom))
text = clean(done.stdout + done.stderr)
check("تنسيق ملف BOM بيشتغل", done.returncode == 0 and "اطبع" in text, text[:300])

done = run_cli("شارك", str(bom))
check("شارك بيقرا ملف BOM", done.returncode == 0, clean(done.stdout + done.stderr)[:300])

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)

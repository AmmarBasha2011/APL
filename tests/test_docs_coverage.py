"""كل أمر لازم يكون مذكور في المساعدة وفي README.

الفكرة: أمر جديد بيتضاف وبيشتغل، لكن محدش بيعرف بيه لأنه مش في المساعدة ولا
في الجدول. الاختبار ده بيفشل في الحالة دي، فالتوثيق بيمشي مع الكود.

Usage:  python tests/test_docs_coverage.py
"""
from __future__ import annotations

import json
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
# من ٣٠ ديسمبر ٢٠٢٦ الـREADME اتقصّر، وجدول الأوامر الكامل بقى في docs/commands.md.
# الشرط زي ما هو: كل أمر لازم يكون مكتوب في توثيق بيقراه المستخدم — بس المكان
# بقى الـREADME أو صفحة الأوامر، مش الـREADME بالضرورة.
user_docs = readme + "\n" + (ROOT / "docs" / "commands.md").read_text(encoding="utf-8") \
    + "\n" + (ROOT / "docs" / "programs.md").read_text(encoding="utf-8")
check("المساعدة فيها أوامر", "عمار شغل" in help_text, help_text[:200])
check("README فيه جدول", "|" in readme, readme[:200])

missing_help = [(command, aliases[:3]) for command, aliases in sorted(by_command.items())
                if not any(alias in help_text for alias in aliases)]
check(f"كل الأوامر ({len(by_command)}) مذكورة في المساعدة", not missing_help, missing_help)

missing_readme = [(command, aliases[:3]) for command, aliases in sorted(by_command.items())
                  if not any(alias in user_docs for alias in aliases)]
check(f"كل الأوامر ({len(by_command)}) مذكورة في الـREADME أو docs/commands.md",
      not missing_readme, missing_readme)

windows = sorted(command for command in by_command if command.startswith("app-"))
missing_windows = [command for command in windows
                   if not any(alias in help_text for alias in by_command[command])]
check(f"كل النوافذ ({len(windows)}) في قسم النوافذ", not missing_windows, missing_windows)
check("في قسم اسمه النوافذ", "النوافذ" in help_text, help_text[-600:])

# --- أرقام المكتبات بتتولّد من الكتالوج، مش بتتكتب بالإيد -----------------------
catalog = json.loads((ROOT / "data" / "libraries.json").read_text(encoding="utf-8"))
count = len(catalog)
marked = re.compile(r"<!--[^>]+-->.*?<!--/[^>]+-->", re.S)

generated = subprocess.run([sys.executable, str(ROOT / "tools" / "build_doc_facts.py"), "--check"],
                           capture_output=True, text=True, encoding="utf-8", env=env)
check("أرقام التوثيق مطابقة للكتالوج", generated.returncode == 0,
      (generated.stdout or "") + (generated.stderr or ""))

for rel in ("README.md", "APL-for-AI-agents.md", "editors/lsp/README.md"):
    text = (ROOT / rel).read_text(encoding="utf-8")
    spans = re.findall(r"<!--عدد_المكتبات-->(.*?)<!--/عدد_المكتبات-->", text, re.S)
    check(f"{rel}: عدد المكتبات جاي من الكتالوج", bool(spans) and all(s.strip() == str(count) for s in spans), spans)

hand = [ROOT / "README.md", ROOT / "APL-for-AI-agents.md", ROOT / "editors/lsp/README.md"]
hand += sorted((ROOT / "docs").glob("*.md")) + sorted((ROOT / "docs" / "tutorials").glob("*.md"))
written_by_hand = []
for doc in hand:
    if not doc.exists():
        continue
    for hit in re.finditer(r"\d{3,}\s*(?:مكتبة|ريبو)|\(\d+\s+of them", marked.sub("", doc.read_text(encoding="utf-8"))):
        written_by_hand.append(f"{doc.name}: {hit.group(0)}")
check("مفيش عدد مكتبات مكتوب بالإيد في التوثيق", not written_by_hand, written_by_hand)

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)

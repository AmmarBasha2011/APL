"""المكتبة المسطّبة بتتقري من مجلدها ومانيفستها، مش من اسم ملف.

مجلد التسطيب اسمه اسم المكتبة في الكتالوج، وملف الكلمات جواه ممكن يكون اسمه
حاجة تانية: `tidylib/pytidylib_funcs.py`. التحميل كان بيستنتج اسم الموديول من
اسم الملف، فبيدوّر في `libs/pytidylib_funcs.py` (مش موجود) ويرمي
FileNotFoundError — والاستثناء ده بيطلع من تمريرة المفردات، فبيوقف كل برنامج،
حتى البرامج اللي بتستخدم مكتبة تانية سليمة.

الفحص ده بيغطي الوعد اللي اتكسر: مكتبتين مسطّبتين، واحدة منهم مانيفستها مش
متوافق مع اسم ملفها، والتانية لازم تفضل شغالة.

Usage:  python tests/test_library_loader_folder.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:700]))
    failures += 0 if ok else 1


def library(home, folder, name, entry, word, entry_exists=True):
    """مكتبة مسطّبة: مجلد باسم الكتالوج، ومانيفست بيعلن ملف كلمات باسم تاني."""
    target = home / folder
    target.mkdir(parents=True)
    (target / "apl-library.json").write_text(json.dumps({
        "name": name, "version": "1.0.0", "entry": entry, "title": f"مكتبة {name}",
    }, ensure_ascii=False), encoding="utf-8")
    if not entry_exists:
        return target
    upper = name.upper()
    (target / entry).write_text(
        f'{upper}_FUNCS = {{"{word}": "print"}}\n'
        f'{upper}_PATTERN = r"(?<!\\w){word}\\s*\\("\n', encoding="utf-8")
    return target


base = Path(tempfile.mkdtemp(prefix="apl-loader-"))


def run(libs, program):
    env = dict(os.environ, APL_LIBRARIES=str(libs), APL_HOME=str(base / "home"),
               PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PATH="/usr/bin:/bin")
    result = subprocess.run([sys.executable, str(ROOT / "apl.py"), str(program)],
                            capture_output=True, text=True, encoding="utf-8",
                            errors="replace", env=env, timeout=180)
    return result.returncode, (result.stdout + result.stderr)


program = base / "p.apl"
program.write_text('اتكلم("شغال")\n', encoding="utf-8")

# 1. مكتبة سليمة لوحدها: المراجع.
alone = base / "alone"
alone.mkdir()
library(alone, "goodlib", "goodlib", "goodlib_funcs.py", "اتكلم")
code, out = run(alone, program)
check("a healthy library works on its own", code == 0 and "شغال" in out, out[-400:])

# 2. نفس المكتبة السليمة + مكتبة ملفها اسمه مختلف عن مجلدها.
mixed = base / "mixed"
mixed.mkdir()
library(mixed, "goodlib", "goodlib", "goodlib_funcs.py", "اتكلم")
library(mixed, "tidylib", "tidylib", "pytidylib_funcs.py", "نضف")
code, out = run(mixed, program)
check("a mismatched manifest does not break the healthy library",
      code == 0 and "شغال" in out, out[-500:])
check("the mismatch does not report a file that was never the path",
      "pytidylib_funcs.py'" not in out, out[-300:])

# 3. المكتبة اللي ملفها اسمه مختلف بتشتغل هي كمان بكلمتها.
word = base / "t.apl"
word.write_text('نضف("تم")\n', encoding="utf-8")
code, out = run(mixed, word)
check("the library with a mismatched manifest works by its own word",
      code == 0 and "تم" in out, out[-500:])

# 4. مكتبة مكسورة فعلاً (مانيفست بيشاور على ملف مش موجود): تمريرة المفردات
#    بتتخطاها بدل ما ترمي. البرنامج نفسه لسه بيقف على LIBRARIES (عيب تاني،
#    مش من البطاقة دي)، فالفحص هنا على مستوى الـregistry.
broken = base / "broken"
broken.mkdir()
library(broken, "goodlib", "goodlib", "goodlib_funcs.py", "اتكلم")
library(broken, "lostlib", "lostlib", "gone_funcs.py", "ضايع", entry_exists=False)
os.environ["APL_LIBRARIES"] = str(broken)
os.environ["APL_HOME"] = str(base / "home")
from core.libraries import registry as broken_registry  # noqa: E402

broken_registry.refresh()
try:
    rewritten = broken_registry.substitute_all('اتكلم("شغال")', set())
    raised = None
except Exception as exc:  # noqa: BLE001 - the point is that it must not raise
    rewritten, raised = "", repr(exc)
check("a library whose file is missing is skipped, not raised",
      raised is None and "print" in rewritten, raised or rewritten)
try:
    list(broken_registry.symbols())
    symbols_raised = None
except Exception as exc:  # noqa: BLE001
    symbols_raised = repr(exc)
check("the symbol index skips a library it cannot load", symbols_raised is None, symbols_raised)

# 4ب. نفس الحالة ببرنامج حقيقي: الطريقين اللي المكتبة المكسورة كانت بتوقفهم.
code, out = run(broken, program)
check("a real program still runs with a broken library installed",
      code == 0 and "شغال" in out, out[-500:])
plain = base / "plain.apl"
plain.write_text('اطبع "الناتج=1"\n', encoding="utf-8")
code, out = run(broken, plain)
check("a program that uses no library words still runs",
      code == 0 and "الناتج=1" in out, out[-500:])

# 5. على مستوى الـregistry: المجلد والموديول من المانيفست.
from core.libraries import registry  # noqa: E402

os.environ["APL_LIBRARIES"] = str(mixed)
os.environ["APL_HOME"] = str(base / "home")
registry.refresh()
entries = {entry["name"]: entry for entry in registry.ENTRIES}
check("the registry sees both libraries", set(entries) == {"goodlib", "tidylib"}, sorted(entries))
check("the module comes from the manifest, not from the folder",
      entries.get("tidylib", {}).get("module") == "pytidylib_funcs", entries.get("tidylib"))
check("the folder is recorded on the entry",
      entries.get("tidylib", {}).get("folder", "").endswith("tidylib"), entries.get("tidylib"))
check("the module path is inside that folder",
      registry.library_path(entries["tidylib"]).name == "pytidylib_funcs.py",
      registry.library_path(entries["tidylib"]))

print()
if failures:
    print(f"{failures} فشل")
    sys.exit(1)
print("تحميل المكتبات من المجلد والمانيفست سليم")

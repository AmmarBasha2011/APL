"""الملف التنفيذي لازم يشحن مصادر core/ اللي بتتقرا كنص وقت التشغيل.

`عمار ويب` و`عمار شارك` بياخدوا المترجم نفسه ويحطوه جوه الصفحة، فـ
`core/webexport.py: bundle()` بيقرا كل ملف في `MODULES` من `Path(__file__)`.
جوه ملف PyInstaller، `__file__` بيشاور على مجلد `_MEI...` المؤقت، والمصادر
مابتكونش هناك غير لو البناء شحنها بـ`--add-data`.

alpha.27 اتبنى من غير السطر ده، فالأمرين طلعوا FileNotFoundError على
`/tmp/_MEI.../core/__init__.py`. الفحص ده بيمسك نفس العيب وقت الـPR: كل مسار
في `MODULES` لازم تكون فيه قاعدة `--add-data` بتحطه في نفس مكانه النسبي، في
البناء الرئيسي وفي بناء البرنامج المستقل.

Usage:  python tests/test_packaging_datas.py
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(ROOT))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:700]))
    failures += 0 if ok else 1


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


from core import webexport  # noqa: E402

build_exe = load(TOOLS / "build_exe.py", "build_exe_under_test")
build_program = load(TOOLS / "build_program.py", "build_program_under_test")
SEPARATOR = ";" if sys.platform == "win32" else ":"


def add_data(argv):
    """[(مصدر, وجهة)] لكل --add-data في سطر الأوامر."""
    rules = []
    for index, arg in enumerate(argv):
        if arg == "--add-data" and index + 1 < len(argv):
            source, _, dest = argv[index + 1].rpartition(SEPARATOR)
            rules.append((source, dest))
    return rules


def lands_at(path, rules):
    """المسار بيتحط في نفس مكانه النسبي من جذر الحزمة؟"""
    for source, dest in rules:
        source_path = Path(source)
        if source_path.is_absolute():
            try:
                source_path = source_path.relative_to(ROOT)
            except ValueError:
                continue
        try:
            relative = Path(path).relative_to(source_path)
        except ValueError:
            continue
        # المقارنة بـas_posix عشان الفاصل يبقى / على ويندوز وعلى لينكس: المقارنة
        # النصية كانت بتفشل على ويندوز (backslash) ولو المسار صح.
        if (Path(dest) / relative).as_posix() == Path(path).as_posix():
            return True
    return False


check("the module list is not empty", len(webexport.MODULES) > 0, webexport.MODULES)

exe_rules = add_data(build_exe.command())
missing_exe = [name for name in webexport.MODULES if not lands_at(name, exe_rules)]
check("every source webexport reads is shipped by the executable build", missing_exe == [], missing_exe)

program_rules = add_data(build_program.command(ROOT / "apl.py", "prog", ROOT / "build", ROOT / "dist"))
missing_program = [name for name in webexport.MODULES if not lands_at(name, program_rules)]
check("every source webexport reads is shipped by the standalone builder", missing_program == [], missing_program)

# الشكل اللي الحزمة بتقرا بيه: bundle() بيقرا <جذر>/<الاسم>، وده اللي بيتحول
# لـ_MEIPASS/<الاسم> جوه الملف التنفيذي.
check("the build ships the whole core tree or the files themselves",
      any(Path(source).name == "core" for source, _dest in exe_rules)
      or len(missing_exe) == 0, exe_rules)

print()
if failures:
    print(f"{failures} فشل")
    sys.exit(1)
print("شحن مصادر webexport سليم")

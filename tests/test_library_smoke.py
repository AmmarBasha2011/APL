"""tools/library_smoke.py imports a library file by path, not by its name.

The import step is the one that proves a library works from install to call.
It used to run `python -c "import <name>_funcs"`, which is not a valid statement
for a name that begins with a digit (2captcha_python), so the health page could
never pass those libraries. The loader itself (core/libraries/registry.py) reads
the file by path under a synthetic module name, and the smoke step now does the
same.

Usage:  python tests/test_library_smoke.py
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "library_smoke.py"

# أسماء الفحوص عربي، وstdout على ويندوز cp1252 افتراضيًا.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")


def load(path, name):
    """تحميل أداة من مسارها، زي ما الأداة نفسها بتحمّل ملف المكتبة."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tool = load(TOOL, "library_smoke_under_test")

failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:600]))
    failures += 0 if ok else 1


def library_file(folder, name):
    """مكتبة صغيرة: ملف <اسم>_funcs.py فيه جدول كلمات بيطبع علامة."""
    folder.mkdir(parents=True, exist_ok=True)
    module = folder / f"{name}_funcs.py"
    module.write_text('FUNCS = {"اتكلم": "print"}\nprint("اتحمّلت")\n', encoding="utf-8")
    return module


def run(code, cwd):
    return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", cwd=str(cwd), timeout=60)


base = Path(tempfile.mkdtemp(prefix="apl-smoke-test"))

# 1. اسم بيبدأ برقم: التحميل بيقراه، والاستيراد بالاسم مش سطر صالح.
digit_dir = base / "digit"
digit_module = library_file(digit_dir, "2leadtest")
by_path = run(tool.import_code(digit_module), digit_dir)
check("a digit-led library file imports by path", by_path.returncode == 0, by_path.stderr)
check("importing by path really executes the file", "اتحمّلت" in by_path.stdout, by_path.stdout)
by_name = run("import 2leadtest_funcs", digit_dir)
check("importing the same file by name is not valid python", by_name.returncode != 0, by_name.stdout)
check("and the failure is a syntax error", "SyntaxError" in by_name.stderr or "invalid" in by_name.stderr,
      by_name.stderr)

# 2. اسم عادي: الاتنين شغالين، فالفرق مش في السلوك التاني.
plain_dir = base / "plain"
plain_module = library_file(plain_dir, "plainlib")
plain_path = run(tool.import_code(plain_module), plain_dir)
plain_name = run("import plainlib_funcs", plain_dir)
check("a plain library file imports by path", plain_path.returncode == 0, plain_path.stderr)
check("a plain library file also imports by name", plain_name.returncode == 0, plain_name.stderr)

# 3. المسار بيتقتبس: مسافة في اسم المجلد مش بتكسر السطر.
space_dir = base / "apl smoke dir"
space_module = library_file(space_dir, "2leadtest")
space_run = run(tool.import_code(space_module), space_dir)
check("a path with a space still imports", space_run.returncode == 0, space_run.stderr)

# 4. الملف اللي مش بيتقرا بيرجّع فشل، مش نجاح بالسكوت.
broken_dir = base / "broken"
broken_dir.mkdir(parents=True, exist_ok=True)
broken = broken_dir / "broken_funcs.py"
broken.write_text("def (\n", encoding="utf-8")
broken_run = run(tool.import_code(broken), broken_dir)
check("a file that does not parse fails the import", broken_run.returncode != 0, broken_run.stdout)

# 5. الخطوة نفسها في الأداة بتستخدم الدالة، مش سطر `import <الاسم>`.
source = TOOL.read_text(encoding="utf-8")
check("the smoke step imports by path", '"-c", import_code(module)' in source,
      [line for line in source.splitlines() if '"-c"' in line])
check("no literal `import <name>` statement is left", 'f"import {module.stem}"' not in source,
      [line for line in source.splitlines() if "module.stem" in line])

print()
if failures:
    print(f"{failures} فشل")
    sys.exit(1)
print("كل فحوص فحص المكتبات نجحت")

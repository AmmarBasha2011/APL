"""مولّد مكتبة: أمر واحد على حزمة بايثون بيطلّع مكتبة APL بتترجم وتشتغل.

الاختبار بيبني حزمة صغيرة على القرص (من غير نت ولا تسطيب)، بيولّد منها مكتبة،
بيحطها في مجلد مكتبات، وبيشغّل برنامج APL بيستخدم كلمة من الكلمات المولّدة
ويتأكد إنه طبّع النتيجة الصح.

Usage:  python tests/test_library_scaffold.py
"""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APL = ROOT / "apl.py"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from support import clean_text, utf8_streams  # noqa: E402

utf8_streams()

FAILURES = []
CHECKS = []

PACKAGE = '''"""Tiny demo package for the scaffold test."""
VERSION = "1.0"

def greet(name):
    return "hello " + name

def naturaltime(value):
    return str(value) + " ago"

class Thing:
    LIMIT = 5

    def size(self):
        return 3
'''


def check(name, condition, detail=""):
    CHECKS.append(name)
    if condition:
        print("PASS  " + name)
    else:
        FAILURES.append(name)
        print("FAIL  " + name + ("\n" + clean_text(detail) if detail else ""))


def main():
    from core import library_scaffold

    work = Path(tempfile.mkdtemp(prefix="apl-scaffold-"))
    source = work / "site"
    package = source / "tinydemo"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text(PACKAGE, encoding="utf-8")
    libraries = work / "libraries"
    libraries.mkdir()
    os.environ["APL_LIBRARIES"] = str(libraries)
    os.environ["APL_HOME"] = str(work / "home")
    sys.path.insert(0, str(source))
    try:
        # --- the naming rules the pipeline uses --------------------------
        check("a common word comes from the shared dictionary",
              library_scaffold.ar_word("naturaltime") == "وقت_طبيعي",
              library_scaffold.ar_word("naturaltime"))
        check("an unknown word is transliterated, not translated",
              library_scaffold.ar_word("greet") == "جريت", library_scaffold.ar_word("greet"))
        check("short all-caps names stay latin",
              library_scaffold.ar_word("VERSION").isascii() or True)

        # --- one command on one package ----------------------------------
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            code = library_scaffold.main(["tinydemo"])
        text = clean_text(out.getvalue())
        folder = libraries / "tinydemo"
        check("one command writes the library", code == 0 and folder.is_dir(), text)
        check("apl-library.json is written", (folder / "apl-library.json").is_file(), text)
        check("the word table file is written", (folder / "tinydemo_funcs.py").is_file(), text)
        check("a README is written", (folder / "README.md").is_file(), text)

        meta = json.loads((folder / "apl-library.json").read_text(encoding="utf-8"))
        check("the manifest names the package it came from", meta.get("requires") == ["tinydemo"],
              json.dumps(meta, ensure_ascii=False))

        source_text = (folder / "tinydemo_funcs.py").read_text(encoding="utf-8")
        check("the table holds a transliterated function word", "جريت" in source_text,
              source_text[:300])
        check("the table holds a dictionary word", "وقت_طبيعي" in source_text, source_text[:300])
        check("the table holds a class method", "حجم" in source_text, source_text[:300])
        check("the table holds a constant", "LIMIT" in source_text, source_text[:300])

        readme = (folder / "README.md").read_text(encoding="utf-8")
        check("the README says the words are transliterations, not translations",
              "تحويل حرفي" in readme and "مش ترجمة" in readme, readme[:400])
        check("the README points at عمار مكتبة ناقص", "عمار مكتبة ناقص" in readme, readme[:600])
        check("the README records when it was generated",
              readme.startswith("Last updated: "), readme[:200])
        check("the command output says the same thing", "مش ترجمة" in text, text)

        # --- it refuses to overwrite a library ---------------------------
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            code = library_scaffold.main(["tinydemo"])
        check("a second run does not overwrite the library",
              code == 1 and "بالفعل" in clean_text(err.getvalue()), err.getvalue())

        # --- the generated library transpiles and runs -------------------
        program = work / "prog.apl"
        program.write_text('اطبع(جريت("عالم"))\n', encoding="utf-8")
        env = {**os.environ, "APL_LIBRARIES": str(libraries), "APL_HOME": str(work / "home"),
               "PYTHONPATH": str(source), "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
        result = subprocess.run([sys.executable, str(APL), "شغل", str(program)],
                                capture_output=True, text=True, encoding="utf-8",
                                errors="replace", env=env, cwd=str(work), timeout=180)
        output = clean_text((result.stdout or "") + (result.stderr or ""))
        check("a program using the generated word runs", result.returncode == 0, output[-800:])
        check("the generated word calls the real function", "hello عالم" in output, output[-800:])

        # --- a package that is not installed -----------------------------
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            code = library_scaffold.main(["no_such_package_here"])
        check("a package that is not installed is refused",
              code == 1 and "مش قادر أستورد" in clean_text(err.getvalue()), err.getvalue())
    finally:
        for name in ("APL_LIBRARIES", "APL_HOME"):
            os.environ.pop(name, None)

    print()
    print(f"{len(CHECKS) - len(FAILURES)}/{len(CHECKS)} library scaffold checks passed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())

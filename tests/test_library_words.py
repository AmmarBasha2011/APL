"""Check that a missing library is named in the error.

The language ships no vocabulary: a program that uses a library word without
the library installed fails as an unknown name. The error must say which
library provides the word and how to install it, so the fix is one command
instead of a hunt.

Usage:  python tests/test_library_words.py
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

FAILURES = []
CHECKS = []


def check(name, condition, detail=""):
    CHECKS.append(name)
    if condition:
        print("PASS  " + name)
    else:
        FAILURES.append(name)
        print("FAIL  " + name + ("\n" + detail if detail else ""))


def run(program: str):
    work = Path(tempfile.mkdtemp(prefix="apl-words-"))
    path = work / "program.apl"
    path.write_text(program, encoding="utf-8")
    # مجلد معزول: مكتبة مثبتة على الجهاز بتغيّر الرسالة (لو مثبتة مفيش داعي
    # نقول سطّبها)، والاختبار لازم يشوف حالة "مش متسطبة".
    env = {**os.environ, "APL_HOME": str(work / "home"), "HOME": str(work / "home"),
           # Windows: Python's home is USERPROFILE, and without it a library installed
           # by another test leaks into this one.
           "USERPROFILE": str(work / "home"),
           "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    result = subprocess.run([sys.executable, str(APL), "شغل", str(path)], env=env,
                            capture_output=True, text=True, encoding="utf-8", timeout=60)
    return result, (result.stderr or result.stdout).replace("\u202b", "").replace("\u202c", "")


def missing_word_checks() -> None:
    """`عمار مكتبة ناقص`: أسماء الحزمة اللي مفيش كلمة بتوصلها.

    الأمر ده قراية بس: مابيخترعش عربي ومابيكتبش في جدول الكلمات. الاختبار
    بيبني مكتبة وهمية في مجلد مؤقت (من غير شبكة ولا تسطيب) وبيتأكد إن القايمة
    بتطلع من الحزمة نفسها، وإن أي ملف مااتغيّرش.
    """
    import contextlib
    import hashlib
    import io
    from core import library_gaps
    from core.cli import LIBRARY_ALIASES

    check("ناقص is a مكتبة sub-command",
          LIBRARY_ALIASES.get("ناقص") == "gaps" and LIBRARY_ALIASES.get("gaps") == "gaps",
          LIBRARY_ALIASES.get("ناقص"))

    home = Path(tempfile.mkdtemp(prefix="apl-gaps-home-"))
    table = (home / "fakejson_funcs.py")
    table.write_text(
        "IMPORT_STATEMENT = 'import json'\n"
        "JSON_FUNCS = {'حمّل': 'loads', 'اكتب': 'dumps'}\n"
        "JSON_PATTERN = {'نمط': 'loads'}\n"
        "_PRIVATE = {'خاص': 'load'}\n",
        encoding="utf-8")
    before = hashlib.sha256(table.read_bytes()).hexdigest()
    catalog = (Path(__file__).resolve().parent.parent / "data" / "library_words.json")
    catalog_before = hashlib.sha256(catalog.read_bytes()).hexdigest()

    check("table_path finds a loose library file", library_gaps.table_path("fakejson", home) == table,
          library_gaps.table_path("fakejson", home))

    folder = home / "fakefolder"
    folder.mkdir()
    (folder / "apl-library.json").write_text('{"entry": "code.py"}', encoding="utf-8")
    (folder / "code.py").write_text("IMPORT_MODULES = ['json']\n", encoding="utf-8")
    check("table_path follows apl-library.json",
          library_gaps.table_path("fakefolder", home) == folder / "code.py",
          library_gaps.table_path("fakefolder", home))
    check("table_path says None for a library that is not installed",
          library_gaps.table_path("not-here", home) is None)

    module = library_gaps.load(table)
    tables = library_gaps.tables(module)
    check("tables reads only word tables", list(tables) == ["JSON_FUNCS"], list(tables))
    check("covered is the python names the words reach",
          library_gaps.covered(tables) == {"loads", "dumps"}, library_gaps.covered(tables))
    check("package_of reads the package the library wraps",
          library_gaps.package_of(module) == "json", library_gaps.package_of(module))
    check("package_of prefers IMPORT_MODULES",
          library_gaps.package_of(library_gaps.load(folder / "code.py")) == "json")

    names = library_gaps.public_names("json")
    gaps = library_gaps.missing("json", names, library_gaps.covered(tables))
    check("missing names the uncovered public names",
          "load" in gaps and "dumps" not in gaps and "loads" not in gaps,
          gaps[:10])
    check("missing skips dunder names", not any(n.startswith("_") for n in gaps), gaps[:5])

    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = library_gaps.main(["fakejson", "--مجلد", str(home)])
    text = out.getvalue()
    check("main lists the gaps", code == 0 and "  load" in text and "dumps" not in text.split("دي أسماء")[0],
          text[:400] + err.getvalue()[:200])
    check("main says it invented nothing", "الجدول مااتغيّرش" in text, text[-200:])

    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        library_gaps.main(["fakejson", "--مجلد", str(home), "--الكل"])
    every = out.getvalue()
    check("--الكل prints at least as many names", every.count("\n  ") >= text.count("\n  "),
          f"{every.count(chr(10) + '  ')} vs {text.count(chr(10) + '  ')}")

    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = library_gaps.main(["not-here", "--مجلد", str(home)])
    check("a library that is not installed is refused with the install command",
          code == 1 and "مش مسطّبة" in err.getvalue() and "عمار مكتبة تحميل" in err.getvalue(),
          err.getvalue()[:300])

    missing_pkg = home / "fakenopkg_funcs.py"
    missing_pkg.write_text("IMPORT_STATEMENT = 'import apl_package_that_is_not_installed'\n"
                           "X_FUNCS = {'حاجة': 'anything'}\n", encoding="utf-8")
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = library_gaps.main(["fakenopkg", "--مجلد", str(home)])
    check("a package that is not installed is said plainly, not guessed",
          code == 1 and "مش مسطّبة" in err.getvalue(), err.getvalue()[:300])

    check("the library table was not written to",
          hashlib.sha256(table.read_bytes()).hexdigest() == before)
    check("data/library_words.json was not written to",
          hashlib.sha256(catalog.read_bytes()).hexdigest() == catalog_before)


def main() -> int:
    from core.library_words import library_for, table

    words = table()
    check("the word map is shipped", len(words) > 100, str(len(words)))
    check("words map to a library name",
          all(isinstance(value, str) and value for value in list(words.values())[:50]))
    check("an Arabic word is mapped", library_for("جذر") is not None, str(library_for("جذر")))
    check("a word nobody defines is not mapped", library_for("ززززز") is None)

    result, text = run("اطبع(جذر(4))\n")
    check("an unknown library word still fails", result.returncode != 0, text)
    check("the error names the library", "apl-math" in text, text)
    check("the error gives the install command",
          "عمار مكتبة تحميل math" in text, text)

    result, text = run("اللستة = [1]\nاللستة.ألحق(2)\n")
    check("a missing library method names its library", "apl-advanced" in text, text)

    # مكتبة متسطبة: الرسالة بتبقى "ناديها بأقواس"، مش "سطّبها".
    from core import library_words
    real = library_words.installed
    try:
        library_words.installed = lambda name: True
        check("an installed library stops the install hint", library_words.hint("جذر") == "",
              library_words.hint("جذر"))
        library_words.installed = lambda name: False
        check("a missing library still gets the install hint",
              "عمار مكتبة تحميل" in library_words.hint("جذر"), library_words.hint("جذر"))
    finally:
        library_words.installed = real

    from core.runner.execution import library_word_owner
    check("a word nobody defines has no library owner", library_word_owner("زززززز") is None)

    result, text = run("المتغير مجموع = 5\nاطبع(مجموعع)\n")
    check("a plain typo still suggests the nearby name", "هل تقصد" in text, text)
    check("a plain typo claims no library", "مكتبة apl" not in text, text)

    # و في أول كلمة معروفة مش "and": الكلمة بتسيب حروفها زي ما هي
    from core.runner.compiler import transpile as _transpile
    for _word in ("وسيط", "وقت", "وحدة"):
        _code = _transpile(f"س = {_word}\n")
        check(f"«{_word}» keeps its letters", _word in _code and " and " not in _code, _code)
    _attached = _transpile('حرف >= "a" وحرف <= "z"\n')
    check("attached و still means and", " and " in _attached, _attached)

    # كلمة مكتبة مش ممكن تكون كلمة من كلمات اللغة نفسها: اللغة بتكسب،
    # ولو الاتنين اتساووا التحويل بيطلع كود مش صالح (زي مثل = as).
    import json as _json
    from pathlib import Path as _Path
    from core.runner import patterns as _pat
    from core.runner.interactive import KEYWORDS as _RESERVED
    _catalog = _json.loads((_Path(__file__).resolve().parent.parent / "data" / "library_words.json")
                           .read_text(encoding="utf-8"))
    _language = (set(_RESERVED) | set(_pat._INLINE_FUNCS) | set(_pat._LANGUAGE_LOGIC_WORDS)
                 | set(_pat._METHOD_ALIASES) | set(_pat._ATTRIBUTE_ALIASES)
                 | {"صحيح", "نص", "عشري", "منطق"})
    _clash = sorted(set(_catalog) & _language)
    check("no library word is a language keyword", not _clash,
          f"{len(_clash)} clashing words" if _clash else "")

    missing_word_checks()

    print()
    total = len(CHECKS)
    print(f"{total - len(FAILURES)}/{total} library word checks passed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())

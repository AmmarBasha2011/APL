"""الفاصلة العربية «،» والفاصلة المنقوطة «؛» بيتقبلوا زي الإنجليزي.

اللي بيكتب عمار بيكتب على كيبورد عربي، فالفاصلة اللي بيصباعه هي «،». المترجم
لازم يفهمها زي «,» بالظبط، وفي نفس الوقت مايلمسش اللي جوه النصوص، والخطأ الحقيقي
لازم يقول الحرف اللي المستخدم كتبه مش حرف تاني بعد ما اتغيّر.

Usage:  python tests/test_arabic_separators.py
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from support import clean_text, utf8_streams  # noqa: E402

utf8_streams()

FAILURES = []


def check(name, condition, detail=""):
    if condition:
        print("PASS  " + name)
    else:
        FAILURES.append(name)
        print("FAIL  " + name + ("\n" + detail if detail else ""))


def run(source):
    """Run an APL program the way a user does, and return (code, output)."""
    path = Path(tempfile.mkdtemp(prefix="apl-seps-")) / "برنامج.apl"
    path.write_text(source, encoding="utf-8")
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "شغل", str(path)],
                          cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          env=env, timeout=120)
    return done.returncode, clean_text(done.stdout.decode("utf-8", "replace"))


def main() -> int:
    from core.arabic import ascii_separators

    check("the Arabic comma becomes a code comma",
          ascii_separators("اطبع(أ، ب)") == "اطبع(أ, ب)", ascii_separators("اطبع(أ، ب)"))
    check("the Arabic semicolon becomes a code semicolon",
          ascii_separators("س = 1؛ اطبع س") == "س = 1; اطبع س", ascii_separators("س = 1؛ اطبع س"))
    check("a comma inside a string is left alone",
          ascii_separators('اطبع("أ، ب")') == 'اطبع("أ، ب")', ascii_separators('اطبع("أ، ب")'))
    check("an escaped quote does not open a string",
          ascii_separators('اطبع("\\"، ب")') == 'اطبع("\\"، ب")', ascii_separators('اطبع("\\"، ب")'))
    check("replacing keeps every column where it was",
          len(ascii_separators("اطبع(أ، ب، ج)")) == len("اطبع(أ، ب، ج)"))

    code, output = run("دالة جمع(أ، ب):\n    ارجع أ + ب\n\nاطبع(جمع(2، 3))\n")
    check("a function defined with Arabic commas works", code == 0 and "5" in output, output)

    code, output = run("ق = [1، 2، 3]\nاطبع(ق[0] + ق[2])\n")
    check("a list written with Arabic commas works", code == 0 and "4" in output, output)

    code, output = run('اطبع("أ، ب")\n')
    check("a string keeps its own Arabic comma", code == 0 and "أ، ب" in output, output)

    code, output = run("س = 1؛ اطبع س\n")
    check("the Arabic semicolon separates two statements", code == 0 and "1" in output, output)

    # فاصل غلط فعلاً: الحرف لازم يظهر زي ما المستخدم كتبه، والسطر يفضل صح.
    code, output = run('ق = [1، 2، 3]\n\nاطبع(ق[0]\u066b)\n')
    check("a wrong separator still fails", code != 0, output)
    check("the error names the character the user typed", "\u066b" in output and "U+066B" in output, output)
    check("the error points at the line the wrong character is on", ":3:" in output, output)

    # النص اللي بيتعرض للمستخدم هو نصه هو: الفاصلة العربية زي ما كتبها.
    code, output = run("س = 1\nاطبع(غير_معرف\u060c س)\n")
    check("the shown source line keeps the user's Arabic comma", "\u060c" in output, output)
    check("a name error on a line with Arabic commas is still found", code != 0 and "NameError" in output, output)

    print()
    if FAILURES:
        print("%d separator checks failed" % len(FAILURES))
        return 1
    print("all separator checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())

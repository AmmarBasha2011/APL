"""`عمار نسخة` prints the language version, and the release only when there is one.

Two different numbers reach a user: the language version in the code, and the
release they downloaded. A source checkout has no release, so it must print one
number and not a blank parenthetical.

Usage:  python tests/test_version_print.py
"""
from __future__ import annotations

import io
import os
import subprocess
import sys
from contextlib import redirect_stdout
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


def version_line(tag):
    """What `عمار نسخة` prints with core/release_tag.py holding `tag`."""
    from core import cli, release_tag

    before = release_tag.TAG
    release_tag.TAG = tag
    buffer = io.StringIO()
    try:
        with redirect_stdout(buffer):
            cli.main(["نسخة"])
    finally:
        release_tag.TAG = before
    return clean_text(buffer.getvalue()).strip()


def main() -> int:
    from core.runner.main import __version__

    source = version_line("")
    check("a source checkout prints the language version", "APL v%s" % __version__ in source, source)
    check("a source checkout prints no release", "إصدار" not in source, source)

    tagged = version_line("v1.0.0-alpha.26")
    check("a tagged build still prints the language version", "APL v%s" % __version__ in tagged, tagged)
    check("a tagged build prints the release too", "(إصدار 1.0.0-alpha.26)" in tagged, tagged)
    check("the release is printed once", tagged.count("1.0.0-alpha.26") == 1, tagged)

    plain = version_line("1.0.0")
    check("a tag without the v prefix prints as it is", "(إصدار 1.0.0)" in plain, plain)

    # The same thing through the real entry point, the way a user runs it.
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "نسخة"], cwd=str(ROOT),
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, timeout=120)
    output = clean_text(done.stdout.decode("utf-8", "replace")).strip()
    check("عمار نسخة runs from the command line", done.returncode == 0, output[-300:])
    check("the command line prints APL v", "APL v" in output, output)

    print()
    if FAILURES:
        print("%d/%d version checks failed" % (len(FAILURES), len(FAILURES) + 8))
        return 1
    print("all version checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())

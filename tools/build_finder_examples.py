#!/usr/bin/env python3
"""Build tools/finder_examples.json: one run example for every word APL Finders knows.

The finder (tools/finders/finders.apl) reads its words from the language's own
source at run time, so there is no word table here to go stale. What it cannot
do by itself is *prove* an example works, because running one would mean
compiling code from inside the finder. This tool does that part: it asks the
finder for every entry and the snippets that could show it (`--تصدير`), runs
each snippet on the real compiler, and keeps the first one that runs clean and
prints something. A snippet that fails is dropped, never fixed by hand.

Usage:
    python tools/build_finder_examples.py            # write the file
    python tools/build_finder_examples.py --check    # fail if it is stale
"""
from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FINDER = ROOT / "tools" / "finders" / "finders.apl"
TARGET = ROOT / "tools" / "finder_examples.json"
LIMIT_SECONDS = 30  # a snippet runs in its own process now: startup alone costs ~0.2 s

# A snippet is written by a third party, so it runs in a separate interpreter with a clean
# environment, a scratch cwd, no bytecode and -I (no user site, no PYTHON* env). The guard below
# closes the Python-level network paths; it is a barrier, not a jail, and the point is that a
# package's example cannot reach our tokens, our cwd or the network by accident or on purpose.
GUARD = """
import socket as _socket


def _no_network(*_args, **_kwargs):
    raise OSError("network is disabled while building finder examples")


_socket.socket = _no_network
_socket.create_connection = _no_network
_socket.getaddrinfo = _no_network
"""
TIMED_OUT = 0
TRIED = 0

# Only snippets that stay inside the standard library can be trusted to print the same thing on a
# runner we have never seen. An example that needs a package the machine happens to have is not an
# example of the finder, it is an example of that machine - and that is what made this file
# disagree with itself between CI and a laptop.
STDLIB = set(getattr(sys, "stdlib_module_names", set()))

# Anything that moves between two runs of the same machine: an address, a clock, a pid, a path.
NONDETERMINISTIC = re.compile(
    r"0x[0-9a-fA-F]{6,}"
    r"|\b\d{1,2}:\d{2}(:\d{2})?\b"
    r"|\b(?:pid|PID)\b"
    r"|(?:^|\s)(?:/|[A-Za-z]:\\)"
)


def imports_only_stdlib(code: str) -> bool:
    """False when the snippet imports anything that is not part of the standard library."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return False
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] not in STDLIB:
                    return False
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                return False
            root = (node.module or "").split(".")[0]
            if root and root not in STDLIB:
                return False
    return True



def utf8_streams() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def clean(text: str) -> str:
    """Drop the direction marks the Arabic console wrapper adds."""
    for mark in ("\u202a", "\u202b", "\u202c", "\u202d", "\u202e", "\u200e", "\u200f"):
        text = text.replace(mark, "")
    return text.strip()


def ask_finder() -> dict:
    """Every entry the finder derives, with its candidate snippets.

    Run with an empty library folder: the examples must come out the same on a
    machine with libraries installed and one without, or the file would depend
    on whose machine built it.
    """
    env = dict(os.environ, APL_LIBRARIES=tempfile.mkdtemp(prefix="finder-empty-libs-"),
               APL_HOME=tempfile.mkdtemp(prefix="finder-home-"))
    result = subprocess.run(
        [sys.executable, str(ROOT / "apl.py"), "شغل", str(FINDER), "--تصدير"],
        capture_output=True, text=True, encoding="utf-8", cwd=str(ROOT), env=env,
    )
    if result.returncode != 0:
        raise SystemExit("the finder failed:\n" + clean(result.stderr)[-2000:])
    return json.loads(clean(result.stdout))


def run_snippet(snippet: str, space: dict | None = None) -> str | None:
    """The snippet's printed output, or None when it does not run.

    `space` is accepted for call compatibility and is no longer used: the snippet runs in its
    own process, which builds the runtime itself.
    """
    from core.runner.compiler import transpile
    global TIMED_OUT
    try:
        code = transpile(snippet)
    except Exception:
        return None
    from core.runner.runtime import _RUNTIME
    if not imports_only_stdlib(code):
        return None
    script = GUARD + "\n" + _RUNTIME + "\n" + code
    # The program goes in on stdin instead of a file on disk: nothing of a third party's code
    # needs to exist as a file, and `python -` reads the program from stdin.
    with tempfile.TemporaryDirectory(prefix="finder-example-") as scratch:
        env = {
            "PATH": os.defpath,
            "HOME": scratch,
            "TMPDIR": scratch,
            "LANG": "C.UTF-8",
            "PYTHONIOENCODING": "utf-8",
        }
        try:
            done = subprocess.run(  # nosec B603 - fixed argv, no shell, no user string
                [sys.executable, "-I", "-B", "-"],
                cwd=scratch,
                env=env,
                input=script,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=LIMIT_SECONDS,
            )
        except subprocess.TimeoutExpired:
            # A snippet that hangs is a failed example, not a failed build.
            TIMED_OUT += 1
            return None
        except OSError:
            return None
    if done.returncode != 0:
        return None
    out = clean(done.stdout)
    if NONDETERMINISTIC.search(out):
        return None
    # A repr with a memory address changes on every run and teaches nothing.
    if "object at 0x" in out:
        return None
    return out or None


def build() -> dict:
    data = ask_finder()
    # An example may write a file; run it in a scratch folder so nothing lands
    # in the repo (a probe like `اكتب_json("ا", "ى")` writes a file named «ا»).
    entries = data.get("entries", [])
    global TRIED
    examples = {}
    tried = 0
    TRIED = 0
    here = os.getcwd()
    os.chdir(tempfile.mkdtemp(prefix="finder-examples-"))
    for entry in entries:
        candidates = entry.get("candidates") or []
        if not candidates:
            continue
        key = f'{entry["word"]}|{entry["kind"]}|{entry["target"]}'
        best = None
        for snippet in candidates:
            tried += 1
            TRIED = tried
            out = run_snippet(snippet)
            if out is None:
                continue
            # The file is compared byte for byte by --check, so an example has to print the same
            # thing every time. A snippet that prints a duration, a path or a memory address
            # differs between two runs of the same build; those are not examples, they are noise.
            if any(run_snippet(snippet) != out for _ in range(2)):
                continue
            if best is None:
                best = {"code": snippet, "out": out}
            if out.strip() not in ("None", ""):
                best = {"code": snippet, "out": out}
                break
        if best is not None:
            examples[key] = best
    os.chdir(here)
    return {
        "version": 1,
        "about": "أمثلة متحقّقة: كل مثال هنا اتشغّل على المترجم وطبعت ناتجه. "
                 "بيتولّد بـ tools/build_finder_examples.py.",
        "entries": len(entries),
        "examples": examples,
    }


def main(argv: list[str]) -> int:
    utf8_streams()
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    built = build()
    text = json.dumps(built, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    if "--check" in argv:
        current = TARGET.read_text(encoding="utf-8") if TARGET.is_file() else ""
        if current != text:
            print("tools/finder_examples.json مش متجدّد — شغّل tools/build_finder_examples.py")
            return 1
        print(f"الأمثلة متجدّدة: {len(built['examples'])} مثال")
        return 0
    TARGET.write_text(text, encoding="utf-8")
    # The counts stay on the console and out of the file on purpose: --check compares the file
    # byte for byte, and how many attempts a snippet took depends on the interpreter and the
    # machine, so a count inside the file would make it stale on every runner that differs.
    print(f"اتكتب {TARGET.name}: {len(built['examples'])} مثال متحقّق "
          f"من {built['entries']} مدخل ({TRIED} محاولة، {TIMED_OUT} timeout)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

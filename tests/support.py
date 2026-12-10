"""Shared scaffolding for the test scripts.

A test script runs in its own process, and on Windows its stdout is cp1252 by
default: printing a check name in Arabic raises UnicodeEncodeError and the job
dies with a traceback instead of a FAIL line. Call `utf8_streams()` before the
first print. The CLI also wraps Arabic output in bidi marks, so a substring
check has to go through `clean_text()` to see the words.

    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from support import utf8_streams, clean_text

    utf8_streams()
"""
from __future__ import annotations

import sys

#: The marks the console layer inserts around right-to-left text.
BIDI_MARKS = "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f"


def utf8_streams():
    """Make this script's stdout and stderr print Arabic on Windows too."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def clean_text(text):
    """Drop the bidi marks so a substring check sees the words themselves."""
    text = str(text or "")
    for mark in BIDI_MARKS:
        text = text.replace(mark, "")
    return text

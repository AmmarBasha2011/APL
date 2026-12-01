"""Standalone programs without PyInstaller: the APL executable with a program appended.

`عمار بناء برنامج.apl` from an installed (frozen) APL copies the running executable and
appends the program source to the copy. When that copy starts it finds the program at
its own end and runs it, so it needs neither APL nor Python on the other machine.

Layout appended to the copy:  payload (UTF-8 JSON)  +  8-byte big-endian length  +  MAGIC.
"""
import json
import os
import shutil
import stat
import sys
from pathlib import Path

MAGIC = b"\n#APL-STANDALONE-v1#\n"
_TAIL = 8 + len(MAGIC)


def read_payload(path):
    """The embedded program of an executable as {'name', 'source'}, or None."""
    try:
        with open(path, "rb") as handle:
            handle.seek(0, os.SEEK_END)
            size = handle.tell()
            if size < _TAIL:
                return None
            handle.seek(size - _TAIL)
            tail = handle.read(_TAIL)
            if tail[8:] != MAGIC:
                return None
            length = int.from_bytes(tail[:8], "big")
            if length <= 0 or length > size - _TAIL:
                return None
            handle.seek(size - _TAIL - length)
            return json.loads(handle.read(length).decode("utf-8"))
    except (OSError, ValueError):
        return None


def embedded_program():
    """The program packed into the running executable, or None (normal APL)."""
    if not getattr(sys, "frozen", False):
        return None
    return read_payload(sys.executable)


def pack(executable, source, filename, output):
    """Write `output`: a copy of `executable` carrying the program. Returns its path."""
    output = Path(output)
    shutil.copyfile(executable, output)
    payload = json.dumps({"name": filename, "source": source}, ensure_ascii=False).encode("utf-8")
    with open(output, "ab") as handle:
        handle.write(payload + len(payload).to_bytes(8, "big") + MAGIC)
    try:
        output.chmod(output.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    except OSError:
        pass
    return output


def run_embedded():
    """Run the packed program. Returns an exit code, or None when nothing is packed."""
    found = embedded_program()
    if not found:
        return None
    from core.runner.execution import Compilation, execute
    namespace = {"__name__": "__main__", "__file__": found["name"]}
    execute(Compilation(found["source"], found["name"]), namespace)
    return 0

"""Standalone programs without PyInstaller: the APL executable with a program appended.

`عمار بناء برنامج.apl` from an installed (frozen) APL copies the running executable and
appends the program source to the copy. When that copy starts it finds the program at
its own end and runs it, so it needs neither APL nor Python on the other machine.

Layout appended to the copy:  payload (UTF-8 JSON)  +  8-byte big-endian length  +  MAGIC.
"""
import base64
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import tempfile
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


MAX_BYTES = 50 * 1024 * 1024
_SKIP_DIRS = {".git", "__pycache__", "node_modules", "dist", "build", ".venv", "venv", ".apl"}
_STRING = re.compile(r"""["']([^"'\n]{1,200})["']""")


def _inside(root, path):
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def collect_files(program, extra=()):
    """Files to pack next to `program`: every .apl file in its folder tree, apl.toml, files
    named in a string of the program or of an imported .apl file, and `extra` files or folders.

    Returns ({relative posix path: bytes}, [skipped notes]). Only files inside the program's
    folder are taken, never anything outside it.
    """
    program = Path(program).resolve()
    root = program.parent
    found, notes = {}, []

    def add(path):
        path = Path(path)
        if not path.is_file() or not _inside(root, path) or path.resolve() == program:
            return
        rel = path.resolve().relative_to(root.resolve()).as_posix()
        if rel not in found:
            found[rel] = path.read_bytes()

    for current, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in _SKIP_DIRS and not d.startswith(".")]
        for name in files:
            if name.endswith(".apl") or name == "apl.toml":
                add(Path(current) / name)
    for rel in list(found) + [program.name]:
        path = root / rel
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for literal in _STRING.findall(text):
            if "\n" in literal or literal.startswith(("http:", "https:")):
                continue
            candidate = root / literal
            try:
                if candidate.is_file():
                    add(candidate)
            except OSError:
                # مقصود: الخطأ هنا مش مؤثر، فبنكمّل من غير ما نوقف البرنامج.
                pass
    for item in extra:
        path = (Path(item) if Path(item).is_absolute() else Path.cwd() / item)
        if not path.exists():
            notes.append("مش لاقي: %s" % item)
        elif not _inside(root, path):
            notes.append("برّه مجلد البرنامج وهيتجاهل: %s" % item)
        elif path.is_dir():
            for current, dirs, files in os.walk(path):
                dirs[:] = [d for d in dirs if d not in _SKIP_DIRS and not d.startswith(".")]
                for name in files:
                    add(Path(current) / name)
        else:
            add(path)
    total = sum(len(v) for v in found.values())
    if total > MAX_BYTES:
        raise ValueError("الملفات المرفقة كبيرة (%d ميجا). الحد %d ميجا." % (total // 2**20, MAX_BYTES // 2**20))
    return found, notes


def extract_files(files, name):
    """Write packed files into a stable temp folder and return it."""
    digest = hashlib.sha256(json.dumps(sorted(files), ensure_ascii=False).encode() + name.encode()
                            + b"".join(hashlib.sha256(base64.b64decode(v)).digest() for _, v in sorted(files.items()))).hexdigest()[:16]
    folder = Path(tempfile.gettempdir()) / ("apl-standalone-" + digest)
    for rel, data in files.items():
        target = folder / rel
        if not _inside(folder, target):
            continue
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(base64.b64decode(data))
    return folder


def pack(executable, source, filename, output, files=None):
    """Write `output`: a copy of `executable` carrying the program (and its files)."""
    output = Path(output)
    shutil.copyfile(executable, output)
    body = {"name": filename, "source": source}
    if files:
        body["files"] = {k: base64.b64encode(v).decode("ascii") for k, v in files.items()}
    payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
    with open(output, "ab") as handle:
        handle.write(payload + len(payload).to_bytes(8, "big") + MAGIC)
    try:
        output.chmod(output.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    except OSError:
        # مقصود: الخطأ هنا مش مؤثر، فبنكمّل من غير ما نوقف البرنامج.
        pass
    return output


def run_embedded():
    """Run the packed program. Returns an exit code, or None when nothing is packed."""
    found = embedded_program()
    if not found:
        return None
    # A packed program runs before the CLI sets the console up, and on Windows
    # that meant printing Arabic to a cp1252 stream: UnicodeEncodeError on the
    # first right-to-left mark. Configure the console here, where the program
    # actually starts.
    try:
        from core.cli import _configure_console
        _configure_console()
    except Exception:  # a broken console must not stop the program itself
        pass
    from core.runner.execution import Compilation, execute, project_imports
    files = found.get("files") or {}
    if not files:
        namespace = {"__name__": "__main__", "__file__": found["name"]}
        execute(Compilation(found["source"], found["name"]), namespace)
        return 0
    folder = extract_files(files, found["name"])
    path = folder / found["name"]
    path.write_text(found["source"], encoding="utf-8")
    os.environ["APL_ORIGINAL_CWD"] = os.getcwd()
    os.chdir(folder)
    sys.path.insert(0, str(folder))
    with project_imports(folder):
        execute(Compilation(found["source"], str(path)),
                {"__name__": "__main__", "__file__": str(path), "__package__": None})
    return 0

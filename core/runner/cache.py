"""
APL - transpilation cache.

Running `apl program.apl` used to re-transpile the source on every launch. For
a 10,000-line program that is ~1.6 s of pure regex work, repeated for no reason:
the source never changed.

This module caches the TRANSPLED PYTHON next to the source (in __pycache__),
keyed by a SHA-256 of the APL source plus an engine tag. On a cache hit the
transpile step is skipped entirely. CPython then compiles the cached .py to its
own .pyc on the first run and reuses that afterwards, so a warm run does no
transpile AND no parse.

Set APL_NO_CACHE=1 to disable. `python apl.py --clear-cache` removes entries.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import sys

ENV_DISABLE = "APL_NO_CACHE"
CACHE_DIRNAME = "__pycache__"
# Cache key inputs. The engine fingerprint means ANY change to the transpiler
# automatically invalidates every cached translation — a hand-written version
# string is always forgotten at some point (it was: a stale cache kept serving
# translations from before a bug fix and failed 7 example tests).
_SRC_ROOT = Path(__file__).resolve().parents[2]


_FINGERPRINT = []


def _stamp(h, path) -> None:
    """Fold a file's identity (size and modification time) into the hash.

    Reading and hashing ~140 files on every launch cost more than the whole
    translation of a small program. A changed file changes its mtime and size.
    """
    try:
        info = path.stat()
        h.update(b"%d:%d" % (info.st_size, info.st_mtime_ns))
    except OSError:
        h.update(b"?")


def _engine_fingerprint() -> str:
    """Hash of every engine source file that affects translation (once per run)."""
    if not _FINGERPRINT:
        _FINGERPRINT.append(_compute_fingerprint())
    return _FINGERPRINT[0]


def _compute_fingerprint() -> str:
    h = hashlib.sha256()
    for rel in sorted(str(p.relative_to(_SRC_ROOT))
                      for p in (_SRC_ROOT / "core/runner").glob("*.py")):
        p = _SRC_ROOT / rel
        try:
            h.update(rel.encode("utf-8"))
            _stamp(h, p)
        except OSError:
            h.update(rel.encode("utf-8"))
    # المكتبات كمان بتاعلة على الترجمة: أي تعديل في أي ملف مكتبة لازم يلغي
    # الكاش، وإلا ترجمة قديمة (بأسماء اتشالت مثلاً) تفضل تُقدَّم لبرنامج
    # لم يتغيّر مصدره. حصل ده فعلاً مع cProfile.label في Python 3.15.
    lib_dir = _SRC_ROOT / "core" / "libraries"
    if lib_dir.is_dir():
        for p in sorted([*lib_dir.glob("*.py"), *lib_dir.glob("*.json")]):
            h.update(p.name.encode("utf-8"))
            _stamp(h, p)
    # Installed libraries (~/.apl/libraries or APL_LIBRARIES) change the
    # translation too: a program compiled before a library was installed must
    # not keep its un-substituted translation afterwards.
    try:
        from core.libraries.registry import library_home
        home = library_home()
        if home.is_dir():
            files = [*home.glob("*_funcs.py"), *home.glob("*/apl-library.json"),
                     *home.glob("*/*.py")]
            for p in sorted(set(files)):
                try:
                    h.update(str(p.relative_to(home)).encode("utf-8"))
                    _stamp(h, p)
                except OSError:
                    # File vanished between listing and hashing: skip it.
                    pass
    except Exception:
        # Hashing is best-effort: an unreadable tree still yields a key.
        pass
    return h.hexdigest()[:12]


_ENGINE_TAG = "apl-cache-v1"


def enabled() -> bool:
    # A frozen build (PyInstaller) has no engine sources to fingerprint, so a
    # cache written by an older binary could serve a stale translation. The
    # cache only makes sense when the engine is source on disk.
    if getattr(sys, "frozen", False):
        return False
    return os.environ.get(ENV_DISABLE, "") not in ("1", "true", "yes")


def _key(source: str) -> str:
    h = hashlib.sha256()
    h.update(_ENGINE_TAG.encode("ascii"))
    h.update(_engine_fingerprint().encode("ascii"))
    h.update(b"\x00")
    h.update(source.encode("utf-8"))
    return h.hexdigest()[:32]


def cache_dir(source_path: Path) -> Path:
    d = source_path.parent / CACHE_DIRNAME
    d.mkdir(parents=True, exist_ok=True)
    return d


def cache_path(source_path: Path, source: str) -> Path:
    return cache_dir(source_path) / (source_path.stem + "." + _key(source) + ".py")


def load_cached(source_path: Path, source: str) -> str | None:
    """Return the cached Python translation, or None on a miss."""
    if not enabled():
        return None
    try:
        p = cache_path(source_path, source)
        if p.is_file():
            return p.read_text(encoding="utf-8")
    except OSError:
        return None
    return None


def runtime_code(text: str):
    """The compiled runtime prologue, kept in the user's APL folder.

    Compiling its ~1000 lines cost ~7 ms on every start. The file name carries
    a hash of the text, so any change to the runtime makes a new entry.
    """
    if not enabled():
        return compile(text, "<apl-runtime>", "exec")
    import marshal  # the cache holds only files this program wrote itself, keyed to this Python build
    home = Path(os.environ.get("APL_HOME") or (Path.home() / ".apl")) / "cache"
    name = "runtime-%08x-%s.bin" % (sys.hexversion, hashlib.sha1(text.encode("utf-8"), usedforsecurity=False).hexdigest()[:16])
    path = home / name
    try:
        return marshal.loads(path.read_bytes())  # nosec B302
    except (OSError, EOFError, ValueError, TypeError):
        # مقصود: الخطأ هنا مش مؤثر، فبنكمّل من غير ما نوقف البرنامج.
        pass
    code = compile(text, "<apl-runtime>", "exec")
    try:
        home.mkdir(parents=True, exist_ok=True)
        for old in home.glob("runtime-*.bin"):
            old.unlink()
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(marshal.dumps(code))
        os.replace(tmp, path)
    except OSError:
        # مقصود: الخطأ هنا مش مؤثر، فبنكمّل من غير ما نوقف البرنامج.
        pass
    return code


def load_code(source_path: Path, source: str, filename: str):
    """The compiled code object saved next to the translation, or None.

    Skips parsing and compiling the translated program on a warm start. It is
    only trusted for the same Python build and the same file name.
    """
    if not enabled():
        return None
    import marshal  # the cache holds only files this program wrote itself, keyed to this Python build
    p = cache_path(source_path, source).with_suffix(".bin")
    try:
        version, name, code = marshal.loads(p.read_bytes())  # nosec B302
    except (OSError, EOFError, ValueError, TypeError):
        return None
    return code if version == sys.hexversion and name == filename else None


def store_code(source_path: Path, source: str, filename: str, code) -> None:
    """Save the compiled code object. Never raises."""
    if not enabled():
        return
    import marshal  # the cache holds only files this program wrote itself, keyed to this Python build
    try:
        p = cache_path(source_path, source).with_suffix(".bin")
        tmp = p.with_suffix(".bin.tmp")
        tmp.write_bytes(marshal.dumps((sys.hexversion, filename, code)))
        os.replace(tmp, p)
    except (OSError, ValueError):
        # مقصود: الخطأ هنا مش مؤثر، فبنكمّل من غير ما نوقف البرنامج.
        pass


def store(source_path: Path, source: str, python_code: str) -> None:
    """Save a successful translation. Never raises."""
    if not enabled():
        return
    try:
        p = cache_path(source_path, source)
        tmp = p.with_suffix(".py.tmp")
        tmp.write_text(python_code, encoding="utf-8")
        os.replace(tmp, p)
    except OSError:
        # A failed cache write only costs a recompile next time.
        pass


def project_root(start: Path | None = None) -> Path | None:
    """The nearest folder above `start` (default: here) holding a project file
    (apl.toml or apl-project.json)."""
    from core.project import find_root
    return find_root(start)


def default_roots() -> list:
    """Where cached translations are looked for: here, and the project root."""
    roots = [Path.cwd()]
    root = project_root()
    if root is not None and root not in roots:
        roots.append(root)
    return roots


def _cache_dirs(root: Path):
    root = Path(root)
    if root.name == CACHE_DIRNAME:
        yield root
    yield from root.rglob(CACHE_DIRNAME)


def clear(source_path: Path | None = None, roots=None) -> int:
    """Delete cached translations. Returns how many files were removed."""
    removed = 0
    if source_path is not None:
        d = source_path.parent / CACHE_DIRNAME
        found = []
        if d.is_dir():
            found = [*d.glob(source_path.stem + ".*.py"), *d.glob(source_path.stem + ".*.bin")]
        for f in found:
            try:
                f.unlink()
                removed += 1
            except OSError:
                # Already removed by another run.
                pass
        return removed

    seen = set()
    for d in (d for root in (roots or default_roots()) for d in _cache_dirs(root)):
        if d in seen or not d.is_dir():
            continue
        seen.add(d)
        for f in [*d.glob("*.py"), *d.glob("*.bin")]:
            # only our generated files, never a real .pyc
            if len(f.name.split(".")) >= 3 and f.name.endswith((".py", ".bin")):
                try:
                    f.unlink()
                    removed += 1
                except OSError:
                    # Already removed by another run.
                    pass
    return removed


def prune(source_path: Path, keep: int = 3) -> None:
    """Keep only the newest `keep` cache entries for a source file."""
    d = source_path.parent / CACHE_DIRNAME
    if not d.is_dir():
        return
    entries = sorted(
        d.glob(source_path.stem + ".*.py"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for old in entries[keep:]:
        for stale in (old, old.with_suffix(".bin")):
            try:
                stale.unlink()
            except OSError:
                # Already removed by another run.
                pass

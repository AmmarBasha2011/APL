"""A target install must not leave an older dist-info claiming files it lost.

pip installs into a target folder with --upgrade, so a new version lands next to
the old dist-info instead of replacing it. The leftover then says the wrong
version is installed. It goes only when its files are gone; a second install
whose files are still on disk is reported, not deleted.

Usage:  python tests/test_stale_dist_info.py
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from core.cli import _prune_stale_dist_infos  # noqa: E402

FAILURES = []


def check(label, condition, detail=""):
    if condition:
        print(f"  ok  {label}")
    else:
        FAILURES.append(label)
        print(f"  FAIL  {label} {detail}")


def write_meta(root, name, version, files):
    meta = root / f"{name}-{version}.dist-info"
    meta.mkdir()
    (meta / "METADATA").write_text(f"Name: {name}\nVersion: {version}\n", encoding="utf-8")
    (meta / "RECORD").write_text("\n".join(f"{path},," for path in files) + "\n", encoding="utf-8")
    return meta


def main():
    # A newer version overwrote the old one's files: the old metadata is a leftover.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "demo").mkdir()
        (root / "demo" / "__init__.py").write_text("", encoding="utf-8")
        old = write_meta(root, "demo", "1.0", ["demo/__init__.py", "demo/old_only.py"])
        new = write_meta(root, "demo", "2.0", ["demo/__init__.py"])
        removed = _prune_stale_dist_infos(root)
        check("the leftover dist-info is gone", not old.exists())
        check("the installed one stays", new.exists())
        check("it names what it removed", removed == ["demo-1.0.dist-info"], str(removed))

    # Both versions still have their files: a real second install, left alone.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "demo").mkdir()
        (root / "demo" / "__init__.py").write_text("", encoding="utf-8")
        (root / "demo" / "old.py").write_text("", encoding="utf-8")
        keep_old = write_meta(root, "demo", "1.0", ["demo/__init__.py", "demo/old.py"])
        keep_new = write_meta(root, "demo", "2.0", ["demo/__init__.py"])
        removed = _prune_stale_dist_infos(root)
        check("a second real install is left alone", keep_old.exists() and keep_new.exists())
        check("nothing reported as removed", removed == [], str(removed))

    # Names are matched the way pip matches them, and 1.10 is newer than 1.9.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name, version in (("other", "1.0"), ("Demo_Pkg", "1.9"), ("demo.pkg", "1.10")):
            write_meta(root, name, version, ["missing.py"])
        _prune_stale_dist_infos(root)
        check("1.10 beats 1.9", (root / "demo.pkg-1.10.dist-info").exists()
              and not (root / "Demo_Pkg-1.9.dist-info").exists())
        check("another distribution is untouched", (root / "other-1.0.dist-info").exists())

    # Nothing to do in an empty or missing folder.
    with tempfile.TemporaryDirectory() as tmp:
        check("an empty folder is fine", _prune_stale_dist_infos(Path(tmp)) == [])
    check("a missing folder is fine", _prune_stale_dist_infos(Path("/nonexistent/apl-site")) == [])

    print()
    if FAILURES:
        print(f"{len(FAILURES)} فشل: " + "، ".join(FAILURES))
        return 1
    print("كل الفحوص نجحت")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

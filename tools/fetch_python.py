#!/usr/bin/env python3
"""Download the standalone Python that ships inside APL.

    python tools/fetch_python.py <dest-folder> [version]

Used by the build workflow: the result is copied into the installers, so a
person who installs APL gets Python with it and library packages install into
APL's own folder without any system Python.
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import pyenv  # noqa: E402


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding='utf-8', errors='replace')
    dest = Path(sys.argv[1])
    version = sys.argv[2] if len(sys.argv) > 2 else pyenv.DEFAULT_PYTHON
    python = pyenv.bootstrap(dest, version)
    # Size only: the test suite and IDLE are not needed to run libraries.
    for pattern in ('lib/python*/test', 'lib/python*/idlelib', 'Lib/test', 'Lib/idlelib',
                    'lib/python*/ensurepip/_bundled'):
        for path in dest.glob(pattern):
            shutil.rmtree(path, ignore_errors=True)
    for path in list(dest.rglob('__pycache__')):
        shutil.rmtree(path, ignore_errors=True)
    print(f'Python for APL: {python}')


if __name__ == '__main__':
    main()

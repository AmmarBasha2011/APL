"""APL's own Python environment.

A library can need Python packages (pygments, numpy...). Those are installed
into a folder that belongs to APL (~/.apl/site-packages), by a Python that
belongs to APL, so a library never depends on whatever Python the machine has
and never touches it.

Which Python runs pip, in order:
  1. APL_PYTHON, when set (a test or a power user).
  2. The Python that ships with the installer, next to the program:
     <install folder>/python.
  3. The one APL downloaded earlier into ~/.apl/python.
  4. When APL runs from source (not the single-file program): the Python
     running it, if it is the default version and has pip.
  5. Otherwise APL downloads a standalone Python once into ~/.apl/python
     (python-build-standalone, checked against the release's SHA256SUMS).

The single-file program cannot run `python -m pip` on itself (it would just
start APL again), which is why step 2 to 5 exist.
"""
import os
import re
import sys
from pathlib import Path
from core.homedir import home as _user_home

#: The Python APL ships with. The single-file program is built with the same
#: version, so compiled packages installed here load inside it.
DEFAULT_PYTHON = '3.11'
RELEASES = 'https://api.github.com/repos/astral-sh/python-build-standalone/releases/latest'


def home() -> Path:
    return Path(os.environ.get('APL_HOME') or (_user_home() / '.apl'))


def site_dir() -> Path:
    return home() / 'site-packages'


def activate() -> None:
    """Put APL's package folder on sys.path (once)."""
    path = str(site_dir())
    if site_dir().is_dir() and path not in sys.path:
        sys.path.append(path)


def _frozen() -> bool:
    return bool(getattr(sys, 'frozen', False))


def install_dir() -> Path:
    """The folder the program was installed into."""
    if _frozen():
        return Path(os.path.realpath(sys.executable)).parent
    return Path(__file__).resolve().parents[1]


def _python_in(folder: Path):
    for candidate in (folder / 'python.exe', folder / 'bin' / 'python3', folder / 'bin' / 'python'):
        if candidate.is_file():
            return candidate
    return None


def _works(python) -> bool:
    import subprocess
    try:
        result = subprocess.run([str(python), '-m', 'pip', '--version'],
                                capture_output=True, text=True, timeout=60, env=clean_env())
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0


def find_python():
    """A Python that can run pip for APL, or None when one must be fetched."""
    override = os.environ.get('APL_PYTHON', '').strip()
    if override:
        return Path(override)
    for folder in (install_dir() / 'python', home() / 'python'):
        python = _python_in(folder)
        if python and _works(python):
            return python
    if (not _frozen() and '%d.%d' % sys.version_info[:2] == DEFAULT_PYTHON
            and _works(sys.executable)):
        return Path(sys.executable)
    return None


def _platform_triple() -> str:
    import platform
    machine = platform.machine().lower()
    arm = machine in ('arm64', 'aarch64')
    if sys.platform == 'win32':
        return 'aarch64-pc-windows-msvc' if arm else 'x86_64-pc-windows-msvc'
    if sys.platform == 'darwin':
        return 'aarch64-apple-darwin' if arm else 'x86_64-apple-darwin'
    return 'aarch64-unknown-linux-gnu' if arm else 'x86_64-unknown-linux-gnu'


def _get(url: str, binary=False):
    import urllib.request
    request = urllib.request.Request(url, headers={'User-Agent': 'apl'})
    token = os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN')
    if token and url.startswith('https://api.github.com/'):
        request.add_header('Authorization', f'Bearer {token}')
    with urllib.request.urlopen(request, timeout=120) as response:
        data = response.read()
    return data if binary else data.decode('utf-8')


def pick_asset(assets, version: str, triple: str):
    """The install_only archive for this Python version and platform."""
    pattern = re.compile(r'^cpython-(%s\.\d+)\+\d+-%s-install_only\.tar\.gz$'
                         % (re.escape(version), re.escape(triple)))
    best = None
    for asset in assets:
        match = pattern.match(asset['name'])
        if match:
            key = tuple(int(part) for part in match.group(1).split('.'))
            if best is None or key > best[0]:
                best = (key, asset)
    return best[1] if best else None


def bootstrap(dest=None, version=DEFAULT_PYTHON, say=print) -> Path:
    """Download a standalone Python into `dest` (default ~/.apl/python)."""
    dest = Path(dest) if dest else home() / 'python'
    import json
    release = json.loads(_get(RELEASES))
    assets = release.get('assets', [])
    asset = pick_asset(assets, version, _platform_triple())
    if asset is None:
        raise RuntimeError(f'مفيش Python {version} جاهز لجهازك ({_platform_triple()})')
    sums = next((a for a in assets if a['name'] == 'SHA256SUMS'), None)
    if sums is None:
        raise RuntimeError('مفيش ملف SHA256SUMS في الإصدار، مش هثبّت من غير تحقق')
    expected = None
    for line in _get(sums['browser_download_url']).splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].lstrip('*') == asset['name']:
            expected = parts[0].lower()
    if not expected:
        raise RuntimeError('مش لاقي المجموع الاختباري للملف، مش هثبّت من غير تحقق')
    say(f'  بنحمّل Python {version} الخاص بـ APL (مرة واحدة)...')
    data = _get(asset['browser_download_url'], binary=True)
    import hashlib
    if hashlib.sha256(data).hexdigest() != expected:
        raise RuntimeError('المجموع الاختباري لـ Python مش مطابق، اتلغى التثبيت')
    import shutil
    import tarfile
    import tempfile
    parent = dest.parent
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        archive = Path(tmp) / 'python.tar.gz'
        archive.write_bytes(data)
        with tarfile.open(archive) as tar:
            members = [m for m in tar.getmembers()
                       if not (m.name.startswith('/') or '..' in Path(m.name).parts)
                       and not ((m.issym() or m.islnk())
                                and (m.linkname.startswith('/') or '..' in Path(m.linkname).parts))]
            if hasattr(tarfile, 'data_filter'):
                tar.extractall(tmp, members=members, filter='data')
            else:
                tar.extractall(tmp, members=members)  # nosec B202
        extracted = Path(tmp) / 'python'
        if not extracted.is_dir():
            raise RuntimeError('شكل ملف Python مش متوقع')
        if dest.exists():
            shutil.rmtree(dest)
        shutil.move(str(extracted), str(dest))
    python = _python_in(dest)
    if python is None or not _works(python):
        raise RuntimeError('Python اتحمّل بس pip مش شغال فيه')
    return python


def clean_env():
    """Environment for APL's Python: no PYTHONPATH/PYTHONHOME from outside."""
    env = dict(os.environ)
    for key in ('PYTHONPATH', 'PYTHONHOME', 'PYTHONSTARTUP', 'PYTHONUSERBASE'):
        env.pop(key, None)
    return env


def pip_command(say=print):
    """The command that installs packages into APL's own folder."""
    python = find_python()
    if python is None:
        python = bootstrap(say=say)
    site_dir().mkdir(parents=True, exist_ok=True)
    return [str(python), '-m', 'pip', 'install', '--disable-pip-version-check',
            '--no-warn-script-location', '--upgrade', '--target', str(site_dir())]

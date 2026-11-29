"""Fast start: lazy imports, cached code objects, lazy stdlib names in programs.

Usage:  python tests/test_startup.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
work = Path(tempfile.mkdtemp(prefix="aplstart"))
env = dict(os.environ, APL_HOME=str(work / "home"))
failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + repr(detail)))
    failures += 0 if ok else 1


def run(*args):
    return subprocess.run([sys.executable, str(ROOT / "apl.py"), *args], capture_output=True, text=True,
                          encoding="utf-8", env=env, cwd=str(work))


prog = work / "p.apl"
prog.write_text("اطبع(1 + 1)\n", encoding="utf-8")
first, second = run(str(prog)), run(str(prog))
check("runs", first.stdout.strip() == "2" and second.stdout.strip() == "2", (first.stderr, second.stderr))
cache = work / "__pycache__"
check("warm start keeps translation and code object", any(cache.glob("p.*.py")) and any(cache.glob("p.*.bin")), list(cache.glob("*")))
check("runtime prologue is cached", any((work / "home" / "cache").glob("runtime-*.bin")))

# A corrupt code cache is ignored, not fatal.
for f in cache.glob("p.*.bin"):
    f.write_bytes(b"garbage")
third = run(str(prog))
check("corrupt code cache is rebuilt", third.stdout.strip() == "2", third.stderr)

# Editing the program changes the cache entry.
prog.write_text("اطبع(5)\n", encoding="utf-8")
check("edited program reruns", run(str(prog)).stdout.strip() == "5")

# Names that programs use without importing still work (loaded on first use).
lazy = work / "lazy.apl"
lazy.write_text("import decimal\nprint(decimal.Decimal('1.10') + 1)\nprint(string.ascii_lowercase[:3])\nprint(pprint.pformat([1]))\n", encoding="utf-8")
out = run(str(lazy))
check("stdlib names load on first use", out.stdout.split() == ["2.10", "abc", "[1]"], (out.stdout, out.stderr))

# Starting a program does not import the translator, the network stack or pprint.
probe = subprocess.run([sys.executable, "-c",
    "import sys; sys.argv=['apl', %r]; sys.path.insert(0, %r)\n"
    "from core.cli import main\n"
    "try: main()\n"
    "except SystemExit: pass\n"
    "print('MODS', sorted(m for m in ('core.runner.compiler','core.runner.patterns','urllib.request','difflib','tarfile','pprint','zoneinfo') if m in sys.modules))"
    % (str(prog), str(ROOT))], capture_output=True, text=True, encoding="utf-8", env=env, cwd=str(work))
loaded = probe.stdout.strip().splitlines()[-1] if probe.stdout.strip() else probe.stderr
check("a cached program loads only what it needs", loaded == "MODS []", loaded)
sys.exit(1 if failures else 0)

"""`عمار من-بايثون` converts Python to APL, and the converted program prints the same.

Usage:  python tests/test_frompython.py
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APL = ROOT / "apl.py"
sys.path.insert(0, str(ROOT))
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from core.frompython import convert  # noqa: E402

work = Path(tempfile.mkdtemp(prefix="apl-py2apl-"))
env = {"APL_HOME": str(work / "home"), "PATH": "/usr/bin:/bin", "PYTHONIOENCODING": "utf-8",
       "PYTHONUTF8": "1"}
FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:700]))
    if not condition:
        FAILURES.append(name)


# كل برنامج: بايثون، والناتج المتوقع إن APL تطبعه زي بايثون بالظبط.
PROGRAMS = {
    "arithmetic": '''
total = 2 + 3 * 4
print(total)
print((total - 2) / 5)
print(total % 7)
''',
    "strings": '''
name = "APL"
print("hello " + name)
print(len(name))
count = 3
print(f"{name} {count}")
''',
    "condition": '''
score = 75
if score >= 90:
    print("A")
elif score >= 60:
    print("B")
else:
    print("C")
if score > 10 and score < 100:
    print("in range")
''',
    "loops": '''
total = 0
for i in range(5):
    total += i
print(total)
count = 0
while count < 3:
    count += 1
print(count)
''',
    "functions": '''
def double(n):
    return n * 2

def greet(who):
    print("hi " + who)
    return len(who)

print(double(4))
print(greet("sara"))
''',
    "collections": '''
items = [3, 1, 2]
print(items[0])
prices = {"a": 10, "b": 20}
print(prices["b"])
print([n * 2 for n in items if n > 1])
print(len(prices))
''',
    "try": '''
try:
    print(1 / 0)
except Exception:
    print("caught")
''',
}


def run_python(path):
    result = subprocess.run([sys.executable, str(path)], capture_output=True, text=True,
                            encoding="utf-8", env=env, timeout=120)
    return result.stdout.strip(), result.returncode


def run_apl(path):
    result = subprocess.run([sys.executable, str(APL), str(path)], capture_output=True, text=True,
                            encoding="utf-8", env=env, timeout=120)
    out = result.stdout.replace("\u202b", "").replace("\u202c", "").replace("\u200f", "")
    return "\n".join(line.rstrip() for line in out.strip().splitlines()), result.returncode


for name, source in PROGRAMS.items():
    py = work / f"{name}.py"
    py.write_text(source.strip() + "\n", encoding="utf-8")
    converted = convert(source.strip() + "\n", str(py))
    check(f"{name}: converts with no warnings", converted.ok, converted.warnings)
    apl = work / f"{name}.apl"
    apl.write_text(converted.text, encoding="utf-8")
    expected, code = run_python(py)
    got, apl_code = run_apl(apl)
    check(f"{name}: same output as Python", got == expected, f"python={expected!r} apl={got!r}")
    check(f"{name}: same exit code", (code != 0) == (apl_code != 0), f"python={code} apl={apl_code}")

# Anything the converter cannot express becomes a TODO comment and a warning,
# never silently wrong code.
hard = '''
with open("x.txt") as handle:
    print(handle.read())
'''
result = convert(hard, "<test>")
check("an unsupported statement is reported", bool(result.warnings), result.warnings)
check("the unsupported line becomes a TODO comment", "# TODO" in result.text, result.text)

# Broken Python is refused with a clear message, not a traceback.
try:
    convert("def broken(:\n  pass\n", "<test>")
    check("broken python is refused", False, "no error raised")
except ValueError as error:
    check("broken python is refused", "بايثون" in str(error), error)

# The command itself: prints to stdout, and -o writes a file.
cli = subprocess.run([sys.executable, str(APL), "من-بايثون", str(work / "loops.py")],
                     capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)
check("the command prints APL", cli.returncode == 0 and "لكل" in cli.stdout, cli.stdout + cli.stderr)
out_file = work / "written.apl"
cli2 = subprocess.run([sys.executable, str(APL), "من-بايثون", str(work / "loops.py"), "-o", str(out_file)],
                      capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)
check("-o writes the file", cli2.returncode == 0 and out_file.is_file(), cli2.stdout + cli2.stderr)
check("the written file runs", run_apl(out_file)[1] == 0, out_file.read_text(encoding="utf-8"))

print()
if FAILURES:
    print(f"{len(FAILURES)} فشل: " + ", ".join(FAILURES))
    sys.exit(1)
print("كل فحوص تحويل بايثون نجحت")

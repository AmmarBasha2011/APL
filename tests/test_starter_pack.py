"""`عمار حزمة-بداية --مكتبة <اسم>`: تسطيب، برنامج شغال، اختبار، README.

Usage:  python tests/test_starter_pack.py
"""
import os, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"): _s.reconfigure(encoding="utf-8", errors="replace")
FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "\n" + str(detail)[:700]))
    if not ok:
        FAILS.append(name)


def clean(text):
    for mark in "\u202a\u202b\u202c\u202d\u202e":
        text = text.replace(mark, "")
    return text


base = Path(tempfile.mkdtemp(prefix="apl-starter-"))
home = base / "home"
env = {**os.environ, "APL_HOME": str(home), "HOME": str(home), "USERPROFILE": str(home),
       "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
for key in ("APL_LIBRARIES", "APL_STALE_FIXTURES", "APL_WORD_COUNTS"):
    env.pop(key, None)


def library(name, funcs, pattern):
    folder = base / ("apl-" + name)
    folder.mkdir(parents=True)
    (folder / "apl-library.json").write_text(
        '{"name":"%s","version":"1.0.0","title":"مكتبة %s","entry":"%s_funcs.py",'
        '"license":"MIT","requires":[]}' % (name, name, name), encoding="utf-8")
    (folder / ("%s_funcs.py" % name)).write_text(
        "import re\n%s_FUNCS = %r\n%s_PATTERN = %r\n"
        'IMPORT_MODULES = ["platform", "math"]\n'
        'IMPORT_CHECK = r"(?<![\\w.])(?:platform|math)\\."\n'
        'IMPORT_STATEMENT = "import platform, math"\n'
        % (name.upper(), funcs, name.upper(), pattern), encoding="utf-8")
    return folder


demo = library("demo", {"إصدار_بايثون": "platform.python_version"}, r"(?<![\w.])(إصدار_بايثون)\s*\(")
rooty = library("rooty", {"جذر_رقم": "math.sqrt"}, r"(?<![\w.])(جذر_رقم)\s*\(")


def run(*args, cwd=None):
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), *args],
                          capture_output=True, text=True, encoding="utf-8", env=env,
                          cwd=str(cwd) if cwd else None, timeout=150)
    return done.returncode, clean(done.stdout + done.stderr)


pack = base / "pack"
code, text = run("حزمة-بداية", "--مكتبة", str(demo), str(pack))
check("the pack is created", code == 0, (code, text))
check("it installed the library first", "بنسطّب المكتبة" in text and "تم تثبيت" in text, text)
check("the program file exists", (pack / "demo.apl").is_file(), sorted(p.name for p in pack.iterdir()))
check("the test file exists", (pack / "test_demo.py").is_file(), sorted(p.name for p in pack.iterdir()))
check("the README exists", (pack / "README.md").is_file(), sorted(p.name for p in pack.iterdir()))
program = (pack / "demo.apl").read_text(encoding="utf-8") if (pack / "demo.apl").is_file() else ""
check("the program has a real call from the library", "اطبع(إصدار_بايثون())" in program, program)
check("the program names the python target it calls", "platform.python_version" in program, program)
readme = (pack / "README.md").read_text(encoding="utf-8") if (pack / "README.md").is_file() else ""
check("the README says how to run and test it",
      "عمار شغل demo.apl" in readme and "python test_demo.py" in readme, readme)

code, text = run("شغل", str(pack / "demo.apl"))
check("the generated program really runs", code == 0 and "3." in text, (code, text))

gen_env = dict(env, PATH=str(ROOT) + os.pathsep + env.get("PATH", ""))
done = subprocess.run([sys.executable, "test_demo.py"], capture_output=True, text=True,
                      encoding="utf-8", env=gen_env, cwd=str(pack), timeout=150)
check("the generated test passes", done.returncode == 0,
      (done.returncode, clean((done.stdout or "") + (done.stderr or ""))))

# مكتبة كل دوالها محتاجة وسايط: يقول كده وميكتبش برنامج مش شغال.
bad = base / "badpack"
code, text = run("حزمة-بداية", "--مكتبة", str(rooty), str(bad))
check("a library with no standalone call is refused clearly",
      code == 1 and "مفيش كلمة" in text, (code, text))
check("and no program is written", not (bad / "rooty.apl").exists(),
      sorted(p.name for p in bad.iterdir()) if bad.is_dir() else "no folder")

# السلوك القديم زي ما هو.
plain = base / "plain"
code, text = run("حزمة-بداية", str(plain))
check("the lesson pack still works", code == 0 and (plain / "01.apl").is_file(), (code, text))

if FAILS:
    print("\nFAILED: " + ", ".join(FAILS))
    raise SystemExit(1)
print("\nALL PASS")

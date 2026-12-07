"""`عمار مكتبة جرّب`: نداء حقيقي واحد من المكتبة في مجلد مؤقت.

Usage:  python tests/test_library_try.py
"""
import os, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"): _s.reconfigure(encoding="utf-8", errors="replace")
from core import library_try  # noqa: E402
FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "\n" + str(detail)[:700]))
    if not ok:
        FAILS.append(name)


def clean(text):
    for mark in "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f":
        text = text.replace(mark, "")
    return text


base = Path(tempfile.mkdtemp(prefix="apl-try-test-"))
home = base / "home"
env = {**os.environ, "APL_HOME": str(home), "HOME": str(home), "USERPROFILE": str(home),
       "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
for key in ("APL_LIBRARIES", "APL_STALE_FIXTURES"):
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
    subprocess.run([sys.executable, str(ROOT / "apl.py"), "مكتبة", "تحميل", str(folder)],
                   capture_output=True, text=True, encoding="utf-8", env=env, timeout=100)


library("demo", {"إصدار_بايثون": "platform.python_version", "جذر": "math.sqrt"},
        r"(?<![\w.])(إصدار_بايثون|جذر)\s*\(")
library("rooty", {"جذر_رقم": "math.sqrt"}, r"(?<![\w.])(جذر_رقم)\s*\(")

os.environ.update({"APL_HOME": str(home), "HOME": str(home), "USERPROFILE": str(home)})
from core.libraries import registry  # noqa: E402
registry.refresh()
entry = next(e for e in registry.ENTRIES if e.get("name") == "demo")
found = library_try.candidates(entry)
check("a no-argument word is a candidate", [c["word"] for c in found] == ["إصدار_بايثون"], found)
check("a word that needs an argument is skipped", all(c["word"] != "جذر" for c in found), found)
check("the program it builds is a real call",
      library_try.program(found[0]) == "اطبع(إصدار_بايثون())\n", library_try.program(found[0]))


def run(*args):
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "مكتبة", *args],
                          capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)
    return done.returncode, clean(done.stdout + done.stderr)


before = sorted(p.name for p in (home / ".apl" / "libraries").iterdir())
code, text = run("جرّب", "demo")
check("the try runs and succeeds", code == 0, (code, text))
check("it says what it ran", "البرنامج اللي اتشغّل" in text and "إصدار_بايثون" in text, text)
check("it shows the real output", "3." in text, text)
check("it says nothing changed on the machine", "مفيش حاجة اتغيرت" in text, text)
after = sorted(p.name for p in (home / ".apl" / "libraries").iterdir())
check("the library folder is untouched", before == after, (before, after))

code, text = run("جرّب", "rooty")
check("a library with only argument-taking words says so",
      code == 1 and "مفيش كلمة" in text, (code, text))

code, text = run("جرّب", "nosuchlib")
check("an uninstalled library says how to install it",
      code == 1 and "مش مسطبة" in text, (code, text))

code, text = run("جرّب")
check("no name is a usage error", code == 2 and "اكتب اسم مكتبة" in text, (code, text))

if FAILS:
    print("\nFAILED: " + ", ".join(FAILS))
    raise SystemExit(1)
print("\nALL PASS")

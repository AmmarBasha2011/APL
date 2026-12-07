"""تسطيب مكتبة فيها كلمة هي نفسها كلمة من اللغة: التنبيه لازم يظهر بعد التسطيب.

Usage:  python tests/test_install_collisions.py
"""
import json, os, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"): _s.reconfigure(encoding="utf-8", errors="replace")
FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "\n" + str(detail)[:600]))
    if not ok:
        FAILS.append(name)


def clean(text):
    for mark in "\u202a\u202b\u202c\u202d\u202e":
        text = text.replace(mark, "")
    return text


def make(base, name, body):
    folder = base / ("apl-" + name)
    folder.mkdir()
    (folder / "apl-library.json").write_text(json.dumps({
        "name": name, "version": "1.0.0", "title": "مكتبة اختبار",
        "entry": name + "_funcs.py", "license": "MIT"}, ensure_ascii=False), encoding="utf-8")
    (folder / (name + "_funcs.py")).write_text(body, encoding="utf-8")
    return folder


def install(folder, env):
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "مكتبة", "تحميل", str(folder)],
                          capture_output=True, text=True, encoding="utf-8", env=env, timeout=100)
    return clean(done.stdout + done.stderr)


base = Path(tempfile.mkdtemp(prefix="apl-collide-"))
home = base / "home"
env = {**os.environ, "APL_HOME": str(home), "HOME": str(home), "USERPROFILE": str(home),
       "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
# «ادخل» كلمة في اللغة (input)، و«بوست» كلمة عادية في المكتبة.
out = install(make(base, "deadword", 'DEADWORD_FUNCS = {"ادخل": "requests.post", "بوست": "requests.post"}\n'), env)
check("the library installs", "تم تثبيت مكتبة deadword" in out, out)
check("the dead word is named after install", "ادخل" in out, out)
check("it says why: the language wins", "اللغة بتكسب" in out, out)
check("a word that is not in the language is not called dead", "بوست مش هتشتغل" not in out, out)
out = install(make(base, "cleanword", 'CLEANWORD_FUNCS = {"بوست_نضيف": "x.y"}\n'), env)
check("a clean library installs with no warning", "تم تثبيت مكتبة cleanword" in out and "مش هتشتغل" not in out, out)

from core import library_collisions as lc  # noqa: E402
dead, warn = lc.collisions('A_FUNCS = {"ادخل": "x"}\nA_METHODS = {"أضف": "y"}\n')
check("bare clash is dead, dot clash is only a note", dead == ["ادخل"] and "أضف" in warn, (dead, warn))
check("a file that does not parse gives nothing", lc.collisions("def (") == ([], []))

print()
if FAILS:
    print(f"{len(FAILS)} فشل")
    sys.exit(1)
print("كل فحوص تعارض الكلمات نجحت")

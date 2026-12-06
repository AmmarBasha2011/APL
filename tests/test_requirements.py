"""`عمار متطلبات <ملف.apl>`: المكتبات اللي البرنامج محتاجها وأوامر تسطيبها.

Usage:  python tests/test_requirements.py
"""
import json, os, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"): _s.reconfigure(encoding="utf-8", errors="replace")
from core import requirements  # noqa: E402
FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "\n" + str(detail)[:700]))
    if not ok:
        FAILS.append(name)


def clean(text):
    for mark in "\u202a\u202b\u202c\u202d\u202e":
        text = text.replace(mark, "")
    return text


mapped = json.loads((ROOT / "data" / "library_words.json").read_text(encoding="utf-8"))
library = "celery" if "celery" in mapped.values() else next(iter(mapped.values()))
word = next(w for w, lib in mapped.items() if lib == library)

base = Path(tempfile.mkdtemp(prefix="apl-req-"))
home = base / "home"
env = {**os.environ, "APL_HOME": str(home), "HOME": str(home), "USERPROFILE": str(home),
       "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
program = base / "p.apl"
program.write_text(
    f'استورد {library}\n'
    f'# تعليق فيه {word} مش استخدام\n'
    f'اطبع("نص فيه {word} برضه")\n'
    f'اطبع({word})\n', encoding="utf-8")
done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "متطلبات", str(program)],
                      capture_output=True, text=True, encoding="utf-8", env=env, timeout=100)
text = clean(done.stdout + done.stderr)
check("it names the library the program needs", library in text, text)
check("it says the library is not installed here", "مش مسطبة" in text, text)
check("it prints the install command", f"عمار مكتبة تحميل {library}" in text, text)
check("it counts the word once, from code only", text.count(word) <= 2, text)
check("a comment and a string are not requirements", requirements.libraries(
    '# ' + word + '\nاطبع("' + word + '")') == {}, requirements.libraries('# ' + word))
check("an import line is read", requirements.imports('استورد requests\n') == ["requests"],
      requirements.imports('استورد requests\n'))
check("a program with no library words says so", requirements.libraries('اطبع(1)\n') == {})

clean_program = base / "clean.apl"
clean_program.write_text('اطبع("أهلا")\n', encoding="utf-8")
done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "متطلبات", str(clean_program)],
                      capture_output=True, text=True, encoding="utf-8", env=env, timeout=100)
text = clean(done.stdout + done.stderr)
check("a language-only program says no libraries are needed", "مفيش مكتبات مطلوبة" in text, text)
check("a missing file exits 2", requirements.report(base / "nope.apl", out=lambda *_: None) == 2)

print()
if FAILS:
    print(f"{len(FAILS)} فشل")
    sys.exit(1)
print("كل فحوص المتطلبات نجحت")

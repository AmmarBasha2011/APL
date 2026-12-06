"""كلمة مكتبة مكتوبة غلط: الرسالة تقول أقرب كلمة حقيقية ومكتبتها وأمر تسطيبها.

Usage:  python tests/test_word_suggest.py
"""
import json, os, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"): _s.reconfigure(encoding="utf-8", errors="replace")
from core import library_words as lw  # noqa: E402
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
# كلمة حقيقية بحمزة، والغلطة الشائعة إنها تتكتب من غير حمزة.
real = next((w for w in mapped if w.startswith("أ") and len(w) > 3), None)
check("the shipped map has a word starting with أ", real is not None, list(mapped)[:3])
typo = "ا" + real[1:]

check("a misspelled word suggests the real one", real in lw.suggest(typo), (typo, lw.suggest(typo)))
check("suggestions are capped at three", len(lw.suggest(typo)) <= 3, lw.suggest(typo))
check("nonsense suggests nothing", lw.suggest("ززززززز") == [], lw.suggest("ززززززز"))
check("a one-letter word suggests nothing", lw.suggest("ا") == [])

home = Path(tempfile.mkdtemp(prefix="apl-suggest-")) / "home"
env = {**os.environ, "APL_HOME": str(home), "HOME": str(home), "USERPROFILE": str(home),
       "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
program = Path(tempfile.mkdtemp(prefix="apl-suggest-prog-")) / "p.apl"
program.write_text("اطبع(" + typo + ")\n", encoding="utf-8")
done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "شغل", str(program)],
                      capture_output=True, text=True, encoding="utf-8", env=env, timeout=100)
text = clean(done.stdout + done.stderr)
check("a program with the typo fails", done.returncode != 0, text)
check("the error suggests the real word", "هل تقصد" in text and real in text, text)
check("the error names the library and the install command",
      f"عمار مكتبة تحميل {mapped[real]}" in text, text)

# كلمة موجودة فعلًا في المكتبة لكن مش مسطبة: الرسالة القديمة تفضل زي ما هي.
exact = lw.hint(real)
check("a real word that is not installed keeps the old install hint",
      f'عمار مكتبة تحميل {mapped[real]}' in exact and "هل تقصد" not in exact, exact)

print()
if FAILS:
    print(f"{len(FAILS)} فشل")
    sys.exit(1)
print("كل فحوص اقتراح الكلمات نجحت")

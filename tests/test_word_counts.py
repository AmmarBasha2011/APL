"""عدّ الكلمات: محلي على الجهاز، وكل سطر بيقول إنه محلي.

Usage:  python tests/test_word_counts.py
"""
import json, os, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"): _s.reconfigure(encoding="utf-8", errors="replace")
from core import word_counts  # noqa: E402
FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "\n" + str(detail)[:700]))
    if not ok:
        FAILS.append(name)


def clean(text):
    for mark in "\u202a\u202b\u202c\u202d\u202e":
        text = text.replace(mark, "")
    return text


base = Path(tempfile.mkdtemp(prefix="apl-counts-"))
home = base / "home"
env = {**os.environ, "APL_HOME": str(home), "HOME": str(home), "USERPROFILE": str(home),
       "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
for key in ("APL_LIBRARIES", "APL_WORD_COUNTS"):
    env.pop(key, None)
os.environ.update({"APL_HOME": str(home), "HOME": str(home), "USERPROFILE": str(home)})
os.environ.pop("APL_WORD_COUNTS", None)

# --- الوحدة نفسها
check("the counter starts at zero", word_counts.count("جدول") == 0)
check("bump returns the new count", word_counts.bump("جدول") == 1)
check("bump counts again", word_counts.bump("جدول") == 2)
check("another word is counted on its own", word_counts.bump("اقرأ_ملف") == 1)
check("count reads it back", word_counts.count("جدول") == 2)
check("the file lives under APL_HOME", str(home) in str(word_counts.path()), word_counts.path())
check("top sorts by count", word_counts.top()[0] == ("جدول", 2), word_counts.top())
check("the line says the count is local", "مش بيطلع" in word_counts.line("جدول"), word_counts.line("جدول"))
check("Arabic plurals read right",
      word_counts.times_ar(1) == "مرة واحدة" and word_counts.times_ar(2) == "مرتين"
      and word_counts.times_ar(5) == "5 مرات" and word_counts.times_ar(11) == "11 مرة",
      [word_counts.times_ar(n) for n in (1, 2, 5, 11)])

# ملف تالف مايوقفش الأمر
word_counts.path().write_text("{مش JSON", encoding="utf-8")
check("a broken counter file is ignored", word_counts.load() == {}, word_counts.load())
check("and counting starts again", word_counts.bump("جدول") == 1)

# --- من سطر الأوامر: مكتبة تجريبية وكلمة منها
lib = base / "apl-demo"
lib.mkdir(parents=True)
(lib / "apl-library.json").write_text(
    '{"name":"demo","version":"1.0.0","title":"مكتبة تجربة","entry":"demo_funcs.py",'
    '"license":"MIT","requires":[]}', encoding="utf-8")
(lib / "demo_funcs.py").write_text(
    'import re\nDEMO_FUNCS = {"إصدار_بايثون": "platform.python_version"}\n'
    'DEMO_PATTERN = %r\n'
    'IMPORT_MODULES = ["platform"]\nIMPORT_CHECK = r"(?<![\\w.])(?:platform)\\."\n'
    'IMPORT_STATEMENT = "import platform"\n' % r"(?<![\w.])(إصدار_بايثون)\s*\(", encoding="utf-8")
subprocess.run([sys.executable, str(ROOT / "apl.py"), "مكتبة", "تحميل", str(lib)],
               capture_output=True, text=True, encoding="utf-8", env=env, timeout=100)
word_counts.path().unlink(missing_ok=True)


def run(*args):
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), *args],
                          capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)
    return done.returncode, clean(done.stdout + done.stderr)


code, text = run("كلمة", "إصدار_بايثون")
check("the first lookup says it is the first time", "أول مرة" in text, text)
check("and says the count is local", "مش بيطلع" in text, text)
code, text = run("كلمة", "إصدار_بايثون")
check("the second lookup shows the count", "مرتين" in text, text)
check("the count is stored on this machine", json.loads(word_counts.path().read_text(encoding="utf-8"))
      == {"إصدار_بايثون": 2}, word_counts.path().read_text(encoding="utf-8"))

code, text = run("كلمة", "--الأكثر")
check("--الأكثر lists the word with its count", code == 0 and "إصدار_بايثون" in text, (code, text))
check("the list says the count is local", "مش بيطلع" in text, text)

empty_home = base / "empty"
env_empty = dict(env, APL_HOME=str(empty_home), HOME=str(empty_home), USERPROFILE=str(empty_home))
done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "كلمة", "--الأكثر"],
                      capture_output=True, text=True, encoding="utf-8", env=env_empty, timeout=100)
text = clean(done.stdout + done.stderr)
check("an empty counter says so", "مفيش عدّ لسه" in text, text)

if FAILS:
    print("\nFAILED: " + ", ".join(FAILS))
    raise SystemExit(1)
print("\nALL PASS")

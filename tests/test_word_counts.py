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
for key in ("APL_LIBRARIES", "APL_WORD_COUNTS", "APL_ERROR_COUNTS"):
    env.pop(key, None)
os.environ.update({"APL_HOME": str(home), "HOME": str(home), "USERPROFILE": str(home)})
os.environ.pop("APL_WORD_COUNTS", None)
os.environ.pop("APL_ERROR_COUNTS", None)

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

# --- عدّ الأخطاء (feature 8): نفس الفكرة، ملف تاني على الجهاز ---
from core import error_counts  # noqa: E402

errors_home = base / "errhome"
env_errors = dict(env, APL_HOME=str(errors_home), HOME=str(errors_home), USERPROFILE=str(errors_home))
env_errors.pop("APL_ERROR_COUNTS", None)
os.environ["APL_HOME"] = str(errors_home)
os.environ["HOME"] = str(errors_home)
os.environ.pop("APL_ERROR_COUNTS", None)

check("the error counter starts empty", error_counts.load() == {}, error_counts.load())
check("bump counts a code", error_counts.bump("APL-E001") == 1)
check("bump counts it again", error_counts.bump("apl-e001") == 2)
check("another code is counted on its own", error_counts.bump("APL-E002") == 1)
check("the error file lives under APL_HOME", str(errors_home) in str(error_counts.path()),
      error_counts.path())
check("error top sorts by count", error_counts.top()[0] == ("APL-E001", 2), error_counts.top())
check("the error counter names the code", "القسمة على صفر" in error_counts.name_of("APL-E001"),
      error_counts.name_of("APL-E001"))
error_counts.path().write_text("{مش JSON", encoding="utf-8")
check("a broken error counter file is ignored", error_counts.load() == {}, error_counts.load())
error_counts.path().unlink(missing_ok=True)

# خمس تشغيلات فيها أخطاء: تلاتة فهرس، اتنين قسمة على صفر
crash_index = base / "index.apl"
crash_index.write_text("المتغير ل = [1]\nاطبع(ل[4])\n", encoding="utf-8")
crash_zero = base / "zero.apl"
crash_zero.write_text("المتغير س = 0\nاطبع(10 / س)\n", encoding="utf-8")
for program, times in ((crash_index, 3), (crash_zero, 2)):
    for _ in range(times):
        subprocess.run([sys.executable, str(ROOT / "apl.py"), str(program)],
                       capture_output=True, text=True, encoding="utf-8", env=env_errors, timeout=100)
stored = json.loads(error_counts.path().read_text(encoding="utf-8"))
check("five crashed runs are counted by code", stored == {"APL-E001": 2, "APL-E002": 3}, stored)

def run_errors(*args):
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), *args],
                          capture_output=True, text=True, encoding="utf-8", env=env_errors, timeout=120)
    return done.returncode, clean(done.stdout + done.stderr)


code, text = run_errors("شرح-خطأ", "--الأكثر")
first = text.splitlines()[1] if len(text.splitlines()) > 1 else ""
check("شرح-خطأ --الأكثر ranks the errors by count",
      code == 0 and "APL-E002" in first and "3" in first, (code, text))
check("the error list is ordered, the rarer one comes second",
      "APL-E001" in text and text.index("APL-E002") < text.index("APL-E001"), text)
check("the error list says the count is local", "مش بيطلع" in text, text)
check("the error list says how to read the code", "شرح-خطأ APL-E002" in text, text)

empty_errors = dict(env_errors, APL_HOME=str(base / "noerrs"), HOME=str(base / "noerrs"),
                    USERPROFILE=str(base / "noerrs"))
done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "شرح-خطأ", "--الأكثر"],
                      capture_output=True, text=True, encoding="utf-8", env=empty_errors, timeout=100)
text = clean(done.stdout + done.stderr)
check("an empty error counter says so", "مفيش أخطاء" in text, text)

if FAILS:
    print("\nFAILED: " + ", ".join(FAILS))
    raise SystemExit(1)
print("\nALL PASS")

"""`عمار كلمة <كلمة>`: شرح كلمة واحدة من مكتبة مسطبة.

Usage:  python tests/test_word_help.py
"""
import json, os, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"): _s.reconfigure(encoding="utf-8", errors="replace")
from core import wordhelp  # noqa: E402
FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "\n" + str(detail)[:700]))
    if not ok:
        FAILS.append(name)


def clean(text):
    for mark in "\u202a\u202b\u202c\u202d\u202e":
        text = text.replace(mark, "")
    return text


def run(env, *args):
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), *args], capture_output=True,
                          text=True, encoding="utf-8", env=env, timeout=100)
    return clean(done.stdout + done.stderr), done.returncode


base = Path(tempfile.mkdtemp(prefix="apl-wordhelp-"))
home = base / "home"
env = {**os.environ, "APL_HOME": str(home), "HOME": str(home), "USERPROFILE": str(home),
       "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}

# كلمة من الخريطة المنشورة، ومكتبتها هنا fixture بنفس الاسم عشان الاختبار مايحتاجش نت.
mapped = json.loads((ROOT / "data" / "library_words.json").read_text(encoding="utf-8"))
word = next((w for w, lib in mapped.items() if lib == "logging"), None)
check("the shipped word map has a logging word", word is not None, list(mapped.items())[:3])

lib = base / "apl-logging"
lib.mkdir()
(lib / "apl-library.json").write_text(json.dumps({
    "name": "logging", "version": "1.0.0", "title": "مكتبة اختبار", "entry": "logging_funcs.py",
    "license": "MIT"}, ensure_ascii=False), encoding="utf-8")
(lib / "logging_funcs.py").write_text(
    "LOGGING_FUNCS = {%r: 'logging.getLogger', 'بوست_نظيف': 'x.y'}\n" % word, encoding="utf-8")
out, _code = run(env, "مكتبة", "تحميل", str(lib))
check("the fixture library installs", "تم تثبيت مكتبة logging" in out, out)

out, code = run(env, "كلمة", word)
check("it names the library", "من مكتبة logging" in out, out)
check("it shows the Python target", "logging.getLogger" in out, out)
check("it shows the signature", "التوقيع" in out and "getLogger" in out, out)
check("it gives a ready example call", "مثال: " + word + "(" in out, out)
check("a found word exits 0", code == 0, code)

out, code = run(env, "كلمة", "زززززز")
check("an unknown word says so and exits 1", "مش كلمة معروفة" in out and code == 1, (out, code))

out, code = run(env, "كلمة")
check("no word prints the usage", "الاستخدام" in out and code == 2, (out, code))

check("a dotted target resolves to its table", wordhelp.find("x", {"A_FUNCS": {"x": "y.z"}}) == ("A_FUNCS", "y.z"))
check("a word that is not there gives nothing", wordhelp.find("nope", {"A_FUNCS": {"x": "y"}}) == (None, None))
check("an example keeps only required parameters",
      wordhelp.example("ن", "(a, b=2, *args, c)") == "ن(قيمة، c=None)", wordhelp.example("ن", "(a, b=2, *args, c)"))
check("no signature still gives a call", wordhelp.example("ن", None) == "ن()")

print()
if FAILS:
    print(f"{len(FAILS)} فشل")
    sys.exit(1)
print("كل فحوص شرح الكلمة نجحت")

"""`عمار مكتبة تحقق`: المكتبة اللي عندك قديمة ولا لأ، وأمر التحديث.

Usage:  python tests/test_library_stale.py
"""
import json, os, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"): _s.reconfigure(encoding="utf-8", errors="replace")
from core import library_stale  # noqa: E402
FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "\n" + str(detail)[:700]))
    if not ok:
        FAILS.append(name)


def clean(text):
    for mark in "\u202a\u202b\u202c\u202d\u202e":
        text = text.replace(mark, "")
    return text


# --- الإصدارات: مقارنة أرقام، مش نص
check("1.0.0 == 1.0.0", library_stale.compare("1.0.0", "1.0.0") == "same")
check("1.0.0 < 1.0.1 is stale", library_stale.compare("1.0.0", "1.0.1") == "stale")
check("0.9.0 < 1.0.0 is stale (numbers, not text)", library_stale.compare("0.9.0", "1.0.0") == "stale")
check("1.2.0 > 1.0.0 is newer", library_stale.compare("1.2.0", "1.0.0") == "newer")
check("v1.2.3 reads as 1.2.3", library_stale.version_key("v1.2.3") == (1, 2, 3))
check("an unreadable version is unknown", library_stale.compare("", "1.0.0") == "unknown")

base = Path(tempfile.mkdtemp(prefix="apl-stale-"))
home = base / "home"
env = {**os.environ, "APL_HOME": str(home), "HOME": str(home), "USERPROFILE": str(home),
       "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
for key in ("APL_STALE_FIXTURES", "APL_LIBRARIES"):
    env.pop(key, None)
lib = base / "apl-tabulate"
lib.mkdir()
(lib / "apl-library.json").write_text(
    '{"name":"tabulate","version":"0.9.0","title":"مكتبة tabulate","entry":'
    '"tabulate_funcs.py","license":"MIT","requires":[]}', encoding="utf-8")
(lib / "tabulate_funcs.py").write_text('TABULATE_FUNCS = {"جدول": "tabulate.tabulate"}\n', encoding="utf-8")

url = library_stale.published_url("tabulate")
check("the published url is the library repo", url.endswith("apl-tabulate/main/apl-library.json"), url)
fixtures = base / "fixtures.json"
fixtures.write_text(json.dumps({url: {"name": "tabulate", "version": "1.0.0"}}), encoding="utf-8")
run_env = dict(env, APL_STALE_FIXTURES=str(fixtures))


def run(*args, env_override=None):
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "مكتبة", *args],
                          capture_output=True, text=True, encoding="utf-8",
                          env=env_override or run_env, timeout=100)
    return done.returncode, clean(done.stdout + done.stderr)


# --- مفيش مكتبات مثبتة
code, text = run("تحقق", env_override=env)
check("no libraries installed says so", "مفيش مكتبات مثبتة" in text and code == 0, (code, text))

subprocess.run([sys.executable, str(ROOT / "apl.py"), "مكتبة", "تحميل", str(lib)],
               capture_output=True, text=True, encoding="utf-8", env=env, timeout=100)

# --- قديمة
code, text = run("تحقق", "tabulate")
check("it names the installed version", "0.9.0" in text, text)
check("it names the published version", "1.0.0" in text, text)
check("it says the library is stale", "قديمة" in text, text)
check("it prints the update command", "عمار مكتبة تحميل tabulate --تحديث" in text, text)
check("stale exits 1", code == 1, (code, text))

# --- نفس الإصدار
fixtures.write_text(json.dumps({url: {"version": "0.9.0"}}), encoding="utf-8")
code, text = run("تحقق", "tabulate")
check("same version says it is the newest", "أحدث نسخة منشورة" in text, text)
check("same version exits 0", code == 0, (code, text))

# --- نسخة محلية أحدث
fixtures.write_text(json.dumps({url: {"version": "0.1.0"}}), encoding="utf-8")
code, text = run("تحقق", "tabulate")
check("a newer local copy is not called stale", "نسختك أحدث" in text and "قديمة" not in text, text)
check("a newer local copy exits 0", code == 0, (code, text))

# --- مفيش نسخة منشورة
fixtures.write_text(json.dumps({}), encoding="utf-8")
code, text = run("تحقق", "tabulate")
check("a library with no published copy says so", "مفيش نسخة منشورة" in text, text)

# --- فشل الشبكة/ملف الإجابات
bad = dict(run_env, APL_STALE_FIXTURES=str(base / "nope.json"))
code, text = run("تحقق", "tabulate", env_override=bad)
check("a failed check is reported, not raised", "تعذر الفحص" in text and code == 0, (code, text))

# --- --json
fixtures.write_text(json.dumps({url: {"version": "1.0.0"}}), encoding="utf-8")
code, text = run("تحقق", "tabulate", "--json")
rows = json.loads(text[text.index("["):]) if "[" in text else []
check("--json gives a verdict per library",
      bool(rows) and rows[0].get("verdict") == "stale" and rows[0].get("published") == "1.0.0", text)

# --- مكتبة مش مسطبة
code, text = run("تحقق", "celery")
check("an uninstalled library says it is not installed", "مش مسطبة" in text, text)

if FAILS:
    print("\nFAILED: " + ", ".join(FAILS))
    raise SystemExit(1)
print("\nALL PASS")

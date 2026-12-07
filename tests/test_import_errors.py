"""مكتبة مش عارفة تستورد حزمة: السبب ونسخة بايثون المطلوبة واللي شغال.

Usage:  python tests/test_import_errors.py
"""
import os, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"): _s.reconfigure(encoding="utf-8", errors="replace")
from core import importerrors  # noqa: E402
FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "\n" + str(detail)[:700]))
    if not ok:
        FAILS.append(name)


def clean(text):
    for mark in "\u202a\u202b\u202c\u202d\u202e":
        text = text.replace(mark, "")
    return text


base = Path(tempfile.mkdtemp(prefix="apl-importerr-"))
home = base / "home"
env = {**os.environ, "APL_HOME": str(home), "HOME": str(home), "USERPROFILE": str(home),
       "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
lib = base / "apl-brokendep"
lib.mkdir()
(lib / "apl-library.json").write_text(
    '{"name":"brokendep","version":"1.0.0","title":"مكتبة اختبار","entry":'
    '"brokendep_funcs.py","license":"MIT","python":">=3.12","requires":[]}', encoding="utf-8")
(lib / "brokendep_funcs.py").write_text(
    'import nosuchmodule_xyz\nBROKENDEP_FUNCS = {"بوست_نظيف": "x.y"}\n', encoding="utf-8")
subprocess.run([sys.executable, str(ROOT / "apl.py"), "مكتبة", "تحميل", str(lib)],
               capture_output=True, text=True, encoding="utf-8", env=env, timeout=100)

program = base / "p.apl"
program.write_text("استورد brokendep\nاطبع(1)\n", encoding="utf-8")
done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "شغل", str(program)],
                      capture_output=True, text=True, encoding="utf-8", env=env, timeout=100)
text = clean(done.stdout + done.stderr)
check("it names the library that failed", "brokendep" in text, text)
check("it says the library could not import its package", "مش عارفة تستورد" in text, text)
check("it names the python version the library declares", ">=3.12" in text, text)
check("it names the python version actually running", importerrors.running_python() in text, text)
check("the running version is the real interpreter", importerrors.running_python() ==
      "%d.%d" % sys.version_info[:2], importerrors.running_python())

# A plain python error that has nothing to do with an installed library stays untouched.
check("a non-import error gets no library line",
      importerrors.explain(ValueError("boom")) == "", importerrors.explain(ValueError("boom")))
check("an import error from outside the library folder gets no library line",
      importerrors.explain(ModuleNotFoundError("No module named 'zzz'")) == "",
      importerrors.explain(ModuleNotFoundError("No module named 'zzz'")))

# على ماك مجلد المؤقت /var بيبقى لينك لـ /private/var، فمسار الملف في التتبع
# مش بيبدأ بمسار المكتبات زي ما اتكتب. الشرح لازم يشتغل برضه.
linked_home = base / "linked-home"
try:
    linked_home.symlink_to(home, target_is_directory=True)
except (OSError, NotImplementedError):
    linked_home = None
if linked_home is not None:
    link_env = {**env, "APL_HOME": str(linked_home), "HOME": str(linked_home),
                "USERPROFILE": str(linked_home)}
    linked_program = base / "linked.apl"
    linked_program.write_text("استورد brokendep\nاطبع(1)\n", encoding="utf-8")
    linked = subprocess.run([sys.executable, str(ROOT / "apl.py"), "شغل", str(linked_program)],
                            capture_output=True, text=True, encoding="utf-8", env=link_env, timeout=100)
    linked_text = clean(linked.stdout + linked.stderr)
    check("a symlinked home still names the library", "مش عارفة تستورد" in linked_text, linked_text)

if FAILS:
    print("\nFAILED: " + ", ".join(FAILS))
    raise SystemExit(1)
print("\nALL PASS")

"""The clash hint: a failing line that starts with a library word the language took.

When a library word is also a language word, the language word runs and the
library word never does. The error then talks about argument counts while the
real problem is which function ran. This test pins the one-line hint that says
so, and pins the cases where it must stay quiet.

Usage:  python tests/test_clash_hint.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
work = Path(tempfile.mkdtemp(prefix="aplclash"))
libs = work / "libraries"
libs.mkdir()
# مكتبة فيها كلمة بتعارض كلمة اللغة بتarget مختلف (طول -> len2)، وكلمة بتعارضها
# بنفس الـtarget (نطاق -> range) عشان الحالة السلبية.
(libs / "clash_funcs.py").write_text(
    'CLASH_FUNCS = {"طول": "len2", "نطاق": "range"}\n', encoding="utf-8")
env = dict(os.environ, APL_HOME=str(work / "home"), APL_LIBRARIES=str(libs))
failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + detail[:400]))
    failures += 0 if ok else 1


def run_source(source, extra_env=None):
    folder = Path(tempfile.mkdtemp(prefix="aplclash-case-"))
    path = folder / "case.apl"
    path.write_text(source, encoding="utf-8")
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), str(path)], capture_output=True,
                          text=True, encoding="utf-8", cwd=str(folder),
                          env=dict(env, **(extra_env or {})), timeout=60)
    return done.stdout + done.stderr


# 1. الحالة اللي المفروض تنبّه: سطر بادي بكلمة المكتبة اللي اللغة واخداها.
out = run_source("طول(1)\n")
check("hint names the library", "مكتبة clash" in out, out)
check("hint names the language word target", "كلمة اللغة (len)" in out, out)
check("hint names the alternative", "clash.len2" in out, out)
check("hint is one line", out.count("مكتبة clash") == 1, out)

# 2. نفس السطر بالإنجليزي، ونفس المساعد.
out_en = run_source("طول(1)\n", {"APL_LANG": "en"})
check("en hint is English", "the clash library defines the same word as clash.len2" in out_en, out_en)
check("en hint has no Arabic hint line", "كلمة اللغة (len)" not in out_en, out_en)

out_both = run_source("طول(1)\n", {"APL_LANG": "both"})
check("both hint has both lines",
      "كلمة اللغة (len)" in out_both and "the clash library defines the same word" in out_both, out_both)

# 3. الحالات السلبية: التنبيه مابيظهرش فيها.
clean = run_source("اطبع(طول([1, 2]))\n")
check("no hint on a clean run", "مكتبة clash" not in clean, clean)

unknown = run_source("نيييك(1)\n")
check("no hint for an unknown word", "مكتبة clash" not in unknown, unknown)

same = run_source('نطاق("x")\n')
check("no hint when the targets are the same", "مكتبة clash" not in same, same)

# السطر اللي مش بادي بالكلمة: مفيش تنبيه، عشان مانخمّنش على كلمة جوه تعبير.
nested = run_source("اطبع(طول(1))\n")
check("no hint when the word is not the first word", "مكتبة clash" not in nested, nested)

print("كل الاختبارات نجحت" if not failures else "%d اختبار فشل" % failures)
sys.exit(1 if failures else 0)

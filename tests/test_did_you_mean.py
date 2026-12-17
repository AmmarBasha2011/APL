"""APL_LANG picks the language of the «هل تقصد» line, not just the error body.

Usage:  python tests/test_did_you_mean.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
work = Path(tempfile.mkdtemp(prefix="apldym"))
env = dict(os.environ, APL_HOME=str(work / "home"))
failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + detail[:400]))
    failures += 0 if ok else 1


def run_source(source, extra_env=None):
    folder = Path(tempfile.mkdtemp(prefix="apldym-case-"))
    path = folder / "case.apl"
    path.write_text(source, encoding="utf-8")
    return subprocess.run([sys.executable, str(ROOT / "apl.py"), str(path)], capture_output=True,
                          text=True, encoding="utf-8", cwd=str(folder),
                          env=dict(env, **(extra_env or {})), timeout=60)


def run(args, extra_env=None):
    return subprocess.run([sys.executable, str(ROOT / "apl.py")] + args, capture_output=True, text=True,
                          encoding="utf-8", env=dict(env, **(extra_env or {})), timeout=60)


from core.runner.errors import did_you_mean  # noqa: E402

# 1. السطر نفسه في التلات لفات.
check("did_you_mean ar", did_you_mean("طول", lang="ar") == "هل تقصد: طول؟",
      did_you_mean("طول", lang="ar"))
check("did_you_mean en", did_you_mean("طول", lang="en") == "Did you mean: طول?",
      did_you_mean("طول", lang="en"))
check("did_you_mean both", did_you_mean("طول", lang="both") == "هل تقصد: طول؟\nDid you mean: طول?",
      did_you_mean("طول", lang="both"))
check("did_you_mean note",
      did_you_mean("طويل", note_ar=" (من مكتبة x)", note_en=" (from library x)", lang="en")
      == "Did you mean: طويل? (from library x)",
      did_you_mean("طويل", note_ar=" (من مكتبة x)", note_en=" (from library x)", lang="en"))

# 2. اسم غلط في البرنامج: السطر بيتبع APL_LANG.
source = "اطبع(طوول)\n"
ar = run_source(source)
out_ar = ar.stdout + ar.stderr
check("ar program hint is Arabic", "هل تقصد" in out_ar and "Did you mean" not in out_ar, out_ar)

en = run_source(source, {"APL_LANG": "en"})
out_en = en.stdout + en.stderr
check("en program hint is English", "Did you mean:" in out_en and "هل تقصد" not in out_en, out_en)

both = run_source(source, {"APL_LANG": "both"})
out_both = both.stdout + both.stderr
check("both program hint has both", "Did you mean:" in out_both and "هل تقصد" in out_both, out_both)

bogus = run_source(source, {"APL_LANG": "klingon"})
out_bogus = bogus.stdout + bogus.stderr
check("unknown APL_LANG keeps Arabic hint", "هل تقصد" in out_bogus and "Did you mean" not in out_bogus,
      out_bogus)

# 3. ملاحظة المكتبة بتتبع اللغة كمان.
out_lib_en = out_en
check("en library note is English", "(from library" in out_lib_en and "(من مكتبة" not in out_lib_en,
      out_lib_en)
check("ar library note is Arabic", "(من مكتبة" in out_ar, out_ar)

# 4. نفس الحاجة في الـCLI: أمر غلط.
cli_en = run(["مكتبه"], {"APL_LANG": "en"})
cli_out_en = cli_en.stdout + cli_en.stderr
check("en CLI hint is English", "Did you mean: مكتبة?" in cli_out_en and "هل تقصد" not in cli_out_en,
      cli_out_en)

cli_ar = run(["مكتبه"])
cli_out_ar = cli_ar.stdout + cli_ar.stderr
check("ar CLI hint is Arabic", "هل تقصد: مكتبة؟" in cli_out_ar, cli_out_ar)

# 5. السطر اللي حوالين الاقتراح في الـCLI بيتبع اللغة كمان.
check("en CLI prefix is English", "Unknown command: مكتبه." in cli_out_en and "أمر غير معروف" not in cli_out_en,
      cli_out_en)
check("en CLI help line is English", "Run: عمار مساعدة" in cli_out_en, cli_out_en)
check("ar CLI prefix is Arabic", "أمر غير معروف: مكتبه." in cli_out_ar and "Unknown command" not in cli_out_ar,
      cli_out_ar)

cli_both = run(["مكتبه"], {"APL_LANG": "both"})
cli_out_both = cli_both.stdout + cli_both.stderr
check("both CLI prefix has both", "أمر غير معروف: مكتبه." in cli_out_both and "Unknown command: مكتبه." in cli_out_both,
      cli_out_both)

print("كل الاختبارات نجحت" if not failures else "%d اختبار فشل" % failures)
sys.exit(1 if failures else 0)

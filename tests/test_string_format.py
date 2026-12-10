"""Format specs work inside a plain string, with no f in front of it.

Usage:  python tests/test_string_format.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
work = Path(tempfile.mkdtemp(prefix="aplfmt"))
env = dict(os.environ, APL_HOME=str(work / "home"), PYTHONIOENCODING="utf-8")
failures = 0


def clean(text):
    """Drop the RTL marks the Arabic console wrapper adds."""
    for mark in ("\u202a", "\u202b", "\u202c", "\u200e", "\u200f"):
        text = text.replace(mark, "")
    return text


def run(src):
    path = work / "case.apl"
    path.write_text(src, encoding="utf-8")
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), str(path)],
                          capture_output=True, text=True, encoding="utf-8",
                          env=env, timeout=60)
    return done, clean(done.stdout), clean(done.stderr)


def check(name, src, needles):
    done, out, err = run(src)
    ok = done.returncode == 0 and "Traceback" not in out + err and all(n in out for n in needles)
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"  out={out!r} err={err[:300]!r}"))
    globals()["failures"] = failures + (0 if ok else 1)


# The list's own test: "{س:>5}" inside a plain string prints at the right width.
check("width and right alignment in a plain string",
      'س = 42\nاطبع("س = {س:>5}|")\n', ["س =    42|"])
check("left alignment", 'س = 42\nاطبع("س = {س:<4}|")\n', ["س = 42  |"])
check("zero fill", 'س = 42\nاطبع("س = {س:05}|")\n', ["س = 00042|"])
check("float precision and percent", 'نسبة = 0.5\nاطبع("{نسبة:.1%}")\n', ["50.0%"])
check("a format spec next to a plain placeholder",
      'س = 42\nالاسم = "عمار"\nاطبع("{س:>3} و {الاسم}")\n', [" 42 و عمار"])
check("attribute name in the placeholder",
      'صنف شخص:\n    دالة_إنشاء(ذات):\n        ذات.الاسم = "عمار"\nش = شخص()\nاطبع("{ش.الاسم:>8}|")\n',
      ["   عمار|"])
check("triple-quoted string formats too",
      'س = 7\nاطبع("""س: {س:>3}""")\n', ["س:   7"])
# f-strings keep working exactly as before.
check("f-string unchanged", 'س = 42\nاطبع(f"بعد: {س + 1:>4}")\n', ["بعد:   43"])
check("f-string with an expression still evaluates",
      'اطبع(f"{2 + 2}")\n', ["4"])
# Text that only looks like a placeholder stays text.
check("json text stays as typed", 'س = 42\nاطبع(\'{"a": 1} و {س:>5}\')\n', ['{"a": 1} و    42'])
check("empty braces stay", 'اطبع("{}")\n', ["{}"])
check("a set-looking brace stays", 'اطبع("{1, 2}")\n', ["{1, 2}"])
check("arabic prose after a colon stays",
      'اطبع("{ملاحظة: مهم}")\n', ["{ملاحظة: مهم}"])
# No regression: the older plain {name} interpolation still works.
check("plain {name} still interpolates", 'الاسم = "عمار"\nاطبع("أهلاً {الاسم}")\n', ["أهلاً عمار"])

# A placeholder with no such variable still fails loudly, as it always did.
done, out, err = run('اطبع("أهلاً {الاسم}")\n')
ok = done.returncode != 0 and "الاسم" in err and "Traceback" not in err
print(("PASS  " if ok else "FAIL  ") + "unknown {name} still raises"
      + ("" if ok else f"  out={out!r} err={err[:300]!r}"))
failures += 0 if ok else 1

print()
print("all checks passed" if failures == 0 else f"{failures} check(s) failed")
sys.exit(1 if failures else 0)

"""«هو» مع قيمة حرفية بيطلّع تحذير عربي، مش تحذير بايثون.

بايثون بيحذّر على `is` مع قيمة حرفية، والتحذير بيوصل للمستخدم بمسار ملف
بايثون ونص إنجليزي فيه كلمة `is` هو ما كتبهاش. الفحص هنا بيتأكد إن التحذير
بيطلع عربي وبسطر البرنامج الأصلي، وإن البرنامج اللي مفيهوش «هو» مابيطّلعش
حاجة.

Usage:  python tests/test_identity_warning.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
work = Path(tempfile.mkdtemp(prefix="aplident"))
env = dict(os.environ, APL_HOME=str(work / "home"), HOME=str(work / "home"))
failures = []


def run(source):
    path = work / "برنامج.apl"
    path.write_text(source, encoding="utf-8")
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "شغل", str(path)],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env, cwd=str(ROOT))
    return done.returncode, done.stdout, done.stderr


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + detail[:400]))
    if not ok:
        failures.append(name)


rc, out, err = run('س = 1\nاطبع(س هو 1)\n')
check("«هو» بيشتغل عادي", rc == 0 and "True" in out, "rc=%s out=%r err=%r" % (rc, out, err))
check("التحذير بالعربي", "تحذير" in err and "الهوية" in err, repr(err))
check("التحذير بيسمّي كلمة اللغة", "«هو»" in err, repr(err))
check("التحذير بسطر البرنامج الأصلي", ":2:" in err, repr(err))
check("مفيش نص بايثون", "SyntaxWarning" not in err and "Did you mean" not in err, repr(err))
check("مفيش مسار الملف المترجم", ".py" not in err.replace(".apl", ""), repr(err))

rc, out, err = run('س = 1\nاطبع(س مش هو 2)\n')
check("«مش هو» كمان بيتحذّر", rc == 0 and "True" in out and "تحذير" in err,
      "rc=%s out=%r err=%r" % (rc, out, err))

rc, out, err = run('س = 1\nاطبع(س == 1)\n')
check("برنامج من غير «هو» مابيطّلعش تحذير", rc == 0 and err.strip() == "",
      "rc=%s out=%r err=%r" % (rc, out, err))

rc, out, err = run('س = [1]\nت = س\nاطبع(س هو ت)\n')
check("«هو» بين متغيرين مابيتحذّرش", rc == 0 and err.strip() == "" and "True" in out,
      "rc=%s out=%r err=%r" % (rc, out, err))

print("عدد الفشل: %d" % len(failures))
sys.exit(1 if failures else 0)

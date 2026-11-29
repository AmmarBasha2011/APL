"""عمار فحص-الجودة: real mistakes are reported on the right APL line, clean code is silent.

Usage:  python tests/test_linter.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
work = Path(tempfile.mkdtemp(prefix="apllint"))
env = dict(os.environ, APL_HOME=str(work / "home"))
failures = 0


def apl(*args):
    r = subprocess.run([sys.executable, str(ROOT / "apl.py"), *args], capture_output=True, text=True,
                       encoding="utf-8", env=env, cwd=str(work), timeout=60)
    return r.returncode, r.stdout + r.stderr


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + repr(detail)))
    failures += 0 if ok else 1


(work / "bad.apl").write_text(
    "import os\n"
    "استورد math\n"
    "دالة أ(س, ق=[]):\n"
    "    ناتج = س + 1\n"
    "    ارجع س\n"
    '    اطبع("لن يتنفذ")\n'
    "دالة أ(ص):\n"
    "    ارجع ص\n"
    "لو math.pi == None:\n"
    "    اطبع(1)\n", encoding="utf-8")
code, text = apl("lint", "bad.apl")
expected = {1: "unused-import", 3: "mutable-default", 4: "unused-variable", 6: "unreachable",
            7: "duplicate-function", 9: "none-compare"}
check("exit code 1 when there are findings", code == 1, code)
for line, rule in expected.items():
    check(f"line {line}: {rule}", f"bad.apl:{line}: [{rule}]" in text, text)
check("a used import is not reported", "[unused-import] الاستيراد ده مش مستخدم: math" not in text, text)

(work / "good.apl").write_text(
    "استورد math\n"
    "دالة جذر(س):\n"
    "    ارجع math.sqrt(س)\n"
    "اطبع(جذر(16))\n", encoding="utf-8")
code, text = apl("lint", "good.apl")
check("clean file is silent and exits 0", code == 0 and "[" not in text, (code, text))

(work / "broken.apl").write_text("دالة (:\n", encoding="utf-8")
code, text = apl("lint", "broken.apl")
check("a syntax error is shown in Arabic, no traceback", code == 1 and "Traceback" not in text, text)
check("no file is an error", apl("lint")[0] != 0)
sys.exit(1 if failures else 0)

"""عمار فحص-أنواع: obvious type-hint mismatches are found before running; clean code is silent.

Usage:  python tests/test_typecheck.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
work = Path(tempfile.mkdtemp(prefix="apltypes"))

# mypy بيتشغّل من `APL_MYPY` لو موجود، فالتست بيحط stub ساكت عشان النتيجة تبقى
# واحدة سواء mypy مسطّب على الجهاز أو لأ.
silent_mypy = work / "silent_mypy.py"
silent_mypy.write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
noisy_mypy = work / "noisy_mypy.py"
noisy_mypy.write_text(
    "import sys\nprint(sys.argv[-1] + ':1:1: error: fake mypy complaint')\nsys.exit(1)\n",
    encoding="utf-8")
env = dict(os.environ, APL_HOME=str(work / "home"),
           APL_MYPY=f"{sys.executable} {silent_mypy}")
failures = 0


def apl(*args):
    r = subprocess.run([sys.executable, str(ROOT / "apl.py"), *args], capture_output=True, text=True,
                       encoding="utf-8", env=env, cwd=str(work), timeout=60)
    return r.returncode, r.stdout + r.stderr


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + repr(detail)[:400]))
    failures += 0 if ok else 1


(work / "bad.apl").write_text(
    "دالة جمع(أ: int, ب: int) -> int:\n"
    "    ارجع أ + ب\n"
    "دالة اسم(س) -> str:\n"
    "    ارجع 5\n"
    "المتغير ع: int = \"نص\"\n"
    "اطبع(جمع(\"س\", 2))\n"
    "اطبع(جمع(1, ب=\"x\"))\n", encoding="utf-8")
code, out = apl("فحص-أنواع", "bad.apl")
check("a bad file exits 1", code == 1, out)
check("wrong argument on line 6", "bad.apl:6:" in out and "المعامل أ" in out, out)
check("wrong keyword argument on line 7", "bad.apl:7:" in out and "المعامل ب" in out, out)
check("wrong return on line 4", "bad.apl:4:" in out and "اسم" in out, out)
check("wrong annotated assignment on line 5", "bad.apl:5:" in out, out)
check("count is reported", "4 تعارض" in out, out)

(work / "good.apl").write_text(
    "دالة جمع(أ: int, ب: float) -> float:\n"
    "    ارجع أ + ب\n"
    "دالة بدون(س):\n"
    "    ارجع س\n"
    "اطبع(جمع(1, 2))\n"
    "اطبع(بدون(\"أي حاجة\"))\n"
    "المتغير ك: list = [1, 2]\n", encoding="utf-8")
code, out = apl("types", "good.apl")
check("an int is accepted for float, unhinted code is skipped", code == 0 and "سليمة" in out, out)

# --- استنتاج الأنواع (feature 11): مش لازم القيمة تبقى حرفية ---
(work / "infer.apl").write_text(
    "دالة ترحيب(اسم: str) -> str:\n"
    "    ارجع \"أهلاً \" + اسم\n"
    "المتغير عمر: int = 20\n"
    "المتغير عدد = 7\n"
    "المتغير طول: str = \"نص\"\n"
    "اطبع(ترحيب(عمر))\n"
    "اطبع(ترحيب(عدد))\n"
    "اطبع(ترحيب(طول))\n", encoding="utf-8")
code, out = apl("فحص-أنواع", "infer.apl")
check("a variable annotated int is caught at a str parameter",
      "infer.apl:6:" in out and "المعامل اسم" in out, out)
check("a variable assigned a literal is caught too", "infer.apl:7:" in out, out)
check("a variable that really holds a str is not reported", "infer.apl:8:" not in out, out)
check("inference counts exactly the two real mismatches", "2 تعارض" in out, out)

(work / "expressions.apl").write_text(
    "دالة ضعف(س: str) -> str:\n"
    "    ارجع س * 3\n"
    "دالة نص_عشري(س: int) -> int:\n"
    "    ارجع س / 2\n"
    "دالة عدّ(ق: list) -> int:\n"
    "    ارجع طول(ق)\n", encoding="utf-8")
code, out = apl("فحص-أنواع", "expressions.apl")
check("str * 3 is a str, so the hint is fine", "expressions.apl:2:" not in out, out)
check("int / 2 is a float, so an int hint is wrong", "expressions.apl:4:" in out and "رقم عشري" in out, out)
check("len() of a list is an int, so that hint is fine", "expressions.apl:6:" not in out, out)
check("only the division is reported", "1 تعارض" in out, out)

# --- mypy (feature 11): بيستخدمه لو مسطّب، وبيتجاهله بهدوء لو مش مسطّب ---
env_mypy = dict(env, APL_MYPY=f"{sys.executable} {noisy_mypy}")
r = subprocess.run([sys.executable, str(ROOT / "apl.py"), "فحص-أنواع", "infer.apl"],
                   capture_output=True, text=True, encoding="utf-8", env=env_mypy,
                   cwd=str(work), timeout=120)
out = r.stdout + r.stderr
check("mypy findings show up when mypy is there", "mypy: fake mypy complaint" in out, out)
check("a mypy finding fails the check", r.returncode == 1, out)
check("the mypy status line is printed", "mypy:" in out and "ملاحظة" in out, out)

env_no_mypy = dict(env, APL_MYPY=str(work / "no-such-mypy-binary"))
r = subprocess.run([sys.executable, str(ROOT / "apl.py"), "فحص-أنواع", "good.apl"],
                   capture_output=True, text=True, encoding="utf-8", env=env_no_mypy,
                   cwd=str(work), timeout=120)
out = r.stdout + r.stderr
check("a missing mypy stays quiet and does not fail the check",
      r.returncode == 0 and "سليمة" in out and "Traceback" not in out, out)

sys.path.insert(0, str(ROOT))
from core.runner import typecheck  # noqa: E402
check("the checker knows when mypy is not installed",
      typecheck.mypy_command()[0] is not None or "مش" in typecheck.mypy_command()[1],
      typecheck.mypy_command())
try:
    import mypy  # noqa: F401
    installed = True
except ImportError:
    installed = False
if installed:
    env_real = {k: v for k, v in env.items() if k != "APL_MYPY"}
    r = subprocess.run([sys.executable, str(ROOT / "apl.py"), "فحص-أنواع", "infer.apl"],
                       capture_output=True, text=True, encoding="utf-8", env=env_real,
                       cwd=str(work), timeout=180)
    out = r.stdout + r.stderr
    check("a real mypy run reports on the APL line",
          "infer.apl:" in out and "mypy:" in out and "Traceback" not in out, out)

(work / "broken.apl").write_text("اطبع(\n", encoding="utf-8")
code, out = apl("فحص-أنواع", "broken.apl")
check("a syntax error is reported, not a crash", code == 1 and "Traceback" not in out, out)
code, out = apl("فحص-أنواع")
check("no file is refused", code == 1, out)
sys.exit(1 if failures else 0)

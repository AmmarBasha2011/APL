"""`عمار إضافة`: ملحقات بتضيف أوامر، ومكسورها ميوقفش اللغة.

Usage:  python tests/test_plugins.py
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APL = ROOT / "apl.py"
work = Path(tempfile.mkdtemp(prefix="apl-plugins-"))
env = {**os.environ, "APL_HOME": str(work / "home"), "HOME": str(work / "home"),
       "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "PATH": "/usr/bin:/bin"}
FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:700]))
    if not condition:
        FAILURES.append(name)


def run(*args):
    return subprocess.run([sys.executable, str(APL), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, cwd=str(work), timeout=120)


PLUGIN = '''الاسم = "تحية"
الوصف = "أمر ترحيب بسيط"

def تحية(argv):
    print("أهلاً " + (" ".join(argv) or "يا صاحبي"))
    return 0

الأوامر = {"تحية": تحية, "hello": تحية}
'''

done = run("إضافة")
check("مفيش ملحقات: رسالة واضحة", done.returncode == 0 and "مفيش ملحقات" in done.stdout, done.stdout + done.stderr)

source = work / "تحية.py"
source.write_text(PLUGIN, encoding="utf-8")
done = run("إضافة", "ثبت", str(source))
check("التثبيت بيرجع 0", done.returncode == 0, done.stdout + done.stderr[-300:])
check("التثبيت بيوري الأوامر", "hello" in done.stdout and "تحية" in done.stdout, done.stdout)
check("الملف اتنسخ في مجلد الملحقات", (work / "home" / "plugins" / "تحية.py").is_file(), done.stdout)

done = run("إضافة", "قائمة")
check("القائمة بتوري الملحق", "تحية" in done.stdout and "أمر ترحيب بسيط" in done.stdout, done.stdout)

done = run("تحية", "عمار")
check("أمر الملحق بيشتغل", done.returncode == 0 and "أهلاً عمار" in done.stdout, done.stdout + done.stderr)
done = run("hello")
check("الاسم التاني بيشتغل", done.returncode == 0 and "يا صاحبي" in done.stdout, done.stdout + done.stderr)

# ملحق بيرجع رمز خروج، ومكسور
code_plugin = work / "رمز.py"
code_plugin.write_text('def رمز(argv):\n    print("شغال")\n    return 3\n', encoding="utf-8")
run("إضافة", "ثبت", str(code_plugin))
done = run("رمز")
check("اسم الملف بيبقى الأمر الافتراضي", done.returncode == 3 and "شغال" in done.stdout, done.stdout + str(done.returncode))

broken = work / "مكسور.py"
broken.write_text('raise ValueError("بوم")\n', encoding="utf-8")
done = run("إضافة", "ثبت", str(broken))
check("ملحق مكسور مبيتثبتش", done.returncode == 1 and "مشكلة" in done.stdout, done.stdout + done.stderr)

# ملحق مكسور في المجلد نفسه: بيبان في القائمة واللغة بتكمل
(work / "home" / "plugins" / "بايت.py").write_text("raise RuntimeError('مش شغال')\n", encoding="utf-8")
done = run("إضافة", "قائمة")
check("المكسور بيبان في القائمة", "مكسور" in done.stdout and "تحية" in done.stdout, done.stdout)
done = run("تحية")
check("اللغة بتكمل مع ملحق مكسور", done.returncode == 0 and "أهلاً" in done.stdout, done.stdout + done.stderr)

done = run("إضافة", "احذف", "تحية")
check("الحذف بيرجع 0", done.returncode == 0 and "اتشال" in done.stdout, done.stdout)
check("الملف اتشال من المجلد", not (work / "home" / "plugins" / "تحية.py").is_file())
done = run("تحية")
check("الأمر اختفى بعد الحذف", done.returncode != 0 and "أمر غير معروف" in done.stdout + done.stderr,
      done.stdout + done.stderr)

done = run("إضافة", "احذف", "مش_موجود")
check("حذف ملحق مش موجود", done.returncode == 1 and "مفيش ملحق" in done.stdout, done.stdout)
done = run("إضافة", "ثبت", str(work / "مفيش.py"))
check("تثبيت ملف مش موجود", done.returncode == 1 and "مفيش ملف" in done.stdout, done.stdout)

done = run("مساعدة")
check("الأمر في المساعدة", "عمار إضافة" in done.stdout, done.stdout[-800:])

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)

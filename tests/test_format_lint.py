"""`عمار تنسيق` و`عمار فحص-الجودة` على مجلد كامل، ووضع الفحص للـ CI.

Usage:  python tests/test_format_lint.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APL = ROOT / "apl.py"
work = Path(tempfile.mkdtemp(prefix="apl-formatlint-"))
env = {**os.environ, "APL_HOME": str(work / "home"), "HOME": str(work / "home"),
       "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "PATH": "/usr/bin:/bin"}
FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:700]))
    if not condition:
        FAILURES.append(name)


def run(*args, cwd=None):
    return subprocess.run([sys.executable, str(APL), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, cwd=str(cwd or work), timeout=120)


proj = work / "proj"
(proj / "فرعي").mkdir(parents=True, exist_ok=True)
tidy = proj / "نظيف.apl"
tidy.write_text("دالة جمع(أ, ب):\n    ارجع أ + ب\n", encoding="utf-8")
messy = proj / "فرعي" / "مبعوج.apl"
# المتغير مستخدم في السطر اللي بعده، عشان الملف يبقى نضيف فعلًا للفحص
messy.write_text("# تعليق   \nالمتغير س = 5   \nاطبع س\n", encoding="utf-8")
(proj / "نotes.txt").write_text("مش كود", encoding="utf-8")

# --- التنسيق
done = run("تنسيق", str(proj), "--تحقق")
check("--تحقق بيلاقي الملف المبعوج", done.returncode == 1 and "مبعوج.apl" in done.stdout, done.stdout + done.stderr[-400:])
check("--تحقق مبيلمسش الملف", messy.read_text(encoding="utf-8").startswith("# تعليق   "), messy.read_text(encoding="utf-8"))
check("--تحقق بيعدّ الملفات", "من 2" in done.stdout, done.stdout)

done = run("تنسيق", str(proj), "--فرق")
check("--فرق بيوري الفرق", done.returncode == 0 and "-المتغير س = 5" in done.stdout, done.stdout[:600])
check("--فرق بيسيب النظيف بره", "نظيف.apl" not in done.stdout, done.stdout[:600])

done = run("تنسيق", str(tidy))
check("ملف واحد لسه بيطبع الناتج", done.returncode == 0 and done.stdout.startswith("دالة جمع"), done.stdout)

done = run("تنسيق", str(proj))
check("مجلد من غير وضع واضح بيرفض", done.returncode == 1 and "--كتابة" in done.stdout + done.stderr, done.stdout + done.stderr)

done = run("تنسيق", str(proj), "--كتابة")
check("--كتابة بيحفظ الملفات", done.returncode == 0 and messy.read_text(encoding="utf-8") == "# تعليق\nالمتغير س = 5\nاطبع س\n",
      messy.read_text(encoding="utf-8") + done.stdout)
check("--كتابة بيقول العدد", "1 ملف" in done.stdout, done.stdout)

done = run("تنسيق", str(proj), "--تحقق")
check("بعد الحفظ مفيش حاجة محتاجة تنسيق", done.returncode == 0 and "تمام" in done.stdout, done.stdout + str(done.returncode))

done = run("تنسيق", str(work / "مفيش"))
check("مسار مش موجود", done.returncode == 1 and "مفيش مسار" in done.stdout + done.stderr, done.stdout + done.stderr)

# --- فحص الجودة
linty = proj / "فرعي" / "ملاحظات.apl"
linty.write_text("دالة حساب():\n    المتغير مؤقت = 5\n    ارجع 7\n", encoding="utf-8")
done = run("فحص-الجودة", str(proj))
check("اللينت بيلاقي متغير مش مستخدم", done.returncode == 1 and "unused-variable" in done.stdout, done.stdout + done.stderr[-300:])
check("اللينت بيكتب الملف والسطر", "ملاحظات.apl:2" in done.stdout, done.stdout)

done = run("فحص-الجودة", str(proj), "--json")
try:
    data = json.loads(done.stdout)
except json.JSONDecodeError:
    data = {}
check("json صالح", isinstance(data, dict) and data.get("count", 0) >= 1, done.stdout[:400])
check("json فيه الملف", any(n.get("file", "").endswith("ملاحظات.apl") for n in data.get("notes", [])), done.stdout[:400])
check("json بيرجع 1 مع ملاحظات", done.returncode == 1, str(done.returncode))
check("json بيعدّ كل الملفات", data.get("files") == 3, data.get("files"))

linty.write_text("دالة حساب():\n    ارجع 7\n", encoding="utf-8")
done = run("فحص-الجودة", str(proj), "--json")
check("مجلد نضيف: json صفر و0", done.returncode == 0 and json.loads(done.stdout)["count"] == 0, done.stdout)

done = run("فحص-الجودة", str(proj))
check("مجلد نضيف: رسالة تمام", done.returncode == 0 and "تمام" in done.stdout, done.stdout)

done = run("فحص-الجودة", str(work / "مفيش"))
check("لينت مسار مش موجود", done.returncode == 1 and "مفيش مسار" in done.stdout + done.stderr, done.stdout + done.stderr)

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)

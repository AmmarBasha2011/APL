"""نظام الاختبارات: تأكد_يرفع، --json، --مرشح، وأبطأ اختبار.

Usage:  python tests/test_testing.py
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
sys.path.insert(0, str(ROOT))
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

work = Path(tempfile.mkdtemp(prefix="apl-testing-"))
os.environ["APL_HOME"] = str(work / "home")
env = {**os.environ, "APL_HOME": str(work / "home"), "HOME": str(work / "home"),
       "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "PATH": "/usr/bin:/bin"}
FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:700]))
    if not condition:
        FAILURES.append(name)


def clean(text):
    for mark in "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f":
        text = text.replace(mark, "")
    return text


def run_cli(*args, cwd=None):
    return subprocess.run([sys.executable, str(APL), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, cwd=str(cwd or work), timeout=180)


folder = work / "مشروع"
folder.mkdir()
(folder / "اختبار_أساسي.apl").write_text('''دالة مربع(س):
    ارجع س * س

دالة تفشل():
    ارفع ValueError("مشكلة في القيمة")

دالة سليمة():
    ارجع 1

دالة اختبار_المربع():
    تأكد_يساوي(مربع(4), 16)

دالة اختبار_الرفع():
    تأكد_يرفع(تفشل)

دالة اختبار_رسالة_الخطأ():
    تأكد_يرفع(تفشل, "مشكلة")

دالة اختبار_رسالة_غلط():
    تأكد_يرفع(تفشل, "حاجة تانية")

دالة اختبار_بدون_رفع():
    تأكد_يرفع(سليمة)
''', encoding="utf-8")

done = run_cli("اختبار", str(folder))
text = clean(done.stdout)
check("التشغيل بيرجع 1 مع فشل", done.returncode == 1, text[-400:])
check("اختبارات الرفع الصحيحة نجحت", "نجح 3" in text and "فشل 2" in text, text[-400:])
check("تأكد_يرفع بيفشل لو الرسالة مختلفة", "رسالة_غلط" in text, text[-600:])
check("تأكد_يرفع بيفشل لو مرفعش", "بدون_رفع" in text, text[-600:])
check("سطر أبطأ اختبار موجود", "أبطأ اختبار" in text, text[-300:])

done = run_cli("اختبار", str(folder), "--مرشح", "المربع")
text = clean(done.stdout)
check("--مرشح بيشغّل اختبار واحد", done.returncode == 0 and "نجح 1، فشل 0" in text, text[-400:])

done = run_cli("اختبار", str(folder), "--json")
try:
    data = json.loads(done.stdout)
except json.JSONDecodeError:
    data = None
check("--json مخرَج صالح", isinstance(data, dict), done.stdout[:400])
if isinstance(data, dict):
    check("--json فيه الإجمالي", data.get("passed") == 3 and data.get("failed") == 2, (data.get("passed"), data.get("failed")))
    tests = data["files"][0]["tests"]
    check("--json فيه كل اختبار بحالته", {t["name"] for t in tests} >=
          {"اختبار_المربع", "اختبار_الرفع", "اختبار_رسالة_غلط"}, [t["name"] for t in tests])
    check("--json فيه أبطأ اختبار", bool(data.get("slowest", {}).get("name")), data.get("slowest"))
check("--json بيرجع 1 مع فشل", done.returncode == 1, done.returncode)

# الكلمة ارفع نفسها
raise_program = work / "رفع.apl"
raise_program.write_text('''دالة تفشل():
    ارفع ValueError("بوم")

حاول:
    تفشل()
امسك مثل خطأ:
    اطبع("امسكنا")
''', encoding="utf-8")
done = run_cli("شغل", str(raise_program))
check("ارفع بيرفع خطأ فعلاً", done.returncode == 0 and "امسكنا" in clean(done.stdout),
      clean(done.stdout + done.stderr))

done = run_cli("شغل", str(raise_program), "--debug")
check("البرنامج مش بيكسر حاجة", "Traceback" not in clean(done.stderr), clean(done.stderr)[-300:])

done = run_cli("مساعدة")
check("ارفع مذكور في المساعدة", "ارفع" in clean(done.stdout), clean(done.stdout)[-600:])

# تخطي وفشل متوقع
skip_folder = work / "تخطي"
skip_folder.mkdir()
(skip_folder / "اختبار_تخطي.apl").write_text('''دالة تفشل():
    ارفع ValueError("باظت")

دالة سليمة():
    ارجع 1

دالة اختبار_متخطى():
    تخطى("لسه مش جاهز")

دالة اختبار_فشل_متوقع():
    متوقع_يفشل(تفشل)

دالة اختبار_نجح_بدل_ما_يفشل():
    متوقع_يفشل(سليمة)

دالة اختبار_عادي():
    تأكد_يساوي(1 + 1, 2)
''', encoding="utf-8")

done = run_cli("اختبار", str(skip_folder))
text = clean(done.stdout)
check("تخطى بيتخطى من غير فشل وبيتحسب في التقرير",
      "اتخطى — لسه مش جاهز" in text and "نجح 1، فشل 1، اتخطى 1، فشل متوقع 1" in text, text[-700:])
check("متوقع_يفشل بيفشل لو الاختبار نجح", "نجح_بدل_ما_يفشل" in text, text[-700:])
check("التشغيل بيرجع 1 لما فيه فشل حقيقي", done.returncode == 1, done.returncode)

done = run_cli("اختبار", str(skip_folder), "--مرشح", "فشل_متوقع")
check("اختبار فشل متوقع لوحده بيعدي بكود صفر",
      done.returncode == 0 and "فشل متوقع 1" in clean(done.stdout), clean(done.stdout)[-400:])

done = run_cli("اختبار", str(skip_folder), "--مرشح", "متخطى")
check("اختبار متخطى لوحده بيعدي بكود صفر",
      done.returncode == 0 and "اتخطى 1" in clean(done.stdout), clean(done.stdout)[-400:])

done = run_cli("اختبار", str(skip_folder), "--json")
try:
    data = json.loads(done.stdout)
except json.JSONDecodeError:
    data = None
check("--json فيه عدّ المتخطى والفشل المتوقع",
      isinstance(data, dict) and data.get("skipped") == 1 and data.get("xfailed") == 1, done.stdout[:400])
if isinstance(data, dict):
    status = {t["name"]: t["status"] for t in data["files"][0]["tests"]}
    check("--json بيقول حالة كل اختبار", status.get("اختبار_متخطى") == "skipped"
          and status.get("اختبار_فشل_متوقع") == "xfail"
          and status.get("اختبار_نجح_بدل_ما_يفشل") == "failed", status)

from core.cli import _SIMPLE_HELP
check("مساعدة الأمر بتقول تخطى ومتوقع_يفشل",
      "تخطى" in _SIMPLE_HELP["test"] and "متوقع_يفشل" in _SIMPLE_HELP["test"], _SIMPLE_HELP["test"])

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)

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

# --- مهلة لكل اختبار (feature 13) ---
import time  # noqa: E402

hang = work / "هنج"
hang.mkdir()
(hang / "اختبار_حلقة.apl").write_text(
    'دالة اختبار_حلقة_مالهاش_نهاية():\n'
    '    المتغير ع = 0\n'
    '    طالما صواب:\n'
    '        ع = ع + 1\n', encoding="utf-8")
started = time.perf_counter()
done = run_cli("اختبار", str(hang), "--مهلة", "1")
took = time.perf_counter() - started
out = clean(done.stdout + done.stderr)
check("a while-True test stops at the timeout instead of hanging",
      done.returncode == 1 and took < 25, (round(took, 1), out[:400]))
check("the timeout is reported as a failure with its reason",
      "اتجاوز المهلة" in out and "فشل 1" in out, out)
check("the slowest-test line still works after a timeout", "أبطأ اختبار" in out, out)

done = run_cli("اختبار", str(hang), "--مهلة", "1", "--json")
try:
    data = json.loads(done.stdout)
except ValueError:
    data = None
check("--json marks the timed-out test as timeout",
      isinstance(data, dict) and data["files"][0]["tests"][0]["status"] == "timeout"
      and data["failed"] == 1, done.stdout[:400])

slow_but_fine = work / "بطيء"
slow_but_fine.mkdir()
(slow_but_fine / "اختبار_بطيء.apl").write_text(
    'دالة اختبار_بطيء_بس_تحت_المهلة():\n'
    '    المتغير ع = 0\n'
    '    طالما ع < 2000:\n'
    '        ع = ع + 1\n'
    '    تأكد_يساوي(ع, 2000)\n', encoding="utf-8")
done = run_cli("اختبار", str(slow_but_fine), "--مهلة", "20")
out = clean(done.stdout + done.stderr)
check("a test that finishes inside the limit still passes",
      done.returncode == 0 and "نجح 1" in out, out)

done = run_cli("اختبار", str(slow_but_fine), "--مهلة", "0")
check("--مهلة 0 turns the cap off", done.returncode == 0, clean(done.stdout + done.stderr)[:300])
done = run_cli("اختبار", str(slow_but_fine), "--مهلة", "مش-رقم")
check("a timeout that is not a number is refused",
      done.returncode == 2 and "مهلة مش مفهومة" in clean(done.stdout + done.stderr),
      clean(done.stdout + done.stderr)[:300])

from core import testing as testing_module  # noqa: E402
check("the default cap is 30 seconds", testing_module.DEFAULT_TIMEOUT == 30.0,
      testing_module.DEFAULT_TIMEOUT)
check("the cap shows up in the JSON report", isinstance(data, dict)
      and data["files"][0].get("timeout") == 1.0, data and data["files"][0].get("timeout"))

# --- تقارير JUnit و HTML (feature 14) ---
import xml.etree.ElementTree as ET  # noqa: E402

reports = work / "تقارير"
reports.mkdir()
(reports / "اختبار_تقرير.apl").write_text(
    'دالة اختبار_سليم():\n'
    '    تأكد_يساوي(1, 1)\n'
    '\n'
    'دالة اختبار_فاشل():\n'
    '    تأكد_يساوي(1, 2)\n'
    '\n'
    'دالة اختبار_متخطى():\n'
    '    تخطى("مش دلوقتي")\n', encoding="utf-8")
done = run_cli("اختبار", str(reports), "--junit", "--html", cwd=reports)
xml_path = reports / "test-results.xml"
html_path = reports / "test-report.html"
out = clean(done.stdout + done.stderr)
check("--junit and --html write their files", xml_path.is_file() and html_path.is_file(), out)
try:
    root = ET.parse(xml_path).getroot()
except Exception as error:                      # noqa: BLE001 - the parse failure is the finding
    root = None
    out += f"\n{error}"
check("the JUnit file is valid XML with a testsuites root",
      root is not None and root.tag == "testsuites", out)
check("the JUnit counts match the run",
      root is not None and root.get("tests") == "3" and root.get("failures") == "1"
      and root.get("skipped") == "1", root is not None and dict(root.attrib))
cases = {case.get("name"): case for case in root.iter("testcase")} if root is not None else {}
check("every test has a testcase", set(cases) == {"اختبار_سليم", "اختبار_فاشل", "اختبار_متخطى"},
      list(cases))
check("a failure carries its message",
      "اختبار_فاشل" in cases and cases["اختبار_فاشل"].find("failure") is not None
      and "المتوقع 2" in (cases["اختبار_فاشل"].find("failure").get("message") or ""), out)
check("a skipped test is marked skipped",
      "اختبار_متخطى" in cases and cases["اختبار_متخطى"].find("skipped") is not None, out)
page = html_path.read_text(encoding="utf-8") if html_path.is_file() else ""
check("the HTML page has every test", all(name in page for name in
      ("اختبار_سليم", "اختبار_فاشل", "اختبار_متخطى")), page[:300])
check("the HTML page is RTL Arabic", 'dir="rtl"' in page and "تقرير اختبارات APL" in page, page[:200])
check("the HTML page has no external assets", "<script" not in page and "http" not in page.split("<body")[0], page[:300])
custom = reports / "نتيجة.xml"
done = run_cli("اختبار", str(reports), "--junit-خرج", str(custom), cwd=reports)
check("--junit-خرج writes to the path it is given", custom.is_file(), clean(done.stdout + done.stderr)[:300])

broken = work / "مكسور"
broken.mkdir()
(broken / "اختبار_مكسور.apl").write_text("اطبع(\n", encoding="utf-8")
done = run_cli("اختبار", str(broken), "--junit", cwd=broken)
out = clean(done.stdout + done.stderr)
check("a file that does not compile is reported, not a crash",
      done.returncode == 1 and "Traceback" not in out and "الملف فيه خطأ" in out, out[:400])
check("and its JUnit file is still written",
      (broken / "test-results.xml").is_file(), out[:200])

# --- اختبارات بمعاملات (feature 15) ---
tables = work / "جداول"
tables.mkdir()
(tables / "اختبار_جدول.apl").write_text(
    'دالة اختبار_الجمع(أ, ب, المتوقع):\n'
    '    تأكد_يساوي(أ + ب, المتوقع)\n'
    '\n'
    'حالات(اختبار_الجمع, [(1, 1, 2), (2, 3, 5), (0, 0, 0)])\n', encoding="utf-8")
done = run_cli("اختبار", str(tables), "-v", cwd=tables)
out = clean(done.stdout + done.stderr)
check("one test with a 3-row table counts as 3 passes",
      done.returncode == 0 and "نجح 3" in out, out)
check("each row is named in the report",
      "[1]" in out and "[2]" in out and "[3]" in out, out)

named = work / "جداول-مسماة"
named.mkdir()
(named / "اختبار_جدول.apl").write_text(
    'دالة اختبار_القسمة(أ, ب, المتوقع):\n'
    '    تأكد_يساوي(أ / ب, المتوقع)\n'
    '\n'
    'حالات(اختبار_القسمة, [(4, 2, 2), (9, 3, 4), (8, 4, 2)], أسماء=["بسيط", "غلط", "تاني"])\n',
    encoding="utf-8")
done = run_cli("اختبار", str(named), "--junit", cwd=named)
out = clean(done.stdout + done.stderr)
check("a named table counts the failing row on its own",
      done.returncode == 1 and "نجح 2" in out and "فشل 1" in out and "[غلط]" in out, out)
rows = ET.parse(named / "test-results.xml").getroot()
names = {case.get("name") for case in rows.iter("testcase")}
check("JUnit has one testcase per row",
      names == {"اختبار_القسمة[تاني]", "اختبار_القسمة[بسيط]", "اختبار_القسمة[غلط]"}, names)

empty_table = work / "جدول-فاضي"
empty_table.mkdir()
(empty_table / "اختبار_فاضي.apl").write_text(
    'دالة اختبار_فاضي(س):\n'
    '    تأكد_يساوي(س, س)\n'
    '\n'
    'حالات(اختبار_فاضي, [])\n', encoding="utf-8")
done = run_cli("اختبار", str(empty_table), cwd=empty_table)
out = clean(done.stdout + done.stderr)
check("an empty table is skipped with a reason, not run with no arguments",
      done.returncode == 0 and "اتخطى 1" in out and "مفيش حالات" in out, out)

# --- بدائل وهمية: بديل على دالة مكتبة بيسجّل النداءات ويرجّع قيمة محددة --------
mocks = work / "بدائل"
mocks.mkdir()
(mocks / "اختبار_بدائل.apl").write_text("""استورد json

دالة اختبار_بديل_مكتبة():
    المتغير د = بديل_مكتبة(json, "dumps", بيرجع="أهلاً")
    تأكد_يساوي(json.dumps({"أ": 1}), "أهلاً")
    تأكد_يساوي(عدد_النداءات(د), 1)
    تأكد_يساوي(آخر_نداء(د)["وسائط"][0], {"أ": 1})

دالة اختبار_الأصل_رجع():
    # الاختبار اللي قبله غيّر json.dumps، ولازم يكون رجع لأصله هنا
    تأكد_يساوي(json.dumps([1]), "[1]")

دالة اختبار_بديل_بيرفع():
    المتغير د = بديل_وهمي(بيرفع=ValueError("مش موجود"))
    تأكد_يرفع(د, "مش موجود", ValueError)
    تأكد_يساوي(عدد_النداءات(د), 1)

دالة ضعف(x):
    ارجع x * 2

دالة اختبار_بديل_بينفّذ():
    المتغير د = بديل_وهمي(بيرجع=ضعف)
    تأكد_يساوي(د(4), 8)
""", encoding="utf-8")
done = run_cli("اختبار", str(mocks), cwd=mocks)
out = clean(done.stdout + done.stderr)
check("بديل وهمي بيسجّل النداءات ويرجّع القيمة", "نجح 4، فشل 0" in out, out)

(mocks / "اختبار_بديل_غلط.apl").write_text("""استورد json

دالة اختبار_بديل_بيسجّل():
    المتغير د = بديل_مكتبة(json, "dumps", بيرجع="س")
    json.dumps(1)
    تأكد_يساوي(عدد_النداءات(د), 5)
""", encoding="utf-8")
done = run_cli("اختبار", str(mocks / "اختبار_بديل_غلط.apl"), cwd=mocks)
out = clean(done.stdout + done.stderr)
check("عدّ النداءات الغلط بيفشل الاختبار", done.returncode == 1 and "فشل 1" in out, out)

(mocks / "اختبار_استرجع_الأصل.apl").write_text("""استورد json

دالة اختبار_ارجع():
    المتغير د = بديل_مكتبة(json, "dumps", بيرجع="س")
    تأكد_يساوي(json.dumps(1), "س")
    استرجع_الأصل(د)
    تأكد_يساوي(json.dumps(1), "1")
""", encoding="utf-8")
done = run_cli("اختبار", str(mocks / "اختبار_استرجع_الأصل.apl"), cwd=mocks)
out = clean(done.stdout + done.stderr)
check("استرجع_الأصل بيرجّع الدالة على طول", "نجح 1، فشل 0" in out, out)

from core.cli import _SIMPLE_HELP
check("مساعدة الأمر بتقول تخطى ومتوقع_يفشل",
      "تخطى" in _SIMPLE_HELP["test"] and "متوقع_يفشل" in _SIMPLE_HELP["test"], _SIMPLE_HELP["test"])
check("مساعدة الأمر بتقول بديل_وهمي", "بديل_وهمي" in _SIMPLE_HELP["test"], _SIMPLE_HELP["test"])

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)

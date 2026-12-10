"""وضع مدرّس: `عمار واجب` — واجب من التمارين، تسليم، تصحيح، وتقرير، كله ملفات في مجلد.

Usage:  python tests/test_classroom.py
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
sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import utf8_streams, clean_text  # noqa: E402

utf8_streams()

from core import classroom, exercises  # noqa: E402

work = Path(tempfile.mkdtemp(prefix="apl-classroom-"))
env = {**os.environ, "APL_HOME": str(work / "home"), "HOME": str(work / "home"),
       "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "PATH": "/usr/bin:/bin",
       "NO_PROXY": "*", "no_proxy": "*"}
FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name
          + ("" if condition else "\n" + str(detail)[:700]))
    if not condition:
        FAILURES.append(name)


def run_cli(*args):
    return subprocess.run([sys.executable, str(APL), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, cwd=str(work), timeout=180)


# --- assignment ------------------------------------------------------------------
path, error = classroom.create("واجب1", ["1", "2"], folder=str(work / "فصل"))
check("واجب: بيتعمل ملف الواجب", path is not None and Path(path).is_file(), error)
data = json.loads(Path(path).read_text(encoding="utf-8")) if path else {}
check("واجب: التمارين محفوظة بالترتيب", data.get("exercises") == [1, 2], data)
check("واجب: عنوان كل تمرين محفوظ",
      data.get("titles") == [exercises.EXERCISES[0]["title"], exercises.EXERCISES[1]["title"]],
      data.get("titles"))

again, error = classroom.create("واجب1", ["1"], folder=str(work / "فصل"))
check("واجب: مش بيغطي واجب موجود", again is None and "بالفعل" in error, error)

bad, error = classroom.create("واجب2", ["999"], folder=str(work / "فصل"))
check("واجب: تمرين مش موجود بيترفض بالسبب", bad is None and "999" in error, error)

bad, error = classroom.create("واجب3", [], folder=str(work / "فصل"))
check("واجب: من غير تمارين بيترفض", bad is None and "التمارين" in error, error)

# --- submissions ----------------------------------------------------------------
right = work / "حل-صح"
right.mkdir()
(right / "1.apl").write_text(exercises.EXERCISES[0]["starter"], encoding="utf-8")
(right / "2.apl").write_text(exercises.EXERCISES[1]["starter"], encoding="utf-8")
wrong = work / "حل-غلط"
wrong.mkdir()
(wrong / "1.apl").write_text('اطبع "حاجة غلط"\n', encoding="utf-8")
(wrong / "2.apl").write_text('اطبع "حاجة غلط"\n', encoding="utf-8")
partial = work / "حل-ناقص"
partial.mkdir()
(partial / "1.apl").write_text(exercises.EXERCISES[0]["starter"], encoding="utf-8")
single = work / "حل-ملف-واحد.apl"
single.write_text(exercises.EXERCISES[0]["starter"], encoding="utf-8")

good, error = classroom.submit("واجب1", "سارة", str(right), folder=str(work / "فصل"))
check("تسليم: حل صح بياخد الدرجة الكاملة",
      good is not None and (good["score"], good["total"]) == (2, 2), (error, good))

bad, error = classroom.submit("واجب1", "عمر", str(wrong), folder=str(work / "فصل"))
check("تسليم: حل غلط بياخد صفر", bad is not None and bad["score"] == 0, (error, bad))
check("تسليم: الغلط بيقول أول فرق",
      bad is not None and all(item["message"] for item in bad["results"]), bad)

bad, error = classroom.submit("واجب1", "سارة", str(partial), folder=str(work / "فصل"))
check("تسليم: تمرين ناقص بيترفض بالاسم", bad is None and "2.apl" in error, error)

bad, error = classroom.submit("واجب1", "سارة", str(single), folder=str(work / "فصل"))
check("تسليم: ملف واحد لواجب فيه تمرينين بيترفض ويشرح",
      bad is None and "مجلد" in error and "1.apl" in error, error)

bad, error = classroom.submit("مش-موجود", "سارة", str(right), folder=str(work / "فصل"))
check("تسليم: واجب مش موجود بيترفض", bad is None and "مفيش واجب" in error, error)

bad, error = classroom.submit("واجب1", "سارة", str(work / "مفيش"), folder=str(work / "فصل"))
check("تسليم: ملف مش موجود بيترفض", bad is None and "مفيش ملف" in error, error)

bad, error = classroom.submit("واجب1", "  ", str(right), folder=str(work / "فصل"))
check("تسليم: من غير اسم طالب بيترفض", bad is None and "الطالب" in error, error)

records = classroom.submissions(str(work / "فصل"), "واجب1")
check("تقرير: التسليمين محفوظين", len(records) == 2, [r.get("student") for r in records])
rows = classroom.report_rows(records)
check("تقرير: صف لكل طالب بدرجته",
      [(r[0], r[1], r[2]) for r in rows] == [("سارة", 2, 2), ("عمر", 0, 2)], rows)
check("تقرير: الغلط بيظهر بأرقام التمارين", rows[1][3] == "1، 2", rows)

# --- the command ----------------------------------------------------------------
result = run_cli("واجب", "اعمل", "واجب2", "--تمارين", "1", "--مجلد", str(work / "فصل2"))
check("أمر: واجب اعمل بيشتغل", result.returncode == 0 and "واجب2" in clean_text(result.stdout),
      result.stdout + result.stderr)
check("أمر: واجب اعمل بيقول إزاي الطالب يسلّم",
      "عمار واجب سلّم" in clean_text(result.stdout) and ".apl" in clean_text(result.stdout),
      clean_text(result.stdout))

result = run_cli("واجب", "سلّم", "واجب1", "--طالب", "ليلى", "--حل", str(right),
                 "--مجلد", str(work / "فصل"))
check("أمر: واجب سلّم بيطبع الدرجة",
      result.returncode == 0 and "2/2" in clean_text(result.stdout),
      result.stdout + result.stderr)

result = run_cli("واجب", "تقرير", "واجب1", "--مجلد", str(work / "فصل"))
out = clean_text(result.stdout)
check("أمر: تقرير بيطبع جدول الفصل",
      result.returncode == 0 and "ليلى" in out and "عمر" in out and "سارة" in out,
      out + result.stderr)
check("أمر: تقرير بيطبع متوسط الفصل", "متوسط الفصل" in out, out)

result = run_cli("واجب", "صحّح", "واجب1", "--مجلد", str(work / "فصل"))
check("أمر: صحّح بيطبع درجة كل طالب",
      result.returncode == 0 and clean_text(result.stdout).count("/2") == 3,
      result.stdout + result.stderr)

result = run_cli("واجب", "تقرير", "مش-موجود", "--مجلد", str(work / "فصل"))
check("أمر: واجب مش موجود بيرجع بكود فشل", result.returncode != 0, result.stdout)

result = run_cli("مساعدة")
check("مساعدة: فيها سطر الواجب", "عمار واجب" in clean_text(result.stdout),
      clean_text(result.stdout)[:800])

# --- offline, files only ---------------------------------------------------------
names = sorted(p.name for p in (work / "فصل" / "واجب1").rglob("*"))
check("مجلد: الواجب والتسليمات ملفات بس",
      names == sorted(["تسليمات", "واجب.json", "ليلى.json", "عمر.json", "سارة.json"]), names)
check("مجلد: مفيش أي حاجة غير الملفات (مفيش قاعدة بيانات ولا سيرفر)",
      not list((work / "فصل" / "واجب1").rglob("*.db")), names)
source = Path(classroom.__file__).read_text(encoding="utf-8")
check("كود: مفيش شبكة ولا سيرفر",
      not any(word in source for word in ("socket", "urllib", "http", "requests", "flask")),
      "classroom.py بستخدم حاجة شبكة")

print()
if FAILURES:
    print(f"FAILED ({len(FAILURES)}): " + "، ".join(FAILURES))
    raise SystemExit(1)
print("كل الفحوص نجحت")

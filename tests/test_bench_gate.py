"""بوابة الأداء: المقارنة بأساس محفوظ والفشل لما يبطأ.

Usage:  python tests/test_bench_gate.py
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

from core.apps.bench import baseline_from_results, gate, load_baseline  # noqa: E402

work = Path(tempfile.mkdtemp(prefix="apl-bench-gate-"))
env = {**os.environ, "APL_HOME": str(work / "home"), "HOME": str(work / "home"),
       "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:700]))
    if not condition:
        FAILURES.append(name)


def clean(text):
    for mark in "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f":
        text = text.replace(mark, "")
    return text


rows = [
    {"id": "a", "name": "أ", "ok": True, "ratio": 2.5},
    {"id": "b", "name": "ب", "ok": True, "ratio": 1.0},
    {"id": "c", "name": "ج", "ok": True, "ratio": 3.0},
    {"id": "d", "name": "د", "ok": False, "ratio": 0.0},
]
baseline = {"a": 2.0, "b": 1.0}

slow, fresh = gate(rows, baseline, 0.20)
check("اختبار بطّأ 25% بيتحسب بطيء", [item["id"] for item in slow] == ["a"], slow)
check("تغيّر أقل من الحد مش بيتحسب", all(item["id"] != "b" for item in slow), slow)
check("اختبار مش في الأساس بيتحسب جديد مش فشل",
      fresh == ["ج"] and all(item["id"] != "c" for item in slow), (slow, fresh))
check("اختبار فاشل مش بيدخل الحساب", all(item["id"] != "d" for item in slow) and "د" not in fresh,
      (slow, fresh))

slow, _ = gate(rows, {"a": 2.0, "b": 1.0, "c": 3.2}, 0.60)
check("الحد الأعلى بيسيب الاختبار يعدي", slow == [], slow)

payload = baseline_from_results(rows)
check("ملف الأساس بياخد الاختبارات الناجحة بس",
      [row["id"] for row in payload["tests"]] == ["a", "b", "c"], payload)

missing = work / "مفيش.json"
check("أساس مش موجود بيرجع فاضي", load_baseline(missing) == {}, load_baseline(missing))
as_list = work / "list.json"
as_list.write_text(json.dumps([{"id": "a", "ratio": 1.5}]), encoding="utf-8")
check("أساس بصيغة قايمة بيتقرا", load_baseline(as_list) == {"a": 1.5}, load_baseline(as_list))

ci_baseline = load_baseline(ROOT / "data" / "bench-baseline-ci.json")
local_baseline = load_baseline(ROOT / "data" / "bench-baseline.json")
check("أساس الـCI فيه نفس الاختبارات اللي في أساس جهاز المطوّر",
      set(ci_baseline) == set(local_baseline) and len(ci_baseline) == 30,
      (len(ci_baseline), sorted(set(local_baseline) - set(ci_baseline))))

impossible = work / "impossible.json"
real = json.loads((ROOT / "data" / "bench-baseline.json").read_text(encoding="utf-8"))
for row in real["tests"]:
    row["ratio"] = row["ratio"] / 2
impossible.write_text(json.dumps(real, ensure_ascii=False), encoding="utf-8")
done = subprocess.run([sys.executable, str(APL), "قياس", "--cli", "1", "--فقط", "fib,closure",
                       "--أساس", str(impossible), "--حد", "20"], capture_output=True, text=True, encoding="utf-8",
                      errors="replace", env=env, cwd=str(ROOT), timeout=300)
out = clean(done.stdout + done.stderr)
check("البوابة بتفشل على أساس مستحيل", done.returncode == 1 and "فشلت" in out, out[-500:])

lenient = work / "lenient.json"
for row in real["tests"]:
    row["ratio"] = row["ratio"] * 10
lenient.write_text(json.dumps(real, ensure_ascii=False), encoding="utf-8")
done = subprocess.run([sys.executable, str(APL), "قياس", "--cli", "1", "--فقط", "fib,closure",
                       "--أساس", str(lenient), "--حد", "20"], capture_output=True, text=True, encoding="utf-8",
                      errors="replace", env=env, cwd=str(ROOT), timeout=300)
out = clean(done.stdout + done.stderr)
check("البوابة بتعدي لما مفيش تباطؤ", done.returncode == 0 and "عدّت" in out, out[-500:])

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)

"""بيئة القياس مثبّتة: صورة الرانر اللي الأرقام اتقاست عليها مش بتتحرك لوحدها.

سقف Pyrefly (496 خطأ / 67 تحذير) مش رقم في الفراغ: Pyrefly بيحلل حسب الحزم
اللي يقدر يستوردها من البيئة، فصورة رانر بتضيف أو تشيل حزمة بتحرّك الرقم من
غير سطر كود واحد. نفس الكلام على بوابة الأداء: الحد 20% والضوضاء اتظبطوا على
صورة بعينها.

الفحص ده بيمنع الحركة الصامتة:

1. الـworkflow اللي بيغذّي سقف محفوظ بيسمّي صورة بإصدارها (ubuntu-26.04)،
   مش `-latest`.
2. إصدار بايثون مثبّت في نفس الـworkflows.
3. الصورة اللي في الـworkflow هي نفسها اللي مكتوبة في .github/pyrefly-baseline.json
   في measured_where، وإصدار Pyrefly في السقف هو نفس اللي في
   .github/pyrefly-requirements.txt.

يعني تغيير الصورة أو الأداة بيبقى قرار مقصود: حد بيعدّل الـworkflow والسقف
مع بعض، مش رقم بيتغيّر في نص الليل.

Usage:  python tests/test_pinned_analysis_env.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

#: الـworkflows اللي أرقامها بتتحفظ كأساس في الريبو.
PINNED = {
    "pyrefly": ROOT / ".github" / "workflows" / "pyrefly.yml",
    "performance": ROOT / ".github" / "workflows" / "performance.yml",
}

RUNNER = re.compile(r"^\s*runs-on:\s*(\S+)\s*$", re.MULTILINE)
PYTHON = re.compile(r'python-version:\s*"?([0-9.]+)"?')

failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:500]))
    failures += 0 if ok else 1


def read(path):
    return path.read_text(encoding="utf-8")


def main() -> int:
    images = {}
    for label, path in PINNED.items():
        if not path.is_file():
            check("الـworkflow موجود: %s" % label, False, str(path))
            continue
        text = read(path)
        found = RUNNER.findall(text)
        # 26 Dec: كان بيلزم صورة واحدة بالظبط في الـworkflow. أداء بقى فيه job تاني
        # (notify-failure) بيبعت إنذار لما المسح الليلي يفشل، فبقى فيه أكتر من
        # runs-on. اللي يهم مش العدد: إن كل job بيسكّت صورة بإصدارها، وإنهم كلهم
        # على نفس الصورة عشان القياس يفضل على نفس الجهاز.
        check("%s كل job بيسكّت صورة رانر" % label, bool(found), found)
        image = found[0] if found else ""
        images[label] = image
        check("%s كل الـjobs على نفس الصورة" % label, len(set(found)) == 1, found)
        check("%s مش -latest" % label, bool(found) and all(i != "ubuntu-latest" for i in found), found)
        check("%s كل صورة بإصدارها" % label, bool(found) and all(re.fullmatch(r"ubuntu-\d+\.\d+", i) for i in found), found)
        versions = set(PYTHON.findall(text))
        check("%s بايثون مثبّت" % label, versions == {"3.11"}, versions)

    baseline_path = ROOT / ".github" / "pyrefly-baseline.json"
    baseline = json.loads(read(baseline_path))
    where = baseline.get("measured_where", "")
    check("السقف بيقول فين اتقاس", "CI" in where, where)
    pyrefly_image = images.get("pyrefly", "")
    check("صورة الـworkflow هي اللي في السقف", bool(pyrefly_image) and pyrefly_image in where,
          "%s مش في «%s»" % (pyrefly_image, where))
    check("السقف بيقول إن الصورة مثبّتة", "مثبّت" in where or "مثبّت" in baseline.get("note", ""),
          where)

    requirements = read(ROOT / ".github" / "pyrefly-requirements.txt")
    pinned_tool = re.search(r"^pyrefly==([0-9.]+)", requirements, re.MULTILINE)
    check("إصدار Pyrefly في الملفات", bool(pinned_tool), requirements[:200])
    check("إصدار Pyrefly في السقف زي المثبّت",
          bool(pinned_tool) and pinned_tool.group(1) == baseline.get("tool_version"),
          "%s != %s" % (pinned_tool.group(1) if pinned_tool else "?", baseline.get("tool_version")))
    check("تسطيب Pyrefly ببصمة", "--require-hashes" in read(PINNED["pyrefly"])
          and "--hash=sha256:" in requirements, "التسطيب مش مثبّت ببصمة")

    print()
    print("كله نجح" if failures == 0 else "%d فشل" % failures)
    return 1 if failures != 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())

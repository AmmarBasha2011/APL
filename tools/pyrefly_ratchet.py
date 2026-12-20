#!/usr/bin/env python3
"""بوابة فحص الأنواع: Pyrefly بسقف محفوظ في الريبو.

    python tools/pyrefly_ratchet.py            # يقيس ويقارن بالسقف (بيفشل لو زاد)
    python tools/pyrefly_ratchet.py --log f    # نفس الحاجة، ويسيب الخرج الكامل في f
    python tools/pyrefly_ratchet.py --print    # يطبع الأرقام بس (للتحديث اليدوي)
    python tools/pyrefly_ratchet.py --update   # يكتب السقف من القياس الحالي

ليه سقف مش بوابة على الصفر: على الريبو ده فيه ديون أنواع قديمة (٤٩١ خطأ و٧٣ تحذير
وقت ما البوابة اتكتبت). بوابة على الصفر كانت هتقفل كل PR لحد ما حملة تنظيف تخلص،
وده بيخلّي الفحص يتشال بدل ما يتصلح. السقف بيعمل العكس: الدين القديم مسجّل ومسموح،
وأي زيادة جديدة بتفشل الـCI، فالرقم بينزل مع الوقت ومابيزيدش.

السقف مقاس في المكان اللي البوابة بتشتغل فيه (CI)، مش على جهاز المطوّر: Pyrefly
بيحلل حسب الحزمة اللي يقدر يستوردها، فالأرقام بتفرق شوية بين بيئة وبيئة. الرقم
اللي بيفشل هو رقم CI، وده اللي مسجّل في السقف.

الصيغة اللي بيتقرا منها: Pyrefly بيطبع في الآخر سطر زي

    INFO 491 errors (73 warnings)

والسقف في `.github/pyrefly-baseline.json`، وفيه كمان إصدار الأداة اللي اتقاس بيه،
عشان ترقية Pyrefly تبقى قرار مقصود مش رقم بيتغيّر لوحده.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASELINE = ROOT / ".github" / "pyrefly-baseline.json"
REQUIREMENTS = ROOT / ".github" / "pyrefly-requirements.txt"

SUMMARY = re.compile(r"INFO\s+(\d+)\s+errors?\s+\((\d+)\s+warnings?\)")

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")


def pinned_version():
    """إصدار Pyrefly المثبّت في .github/pyrefly-requirements.txt."""
    for line in REQUIREMENTS.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("pyrefly=="):
            return line.split("==", 1)[1].split()[0].rstrip("\\").strip()
    return ""


def _cli_arg(value):
    """قيمة جايه من سطر أوامر المطوّر، زي --log و--from-log.

    مش دخل من الشبكة ولا من مستخدم: اللي بيشغّل الأداة هو اللي بيحدد المسار
    بنفسه، وكل أدوات tools/ بتاخد مسارات خرج كده (build_health --out مثلًا).
    """
    return value


def counts_from(output):
    """(أخطاء، تحذيرات) من خرج Pyrefly، أو None لو مفيش سطر ملخص."""
    found = SUMMARY.findall(output)
    if not found:
        return None
    errors, warnings = found[-1]
    return int(errors), int(warnings)


def measure(log_path=None):
    """يشغّل Pyrefly ويرجّع (أخطاء، تحذيرات، الخرج الكامل)."""
    done = subprocess.run([sys.executable, "-m", "pyrefly", "check"],
                          cwd=str(ROOT), capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    output = (done.stdout or "") + (done.stderr or "")
    if log_path:
        Path(_cli_arg(log_path)).write_text(output, encoding="utf-8")
    counts = counts_from(output)
    if counts is None:
        print("مش لاقي سطر ملخص من Pyrefly في الخرج. الخرج:")
        print(output[-2000:])
        raise SystemExit(2)
    return counts[0], counts[1], output


def load_baseline():
    return json.loads(BASELINE.read_text(encoding="utf-8"))


def save_baseline(errors, warnings, reason=""):
    data = load_baseline()
    head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=str(ROOT),
                          capture_output=True, text=True).stdout.strip()
    data.update({
        "errors": errors,
        "warnings": warnings,
        "tool": "pyrefly",
        "tool_version": pinned_version(),
        "measured_at": datetime.date.today().isoformat(),
        "commit": head,
    })
    if reason:
        data["note"] = reason
    BASELINE.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("اتكتب السقف: %d خطأ، %d تحذير (على %s)" % (errors, warnings, head or "HEAD"))


def compare(errors, warnings, baseline):
    """قائمة الزيادات اللي تفشل البوابة."""
    problems = []
    if errors > baseline["errors"]:
        problems.append("أخطاء الأنواع زادت من %d لـ%d" % (baseline["errors"], errors))
    if warnings > baseline["warnings"]:
        problems.append("التحذيرات زادت من %d لـ%d" % (baseline["warnings"], warnings))
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", help="مسار يتحفظ فيه خرج Pyrefly الكامل")
    parser.add_argument("--from-log", dest="from_log",
                        help="اقرا الأرقام من خرج Pyrefly محفوظ بدل ما تشغّل الأداة "
                             "(بيفيد في CI اللي مش فيه pyrefly، وفي إعادة قراءة تقرير)")
    parser.add_argument("--print", dest="print_only", action="store_true",
                        help="اطبع الأرقام بس، من غير مقارنة")
    parser.add_argument("--update", action="store_true", help="اكتب السقف من القياس الحالي")
    parser.add_argument("--reason", default="", help="سبب تحديث السقف (مع --update)")
    args = parser.parse_args(argv)

    if args.from_log:
        saved = Path(_cli_arg(args.from_log)).read_text(encoding="utf-8", errors="replace")
        counts = counts_from(saved)
        if counts is None:
            print("مفيش سطر ملخص في الملف: %s" % args.from_log)
            return 2
        errors, warnings = counts
    else:
        errors, warnings, _ = measure(args.log)
    baseline = load_baseline()
    print("Pyrefly: %d خطأ، %d تحذير. السقف: %d خطأ، %d تحذير."
          % (errors, warnings, baseline["errors"], baseline["warnings"]))

    if args.update:
        save_baseline(errors, warnings, args.reason)
        return 0
    if args.print_only:
        return 0

    problems = compare(errors, warnings, baseline)
    if problems:
        for line in problems:
            print("::error::" + line)
        # الرقمين مع بعض، ومكان قياس السقف، عشان اللي بيصلّح يشوف الفرق من غير
        # ما يدوّر: السقف مربوط بالبيئة كمان، وتحديث صورة الرانر بيحرّك الرقم.
        print("المقاس دلوقتي: %d خطأ، %d تحذير. السقف: %d خطأ، %d تحذير (%s، كوميت %s)."
              % (errors, warnings, baseline["errors"], baseline["warnings"],
                 baseline.get("measured_where", "مكان القياس مش مسجّل"),
                 baseline.get("commit", "?")))
        print("لو الزيادة صغيرة وموزّعة على ملفات كتير، أو في كود ملمستهوش، شك في تغيّر "
              "بيئة الرانر قبل ما تدوّر على أخطاء جديدة: قارن الرقمين فوق.")
        print("صلّح الزيادة، أو ارفع السقف في .github/pyrefly-baseline.json بسبب مكتوب "
              "في نفس التغيير (tools/pyrefly_ratchet.py --update --reason \"...\").")
        return 1
    print("الفحص تمام: مفيش زيادة عن السقف.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

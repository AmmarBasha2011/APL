#!/usr/bin/env python3
"""بوابة فحص الأنواع: Pyrefly بسقف محفوظ في الريبو.

    python tools/pyrefly_ratchet.py                  # يقيس ويقارن بالسقف
    python tools/pyrefly_ratchet.py > report.txt     # نفس الحاجة، والتقرير في ملف
    python tools/pyrefly_ratchet.py --from-stdin < report.txt   # يقرا تقرير محفوظ
    python tools/pyrefly_ratchet.py --print          # يطبع الأرقام بس
    python tools/pyrefly_ratchet.py --update         # يكتب السقف من القياس الحالي

ليه سقف مش بوابة على الصفر: على الريبو ده فيه ديون أنواع قديمة (٤٩١ خطأ و٧٣ تحذير
وقت ما البوابة اتكتبت). بوابة على الصفر كانت هتقفل كل PR لحد ما حملة تنظيف تخلص،
وده بيخلّي الفحص يتشال بدل ما يتصلح. السقف بيعمل العكس: الدين القديم مسجّل ومسموح،
وأي زيادة جديدة بتفشل الـCI، فالرقم بينزل مع الوقت ومابيزيدش.

السقف مقاس في المكان اللي البوابة بتشتغل فيه (CI)، مش على جهاز المطوّر: Pyrefly
بيحلل حسب الحزمة اللي يقدر يستوردها، فالأرقام بتفرق شوية بين بيئة وبيئة. الرقم
اللي بيفشل هو رقم CI، وده اللي مسجّل في السقف.

الصيغة اللي بيتقرا منها: Pyrefly بيطبع في الآخر سطر زي

    INFO 491 errors (73 warnings)
    INFO 502 errors (67 warnings, 17 suppressed)   # لما يبقى فيه قمع

الرقم اللي البوابة بتحرسه هو الأولين. عدد المقموع بيتطبع في سطر الحكم عشان
القمع يفضل ظاهر، لكنه مش داخل في المقارنة (مفيش سقف ليه لحد الآن).

والسقف في `.github/pyrefly-baseline.json`، وفيه كمان إصدار الأداة اللي اتقاس بيه،
عشان ترقية Pyrefly تبقى قرار مقصود مش رقم بيتغيّر لوحده.
"""
from __future__ import annotations

import argparse
import datetime
import io
import json
import re
import subprocess
import sys
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASELINE = ROOT / ".github" / "pyrefly-baseline.json"
REQUIREMENTS = ROOT / ".github" / "pyrefly-requirements.txt"

# Pyrefly بيزوّد «, N suppressed» جوه القوسين لما يبقى فيه قمع بـ
# تعليق pyrefly ignore. السطر ده كان بيفشل الأداة نفسها (exit 2،
# «مش لاقي سطر ملخص») قبل ما الصيغة تتظبط، فالقمع كان بيكسر البوابة
# بدل ما يعدّي منها.
SUMMARY = re.compile(
    r"INFO\s+(\d+)\s+errors?\s+\((\d+)\s+warnings?"
    r"(?:,\s*(\d+)\s+suppressed)?\)"
)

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


def counts_from(output):
    """(أخطاء، تحذيرات) من خرج Pyrefly، أو None لو مفيش سطر ملخص."""
    found = SUMMARY.findall(output)
    if not found:
        return None
    errors, warnings, _suppressed = found[-1]
    return int(errors), int(warnings)


def suppressed_from(output):
    """عدد الأخطاء المقموعة بتعليق pyrefly ignore في آخر سطر ملخص."""
    found = SUMMARY.findall(output)
    if not found:
        return 0
    return int(found[-1][2] or 0)


def measure():
    """يشغّل Pyrefly ويرجّع (أخطاء، تحذيرات، الخرج الكامل).

    الخرج الكامل بيطلع على stdout، فـCI بيحفظه بـ`> pyrefly-report.txt` بدل ما
    الأداة تاخد مسار ملف. مفيش مسار خرج هنا عن قصد: الأداة بتتقري من أنبوب،
    والـworkflow هو اللي بيقرر الملف فين.
    """
    done = subprocess.run([sys.executable, "-m", "pyrefly", "check"],
                          cwd=str(ROOT), capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    output = (done.stdout or "") + (done.stderr or "")
    sys.stdout.write(output)
    counts = counts_from(output)
    if counts is None:
        print("مش لاقي سطر ملخص من Pyrefly في الخرج. الخرج:")
        print(output[-2000:])
        raise SystemExit(2)
    return counts[0], counts[1], output


def load_baseline():
    return json.loads(BASELINE.read_text(encoding="utf-8"))


def save_baseline(errors, warnings, reason="", suppressed=None):
    data = load_baseline()
    head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=str(ROOT),
                          capture_output=True, text=True).stdout.strip()
    data.update({
        "errors": errors,
        "warnings": warnings,
        **({"suppressed": suppressed} if suppressed is not None else {}),
        "tool": "pyrefly",
        "tool_version": pinned_version(),
        "measured_at": datetime.date.today().isoformat(),
        "commit": head,
    })
    if reason:
        data["note"] = reason
    BASELINE.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("اتكتب السقف: %d خطأ، %d تحذير، %d مقموع (على %s)"
          % (errors, warnings, suppressed if suppressed is not None else -1, head or "HEAD"))


def compare(errors, warnings, baseline, suppressed=None, bad_ignores=()):
    """قائمة الزيادات اللي تفشل البوابة.

    `suppressed` بيعدّ الأخطاء المقموعة بتعليق pyrefly ignore. ليه سقف؟ لأن
    القمع من غير سقف بيلغي البوابة: تقمع خطأ جديد، الرقم يفضل ثابت، والفحص
    يعدّي. السقف بيتحرك مع الرقم في الاتجاهين (زي سقف الأخطاء).
    """
    problems = []
    if errors > baseline["errors"]:
        problems.append("أخطاء الأنواع زادت من %d لـ%d" % (baseline["errors"], errors))
    if warnings > baseline["warnings"]:
        problems.append("التحذيرات زادت من %d لـ%d" % (baseline["warnings"], warnings))
    if suppressed is not None and "suppressed" in baseline:
        if suppressed > baseline["suppressed"]:
            problems.append("المقموع زاد من %d لـ%d" % (baseline["suppressed"], suppressed))
    for where in bad_ignores:
        problems.append("قمع على سطر مش استيراد PySide6: %s" % where)
    return problems


# القمع مسموح على سطر استيراد PySide6 بس: PySide6 مش منزّل في مهمة الفحص،
# فاستيراده مش قابل للحل هناك. أي قمع على سطر تاني = خطأ في البوابة.
IGNORE_MARK = re.compile(r"pyrefly:\s*ignore")
IGNORE_ALLOWED = re.compile(r"^\s*(?:from|import)\s+PySide6\b.*#\s*pyrefly:\s*ignore\[missing-import\]")


def bad_ignores(root=None):
    """سطور فيها قمع ومش استيراد PySide6، في صيغة `مسار:سطر`."""
    root = Path(root or ROOT)
    found = []
    for path in sorted(root.rglob("*.py")):
        rel = path.relative_to(root)
        if rel.parts and rel.parts[0] in (".git", "frozen"):
            continue
        try:
            text = path.read_text(encoding="utf-8")
            lines = text.splitlines()
            tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
        except (OSError, UnicodeDecodeError, tokenize.TokenError, IndentationError):
            continue
        # تعليقات بس: العلامة ممكن تتكتب جوه دوكسترينج أو نص في اختبار، وده مش قمع.
        for token in tokens:
            if token.type != tokenize.COMMENT or not IGNORE_MARK.search(token.string):
                continue
            number = token.start[0]
            line = lines[number - 1] if number <= len(lines) else ""
            if not IGNORE_ALLOWED.match(line):
                found.append("%s:%d" % (rel.as_posix(), number))
    return found


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-stdin", dest="from_stdin", action="store_true",
                        help="اقرا خرج Pyrefly من الأنبوب بدل ما تشغّل الأداة "
                             "(بيفيد في الاختبارات، وفي إعادة قراءة تقرير محفوظ)")
    parser.add_argument("--print", dest="print_only", action="store_true",
                        help="اطبع الأرقام بس، من غير مقارنة")
    parser.add_argument("--update", action="store_true", help="اكتب السقف من القياس الحالي")
    parser.add_argument("--reason", default="", help="سبب تحديث السقف (مع --update)")
    args = parser.parse_args(argv)

    if args.from_stdin:
        saved = sys.stdin.read()
        counts = counts_from(saved)
        if counts is None:
            print("مفيش سطر ملخص في اللي جاي على الأنبوب.")
            return 2
        errors, warnings = counts
        suppressed = suppressed_from(saved)
    else:
        errors, warnings, output = measure()
        suppressed = suppressed_from(output)
    baseline = load_baseline()
    print("Pyrefly: %d خطأ، %d تحذير، %d مقموع. السقف: %d خطأ، %d تحذير."
          % (errors, warnings, suppressed, baseline["errors"], baseline["warnings"]))

    if args.update:
        save_baseline(errors, warnings, args.reason, suppressed)
        return 0
    if args.print_only:
        return 0

    ignores = bad_ignores()
    problems = compare(errors, warnings, baseline, suppressed, ignores)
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
        print("بتشغّل محليًا؟ الأرقام هتفرق عن CI شوية (السقف مقاس هناك)؛ "
              "--print بيطبع الأرقام من غير بوابة.")
        print("صلّح الزيادة، أو ارفع السقف في .github/pyrefly-baseline.json بسبب مكتوب "
              "في نفس التغيير (tools/pyrefly_ratchet.py --update --reason \"...\").")
        return 1
    print("الفحص تمام: مفيش زيادة عن السقف.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

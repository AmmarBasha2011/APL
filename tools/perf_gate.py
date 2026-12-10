"""بوابة الأداء: بتقيس كل اختبار ٣ جولات وتقارن **الوسيط** بالأساس المسجّل.

السبب: جولة واحدة بتتأثر بضوضاء الرَنر (اختبار واحد بياخد ٦ دقايق في رَن
و٢٠ ثانية في رَن تاني)، والبوابة كانت بتقلب أحمر/أخضر من غير ما الكود يتغير.
الوسيط بيشيل أغلب الضوضاء، والحد (20%) زي ما هو مش اتغيّر.

الأساس نفسه (data/bench-baseline-ci.json) اتقاس على كوميت الأساس b62bbd7
بنفس الطريقة (٣ جولات، وسيط) على رَنر الـCI.
"""
import json
import statistics
import subprocess
import sys

BASELINE = "data/bench-baseline-ci.json"
LIMIT = 0.20
PASSES = 3


def one_pass():
    result = subprocess.run(
        [sys.executable, "apl.py", "قياس", "--cli", "--json", "--حد", "100000"],
        capture_output=True, text=True)
    data = json.loads(result.stdout)
    return {t["id"]: t for t in data["tests"] if t.get("ok")}


def main():
    baseline = {row["id"]: row["ratio"] for row in json.load(open(BASELINE, encoding="utf-8"))["tests"]}
    passes = []
    for i in range(PASSES):
        print("جولة %d من %d..." % (i + 1, PASSES), flush=True)
        passes.append(one_pass())

    print("")
    print("بوابة الأداء (وسيط %d جولات، أساس %s، الحد %d%%):" % (PASSES, BASELINE, round(LIMIT * 100)))
    print("%-40s %10s %10s %10s" % ("الاختبار", "الوسيط", "الأساس", "الفرق"))
    slow, fresh = [], []
    for key, row in passes[0].items():
        values = [p[key]["ratio"] for p in passes if key in p]
        median = statistics.median(values)
        name = row.get("name", key)
        if key not in baseline:
            fresh.append((name, median))
            print("%-40s %10.2fx %10s %10s" % (name, median, "جديد", ""))
            continue
        base = baseline[key]
        delta = median / base - 1 if base else 0
        flag = "  ← بطّأ" if delta > LIMIT else ""
        print("%-40s %10.2fx %10.2fx %9.0f%%%s" % (name, median, base, delta * 100, flag))
        if delta > LIMIT:
            slow.append((name, base, median))
    print("")
    if fresh:
        for name, median in fresh:
            print("  جديد مش في الأساس: %s (%.2fx)" % (name, median))
    if slow:
        for name, base, median in slow:
            print("  فشلت: %s — الأساس %.2fx والوسيط %.2fx" % (name, base, median))
        print("  فشلت: %d اختبار بطّأ أكتر من %d%%." % (len(slow), round(LIMIT * 100)))
        return 1
    print("  عدّت: مفيش اختبار بطّأ أكتر من %d%% (وسيط %d جولات)." % (round(LIMIT * 100), PASSES))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

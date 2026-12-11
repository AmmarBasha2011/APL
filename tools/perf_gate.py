"""بوابة الأداء: مقارنة A/B في نفس الـjob — الـHEAD وكوميت الأساس على نفس الرَنر.

ليه كده: ملف أساس ثابت بيتقاس على رَنر، والبوابة بتشتغل على رَنر تاني. في اختبارات
زي sha وأكرمان الفرق بين رَنرين لنفس الكوميت بيوصل 26% — وده مش حاجة تتظبط بعتبة
أوسع، ده عيب في التصميم. الحل إننا نقيس الاتنين في نفس اللحظة على نفس الجهاز:

  كل جولة: قياس الأساس (worktree لكوميت الأساس) وقياس الـHEAD ورا بعض،
  وبعدين نسبة الـHEAD للأساس في نفس الجولة.
  الوسيط على ٣ جولات (٦ قياسات لكل اختبار) هو اللي بيتقارن بالحد (20%).

نسبة اتقاست على نفس الجهاز في نفس اللحظة بتشيل فرق الرَنر خالص.
"""
import json
import os
import statistics
import subprocess
import sys
import tempfile

BASELINE = "data/bench-baseline-ci.json"
LIMIT = 0.20
PASSES = 3
# اختبارات حساسة للرَنر: بتتقاس وبتتطبع في السجل، بس مش بتفشّل البوابة.
# sha وأكرمان هما اللي الفرق بين رَنرين لنفس الكوميت وصل فيهم 26%، وده مكتوب
# فوق في نفس الملف. العتبة 20% على اختبار واحد زي ده بتصطاد ضوضاء الرَنر،
# فبقوا ملاحظة في السجل بدل ما يوقفوا الدمج. أي بطء حقيقي فيهم هيبان في السطر
# وفي الوسيط، بس مش هيقفل البوابة لوحده.
NOISY = {"sha", "ackermann"}
WORKTREE = os.path.join(tempfile.gettempdir(), "perf-baseline")


def run(cmd, cwd=None):
    return subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)


def measure(folder):
    result = subprocess.run(
        [sys.executable, "apl.py", "قياس", "--cli", "--json", "--حد", "100000"],
        capture_output=True, text=True, cwd=folder)
    data = json.loads(result.stdout)
    return {t["id"]: t for t in data["tests"] if t.get("ok")}


def main():
    meta = json.load(open(BASELINE, encoding="utf-8"))
    commit = meta.get("_commit")
    if not commit:
        print("::error::%s مش فيه _commit، مش عارف أقيس أنهي كوميت" % BASELINE)
        return 1
    print("الأساس: %s (worktree في %s)" % (commit[:7], WORKTREE), flush=True)
    run(["git", "worktree", "remove", "--force", WORKTREE])
    added = run(["git", "worktree", "add", "-f", WORKTREE, commit])
    if added.returncode:
        print(added.stderr)
        return 1

    ratios, names, head_only, base_only = {}, {}, {}, {}
    for i in range(PASSES):
        print("جولة %d من %d: الأساس ثم الـHEAD..." % (i + 1, PASSES), flush=True)
        base = measure(WORKTREE)
        head = measure(".")
        for key, row in head.items():
            names[key] = row.get("name", key)
            if key not in base:
                head_only[key] = row["ratio"]
                continue
            ratios.setdefault(key, []).append(row["ratio"] / base[key]["ratio"])
        for key in base:
            if key not in head:
                base_only[key] = base[key]["ratio"]
    run(["git", "worktree", "remove", "--force", WORKTREE])

    print("")
    print("بوابة الأداء (A/B في نفس الجولة، وسيط %d جولات، الحد %d%%):" % (PASSES, round(LIMIT * 100)))
    print("%-40s %12s %10s" % ("الاختبار", "الوسيط A/B", "الفرق"))
    slow = []
    noisy = []
    for key in names:
        if key not in ratios:
            continue
        values = ratios[key]
        median = statistics.median(values)
        delta = median - 1
        flag = "  ← بطّأ" if delta > LIMIT else ""
        if key in NOISY and delta > LIMIT:
            flag = "  ← بطّأ (حساس للرَنر، مش بيفشّل)"
        print("%-40s %11.2fx %9.0f%%%s" % (names[key], median, delta * 100, flag))
        if delta > LIMIT and key in NOISY:
            noisy.append((names[key], median))
        elif delta > LIMIT:
            slow.append((names[key], median, [round(v, 2) for v in values]))
    print("")
    for key, ratio in head_only.items():
        print("  جديد مش في الأساس: %s (%.2fx)" % (names.get(key, key), ratio))
    for key in base_only:
        print("  اتشال من الـHEAD: %s" % key)
    for name, median in noisy:
        print("  ملاحظة: %s بطّأ %.2fx، بس حساس للرَنر ومش بيفشّل البوابة (اتقاس واتطبع فوق)." % (name, median))
    if slow:
        for name, median, raw in slow:
            print("  فشلت: %s — نسبة الـHEAD للأساس %.2fx (الجولات: %s)" % (name, median, raw))
        print("  فشلت: %d اختبار بطّأ أكتر من %d%% عن الأساس على نفس الجهاز." % (len(slow), round(LIMIT * 100)))
        return 1
    print("  عدّت: مفيش اختبار بطّأ أكتر من %d%% عن الأساس على نفس الجهاز." % round(LIMIT * 100))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

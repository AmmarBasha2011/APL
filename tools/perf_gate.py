"""بوابة الأداء: مقارنة A/B في نفس الـjob — الـHEAD وكوميت الأساس على نفس الرَنر.

ليه كده: ملف أساس ثابت بيتقاس على رَنر، والبوابة بتشتغل على رَنر تاني. في اختبارات
زي sha وأكرمان الفرق بين رَنرين لنفس الكوميت بيوصل 26% — وده مش حاجة تتظبط بعتبة
أوسع، ده عيب في التصميم. الحل إننا نقيس الاتنين في نفس اللحظة على نفس الجهاز:

  كل جولة: قياس الأساس (worktree لكوميت الأساس) وقياس الـHEAD ورا بعض،
  وبعدين نسبة الـHEAD للأساس في نفس الجولة.
  الوسيط على ٥ جولات (١٠ قياسات لكل اختبار) هو اللي بيتقارن بالحد (20%)،
  والفشل بيتحسب بس لو كل الجولات فوق الحد. السبب: القياس نفسه بيتذبذب.
  شوفنا جولات لنفس الاختبار في نفس الـjob بين 1.08 و1.31، يعني فرق 20%+،
  والبوابة كانت بتفشل على الوسيط لوحده. البطء الحقيقي بيبان في كل جولة،
  فالقاعدة دي بتفشل عليه وبتسيب الضوضاء.

نسبة اتقاست على نفس الجهاز في نفس اللحظة بتشيل فرق الرَنر خالص.
"""
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile

BASELINE = "data/bench-baseline-ci.json"
LIMIT = 0.20
PASSES = 5


def run(cmd, cwd=None):
    return subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)


def measure(folder):
    result = subprocess.run(
        [sys.executable, "apl.py", "قياس", "--cli", "--json", "--حد", "100000"],
        capture_output=True, text=True, cwd=folder)
    data = json.loads(result.stdout)
    return {t["id"]: t for t in data["tests"] if t.get("ok")}


def main():
    # كونسول ويندوز بترميز cp1252 بيرمي UnicodeEncodeError على أي طباعة عربي
    # ويوقف البوابة قبل ما تقيس. نفس الحل اللي باقي أدوات الريبو بتستخدمه.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    with open(BASELINE, encoding="utf-8") as handle:
        meta = json.load(handle)
    commit = meta.get("_commit")
    if not commit:
        print("::error::%s مش فيه _commit، مش عارف أقيس أنهي كوميت" % BASELINE)
        return 1
    # مسار الـworktree بيتعمل لكل تشغيل. المسار الثابت الواحد (gettempdir/
    # perf-baseline) كان بيتخانق عليه تشغيلين في نفس الوقت، وبيفشل لو الجهاز
    # فيه worktree قديم مسجّل لريبو تاني: الإزالة بتتنفّذ جوه الريبو اللي
    # شغّل الأداة، فمابتقدرش تشيل worktree بتاع ريبو غيره، والإضافة بتقع
    # بـ"already exists". الأداة لازم تشتغل مرتين مع بعض على نفس الجهاز.
    holder = tempfile.mkdtemp(prefix="perf-baseline-")
    worktree = os.path.join(holder, "tree")
    try:
        print("الأساس: %s (worktree في %s)" % (commit[:7], worktree), flush=True)
        added = run(["git", "worktree", "add", "-f", worktree, commit])
        if added.returncode:
            print(added.stderr)
            return 1

        ratios, names, head_only, base_only = {}, {}, {}, {}
        for i in range(PASSES):
            print("جولة %d من %d: الأساس ثم الـHEAD..." % (i + 1, PASSES), flush=True)
            base = measure(worktree)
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
    finally:
        run(["git", "worktree", "remove", "--force", worktree])
        shutil.rmtree(holder, ignore_errors=True)

    print("")
    print("بوابة الأداء (A/B في نفس الجولة، وسيط %d جولات، الحد %d%%):" % (PASSES, round(LIMIT * 100)))
    print("%-40s %12s %10s" % ("الاختبار", "الوسيط A/B", "الفرق"))
    slow = []
    for key in names:
        if key not in ratios:
            continue
        values = ratios[key]
        median = statistics.median(values)
        delta = median - 1
        كل_الجولات_بطيئة = all(v > 1 + LIMIT for v in values)
        flag = "  ← بطّأ" if delta > LIMIT else ""
        print("%-40s %11.2fx %9.0f%%  الجولات: %s%s" % (
            names[key], median, delta * 100, [round(v, 2) for v in values], flag))
        # الشرط: كل الجولات فوق الحد. لو جولة واحدة رجعت تحت الحد، يبقى
        # الجهاز اختلف مع نفسه ومش قرار تتخذه البوابة. البطء الحقيقي ثابت.
        if delta > LIMIT and كل_الجولات_بطيئة:
            slow.append((names[key], median, [round(v, 2) for v in values]))
    print("")
    for key, ratio in head_only.items():
        print("  جديد مش في الأساس: %s (%.2fx)" % (names.get(key, key), ratio))
    for key in base_only:
        print("  اتشال من الـHEAD: %s" % key)
    if slow:
        for name, median, raw in slow:
            print("  فشلت: %s — نسبة الـHEAD للأساس %.2fx (الجولات: %s)" % (name, median, raw))
        print("  فشلت: %d اختبار بطّأ في كل الجولات أكتر من %d%% عن الأساس على نفس الجهاز." % (len(slow), round(LIMIT * 100)))
        return 1
    print("  عدّت: مفيش اختبار بطّأ أكتر من %d%% عن الأساس على نفس الجهاز." % round(LIMIT * 100))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

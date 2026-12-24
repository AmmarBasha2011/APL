"""بوابة الأداء: مقارنة A/B في نفس الـjob — الـHEAD وكوميت الأساس على نفس الرَنر.

ليه كده: ملف أساس ثابت بيتقاس على رَنر، والبوابة بتشتغل على رَنر تاني. في اختبارات
زي sha وأكرمان الفرق بين رَنرين لنفس الكوميت بيوصل 26% — وده مش حاجة تتظبط بعتبة
أوسع، ده عيب في التصميم. الحل إننا نقيس الاتنين في نفس اللحظة على نفس الجهاز.

عيبين اتصلحوا هنا (2026-12-24):

  ١. الترتيب: كل جولة كانت بتقيس الأساس كتلة كاملة الأول وبعدين الـHEAD كتلة
     كاملة، فأي انحراف في الجهاز (حرارة، جيران على الرَنر، cache) بييجي على
     الجولة التانية لوحدها. دلوقتي الاتنين بيتناوبوا جوه الجولة نفسها:
     أساس، HEAD، أساس، HEAD. الانحراف بييجي على الاتنين بالتساوي.

  ٢. الأساس: كان كوميت مثبّت في data/bench-baseline-ci.json، ولما بيفضل ثابت
     أسبوعين بيتحوّل المقارنة لـ"كل اللي اتغير في الفرع الرئيسي من ساعتها"
     بدل "التغيير اللي في الـPR". دلوقتي الأساس هو merge-base مع فرع الـPR
     (أو الكوميت اللي قبله في حالة push على main)، والبوابة بتطبع الكوميت اللي
     قاست ضده في أول سطر وفي سطر النتيجة.

كل جولة: ٤ قياسات (أساس، HEAD، أساس، HEAD) ونسبة لكل اقتران متجاور،
والوسيط على ٣ جولات هو اللي بيتقارن بالحد (20%)، والفشل بيتحسب بس لو كل
الجولات فوق الحد. السبب: القياس نفسه بيتذبذب، والبطء الحقيقي بيبان في كل جولة.
"""
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile

LIMIT = 0.20
PASSES = 3


def run(cmd, cwd=None):
    return subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)


def measure(folder):
    result = subprocess.run(
        [sys.executable, "apl.py", "قياس", "--cli", "--json", "--حد", "100000"],
        capture_output=True, text=True, cwd=folder)
    data = json.loads(result.stdout)
    return {t["id"]: t for t in data["tests"] if t.get("ok")}


def base_commit():
    """كوميت الأساس اللي البوابة بتقيس ضده، ومصدره."""
    base_ref = os.environ.get("GITHUB_BASE_REF", "").strip()
    if base_ref:
        merge_base = run(["git", "merge-base", "origin/%s" % base_ref, "HEAD"])
        if merge_base.returncode or not merge_base.stdout.strip():
            run(["git", "fetch", "origin", base_ref])
            merge_base = run(["git", "merge-base", "origin/%s" % base_ref, "HEAD"])
        if merge_base.returncode or not merge_base.stdout.strip():
            return None, "merge-base مع origin/%s فشل" % base_ref
        return merge_base.stdout.strip(), "merge-base مع origin/%s" % base_ref
    previous = run(["git", "rev-parse", "HEAD~1"])
    if previous.returncode or not previous.stdout.strip():
        return None, "مفيش كوميت سابق على HEAD"
    return previous.stdout.strip(), "الكوميت اللي قبل HEAD (push على main)"


def main():
    # كونسول ويندوز بترميز cp1252 بيرمي UnicodeEncodeError على أي طباعة عربي
    # ويوقف البوابة قبل ما تقيس. نفس الحل اللي باقي أدوات الريبو بتستخدمه.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    commit, source = base_commit()
    if not commit:
        print("::error::مش عارف أحدد كوميت الأساس: %s" % source)
        return 1
    subject = run(["git", "log", "-1", "--format=%s", commit]).stdout.strip()

    # مسار الـworktree بيتعمل لكل تشغيل. المسار الثابت الواحد (gettempdir/
    # perf-baseline) كان بيتخانق عليه تشغيلين في نفس الوقت، وبيفشل لو الجهاز
    # فيه worktree قديم مسجّل لريبو تاني: الإزالة بتتنفّذ جوه الريبو اللي
    # شغّل الأداة، فمابتقدرش تشيل worktree بتاع ريبو غيره، والإضافة بتقع
    # بـ"already exists". الأداة لازم تشتغل مرتين مع بعض على نفس الجهاز.
    holder = tempfile.mkdtemp(prefix="perf-baseline-")
    worktree = os.path.join(holder, "tree")
    try:
        print("الأساس: %s %s (%s) — worktree في %s" % (commit[:7], subject, source, worktree), flush=True)
        added = run(["git", "worktree", "add", "-f", worktree, commit])
        if added.returncode:
            print(added.stderr)
            return 1

        ratios, names, head_only, base_only = {}, {}, {}, {}
        for i in range(PASSES):
            print("جولة %d من %d: أساس، HEAD، أساس، HEAD..." % (i + 1, PASSES), flush=True)
            base_one = measure(worktree)
            head_one = measure(".")
            base_two = measure(worktree)
            head_two = measure(".")
            for key, row in head_two.items():
                names[key] = row.get("name", key)
            for key, row in head_one.items():
                names[key] = row.get("name", key)
                if key not in base_one:
                    head_only[key] = row["ratio"]
                    continue
                if key in head_two and key in base_two:
                    ratios.setdefault(key, []).append(statistics.median(
                        [row["ratio"] / base_one[key]["ratio"],
                         head_two[key]["ratio"] / base_two[key]["ratio"]]))
                else:
                    ratios.setdefault(key, []).append(row["ratio"] / base_one[key]["ratio"])
            for key in base_one:
                if key not in head_one:
                    base_only[key] = base_one[key]["ratio"]
    finally:
        run(["git", "worktree", "remove", "--force", worktree])
        shutil.rmtree(holder, ignore_errors=True)

    print("")
    print("بوابة الأداء (نفس الجولة: أساس/HEAD متناوبين، وسيط %d جولات، الحد %d%%):"
          % (PASSES, round(LIMIT * 100)))
    print("الأساس المقاس: %s %s (%s)" % (commit[:7], subject, source))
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
        print("  فشلت: %d اختبار بطّأ في كل الجولات أكتر من %d%% عن الأساس (%s) على نفس الجهاز."
              % (len(slow), round(LIMIT * 100), commit[:7]))
        return 1
    print("  عدّت: مفيش اختبار بطّأ أكتر من %d%% عن الأساس (%s) على نفس الجهاز."
          % (round(LIMIT * 100), commit[:7]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

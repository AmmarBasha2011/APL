"""عمار قارن: مقارنة ناتج برنامجين أو نسختين من نفس البرنامج سطر بسطر.

    عمار قارن قديم.apl جديد.apl      # بيشغّل الاتنين ويقارن اللي بيطبعوه
    عمار قارن قديم.txt جديد.txt      # بيقارن الملفين زي ما هما
    عمار قارن قديم.apl جديد.apl --ملخص   # الأعداد بس

كود الخروج: 0 لو مفيش فرق، 1 لو فيه فرق، 2 لو حصل خطأ (ملف مش موجود،
أو برنامج رمى خطأ وقت التشغيل).
"""
import difflib
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
USAGE = """عمار قارن — مقارنة ناتج برنامجين أو ملفين سطر بسطر

    عمار قارن <الأول> <التاني> [--ملخص] [--سياق N]

    --ملخص     الأعداد بس، من غير ما يعرض السطور
    --سياق N   عدد السطور اللي بتتعرض حوالين الفرق (0 = الفرق بس)

ملف .apl بيتشغّل وبيتقارن اللي بيطبعه، وأي ملف تاني بيتقارن زي ما هو.
كود الخروج: 0 لو مفيش فرق، 1 لو فيه فرق، 2 لو حصل خطأ.
"""


class _خطأ(Exception):
    pass


def _قراءة_المسار(مسار):
    """بيرجّع (اسم، سطور) للمسار، وبيشغّل البرنامج لو كان .apl."""
    if not os.path.exists(مسار):
        raise _خطأ("الملف مش موجود: %s" % مسار)
    if مسار.endswith(".apl"):
        محيط = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
        ناتج = subprocess.run([sys.executable, os.path.join(ROOT, "apl.py"), مسار],
                              capture_output=True, text=True, encoding="utf-8",
                              errors="replace", env=محيط)
        if ناتج.returncode != 0:
            رسالة = (ناتج.stderr or ناتج.stdout).strip().splitlines()
            raise _خطأ("البرنامج %s وقف بخطأ: %s" % (مسار, رسالة[-1] if رسالة else "بلا رسالة"))
        return os.path.basename(مسار), ناتج.stdout.splitlines()
    with open(مسار, encoding="utf-8", errors="replace") as ملف:
        return os.path.basename(مسار), ملف.read().splitlines()


def _مقارنة(سطور1, سطور2, سياق):
    """(أعداد، سطور التقرير): بيقارن سطر بسطر ويرجّع الاختلافات."""
    matcher = difflib.SequenceMatcher(a=سطور1, b=سطور2, autojunk=False)
    مختلف = متساوي = 0
    تقرير = []
    for وسم, بد1, نها1, بد2, نها2 in matcher.get_opcodes():
        if وسم == "equal":
            متساوي += نها1 - بد1
            continue
        مختلف += max(نها1 - بد1, نها2 - بد2)
        if سياق:
            تقرير.append("  …")
        # السطور اللي اتغيّرت، واحدة قصاد واحدة لحد ما واحد منهم يخلص.
        for i in range(max(نها1 - بد1, نها2 - بد2)):
            قديم = سطور1[بد1 + i] if بد1 + i < نها1 else None
            جديد = سطور2[بد2 + i] if بد2 + i < نها2 else None
            رقم = بد1 + i + 1 if قديم is not None else بد1 + 1
            تقرير.append("سطر %d:" % رقم)
            if قديم is not None:
                تقرير.append("  قديم: %s" % قديم)
            if جديد is not None:
                تقرير.append("  جديد: %s" % جديد)
        if سياق:
            تقرير.append("  …")
    return (مختلف, متساوي), تقرير


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help", "مساعدة"):
        print(USAGE.rstrip())
        return 0
    مسارات, ملخص, سياق = [], False, 0
    i = 0
    while i < len(argv):
        كلمة = argv[i]
        if كلمة == "--ملخص":
            ملخص = True
        elif كلمة == "--سياق":
            i += 1
            try:
                سياق = int(argv[i])
            except (IndexError, ValueError):
                print("--سياق محتاج رقم", file=sys.stderr)
                return 2
        elif كلمة.startswith("--"):
            print("خيار مش معروف: %s" % كلمة, file=sys.stderr)
            return 2
        else:
            مسارات.append(كلمة)
        i += 1
    if len(مسارات) != 2:
        print("محتاج مسارين: عمار قارن <الأول> <التاني>", file=sys.stderr)
        return 2
    try:
        اسم1, سطور1 = _قراءة_المسار(مسارات[0])
        اسم2, سطور2 = _قراءة_المسار(مسارات[1])
    except _خطأ as خطأ:
        print(str(خطأ), file=sys.stderr)
        return 2
    (مختلف, متساوي), تقرير = _مقارنة(سطور1, سطور2, سياق)
    print("قارن: %s ← %s" % (اسم1, اسم2))
    if مختلف == 0:
        print("مفيش فرق: %d سطر زي بعض." % متساوي)
        return 0
    if not ملخص:
        for سطر in تقرير:
            print(سطر)
    print("فرق في %d سطر من %d." % (مختلف, مختلف + متساوي))
    return 1


if __name__ == "__main__":
    sys.exit(main())

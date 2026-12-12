"""عمار نظّف-كود: حذف الاستيرادات والمتغيرات اللي مش مستخدمة.

    عمار نظّف-كود ملف.apl            # بيحذف ويكتب
    عمار نظّف-كود ملف.apl --جرّب      # بيقول هيتشال إيه من غير ما يكتب
    عمار نظّف-كود ملف.apl --خرج تاني.apl

بياخد نفس اللي `عمار فحص-الجودة` بيلاقيه، بس بيشيل سطرين بس: الاستيراد
اللي مش مستخدم، والمتغير اللي بياخد قيمة ومش بيتقرا. باقي التحذيرات
بتتساب زي ما هي، لأنها محتاجة قرار من اللي كتب الكود.

الأمان: السطر بيتشال كامل، ومش بيتشال لو فيه أكتر من جملة واحدة (فاصلة
منقوطة). وقبل ما يكتب، بيترجم الملف من جديد ويشغّل الفحص عليه: لو ظهر
تحذير جديد، أو الملف ما اترجمش، بيوقف ومابيكتبش حاجة.

كود الخروج: 0 لو نضيف أو اتنضّف، 1 لو وقف قبل ما يكتب، 2 لو خطأ في المدخلات.
"""
import sys
from pathlib import Path

USAGE = """عمار نظّف-كود — حذف الاستيرادات والمتغيرات اللي مش مستخدمة

    عمار نظّف-كود <ملف.apl> [--جرّب] [--خرج ملف]

    --جرّب        بيقول هيتشال إيه من غير ما يكتب
    --خرج ملف     بيكتب النتيجة في ملف تاني بدل ما يعدّل الأصل

كود الخروج: 0 لو نضيف أو اتنضّف، 1 لو وقف قبل ما يكتب، 2 لو خطأ في المدخلات.
"""

#: السطر بيتشال لو التحذير من النوعين دول بس: هما اللي حذفهم آمن.
_نشيل = ('unused-import', 'unused-variable')


def _فحص(مصدر, مسار):
    """(الترجمة، التحذيرات) للمصدر."""
    from core.runner.execution import Compilation
    from core.runner.linter import lint
    ترجمة = Compilation(مصدر, مسار)
    return ترجمة, lint(ترجمة, مصدر)


def _سطر_يتشال(سطور, رقم, اسم, قاعدة):
    """السطر ده ينفع يتشال كامل؟ بيرجّع (أيوه/لأ، السبب)."""
    if not 0 < رقم <= len(سطور):
        return False, 'رقم سطر بره الملف'
    نص = سطور[رقم - 1]
    if not نص.strip():
        return False, 'السطر فاضي'
    if ';' in نص:
        return False, 'السطر فيه أكتر من جملة (;)'
    if اسم not in نص:
        return False, 'الاسم مش في السطر'
    if قاعدة == 'unused-import' and not any(كلمة in نص for كلمة in ('استورد', 'import', 'من ')):
        return False, 'السطر مش سطر استيراد'
    return True, ''


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ('-h', '--help', 'مساعدة'):
        print(USAGE.rstrip())
        return 0
    مسار, جرّب, خرج = None, False, None
    i = 0
    while i < len(argv):
        كلمة = argv[i]
        if كلمة == '--جرّب':
            جرّب = True
        elif كلمة == '--خرج':
            i += 1
            if i >= len(argv):
                print('--خرج محتاج مسار ملف', file=sys.stderr)
                return 2
            خرج = argv[i]
        elif كلمة.startswith('--'):
            print('خيار مش معروف: %s' % كلمة, file=sys.stderr)
            return 2
        elif مسار is None:
            مسار = كلمة
        else:
            print('مسار واحد بس: عمار نظّف-كود <ملف.apl>', file=sys.stderr)
            return 2
        i += 1
    if مسار is None:
        print('محتاج مسار ملف: عمار نظّف-كود <ملف.apl>', file=sys.stderr)
        return 2
    if not Path(مسار).exists():
        print('الملف مش موجود: %s' % مسار, file=sys.stderr)
        return 2
    مصدر = Path(مسار).read_text(encoding='utf-8')
    سطور = مصدر.split('\n')
    try:
        _, تحذيرات = _فحص(مصدر, مسار)
    except SyntaxError as خطأ:
        print('الملف فيه خطأ صياغة في سطر %s: %s' % (خطأ.lineno, خطأ.msg), file=sys.stderr)
        return 2
    before = {(قاعدة, رسالة) for _, قاعدة, رسالة in تحذيرات}
    خطة = []
    for رقم, قاعدة, رسالة in تحذيرات:
        if قاعدة not in _نشيل:
            continue
        اسم = رسالة.split(':', 1)[-1].strip()
        ينفع, سبب = _سطر_يتشال(سطور, رقم, اسم, قاعدة)
        if ينفع:
            خطة.append((رقم, قاعدة, اسم))
    print('نظّف-كود: %s' % مسار)
    if not خطة:
        print('مفيش حاجة تتشال.')
        return 0
    هيتشال = {رقم for رقم, _, _ in خطة}
    جديد = '\n'.join(سطر for n, سطر in enumerate(سطور, start=1) if n not in هيتشال)
    # قبل ما نكتب: الملف الجديد لازم يترجم، والفحص عليه ما يطلعش تحذير جديد.
    try:
        _, بعد_الفحص = _فحص(جديد, مسار)
    except SyntaxError as خطأ:
        print('وقفت: بعد الحذف الملف ما بقاش يترجم (سطر %s). مفيش حاجة اتكتبت.'
              % خطأ.lineno, file=sys.stderr)
        return 1
    after = {(قاعدة, رسالة) for _, قاعدة, رسالة in بعد_الفحص}
    زادت = after - before
    if زادت:
        قاعدة, رسالة = sorted(زادت)[0]
        print('وقفت: الحذف كان هيعمل تحذير جديد (%s). مفيش حاجة اتكتبت.' % رسالة,
              file=sys.stderr)
        return 1
    for رقم, قاعدة, اسم in sorted(خطة):
        print('سطر %d: %s — %s' % (رقم, 'استيراد مش مستخدم' if قاعدة == 'unused-import'
                                   else 'متغير مش مقروء', اسم))
    if جرّب:
        print('%d سطر هيتشال. مفيش حاجة اتكتبت (--جرّب).' % len(خطة))
        return 0
    هدف = Path(خرج) if خرج else Path(مسار)
    هدف.write_text(جديد, encoding='utf-8')
    print('%d سطر اتشال، والنتيجة في %s.' % (len(خطة), هدف))
    return 0


if __name__ == '__main__':
    sys.exit(main())

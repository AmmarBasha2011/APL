"""مشروع من وصف بالعربي: `عمار مشروع من-وصف "بوت بيرد على أسئلة العملاء"`.

ده مش نموذج لغوي: ده قارئ كلمات مفتاحية بيختار أنسب قالب من قوالب عمار
الجاهزة (ويب، بوت، لعبة، أداة سطر أوامر، بيانات، أو فاضي)، وبيحوّل الوصف
لخطة مكتوبة في README المشروع. بصراحة: لو الوصف مش واضح، بيقول إنه مش متأكد
وبياخد القالب الفاضي بدل ما يخمّن، وتقدر تحدد النوع بنفسك بـ--نوع.

    عمار مشروع من-وصف "أداة لمتابعة المصاريف من ملف CSV" --اسم مصاريفي
"""
from __future__ import annotations

import re
from pathlib import Path

#: كلمات بترجّح نوع المشروع، من الأوضح للأعم.
KIND_WORDS = {
    'web': ('خادم', 'سيرفر', 'ويب', 'موقع', 'صفحة', 'api', 'json', 'رابط', 'متجر'),
    'bot': ('بوت', 'روبوت', 'تلجرام', 'تليجرام', 'واتساب', 'محادثة', 'رد تلقائي', 'رسائل'),
    'game': ('لعبة', 'لعب', 'تخمين', 'نرد', 'أسئلة وأجوبة'),
    'data': ('تقرير', 'csv', 'بيانات', 'مصاريف', 'إحصاء', 'احصائيات', 'تحليل ملف', 'أرقام'),
    'cli': ('أداة', 'اداة', 'سطر أوامر', 'مهام', 'مذكرة', 'تذكير', 'قائمة مهام', 'ملاحظات'),
}

#: حاجات بتتضاف للخطة لو الوصف طلبها.
FEATURE_WORDS = {
    'التخزين': ('تخزين', 'قاعدة بيانات', 'sqlite', 'حفظ دائم', 'ملف'),
    'الاختبارات': ('اختبار', 'تأكد', 'جودة'),
    'الواجهة': ('واجهة', 'شاشة', 'نافذة', 'رسوم'),
    'الشبكة': ('نت', 'إنترنت', 'انترنت', 'طلب', 'api', 'رابط'),
}

#: كلمات مش بتدخل في اسم المشروع.
STOP = {'مشروع', 'برنامج', 'تطبيق', 'أداة', 'اداة', 'يعمل', 'بتاع', 'على', 'في', 'من', 'عن',
        'مع', 'عشان', 'اللي', 'بي', 'واحد', 'جديد'}


def parse(description):
    """(النوع، الميزات، اسم مقترح، ملاحظات) من وصف بالعربي."""
    text = (description or '').strip().lower()
    scores = {}
    for kind, words in KIND_WORDS.items():
        hits = [word for word in words if word in text]
        if hits:
            scores[kind] = len(hits)
    features = [name for name, words in FEATURE_WORDS.items() if any(word in text for word in words)]
    if scores:
        best = max(scores.values())
        winners = [kind for kind, score in scores.items() if score == best]
        kind = winners[0]
        notes = []
        if len(winners) > 1:
            notes.append('الوصف ينفع لأكتر من نوع (' + '، '.join(winners) + ')، اخترت ' + kind +
                         '. غيّره بـ--نوع لو مش مناسب.')
        if best == 1 and len(text.split()) > 6:
            notes.append('التطابق ضعيف، راجع النوع قبل ما تبدأ.')
    else:
        kind = 'blank'
        notes = ['مش لاقي كلمات تدل على نوع معروف، عملت مشروع فاضي. حدد النوع بـ--نوع.']
    return kind, features, name_from(text), notes


def name_from(text):
    """اسم مشروع مقترح: أول كلمة عربية مفيدة، بأحرف صغيرة وشرطات."""
    words = re.findall(r'[\w\u0600-\u06FF]+', text)
    for word in words:
        if word in STOP or len(word) < 3:
            continue
        return word[:20]
    return 'مشروع-جديد'


def plan_lines(description, kind, features, notes):
    """الخطة اللي بتتكتب في README المشروع."""
    from core import starters
    lines = ['## المطلوب (من الوصف)', '', description.strip(), '', '## اللي اتفهم', '']
    lines.append(f'- النوع: {starters.TITLES.get(kind, kind)}')
    lines.append('- الميزات المطلوبة: ' + ('، '.join(features) if features else 'مفيش ميزة محددة اتذكرت'))
    for note in notes:
        lines.append(f'- {note}')
    lines += ['', '## الخطوات', '',
              f'1. شغّل المشروع: {starters.RUN_HINT.get(kind, "عمار مشروع تشغيل")}',
              '2. عدّل الدوال في `منطق.apl` وخلي `main.apl` صغير.',
              '3. عمار اختبار قبل أي تعديل كبير.']
    if 'التخزين' in features:
        lines.append('4. للتخزين: `استورد sqlite3` واستخدم جدول واحد بسيط في البداية.')
    if 'الشبكة' in features:
        lines.append('4. للشبكة: `استورد urllib.request` أو خادم من `http.server` (زي قالب الويب).')
    if 'الواجهة' in features:
        lines.append('4. للواجهة: شوف `عمار استوديو` و`عمار مصحح-نافذة`، والواجهة الرسومية بـtkinter.')
    return lines


def create(description, folder=None, kind=None):
    """يعمل المشروع ويرجّع (المجلد، النوع، الميزات، الملاحظات)."""
    from core import starters
    from core.project import write_toml
    from core import cli

    guessed, features, suggested, notes = parse(description)
    canonical = starters.kind_of(kind) if kind else guessed
    if canonical is None:
        raise ValueError(f'النوع "{kind}" مش معروف. الأنواع: ' + '، '.join(starters.kinds()))
    target = Path(folder or name or suggested)
    if target.exists() and any(target.iterdir()):
        raise FileExistsError(f'المجلد {target} موجود وفيه ملفات. اختار اسم تاني.')
    target.mkdir(parents=True, exist_ok=True)
    if canonical in starters.FILES:
        for rel, text in starters.FILES[canonical].items():
            (target / rel).write_text(text, encoding='utf-8')
    else:
        (target / 'main.apl').write_text(cli.PROJECT_PROGRAM, encoding='utf-8')
        (target / 'اختبار_رئيسي.apl').write_text(cli.PROJECT_TEST, encoding='utf-8')
    (target / '.gitignore').write_text(cli.PROJECT_GITIGNORE, encoding='utf-8')
    write_toml(target / cli.PROJECT_TOML, target.name)
    ci = target / '.github' / 'workflows' / 'ci.yml'
    ci.parent.mkdir(parents=True, exist_ok=True)
    ci.write_text(cli.PROJECT_CI, encoding='utf-8')
    readme = cli.PROJECT_README.format(name=target.name, lang='APL')
    readme += '\n' + '\n'.join(plan_lines(description, canonical, features, notes)) + '\n'
    (target / 'README.md').write_text(readme, encoding='utf-8')
    return target, canonical, features, notes


def main(argv=None):
    """`عمار مشروع من-وصف "..." [--اسم اسم] [--نوع نوع]`."""
    import sys
    from core import starters
    argv = list(sys.argv[1:] if argv is None else argv)
    description, name, kind = '', None, None
    index = 0
    while index < len(argv):
        item = argv[index]
        if item in ('--اسم', '--name') and index + 1 < len(argv):
            name = argv[index + 1]
            index += 2
            continue
        if item in ('--نوع', '--type') and index + 1 < len(argv):
            kind = argv[index + 1]
            index += 2
            continue
        if not item.startswith('-'):
            description = (description + ' ' + item).strip()
        index += 1
    if not description:
        print('اكتب وصف المشروع بالعربي. مثال: عمار مشروع من-وصف "بوت بيرد على أسئلة العملاء"')
        return 2
    try:
        target, canonical, features, notes = create(description, name, kind=kind)
    except (ValueError, FileExistsError) as error:
        print(str(error))
        return 1
    print(f'فهمت: {starters.TITLES.get(canonical, canonical)}')
    print('الميزات: ' + ('، '.join(features) if features else 'مفيش ميزة محددة'))
    for note in notes:
        print(f'  - {note}')
    print()
    print(f'اتعمل المشروع في {target.resolve()}')
    print(f'ابدأ بـ: cd {target} ثم {starters.RUN_HINT.get(canonical, "عمار مشروع تشغيل")}')
    print('الخطة والوصف مكتوبين في README.md')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

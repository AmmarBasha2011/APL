"""تمارين عملية: كل تمرين ليه مطلوب، وبداية كود، ومخرَج متوقع بيتقارن بالظبط.

    عمار تمارين            قايمة التمارين
    عمار تمارين 3          التمرين وبعده الحل (من ملف أو من الإدخال)
    عمار تمارين 3 --حل حلي.apl
    وجوه الطرفية: تمرين 3

المقارنة بالمخرَج المتوقع بعد تنضيف بسيط (مسافات آخر السطر، السطور الفاضية،
وعلامات الاتجاه العربي)، فالتمرين بيقولك أول سطر مختلف بدل "غلط" وخلاص.
"""
from __future__ import annotations

import contextlib
import io
import os
import re
import sys
import tempfile
from pathlib import Path
from core.runner.source import read_source

MARKS = re.compile('[\u202a-\u202e\u2066-\u2069\u200e\u200f]')

EXERCISES = [
    {
        'title': 'أول طباعة',
        'text': 'اطبع الجملة: أنا بتعلم APL',
        'starter': 'اطبع("أنا بتعلم APL")\n',
        'hint': [
            'الطباعة في APL هي «اطبع»، وبين القوسين تكتب اللي عايز تطبعه.',
            'الجملة بتتكتب بين علامتي تنصيص جوه اطبع: اطبع("...").',
            'الجملة المطلوبة حرفيًا: أنا بتعلم APL',
        ],
        'expected': ['أنا بتعلم APL'],
    },
    {
        'title': 'متغير وحساب',
        'text': 'اعمل متغير س = 7 ومتغير ص = 5، واطبع ناتج س * ص في سطر، وناتج س - ص في سطر تاني.',
        'starter': 'المتغير س = 7\nالمتغير ص = 5\nاطبع(س * ص)\nاطبع(س - ص)\n',
        'hint': [
            'اعمل المتغيرين الأول، كل واحد في سطر، وبعدين اطبع العمليتين كل واحدة في سطر.',
            'العمليات زي بايثون: س * ص و س - ص جوه اطبع.',
            'خلي س = 7 و ص = 5، والمخرَج سطرين: 35 وبعده 2.',
        ],
        'expected': ['35', '2'],
    },
    {
        'title': 'نص منسّق',
        'text': 'اعمل متغير اسم = "عمار" واطبع: أهلاً عمار (باستخدام النص المنسّق {اسم}).',
        'starter': 'المتغير اسم = "عمار"\nاطبع("أهلاً {اسم}")\n',
        'hint': [
            'النص المنسّق بيحط قيمة المتغير جوه {}.',
            'بعد ما تعرّف اسم، اكتب: اطبع("أهلاً {اسم}")',
            'المتغير اسم لازم يبقى = "عمار" عشان يطلع «أهلاً عمار».',
        ],
        'expected': ['أهلاً عمار'],
    },
    {
        'title': 'شرط',
        'text': 'اعمل متغير درجة = 55. لو الدرجة 60 أو أكتر اطبع "ناجح"، غير كده اطبع "حاول تاني".',
        'starter': 'المتغير درجة = 55\nلو درجة >= 60:\n    اطبع("ناجح")\nوالا:\n    اطبع("حاول تاني")\n',
        'hint': [
            'المقارنة بتتكتب زي بايثون: درجة >= 60.',
            'لو الشرط صح اطبع «ناجح»، والا اطبع «حاول تاني»، والمسافة البادئة جوه لو مطلوبة.',
            'الدرجة 55 يعني هتطبع «حاول تاني».',
        ],
        'expected': ['حاول تاني'],
    },
    {
        'title': 'تكرار',
        'text': 'اطبع الأرقام من 1 لـ 5، كل رقم في سطر (استخدم لكل مع نطاق).',
        'starter': 'لكل ع في نطاق(1, 6):\n    اطبع(ع)\n',
        'hint': [
            'نطاق(1, 6) بيدي الأرقام من 1 لـ 5.',
            'جوه لكل اطبع ع، والمسافة البادئة مهمة.',
            'المخرَج 5 سطور: 1 ثم 2 ثم 3 ثم 4 ثم 5.',
        ],
        'expected': ['1', '2', '3', '4', '5'],
    },
    {
        'title': 'قوائم',
        'text': 'اعمل قايمة [1, 2, 3, 4] واطبع قايمة فيها كل رقم مضروب في نفسه (فهم القوايم).',
        'starter': 'المتغير أرقام = [1, 2, 3, 4]\nاطبع([ع * ع لكل ع في أرقام])\n',
        'hint': [
            'فهم القوائم بيعمل قايمة جديدة من قايمة قديمة.',
            '[ع * ع لكل ع في أرقام] بيربّع كل رقم في القايمة.',
            'المخرَج سطر واحد فيه [1, 4, 9, 16].',
        ],
        'expected': ['[1, 4, 9, 16]'],
    },
    {
        'title': 'دالة',
        'text': 'اكتب دالة اسمها مربع بتاخد رقم وبترجع الرقم في نفسه، واطبع مربع(9).',
        'starter': 'دالة مربع(س):\n    ارجع س * س\n\nاطبع(مربع(9))\n',
        'hint': [
            'الدالة بتتعرف بـ دالة، وبترجع بـ ارجع.',
            'دالة مربع(س): وبعدها سطر بادئ بمسافة: ارجع س * س.',
            'بعد تعريف الدالة اطبع(مربع(9)) والمتوقع 81.',
        ],
        'expected': ['81'],
    },
    {
        'title': 'خطأ متوقع',
        'text': 'استخدم حاول/امسك: جرّب 1 / 0 وامسك الخطأ واطبع "امسكنا الخطأ".',
        'starter': 'حاول:\n    المتغير س = 1 / 0\nامسك مثل خطأ:\n    اطبع("امسكنا الخطأ")\n',
        'hint': [
            'حاول: بيحتوي الكود اللي ممكن يقع، وامسك: على اللي يحصل لو وقع.',
            'القسمة على صفر جوه حاول، والطباعة جوه امسك.',
            'المخرَج سطر واحد: امسكنا الخطأ.',
        ],
        'expected': ['امسكنا الخطأ'],
    },
    {
        'title': 'صنف وكائن',
        'text': 'اعمل صنف اسمه كلب فيه دالة_إنشاء بتخزن اسم الكلب، ودالة اسمها نبح بترجع "هاو". اعمل كائن باسم "ركس" واطبع: ركس: هاو',
        'starter': 'صنف كلب:\n    دالة_إنشاء(ذات, اسم):\n        ذات.اسم = اسم\n\n    دالة نبح(ذات):\n        ارجع "هاو"\n\nالمتغير ك = كلب("ركس")\nاطبع(ك.اسم + ": " + ك.نبح())\n',
        'hint': [
            'الصنف بيتعرّف بـ صنف الاسم: وجواه دالة_إنشاء بتاخد ذات.',
            'دالة_إنشاء(ذات, اسم): وبعدها ذات.اسم = اسم، وبعدها دالة نبح(ذات) بترجع نص.',
            'اعمل كائن كلب("ركس") واطبع ك.اسم + ": " + ك.نبح().',
        ],
        'expected': ['ركس: هاو'],
    },
    {
        'title': 'وراثة',
        'text': 'اعمل صنف حيوان فيه دالة_إنشاء بتخزن الاسم ودالة صوت بترجع "...". اعمل صنف قطة بيرث من حيوان وبيعيد تعريف صوت بترجع "مياو". اعمل قطة اسمها "مشمش" واطبع: مشمش: مياو',
        'starter': 'صنف حيوان:\n    دالة_إنشاء(ذات, اسم):\n        ذات.اسم = اسم\n\n    دالة صوت(ذات):\n        ارجع "..."\n\nصنف قطة(حيوان):\n    دالة صوت(ذات):\n        ارجع "مياو"\n\nالمتغير ق = قطة("مشمش")\nاطبع(ق.اسم + ": " + ق.صوت())\n',
        'hint': [
            'الصنف الابن بيتكتب صنف قطة(حيوان): وبيرث الدوال.',
            'لو الابن عرّف دالة صوت، بتغلب دالة الأب.',
            'المخرَج: مشمش: مياو.',
        ],
        'expected': ['مشمش: مياو'],
    },
    {
        'title': 'ملفات',
        'text': 'اكتب ملف اسمه تجربة.txt فيه سطرين، اقراه تاني، واطبع عدد سطوره: سطرين',
        'starter': 'اكتب("تجربة.txt", "سطر أول\\nسطر تاني\\n")\nالمتغير محتوى = اقرأ("تجربة.txt")\nاطبع(عدد_ومعدود(len(محتوى.splitlines()), "سطر"))\n',
        'hint': [
            'اكتب(اسم الملف, النص) بيكتب ملف، واقرأ(اسم الملف) بيرجّع محتواه.',
            'اكتب سطرين بينهم \\n، وبعدين اقرأ الملف واحسب عدد السطور بـ splitlines.',
            'اطبع عدد_ومعدود(عدد السطور, "سطر") والمتوقع «سطرين».',
        ],
        'expected': ['سطرين'],
    },
    {
        'title': 'استيراد ملف',
        'text': 'اكتب ملف اسمه مساعدة.apl فيه دالة ضعف بترجع الرقم في 2، استورده، واطبع ضعف(21): 42',
        'starter': 'اكتب("مساعدة.apl", "دالة ضعف(س):\\n    ارجع س * 2\\n")\nاستورد "مساعدة.apl"\nاطبع(ضعف(21))\n',
        'hint': [
            'اكتب ملف .apl فيه الدالة، وبعدين استورده بالاسم بين علامتي تنصيص.',
            'محتوى الملف: دالة ضعف(س): وبعدها سطر بادئ بمسافة: ارجع س * 2.',
            'بعد الاستيراد اطبع(ضعف(21)) والمتوقع 42.',
        ],
        'expected': ['42'],
    },
]


def titles():
    return [exercise['title'] for exercise in EXERCISES]


def show(number):
    """سطور عرض التمرين (1-based)."""
    exercise = EXERCISES[number - 1]
    lines = [f'تمرين {number} من {len(EXERCISES)}: {exercise["title"]}', '', exercise['text'], '', 'بداية:']
    lines += ['    ' + line for line in exercise['starter'].rstrip('\n').splitlines()]
    if exercise.get('hint'):
        lines += ['', f'محتاج مساعدة؟ تلميح متدرّج: عمار تمارين {number} --تلميح [مستوى 1-{len(exercise["hint"])}]']
    return lines


def hints(number, level=None):
    """تلميحات التمرين بالتدريج: (التلميحات المطلوبة، إجمالي المستويات)."""
    exercise = EXERCISES[number - 1]
    levels = list(exercise.get('hint') or [])
    if level is None:
        level = 1
    return levels[:max(0, min(level, len(levels)))], len(levels)


def normalize(text):
    """المخرَج بعد التنضيف: بدون علامات اتجاه، بدون مسافات آخر السطر، بدون سطور فاضية."""
    lines = []
    for line in MARKS.sub('', text).replace('\r\n', '\n').split('\n'):
        # المسافات حوالين السطر بتتغير حسب اللي بيطبع (الطرفية بتلف السطر
        # بعلامات اتجاه ومسافات)، فالمقارنة بتتجاهلها.
        line = line.strip()
        if line:
            lines.append(line)
    return lines


def run_source(source, timeout=30):
    """(رمز الخروج، المخرَج، الخطأ) لتشغيل كود المستخدم في مجلد مؤقت خاص بالمحاولة."""
    from core.runner.execution import execute_file
    scratch = tempfile.mkdtemp(prefix='apl-exercise-')
    handle, path = tempfile.mkstemp(suffix='.apl', dir=scratch)
    buffer, errors = io.StringIO(), io.StringIO()
    previous = os.getcwd()
    try:
        with os.fdopen(handle, 'w', encoding='utf-8') as out:
            out.write(source)
        try:
            os.chdir(scratch)
            with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(errors):
                execute_file(path)
                code = 0
        except SystemExit as exit_error:
            code = exit_error.code or 0
        except Exception as error:  # برنامج المستخدم ممكن يقع بأي طريقة
            errors.write(f'{type(error).__name__}: {error}')
            code = 1
    finally:
        os.chdir(previous)
        os.unlink(path)
    return (code or 0), buffer.getvalue(), errors.getvalue()


def check(number, source):
    """(صح؟، رسالة، المخرَج) لمحاولة حل التمرين."""
    exercise = EXERCISES[number - 1]
    code, output, errors = run_source(source)
    got = normalize(output)
    want = exercise['expected']
    if code != 0:
        first = (normalize(errors) or [''])[0]
        return False, f'البرنامج وقع: {first}', output
    if got == want:
        return True, 'صح!', output
    for index, expected in enumerate(want, 1):
        actual = got[index - 1] if index <= len(got) else '(مفيش سطر)'
        if actual != expected:
            return False, f'السطر {index}: المتوقع "{expected}" والطلع "{actual}"', output
    extra = got[len(want):]
    if extra:
        return False, f'فيه سطور زيادة: {extra[:3]}', output
    return False, 'المخرَج مش زي المتوقع', output


def read_solution(argv):
    """الحل من --حل ملف، أو من الإدخال لو مش طرفية، وإلا None."""
    for flag in ('--حل', '--solution'):
        if flag in argv:
            index = argv.index(flag)
            if index + 1 < len(argv):
                path = Path(argv[index + 1])
                if not path.is_file():
                    return None, f'مفيش ملف بالاسم ده: {path}'
                return read_source(path), ''
    if not sys.stdin.isatty():
        text = sys.stdin.read()
        # إدخال فاضي مش حل غلط: زي ما الطالب ما كتبش حاجة.
        return (text, '') if text.strip() else (None, '')
    return None, ''


def main(argv=None):
    """`عمار تمارين [رقم] [--حل ملف]`."""
    argv = list(sys.argv[1:] if argv is None else argv)
    words = [item for item in argv if not item.startswith('-')]
    if not words:
        print('تمارين APL. اختار رقم: عمار تمارين <رقم>')
        print()
        for number, title in enumerate(titles(), 1):
            print(f'  {number:>2}. {title}')
        print()
        print('الحل: عمار تمارين 3 --حل حلي.apl   أو  عمار تمارين 3 < حلي.apl')
        print('محتاج مساعدة؟ عمار تمارين 3 --تلميح   (وبعدها --تلميح 2 لمستوى أعمق)')
        return 0
    try:
        number = int(words[0])
    except ValueError:
        print('اكتب رقم التمرين. مثال: عمار تمارين 1')
        return 2
    if not 1 <= number <= len(EXERCISES):
        print(f'التمارين من 1 لـ {len(EXERCISES)}')
        return 2
    for line in show(number):
        print(line)
    print()
    if '--تلميح' in argv or '--hint' in argv:
        level = None
        for flag in ('--تلميح', '--hint'):
            if flag in argv:
                index = argv.index(flag)
                if index + 1 < len(argv) and argv[index + 1].isdigit():
                    level = int(argv[index + 1])
        shown, total = hints(number, level)
        for position, hint in enumerate(shown, 1):
            print(f'تلميح {position} من {total}: {hint}')
        if len(shown) < total:
            print(f'محتاج أكتر؟ عمار تمارين {number} --تلميح {len(shown) + 1}')
        return 0
    solution, problem = read_solution(argv)
    if problem:
        print(problem)
        return 2
    if solution is None:
        print('ابعت حلك: عمار تمارين %d --حل حلي.apl' % number)
        return 0
    ok, message, output = check(number, solution)
    if output.strip():
        print('الناتج:')
        print(output.rstrip())
        print()
    print(message)
    return 0 if ok else 1


def repl_command(line):
    """لو السطر أمر تمرين جوه الطرفية: (الرقم أو None، هل هو أمر تمارين؟)."""
    text = line.strip()
    if text in ('تمارين', 'exercises'):
        return 0, True
    match = re.match(r'^(?:تمرين|exercise)\s+(\d+)$', text)
    if match:
        return int(match.group(1)), True
    return None, False

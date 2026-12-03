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
        'expected': ['أنا بتعلم APL'],
    },
    {
        'title': 'متغير وحساب',
        'text': 'اعمل متغير س = 7 ومتغير ص = 5، واطبع ناتج س * ص في سطر، وناتج س - ص في سطر تاني.',
        'starter': 'المتغير س = 7\nالمتغير ص = 5\nاطبع(س * ص)\nاطبع(س - ص)\n',
        'expected': ['35', '2'],
    },
    {
        'title': 'نص منسّق',
        'text': 'اعمل متغير اسم = "عمار" واطبع: أهلاً عمار (باستخدام النص المنسّق {اسم}).',
        'starter': 'المتغير اسم = "عمار"\nاطبع("أهلاً {اسم}")\n',
        'expected': ['أهلاً عمار'],
    },
    {
        'title': 'شرط',
        'text': 'اعمل متغير درجة = 55. لو الدرجة 60 أو أكتر اطبع "ناجح"، غير كده اطبع "حاول تاني".',
        'starter': 'المتغير درجة = 55\nلو درجة >= 60:\n    اطبع("ناجح")\nوالا:\n    اطبع("حاول تاني")\n',
        'expected': ['حاول تاني'],
    },
    {
        'title': 'تكرار',
        'text': 'اطبع الأرقام من 1 لـ 5، كل رقم في سطر (استخدم لكل مع نطاق).',
        'starter': 'لكل ع في نطاق(1, 6):\n    اطبع(ع)\n',
        'expected': ['1', '2', '3', '4', '5'],
    },
    {
        'title': 'قوائم',
        'text': 'اعمل قايمة [1, 2, 3, 4] واطبع قايمة فيها كل رقم مضروب في نفسه (فهم القوايم).',
        'starter': 'المتغير أرقام = [1, 2, 3, 4]\nاطبع([ع * ع لكل ع في أرقام])\n',
        'expected': ['[1, 4, 9, 16]'],
    },
    {
        'title': 'دالة',
        'text': 'اكتب دالة اسمها مربع بتاخد رقم وبترجع الرقم في نفسه، واطبع مربع(9).',
        'starter': 'دالة مربع(س):\n    ارجع س * س\n\nاطبع(مربع(9))\n',
        'expected': ['81'],
    },
    {
        'title': 'خطأ متوقع',
        'text': 'استخدم حاول/امسك: جرّب 1 / 0 وامسك الخطأ واطبع "امسكنا الخطأ".',
        'starter': 'حاول:\n    المتغير س = 1 / 0\nامسك مثل خطأ:\n    اطبع("امسكنا الخطأ")\n',
        'expected': ['امسكنا الخطأ'],
    },
]


def titles():
    return [exercise['title'] for exercise in EXERCISES]


def show(number):
    """سطور عرض التمرين (1-based)."""
    exercise = EXERCISES[number - 1]
    lines = [f'تمرين {number} من {len(EXERCISES)}: {exercise["title"]}', '', exercise['text'], '', 'بداية:']
    lines += ['    ' + line for line in exercise['starter'].rstrip('\n').splitlines()]
    return lines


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
    """(رمز الخروج، المخرَج، الخطأ) لتشغيل كود المستخدم."""
    from core.runner.execution import execute_file
    handle, path = tempfile.mkstemp(suffix='.apl')
    buffer, errors = io.StringIO(), io.StringIO()
    try:
        with os.fdopen(handle, 'w', encoding='utf-8') as out:
            out.write(source)
        try:
            with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(errors):
                execute_file(path)
                code = 0
        except SystemExit as exit_error:
            code = exit_error.code or 0
        except Exception as error:  # برنامج المستخدم ممكن يقع بأي طريقة
            errors.write(f'{type(error).__name__}: {error}')
            code = 1
    finally:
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

"""كلمة مكتبة مش مسطبة: نقول المكتبة، ونقول كلمة اللغة القريبة كمان.

`#624`: واحد عايز `continue` كتب `استمر` (أقرب كلمة عربية للمعنى)، والكلمة دي
مسجّلة لمكتبة apl-web، فالرسالة كانت بتوديه يستقر مكتبة مالهاش علاقة باللي هو
عايزه. الاسم موجود في اللغة، بس باسم تاني.

الفحوص بتقرا رسالة الخطأ نفسها من تشغيل برنامج حقيقي، مش من نداء دالة.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
failures = 0


def check(label, ok, detail=''):
    global failures
    print(('PASS  ' if ok else 'FAIL  ') + label + (('  ' + str(detail)[:400]) if not ok else ''))
    if not ok:
        failures += 1


def run(work, name, source):
    path = work / f'{name}.apl'
    path.write_text(source, encoding='utf-8')
    env = dict(os.environ)
    env.pop('APL_LANG', None)
    result = subprocess.run([sys.executable, str(ROOT / 'apl.py'), str(path)],
                            capture_output=True, text=True, encoding='utf-8',
                            env=env, timeout=120)
    return result.returncode, result.stdout + result.stderr


LOOP = 'لكل ع في [1, 2, 3]:\n    لو ع == 2:\n        استمر\n    اطبع(ع)\n'


def main():
    sys.path.insert(0, str(ROOT))
    from core import library_words

    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        code, out = run(work, 'loop', LOOP)
        check('البرنامج بيفضل يوقف بخطأ', code != 0, out)
        check('الرسالة بتقول الكلمة من مكتبة', 'من مكتبة' in out, out)
        check('وبتقول أمر التسطيب', 'عمار مكتبة تحميل' in out, out)
        check('وبتسمّي كلمة اللغة للحلقة: اكمل', 'اكمل' in out, out)
        check('وبتقول إن اكمل هي continue', 'continue' in out, out)

    check('الكلمة المسجلة نفسها بتعرف مكتبتها', library_words.library_for('استمر') is not None)
    text = library_words.hint('استمر')
    check('hint بيرجّع سطرين: المكتبة واللغة', text.count('\n') >= 1, text)
    check('hint فيه اسم المكتبة', 'مكتبة' in text, text)
    check('hint فيه كلمة اللغة', 'اكمل' in text, text)

    empty = library_words.hint('كلمة_مش_موجودة_خالص_زي_ززز')
    check('كلمة مش معروفة خالص مالهاش سطر مكتبة', empty == '' or 'مكتبة' not in empty, empty)

    print('كله نجح' if failures == 0 else f'{failures} فشل')
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())

"""الدالة المدمجة بالاسم، و`مفتاح` كوسيط مسمّى: `مرتب(["bb", "a"], مفتاح=طول)`.

`طول` كانت بتتحوّل لـ`len` بس لما بعدها `(`، فلما تتبعت كقيمة (`مفتاح=طول`) كانت
بتوصل بايثون بالعربي وتقول «الاسم 'طول' مش معرّف». و`مفتاح` نفسها مكانتش في جدول
أسماء الوسائط المسمّاة، فحتى لو الدالة اتظبطت كان الاسم هيفضل عربي.

الفحوص بتشغّل برامج حقيقية وتقرا الخرج.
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
    print(('PASS  ' if ok else 'FAIL  ') + label + (('  ' + str(detail)[:300]) if not ok else ''))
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


CASES = [
    ('مرتب بمفتاح دالة بالاسم',
     'اطبع(مرتب(["bb", "a"], مفتاح=طول))\n', "['a', 'bb']"),
    ('مرتب بمفتاح لامدا',
     'اطبع(مرتب([3, 1, 2], مفتاح=سهم ع: -ع))\n', '[3, 2, 1]'),
    ('مرتب عكسي',
     'اطبع(مرتب([1, 3, 2], عكسي=صواب))\n', '[3, 2, 1]'),
    ('أقصى بمفتاح',
     'اطبع(أقصى(["a", "bbb"], مفتاح=طول))\n', 'bbb'),
    ('أدنى بمفتاح',
     'اطبع(أدنى(["a", "bbb"], مفتاح=طول))\n', 'a'),
    ('الدالة بالاسم في متغيّر',
     'د = طول\nاطبع(د([1, 2, 3]))\n', '3'),
    ('الدالة بالاسم في قاموس',
     'د = {"ط": طول}\nاطبع(د["ط"]([1, 2]))\n', '2'),
    ('النداء العادي لسه شغال',
     'اطبع(طول([1, 2]))\n', '2'),
    ('مفتاح كمتغيّر عادي لسه شغال',
     'مفتاح = 5\nاطبع(مفتاح)\n', '5'),
    ('اسم بيبدأ بكلمة مدمجة مش بيتحوّل',
     'سوبرمان = 5\nاطبع(سوبرمان)\n', '5'),
    ('اسم فيه كلمة مدمجة في النص مش بيتحوّل',
     'طول_القائمة = 3\nاطبع(طول_القائمة)\n', '3'),
]


def main():
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        for index, (name, source, expected) in enumerate(CASES):
            code, out = run(work, f'c{index}', source)
            check(name, code == 0 and expected in out, f'rc={code} {out!r}')

        code, out = run(work, 'bad', 'اطبع(مرتب(["bb", "a"], مفتاح=طول))\n')
        check('مفيش متغير غير معروف', 'APL-E009' not in out, out)
        check('ومفيش Traceback', 'Traceback' not in out, out)

    print('كله نجح' if failures == 0 else f'{failures} فشل')
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())

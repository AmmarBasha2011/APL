"""الثوابت المحجوزة ليها قيمة: `اطبع ط` لازم يطبع π.

`ط` و`ه` و`تاو` و`لانهائي_موجب` في جدول الثوابت في `patterns.py`، والترجمة
بتحوّلهم لـ`math.pi` و`math.e` و`math.tau` و`math.inf`. لكن `math` مكانش موجود
في مساحة البرنامج، فـ`اطبع ط` كان بيطلع `APL-E009`: «الاسم 'math' مش معرّف» —
يعني كلمة معلنة في اللغة إنها محجوزة ومكسورة في نفس الوقت، في أي برنامج.

الموديول بيتحمّل بنفس طريقة باقي موديولات المكتبة القياسية اللي البرنامج بيسميها
من غير استيراد (`zoneinfo`، `decimal`، `fractions`، `string`، `secrets`،
`getpass`، `pprint`): `_apl_LazyMod` في `core/runner/runtime.py`.

قاعدة تانية قريبة بس مش هنا: اسم وسيط اسمه `ط` مش قيمة — الفحص بتاعها في
`tests/test_param_name_not_a_constant.py`.

الفحوص بتشغّل برامج حقيقية وتقرا الخرج.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import utf8_streams, clean_text

utf8_streams()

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


PI = '3.141592653589793'
E = '2.718281828459045'
TAU = '6.283185307179586'

CASES = [
    ('اطبع ط', 'اطبع(ط)\n', PI),
    ('اطبع ه', 'اطبع(ه)\n', E),
    ('اطبع تاو', 'اطبع(تاو)\n', TAU),
    ('لانهائي_موجب', 'اطبع(لانهائي_موجب)\n', 'inf'),
    ('ط في تعبير', 'اطبع(ط * 2)\n', TAU),
    ('ط كقيمة افتراضية', 'دالة ف(س=ط):\n    ارجع س\nاطبع(ف())\n', PI),
    ('ه جوه حساب', 'اطبع(ه > 2.7)\n', 'True'),
    # الاسم اللي في الـprelude مش محجوز: البرنامج يقدر يسمّي متغيّره `math`
    ('math اسم متغيّر للمستخدم', 'math = 5\nاطبع(math)\n', '5'),
    ('math كوسيط', 'دالة ف(math):\n    ارجع math\nاطبع(ف(9))\n', '9'),
    ('string اسم متغيّر للمستخدم', 'string = 5\nاطبع(string)\n', '5'),
]


def main():
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        for index, (name, source, expected) in enumerate(CASES):
            code, out = run(work, f'k{index}', source)
            clean = clean_text(out)
            check(name, code == 0 and expected in clean, f'rc={code} {out!r}')

        code, out = run(work, 'pi', 'اطبع(ط)\n')
        clean = clean_text(out)
        check('مفيش E009 على ط', 'APL-E009' not in clean, out)
        check('ومفيش Traceback', 'Traceback' not in clean, out)

    print('كله نجح' if failures == 0 else f'{failures} فشل')
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())

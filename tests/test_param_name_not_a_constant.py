"""اسم الوسيط مش قيمة: `دالة ف(ط):` لازم تفضل `def ف(ط):`.

الثوابت المحجوزة (`ط` = π، `ه` = e، `لا_شيء`، `صواب`، `خطأ`) بتتحوّل في أي
تعبير عادي، وكانت بتتحوّل كمان على توقيع الدالة كله — يعني على أسماء الوسائط
والتعليق النوعي. فدالة سليمة زي `دالة عدد_طرق(س, ه):` كانت تطلع
`def عدد_طرق(س, math.e):` وتقع بـ`SyntaxError`، والأمثلة الخمسة اللي بتسمّي
وسيط `ط` أو `ه` (857، 1238، 1373، 1668، 2692) وقعت كلها.

القاعدة اللي الفحوص دي بتحرسها: الثابت بيتحوّل في القيمة الافتراضية (`ق=لا_شيء`)
وفي وسيط الديكوريتور (`@dataclass(order=صواب)`)، ومش في مكان الاسم.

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


CASES = [
    ('وسيط اسمه ط',
     'دالة ف(ط):\n    ارجع ط\nاطبع(ف(7))\n', '7'),
    ('وسيط اسمه ه',
     'دالة ف(ه):\n    ارجع ه\nاطبع(ف(7))\n', '7'),
    ('وسيطين ط و ع',
     'دالة ف(ط, ع):\n    ارجع ط + ع\nاطبع(ف(2, 3))\n', '5'),
    ('ط مع قيمة افتراضية ثابتة',
     'دالة ف(ط, ع=خطأ):\n    ارجع ع\nاطبع(ف(1))\n', 'False'),
    ('ط في طريقة جوه صنف',
     'صنف أ:\n    دالة ف(ذات, ط):\n        ارجع ط\nاطبع(أ().ف(9))\n', '9'),
    ('ط في دالة غير متزامنة',
     'دالة_غير_متزامنة ف(ط):\n    ارجع ط\nاطبع("تم")\n', 'تم'),
    ('ط كمتغير حلقة لسه شغال',
     'لكل ط في [1, 2]:\n    اطبع(ط)\n', '2'),
    # النموذج اللي وقع في الأمثلة: دالة بتعدّ المتتاليات المميزة (مثال 857)
    ('دالة عدد_طرق(س, ه) زي مثال 857',
     'دالة عدد_طرق(س, ه):\n'
     '    د = [0] * (طول(ه) + 1)\n'
     '    د[0] = 1\n'
     '    لكل ح في س:\n'
     '        لكل ج في نطاق(طول(ه), 0, -1):\n'
     '            لو ه[ج - 1] == ح:\n'
     '                د[ج] = د[ج] + د[ج - 1]\n'
     '    ارجع د[طول(ه)]\n'
     'اطبع(عدد_طرق("rabbbit", "rabbit"))\n', '3'),
    # حراسة التحويل اللي اتضاف في #869: الثوابت في القيم الافتراضية
    ('لا_شيء كقيمة افتراضية لسه شغالة',
     'دالة ف(ق=لا_شيء):\n    ارجع ق\nاطبع(ف())\n', 'None'),
    ('صواب في وسيط ديكوريتور لسه شغال',
     'من dataclasses استورد dataclass\n@dataclass(order=صواب)\nصنف أ:\n    س: صحيح\nاطبع(أ(1) < أ(2))\n', 'True'),
]


def main():
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        for index, (name, source, expected) in enumerate(CASES):
            code, out = run(work, f'p{index}', source)
            check(name, code == 0 and expected in clean_text(out), f'rc={code} {out!r}')

        code, out = run(work, 'clean', 'دالة ف(ط):\n    ارجع ط\nاطبع(ف(1))\n')
        clean = clean_text(out)
        check('مفيش SyntaxError', 'SyntaxError' not in clean, out)
        check('ومفيش Traceback', 'Traceback' not in clean, out)

    print('كله نجح' if failures == 0 else f'{failures} فشل')
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())

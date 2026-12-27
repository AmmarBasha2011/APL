"""`دالة_إنشاء` بتتنادى كدالة، مش في سطر التعريف بس.

`دالة_إنشاء(ذات, ...)` كانت بتتحوّل لـ`__init__` في سطر التعريف، وخلاص. فلما
ابن ينادي باني الأب — `سوبر().دالة_إنشاء(5)` — الكلمة كانت بتوصل بايثون زي ما
هي، والرسالة تقول «'super' ماعندوش الخاصية 'دالة_إنشاء'». الحل عند المستخدم كان
إنه يكتب `سوبر().__init__(5)`، يعني يعرف الاسم البايثوني.

الفحوص بتشغّل برامج حقيقية وتقرا الخرج.

Usage:  python tests/test_init_call.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")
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
    ('الابن بينادي باني الأب بـ سوبر()',
     'صنف أ:\n'
     '    دالة_إنشاء(ذات, س):\n'
     '        ذات.س = س\n'
     '\n'
     'صنف ب(أ):\n'
     '    دالة_إنشاء(ذات):\n'
     '        سوبر().دالة_إنشاء(5)\n'
     '\n'
     'اطبع(ب().س)\n', '5'),
    ('الابن بينادي باني الأب باسم الصنف',
     'صنف أ:\n'
     '    دالة_إنشاء(ذات, س):\n'
     '        ذات.س = س\n'
     '\n'
     'صنف ب(أ):\n'
     '    دالة_إنشاء(ذات):\n'
     '        أ.دالة_إنشاء(ذات, 7)\n'
     '\n'
     'اطبع(ب().س)\n', '7'),
    ('نداء الباني على كائن موجود',
     'صنف أ:\n'
     '    دالة_إنشاء(ذات):\n'
     '        ذات.س = 1\n'
     '\n'
     'ك = أ()\n'
     'ك.دالة_إنشاء()\n'
     'اطبع(ك.س)\n', '1'),
    ('سطر التعريف لسه بيتحوّل لـ__init__',
     'صنف أ:\n'
     '    دالة_إنشاء(ذات, س):\n'
     '        ذات.س = س\n'
     '\n'
     'اطبع(أ(3).س)\n', '3'),
    ('الوسائط بتوصل كاملة للأب',
     'صنف أ:\n'
     '    دالة_إنشاء(ذات, س, ص=2):\n'
     '        ذات.ن = س + ص\n'
     '\n'
     'صنف ب(أ):\n'
     '    دالة_إنشاء(ذات):\n'
     '        سوبر().دالة_إنشاء(1, ص=10)\n'
     '\n'
     'اطبع(ب().ن)\n', '11'),
]


def main():
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        for index, (name, source, expected) in enumerate(CASES):
            code, out = run(work, f'c{index}', source)
            check(name, code == 0 and expected in out, f'rc={code} {out!r}')

        code, out = run(work, 'bad', CASES[0][1])
        check('مفيش رسالة الخاصية الغلط', 'دالة_إنشاء' not in out.replace('__init__', ''), out)
        check('ومفيش Traceback', 'Traceback' not in out, out)

    print('كله نجح' if failures == 0 else f'{failures} فشل')
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())

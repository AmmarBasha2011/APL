"""استيعاب عربي جوه نداء دالة: `any(ن > 1 لكل ن في [1, 2])` بيساوي `any(...)`.

الشكل ده كان بيرفع `APL-E027` («يمكن نسيت فاصلة»)، وبيشتغل بس لو المستخدم حط
الأقواس المربعة بنفسه: `any([ن > 1 لكل ن في [1, 2]])`. المستخدم مش مطالب يعرف
إن الأقواس هي الفرق.

الفحوص بتشغّل برامج حقيقية وتقرا الخرج، ومابتشوفش الترجمة.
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
    ('any على استيعاب من غير أقواس',
     'اطبع(any(ن > 1 لكل ن في [1, 2]))\n', 'True'),
    ('sum على استيعاب من غير أقواس',
     'اطبع(sum(ن لكل ن في [1, 2, 3]))\n', '6'),
    ('list على استيعاب من غير أقواس',
     'اطبع(list(ن * 2 لكل ن في [1, 2]))\n', '[2, 4]'),
    ('استيعاب جوه نداء جوه نداء',
     'اطبع(str(sum(ن لكل ن في [1, 2])))\n', '3'),
    ('هدفين جوه نداء',
     'ق = [(1, 2), (3, 4)]\nاطبع(sum(أ + ب لكل أ, ب في ق))\n', '10'),
    ('الأقواس المربعة لسه شغالة',
     'اطبع(any([ن > 1 لكل ن في [1, 2]]))\n', 'True'),
    ('الحلقة العادية لسه شغالة',
     'لكل ن في [1, 2]:\n    اطبع(ن)\n', '1'),
    ('نداء عادي من غير استيعاب',
     'اطبع(max(1, 2))\n', '2'),
]


def main():
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        for index, (name, source, expected) in enumerate(CASES):
            code, out = run(work, f'c{index}', source)
            check(name, code == 0 and expected in out, f'rc={code} {out!r}')

        code, out = run(work, 'bad', 'اطبع(any(ن > 1 لكل ن في [1, 2]))\n')
        check('مفيش E027 على الاستيعاب في نداء', 'APL-E027' not in out, out)
        check('ومفيش Traceback', 'Traceback' not in out, out)

    print('كله نجح' if failures == 0 else f'{failures} فشل')
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())

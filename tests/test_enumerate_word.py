"""«عدد» بالشكلين: `عدد(ق)` = enumerate، و`س.عدد(ش)` = `س.count(ش)`.

الكلمة كانت بتتحوّل لـ`.count` في الحالتين، فـ`عدد([10, 20])` كان بيفشل بـ
«list.count() takes exactly one argument (0 given)» — وهي مكتوبة في
`عمار مساعدة` إنها enumerate. الشكلين بقوا مع بعض، وسطر المساعدة بيقول
الاتنين صريح.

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
    ('عدد(ق) بيرجّع أزواج الفهرس والقيمة',
     'اطبع(قائمة(عدد(["a", "b"])))\n', "[(0, 'a'), (1, 'b')]"),
    ('عدد في حلقة',
     'لكل ف, ن في عدد(["a", "b"]):\n    اطبع(ف)\n', '1'),
    ('عدد مع نطاق',
     'اطبع(قائمة(عدد(نطاق(2))))\n', '[(0, 0), (1, 1)]'),
    ('س.عدد(ش) لسه عدّ',
     'س = [1, 2, 1]\nاطبع(س.عدد(1))\n', '2'),
    ('س.عدد(ش) على نص',
     'اطبع("aab".عدد("a"))\n', '2'),
    ('س.عدد(ش) جوه صنف',
     'صنف أ:\n    دالة ف(ذات, س):\n        ارجع س.عدد(1)\nاطبع(أ().ف([1, 1]))\n', '2'),
    ('عد لسه عدّ',
     'س = [1, 1]\nاطبع(س.عد(1))\n', '2'),
]


def main():
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        for index, (name, source, expected) in enumerate(CASES):
            code, out = run(work, f'c{index}', source)
            check(name, code == 0 and expected in out, f'rc={code} {out!r}')

        code, out = run(work, 'bad', 'اطبع(قائمة(عدد(["a"])))\n')
        check('مفيش list.count على عدد', 'list.count()' not in out, out)
        check('ومفيش Traceback', 'Traceback' not in out, out)

    help_text = subprocess.run([sys.executable, str(ROOT / 'apl.py'), 'مساعدة'],
                               capture_output=True, text=True, encoding='utf-8', timeout=120).stdout
    check('سطر المساعدة بيقول الشكلين', 'enumerate' in help_text and 'count' in help_text, help_text[:200])

    print('كله نجح' if failures == 0 else f'{failures} فشل')
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())

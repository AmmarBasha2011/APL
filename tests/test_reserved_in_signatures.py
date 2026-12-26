"""الثوابت المحجوزة في توقيع الدالة: `ق=لا_شيء` و`@dataclass(order=صواب)`.

`لا_شيء` و`صواب` شغالين في أي تعبير عادي، لكن في توقيع دالة أو في وسيط ديكوريتور
كانوا بيوصلوا بايثون بالعربي، فيطلع `APL-E009` «الاسم 'لا_شيء' مش معرّف» — رسالة
بتقول للمستخدم إن الكلمة مش موجودة، وهي موجودة في اللغة.

التوقيع بيتبني في `transpiler.py` مش في `_inline_replace`، فمكانتش بتعدّي على
تحويل الثوابت. الفحوص دي بتشغّل برامج حقيقية وتقرا الخرج.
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
    ('لا_شيء كقيمة افتراضية',
     'دالة ف(ق=لا_شيء):\n    ارجع ق\nاطبع(ف())\n', 'None'),
    ('خطأ كقيمة افتراضية',
     'دالة ف(ق=خطأ):\n    ارجع ق\nاطبع(ف())\n', 'False'),
    ('صواب كقيمة افتراضية',
     'دالة ف(ق=صواب):\n    ارجع ق\nاطبع(ف())\n', 'True'),
    ('القيمة بتتغيّر لما تتبعت',
     'دالة ف(ق=لا_شيء):\n    ارجع ق\nاطبع(ف(5))\n', '5'),
    ('صواب في وسيط ديكوريتور',
     'من dataclasses استورد dataclass\n@dataclass(order=صواب)\nصنف أ:\n    س: صحيح\nاطبع(أ(1) < أ(2))\n', 'True'),
    ('ديكوريتور بأكتر من وسيط',
     'من dataclasses استورد dataclass\n@dataclass(order=صواب, frozen=خطأ)\nصنف أ:\n    س: صحيح\nاطبع(أ(3).س)\n', '3'),
    ('لا_شيء في دالة غير متزامنة',
     'دالة_غير_متزامنة ف(ق=لا_شيء):\n    ارجع ق\nاطبع("تم")\n', 'تم'),
    ('طريقة جوه صنف بقيمة افتراضية',
     'صنف أ:\n    دالة ف(ذات, ق=لا_شيء):\n        ارجع ق\nاطبع(أ().ف())\n', 'None'),
    ('قيمة افتراضية عادية لسه شغالة',
     'دالة ف(ق=7):\n    ارجع ق\nاطبع(ف())\n', '7'),
    ('قيمة افتراضية نصية لسه شغالة',
     'دالة ف(ق="لا_شيء"):\n    ارجع ق\nاطبع(ف())\n', 'لا_شيء'),
]


def main():
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        for index, (name, source, expected) in enumerate(CASES):
            code, out = run(work, f'c{index}', source)
            check(name, code == 0 and expected in out, f'rc={code} {out!r}')

        code, out = run(work, 'bad', 'دالة ف(ق=لا_شيء):\n    ارجع ق\nاطبع(ف())\n')
        check('مفيش E009 على لا_شيء', 'APL-E009' not in out, out)
        check('ومفيش Traceback', 'Traceback' not in out, out)

    print('كله نجح' if failures == 0 else f'{failures} فشل')
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())

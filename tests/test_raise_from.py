"""`ارفع خطأ من سبب` — raise ... from ...، والسبب بيبان من الغلاف.

`ارفع ValueError("رسالة")` كانت شغالة، لكن رفع خطأ مع سبب (`raise X from Y`)
مكانش ليه شكل: `ارفع ValueError("س") من TypeError("أصل")` كان بيرمي `APL-E026`.
والسبب مهم: هو اللي بيقول الخطأ الأصلي اللي اتسبب في الرفع.

الفحوص بتشغّل برامج حقيقية وتقرا الخرج.

Usage:  python tests/test_raise_from.py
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
    ('ارفع مع سبب',
     'حاول:\n'
     '    ارفع ValueError("س") من TypeError("أصل")\n'
     'امسك مثل خطأ:\n'
     '    اطبع("مسكت", خطأ)\n', 'مسكت س'),
    ('السبب بيبان من الغلاف',
     'حاول:\n'
     '    ارفع ValueError("س") من TypeError("أصل")\n'
     'امسك مثل خطأ:\n'
     '    اطبع(خطأ.__cause__)\n', 'أصل'),
    ('من غير سبب __cause__ فاضي',
     'حاول:\n'
     '    ارفع ValueError("س")\n'
     'امسك مثل خطأ:\n'
     '    اطبع(خطأ.__cause__)\n', 'None'),
    ('«من» جوه النص مش بتقسم السطر',
     'حاول:\n'
     '    ارفع ValueError("رسالة من هنا")\n'
     'امسك مثل خطأ:\n'
     '    اطبع("مسكت", خطأ)\n', 'رسالة من هنا'),
    ('«من» جوه الأقواس مش بتقسم',
     'حاول:\n'
     '    ارفع ValueError(نص(1)) من TypeError("أ")\n'
     'امسك مثل خطأ:\n'
     '    اطبع("مسكت")\n', 'مسكت'),
    ('ارفع من غير سبب زي ما هي',
     'حاول:\n'
     '    ارفع ValueError("س")\n'
     'امسك مثل خطأ:\n'
     '    اطبع("مسكت", خطأ)\n', 'مسكت س'),
]


def main():
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        for index, (name, source, expected) in enumerate(CASES):
            code, out = run(work, f'c{index}', source)
            check(name, code == 0 and expected in out, f'rc={code} {out!r}')

        code, out = run(work, 'bare', 'حاول:\n    ارفع ValueError("س")\nامسك مثل خطأ:\n    ارفع\n')
        check('ارفع لوحدها لسه بترفع', code != 0, out)

    print('كله نجح' if failures == 0 else f'{failures} فشل')
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())

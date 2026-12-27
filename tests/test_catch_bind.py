"""`امسك مثل <نوع> ك <اسم>:` — تمسك نوع معيّن وتحتفظ بالخطأ في نفس الوقت.

قبل كده كان فيه شكلين بس: `امسك مثل خطأ:` بيمسك كل الأنواع ويربط، و
`امسك ValueError:` بيمسك النوع من غير ربط. اللي عايز `except ValueError as e`
مكانش قادر: يا يمسك كل حاجة (ويخبي أخطاء تانية)، يا يمسك النوع ومش شايف الخطأ.

الفحوص بتشغّل برامج حقيقية وتقرا الخرج.

Usage:  python tests/test_catch_bind.py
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
    ('نوع معيّن مع ربط الخطأ',
     'حاول:\n'
     '    ارفع ValueError("رسالة")\n'
     'امسك مثل ValueError ك خطأ:\n'
     '    اطبع("مسكت", خطأ)\n', 'مسكت رسالة'),
    ('الاسم اللي بعد ك مش بيتحوّل لثابت',
     'حاول:\n'
     '    ارفع ValueError("رسالة")\n'
     'امسك مثل ValueError ك ه:\n'
     '    اطبع("مسكت", ه)\n', 'مسكت رسالة'),
    ('نوع تاني مش بيتمسك',
     'حاول:\n'
     '    ارفع TypeError("نوع")\n'
     'امسك مثل ValueError ك خطأ:\n'
     '    اطبع("مسكت")\n', 'APL-TypeError'),
    ('امسك مثل خطأ لسه بيمسك كل حاجة',
     'حاول:\n'
     '    ارفع TypeError("نوع")\n'
     'امسك مثل خطأ:\n'
     '    اطبع("مسكت", خطأ)\n', 'مسكت نوع'),
    ('نوع من غير ربط لسه شغال',
     'حاول:\n'
     '    ارفع ValueError("س")\n'
     'امسك ValueError:\n'
     '    اطبع("مسكت")\n', 'مسكت'),
    ('امسك لوحده لسه شغال',
     'حاول:\n'
     '    ارفع ValueError("س")\n'
     'امسك:\n'
     '    اطبع("مسكت")\n', 'مسكت'),
    ('الربط بنوع عام خطأ ك',
     'حاول:\n'
     '    ارفع KeyError("مفتاح")\n'
     'امسك مثل خطأ ك ه:\n'
     '    اطبع("مسكت", ه)\n', 'مسكت'),
]


def main():
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        for index, (name, source, expected) in enumerate(CASES):
            code, out = run(work, f'c{index}', source)
            if expected.startswith('APL-'):
                check(name, code != 0 and expected in out, f'rc={code} {out!r}')
            else:
                check(name, code == 0 and expected in out, f'rc={code} {out!r}')
        code, out = run(work, 'clean', CASES[0][1])
        check('مفيش Traceback في الحالة الشغالة', 'Traceback' not in out, out)

    print('كله نجح' if failures == 0 else f'{failures} فشل')
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())

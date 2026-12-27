"""`فراغ` هي كلمة pass: بلوك مفيش فيه حاجة.

من غيرها كلاس بيرث ومش بيضيف حاجة (`صنف ب(أ):`) مالوش شكل يتكتب: السطر اللي
بعده بيطلع `IndentationError`، والمستخدم مابيعرفش إن فيه كلمة ناقصة. الفحص هنا
بيتأكد إن الكلمة شغالة في كل بلوك، وإن رسالة الخطأ بتقولها للي ميعرفهاش.

Usage:  python tests/test_pass_word.py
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
    ('كلاس بيرث ومش بيضيف حاجة',
     'صنف أ:\n'
     '    دالة ع(ذات):\n'
     '        ارجع 1\n'
     '\n'
     'صنف ب(أ):\n'
     '    فراغ\n'
     '\n'
     'اطبع(ب().ع())\n', '1'),
    ('دالة فاضية',
     'دالة ف():\n'
     '    فراغ\n'
     '\n'
     'اطبع(ف())\n', 'None'),
    ('فرع والا فاضي',
     'لو 1 > 2:\n'
     '    اطبع("أ")\n'
     'والا:\n'
     '    فراغ\n'
     'اطبع("خلص")\n', 'خلص'),
    ('امسك فاضي',
     'حاول:\n'
     '    ارفع ValueError("س")\n'
     'امسك ValueError:\n'
     '    فراغ\n'
     'اطبع("خلص")\n', 'خلص'),
    ('بعد نقطتين',
     'دالة ف():\n'
     '    فراغ:\n'
     '\n'
     'اطبع(ف())\n', 'None'),
    ('جوه بلوك متداخل',
     'لكل س في نطاق(2):\n'
     '    لو س == 1:\n'
     '        فراغ\n'
     'اطبع("خلص")\n', 'خلص'),
]


def main():
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        for index, (name, source, expected) in enumerate(CASES):
            code, out = run(work, f'c{index}', source)
            check(name, code == 0 and expected in out, f'rc={code} {out!r}')

        code, out = run(work, 'empty', 'صنف أ:\n\nاطبع(1)\n')
        check('رسالة البلوك الفاضي بتقول الكلمة', code != 0 and 'فراغ' in out, out)

    print('كله نجح' if failures == 0 else f'{failures} فشل')
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())

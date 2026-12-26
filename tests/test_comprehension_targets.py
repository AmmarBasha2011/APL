"""هدف التفكيك جوه الاستيعاب العربي: `[أ لكل أ, ب في ق]` بيفكك، زي الحلقة.

`لكل أ, ب في ق:` كان شغال كحلقة، ونفس السطر جوه استيعاب كان بيرفع `APL-E027`
ورسالة «يمكن نسيت فاصلة» — الرسالة نفسها بتوديه في اتجاه غلط. السبب إن نمط
الاستيعاب كان بيمسك `\\w+` واحد كهدف، فالفاصلة كانت بتخلي السطر كله يفشل.

الفحوص بتشغّل برامج حقيقية وتقرا الخرج، والطفرة (رجوع `\\w+`) بتخلي أغلبها أحمر.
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
    ('هدفين في استيعاب',
     'ق = [(1, 2), (3, 4)]\nاطبع([أ لكل أ, ب في ق])\n', '[1, 3]'),
    ('الاسمين مستخدمين في التعبير',
     'ق = [(1, 2), (3, 4)]\nاطبع([أ+ب لكل أ, ب في ق])\n', '[3, 7]'),
    ('مسافة زيادة حوالين الفاصلة',
     'ق = [(5, 6)]\nاطبع([أ*ب لكل أ ,ب في ق])\n', '[30]'),
    ('تلات أسماء',
     'ق = [(1, 2, 3)]\nاطبع([أ+ب+ج لكل أ, ب, ج في ق])\n', '[6]'),
    ('هدف واحد لسه شغال',
     'اطبع([ن لكل ن في [1, 2]])\n', '[1, 2]'),
    ('الحلقة العادية لسه شغالة',
     'ق = [(1, 2)]\nلكل أ, ب في ق:\n    اطبع(أ+ب)\n', '3'),
    ('الاستيعاب على قاموس لسه شغال',
     'م = {"a": 1}\nاطبع([ك لكل ك في م])\n', "['a']"),
]


def main():
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        for index, (name, source, expected) in enumerate(CASES):
            code, out = run(work, f'c{index}', source)
            check(name, code == 0 and expected in out, f'rc={code} {out!r}')

        code, out = run(work, 'bad', 'ق = [(1, 2)]\nاطبع([أ لكل أ, ب في ق])\n')
        check('مفيش E027 على التفكيك', 'APL-E027' not in out, out)
        check('ومفيش Traceback', 'Traceback' not in out, out)

    print('كله نجح' if failures == 0 else f'{failures} فشل')
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())

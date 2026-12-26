"""استيعاب القاموس والمجموعة: `{ك: ك لكل ك في ص}` و`{ع لكل ع في ص}`.

الشكلين كانوا بيرفعوا `APL-E027` («يمكن نسيت فاصلة»)، و`[ن لكل ن في ص]` (قائمة)
كان شغال — الفرق إن الأقواس معقوفة. القاعدة واحدة للاتنين، والفرق بينهم النقطتين
بس، زي بايثون.

الفحوص بتشغّل برامج حقيقية وتقرا الخرج، وفيها إن قاموس عادي مابيتغيّرش.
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
    ('استيعاب قاموس', 'م = {ك: ك * 2 لكل ك في [1, 2]}\nاطبع(م[1])\n', '2'),
    ('استيعاب قاموس بيستخدم الاسمين',
     'ق = [1, 2, 3]\nم = {ن: ن * ن لكل ن في ق}\nاطبع(م[3])\n', '9'),
    ('استيعاب قاموس من أزواج',
     'ق = [(1, 2), (3, 4)]\nم = {أ: ب لكل أ, ب في ق}\nاطبع(م[3])\n', '4'),
    ('استيعاب مجموعة بيشيل التكرار',
     'م = {ع لكل ع في [1, 1, 2]}\nاطبع(طول(م))\n', '2'),
    ('استيعاب مجموعة على نص',
     'م = {ح لكل ح في "aab"}\nاطبع(طول(م))\n', '2'),
    ('قاموس عادي لسه شغال', 'م = {"a": 1}\nاطبع(م["a"])\n', '1'),
    ('قاموس فاضي لسه شغال', 'م = {}\nاطبع(طول(م))\n', '0'),
    ('استيعاب قائمة لسه شغال', 'اطبع([ن لكل ن في [1, 2]])\n', '[1, 2]'),
    ('نص فيه أقواس معقوفة لسه نص',
     'اطبع("{س}")' + '\n', ''),
]


def main():
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        for index, (name, source, expected) in enumerate(CASES):
            code, out = run(work, f'c{index}', source)
            ok = code == 0 and expected in out
            if name == 'نص فيه أقواس معقوفة لسه نص':
                ok = code != 0 and '{س}' in out  # س مش معرّفة: الرسالة بتوريها زي ما هي
            check(name, ok, f'rc={code} {out!r}')

        code, out = run(work, 'bad', 'م = {ك: ك لكل ك في [1, 2]}\nاطبع(م[1])\n')
        check('مفيش E027 على استيعاب القاموس', 'APL-E027' not in out, out)
        check('ومفيش Traceback', 'Traceback' not in out, out)

    print('كله نجح' if failures == 0 else f'{failures} فشل')
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())

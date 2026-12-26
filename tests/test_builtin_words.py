"""أقصى/أدنى/مرتب: أكبر قيمة، أصغر قيمة، وقائمة مرتّبة.

التلات كلمات مكتوبين في `core/library_scaffold.py` كأسماء بايثون المكافئة
(`max`/`min`/`sorted`) للي بيولّد مكتبة، و`مجموع` شغالة فعلًا في اللغة — لكن
التلاتة دول كانوا «متغير غير معروف»، و`data/library_word_sources.json` مفيهوش
حد فيهم، يعني مكانش في مكتبة بتوفّرهم.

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
    ('أقصى على قائمة', 'اطبع(أقصى([1, 5, 3]))\n', '5'),
    ('أدنى على قائمة', 'اطبع(أدنى([1, 5, 3]))\n', '1'),
    ('أقصى على نص', 'اطبع(أقصى("abc"))\n', 'c'),
    ('أقصى بين قيمتين', 'اطبع(أقصى(3, 9))\n', '9'),
    ('مرتب بيرجّع قائمة جديدة',
     'ق = [3, 1, 2]\nم = مرتب(ق)\nاطبع(م)\nاطبع(ق)\n', '[1, 2, 3]'),
    ('مرتب على نصوص', 'اطبع(مرتب(["bb", "a"]))\n', "['a', 'bb']"),
    ('أقصى جوه تعبير', 'اطبع(أقصى([1, 5]) + أدنى([1, 5]))\n', '6'),
    ('طول لسه شغالة', 'اطبع(طول([1, 2]))\n', '2'),
    ('نطاق لسه شغالة', 'اطبع(قائمة(نطاق(3)))\n', '[0, 1, 2]'),
]


def main():
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        for index, (name, source, expected) in enumerate(CASES):
            code, out = run(work, f'c{index}', source)
            check(name, code == 0 and expected in out, f'rc={code} {out!r}')

        code, out = run(work, 'bad', 'اطبع(أقصى([1, 5]))\n')
        check('مفيش متغير غير معروف', 'APL-E009' not in out, out)
        check('ومفيش Traceback', 'Traceback' not in out, out)

    print('كله نجح' if failures == 0 else f'{failures} فشل')
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())

"""رسالة الاسم غير المعروف: بتقول الموضع والسبب، والاقتراح لما الفرق يبان.

تلات حالات من #622:

1. اسم جوه نص (`"أهلا {الاسم}"`): الأقواس بتتفسّر كمتغير، فالمفروض الرسالة
   تقول ده وتشاور على `{{ }}`، مش تدوّر على مكتبة بالاسم ده، والسهم يقع على
   الاسم نفسه مش على أول السطر.
2. اسم فيه حرف من نص تاني (`nظّف`): الحرفين شكلهم قريب على الشاشة، فالمفروض
   الرسالة تقول إن فيه حرف لاتيني وتقول رقمه، بدل «هل تقصد» لاسم شكله مطابق.
3. اسمين بيتفرقوا في التشكيل بس (`نظف` و`نظّف`): مفيش اقتراح، لأن الفرق مش باين.

والحالة اللي لازم تفضل زي ما هي: غلطة إملائية فرقها باين (`اطبعع`) لسه بتقترح.

Usage:  python tests/test_unknown_name_message.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# ويندوز بيدي الأنابيب cp1252، وطباعة اسم عربي بتوقف السكربت نفسه.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8', errors='replace')
failures = 0


def check(label, ok, detail=''):
    global failures
    print(('PASS  ' if ok else 'FAIL  ') + label + (('  ' + str(detail)[:400]) if not ok else ''))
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


TEXT = 'س = "أهلا {الاسم}، طلبك جاهز."\nاطبع(س)\n'
MIXED = 'دالة نظّف(س):\n    ارجع س\n\nاطبع(nظّف("سطر"))\n'
TASHKEEL = 'دالة نظّف(س):\n    ارجع س\n\nاطبع(نظف("سطر"))\n'


def main():
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)

        code, out = run(work, 'text', TEXT)
        check('اسم جوه نص: البرنامج لسه بيقف', code != 0, out)
        check('اسم جوه نص: الرسالة بتشرح الأقواس', '{{ }}' in out, out)
        check('اسم جوه نص: مفيش سطر مكتبة', 'apl-devtools' not in out, out)
        check('اسم جوه نص: مفيش اقتراح', 'هل تقصد' not in out, out)
        column = TEXT.splitlines()[0].index('{الاسم}') + 2
        caret = [line for line in out.splitlines() if '^' in line]
        check('اسم جوه نص: السهم على الاسم', caret and caret[-1].index('^') + 1 == column,
              f'caret={caret[-1] if caret else None!r} want column={column}')

        code, out = run(work, 'mixed', MIXED)
        check('اسم فيه حرف تاني: الرسالة بتقول لاتيني', 'لاتيني' in out, out)
        check('اسم فيه حرف تاني: الرسالة بتقول رقم الحرف', 'الحرف رقم 1' in out, out)
        check('اسم فيه حرف تاني: مفيش اقتراح', 'هل تقصد' not in out, out)

        code, out = run(work, 'tashkeel', TASHKEEL)
        check('فرق التشكيل بس: مفيش اقتراح مطابق', 'هل تقصد: نظّف' not in out, out)

        code, out = run(work, 'typo', 'اطبعع("مرحبا")\n')
        check('غلطة إملائية واضحة لسه بتقترح', 'هل تقصد: اطبع' in out, out)

        code, out = run(work, 'own', 'عدد_الطلاب = 3\nاطبع(عدد_الطلب)\n')
        check('غلطة في اسم البرنامج لسه بتقترح', 'هل تقصد: عدد_الطلاب' in out, out)

        code, out = run(work, 'ok', 'اسم = "ع"\nاطبع("أهلا {اسم}")\n')
        check('القوس جوه نص بمتغير معرّف لسه بيطبع', code == 0 and 'أهلا ع' in out, out)

    print('كله نجح' if failures == 0 else f'{failures} فشل')
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())

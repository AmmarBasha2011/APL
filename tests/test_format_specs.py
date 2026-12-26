"""مواصفات التنسيق في النص العادي: `{س:03d}` و`{ع:.2f}` بيتنفّذوا، واللي مش مدعوم بيوقف بخطأ.

`اطبع("[{س:03d}]")` كان بيطبع `[{س:03d}]` وكود الخروج ٠ — الحالة الساكنة الوحيدة
في #622: البرنامج بيكمل، والمستخدم بيشوف أقواسه مطبوعة وهو فاكر إنها شغالة.
السبب إن النمط اللي بيحوّل النص لمُنسَّق كان بيسمح بحرف نوع واحد (`d`) أو سطر
من علامات، فـ`03d` و`.2f` مكانوش بيتطابقوا خالص.

الفحوص دي بتشغّل برامج حقيقية وتقرا الخرج، مش بتبص على الترجمة:
- `03d` و`.2f` و`10.3f` بيطلعوا القيمة صح.
- اللي كان شغال قبل كده (`>6`، `d`، `x`، `,`، `.1%`) لسه شغال.
- مواصفة ASCII مش مدعومة (`qq`) بتوقف البرنامج بخطأ `APL-E048` وسطر حل، مش
  ترجّع النص زي ما هو.
- النص العربي بعد النقطتين (`{ملاحظة: مهم}`) والـJSON (`{"a": 1}`) بيفضلوا نص.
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
    ('صفر بادئ', 'س = 42\nاطبع("[{س:03d}]")\n', '[042]'),
    ('دقة عشرية', 'ع = 3.14159\nاطبع("[{ع:.2f}]")\n', '[3.14]'),
    ('عرض ودقة', 'ع = 3.14159\nاطبع("[{ع:10.3f}]")\n', '[     3.142]'),
    ('محاذاة لسه شغالة', 'س = 42\nاطبع("[{س:>6}]")\n', '[    42]'),
    ('نوع d لسه شغال', 'س = 42\nاطبع("[{س:d}]")\n', '[42]'),
    ('ست عشري لسه شغال', 'س = 42\nاطبع("[{س:x}]")\n', '[2a]'),
    ('فاصلة الآلاف لسه شغالة', 'س = 42\nاطبع("[{س:,}]")\n', '[42]'),
    ('نسبة لسه شغالة', 'ع = 3.14159\nاطبع("[{ع:.1%}]")\n', '[314.2%]'),
    ('صفر وست عشري مع بعض', 'س = 42\nاطبع("[{س:04x}]")\n', '[002a]'),
    ('نص عربي بعد النقطتين بيفضل نص', 'اطبع("{ملاحظة: مهم}")\n', '{ملاحظة: مهم}'),
    ('JSON بيفضل نص', 'اطبع(\'{"a": 1}\')\n', '{"a": 1}'),
]


def main():
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        for index, (name, source, expected) in enumerate(CASES):
            code, out = run(work, f'c{index}', source)
            check(name, code == 0 and expected in out, f'rc={code} {out!r}')

        code, out = run(work, 'bad', 'س = 42\nاطبع("[{س:qq}]")\n')
        check('مواصفة مش مدعومة بتوقف البرنامج', code != 0, f'rc={code} {out!r}')
        check('وبتقول الكود APL-E048', 'APL-E048' in out, out)
        check('وبتسمّي المواصفة نفسها', 'qq' in out, out)
        check('وبتدي سطر حل عن التنسيق', 'مواصفة التنسيق' in out, out)
        check('ومابتطبعش النص زي ما هو', '[{س:qq}]' not in out, out)
        check('ومفيش Traceback للمستخدم', 'Traceback' not in out, out)

        code, out = run(work, 'ok', 'س = 7\nاطبع("س = {س}")\n')
        check('الاستبدال العادي لسه شغال', code == 0 and 'س = 7' in out, out)

    print('كله نجح' if failures == 0 else f'{failures} فشل')
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())

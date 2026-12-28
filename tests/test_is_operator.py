"""`هو` و`مش هو` — `is` و`is not`.

`core/frompython.py` بيحوّل `is` لـ«هو» و`is not` لـ«مش هو» في جدولين (OPS
وCOMPARE)، و`tools/build_grammar.py` بيعتبر «هو» عامل في تلوين المحرر. لكن
اللغة نفسها كانت بترفضهم: `اطبع 1 هو 1` بيرمي `APL-E027` («يمكن نسيت فاصلة»).
يعني برنامج بايثون فيه `if x is None:` بيتحوّل لعربي مش بيشتغل.

الفحوص بتشغّل برامج حقيقية وتقرا الخرج، ومعاها فحص تحويل من بايثون للعربي.

Usage:  python tests/test_is_operator.py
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
failures = []


def check(label, ok, detail=''):
    print(('PASS  ' if ok else 'FAIL  ') + label + (('  ' + str(detail)[:300]) if not ok else ''))
    if not ok:
        failures.append(label)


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
    ('هو بين قيمتين متساويتين', 'اطبع 1 هو 1\n', 'True'),
    ('هو بين قيمتين مختلفتين', 'اطبع 1 هو 2\n', 'False'),
    ('هو مع لا_شيء', 'المتغير س = لا_شيء\nاطبع س هو لا_شيء\n', 'True'),
    ('مش هو', 'اطبع 1 مش هو 2\n', 'True'),
    ('مش هو بين قيمتين متساويتين', 'اطبع 1 مش هو 1\n', 'False'),
    ('هو بيتكلم عن نفس الكائن', 'المتغير ق = [1]\nالمتغير ص = ق\nاطبع ص هو ق\n', 'True'),
    ('قايمتين متساويتين مش نفس الكائن', 'اطبع [1] مش هو [1]\n', 'True'),
    ('هو جوه شرط', 'المتغير س = لا_شيء\nلو س هو لا_شيء:\n    اطبع "فاضي"\n', 'فاضي'),
    ('هو جوه استيعاب', 'اطبع [ع لكل ع في [1, لا_شيء] لو ع هو لا_شيء]\n', '[None]'),
]

with tempfile.TemporaryDirectory(prefix='apl-is-') as tmp:
    work = Path(tmp)
    for label, source, expected in CASES:
        code, out = run(work, 'prog', source)
        check(label, code == 0 and expected in out, out.strip()[:300])

    # النص اللي فيه «هو» مايتغيّرش: الكلمة جوّه نص مش عامل.
    for label, source, expected in [
        ('كلمة هو جوّه نص', 'اطبع "هو هنا"\n', 'هو هنا'),
        ('هو جوّه نص مرتين', 'اطبع "الاسم: هو هو"\n', 'الاسم: هو هو'),
        ('هو جوّه تعليق', 'المتغير س = 1  # هو\nاطبع س\n', '1'),
    ]:
        code, out = run(work, 'text', source)
        check(label, code == 0 and expected in out, out.strip()[:300])

# التحويل من بايثون: اللي frompython.py بيطلّعه لازم يشتغل زي ما هو.
sys.path.insert(0, str(ROOT))
from core.frompython import convert  # noqa: E402

source_python = 'x = None\nif x is None:\n    print("فاضي")\nif x is not 1:\n    print("مش واحد")\n'
converted = convert(source_python).text
check('التحويل بيطلّع «هو»', 'هو' in converted, converted[:300])
with tempfile.TemporaryDirectory(prefix='apl-is-py-') as tmp:
    code, out = run(Path(tmp), 'converted', converted)
    check('البرنامج المحوّل من بايثون بيشتغل', code == 0 and 'فاضي' in out and 'مش واحد' in out,
          out.strip()[:300])

print()
print('كل فحوص «هو» و«مش هو» نجحت' if not failures else '%d فحص فشل' % len(failures))
if failures:
    sys.exit(1)

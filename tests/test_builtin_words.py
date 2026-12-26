"""أقصى/أدنى/مرتب: أكبر قيمة، أصغر قيمة، وقائمة مرتّبة.

الطريق اللي الكلمات دي بتعدّي عليه هو `_INLINE_FUNCS` في `core/runner/patterns.py`
و`_INLINE_FUNC_PATTERN` اللي بيتنفّذ في `_inline_replace` (`inline_replacer.py`).
`core/library_scaffold.py` عنده نفس الأسماء بس للي بيولّد مكتبة، مش للغة.

الفحوص بتشغّل برامج حقيقية وتقرا الخرج، وبعدين تتأكد من الطريق نفسه ومن حدوده:
الكلمة بتتحوّل لما تيجي لوحدها، ومابتتحوّلش لما تكون جوه كلمة أطول — `تدفق_أقصى()`
اسم دالة للمستخدم ومينفعش يبقى `تدفق_max()`. الحد ده هو اللي خلّى كسر متعمّد في
الجدول (max بدل maxx) يعدّي على فحص الأمثلة من غير ما يبان: مفيش مثال بينادي
`أقصى(` لوحده.
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
failures = 0

#: البيئة اللي البرنامج بيتشغّل فيها: مبنية هنا بالكامل، مش منقولة من بيئة الـCI.
#: النسخة الكاملة من البيئة كانت بتودّي أي توكن موجود فيها للبرنامج اللي تحت
#: الاختبار، وخرج البرنامج بيتطبع في تقرير الفشل (CodeQL 2752). وحتى نسخة
#: بأسماء مختارة فضلت تخلّي نفس المسار موجود، فمفيش قراءة لبيئة العملية هنا خالص.
#: البيت اللي الطفل بيشوفه جوه مجلد الاختبار المؤقت، فالاختبار مستقل عن بيت
#: الـrunner أصلًا: على ويندوز `pathlib.Path.home()` بيقرا USERPROFILE (أو
#: HOMEDRIVE+HOMEPATH)، وعلى لينكس HOME، و`tempfile` بيقرا TMPDIR وTEMP/TMP.
def child_env(work):
    home = work / 'home'
    home.mkdir(parents=True, exist_ok=True)
    return {
        'HOME': str(home),
        'USERPROFILE': str(home),
        'HOMEDRIVE': home.drive or '',
        'HOMEPATH': str(home)[len(home.drive):] if home.drive else str(home),
        'TMPDIR': str(work), 'TEMP': str(work), 'TMP': str(work),
        'PATH': os.defpath,
        'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1',
    }


#: أي سلسلة طويلة من حروف/أرقام زي دي هي شكل توكن أو مفتاح، مش خرج عادي.
_TOKEN_SHAPE = re.compile(r'[A-Za-z0-9_\-]{24,}')


def excerpt(text, limit=300):
    """مقتطف للتقارير: سطر واحد، مقصوص، ومن غير أي حاجة شكلها توكن."""
    return _TOKEN_SHAPE.sub('***', ' '.join(str(text).split()))[:limit]


def check(label, ok, detail=''):
    global failures
    print(('PASS  ' if ok else 'FAIL  ') + label + (('  ' + str(detail)[:300]) if not ok else ''))
    if not ok:
        failures += 1


def run(work, name, source):
    path = work / f'{name}.apl'
    path.write_text(source, encoding='utf-8')
    env = child_env(work)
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
            check(name, code == 0 and expected in out, f'rc={code} {excerpt(out)!r}')

        code, out = run(work, 'bad', 'اطبع(أقصى([1, 5]))\n')
        check('مفيش متغير غير معروف', 'APL-E009' not in out, excerpt(out))
        check('ومفيش Traceback', 'Traceback' not in out, excerpt(out))

    path_checks()

    print('كله نجح' if failures == 0 else f'{failures} فشل')
    return 1 if failures else 0


#: الكلمة -> الاسم الداخلي، على الطريق اللي البرنامج بيمشي عليه فعلًا.
PATH = [
    ('أقصى', 'max'), ('أدنى', 'min'), ('مرتب', 'sorted'),
    ('طول', 'len'), ('نطاق', 'range'), ('سوبر', 'super'),
]

#: كلمات فيها اسم مضمن جواها؛ لازم تفضل زي ما هي.
BOUNDARY = [
    'تدفق_أقصى()', 'أقصى_حجم', 'مرتب_سابق', 'طول_الموجة()', 'نطاق_زمني',
]


def path_checks():
    """الطريق الحقيقي: `_inline_replace`، وحدوده."""
    sys.path.insert(0, str(ROOT))
    from core.runner.inline_replacer import _inline_replace

    for word, target in PATH:
        source = f'{word}(3, 5)'
        check(f'{word}(...) -> {target}(...)',
              _inline_replace(source) == f'{target}(3, 5)', _inline_replace(source))

    for source in BOUNDARY:
        check(f'{source} مابيتغيّرش', _inline_replace(source) == source, _inline_replace(source))


if __name__ == '__main__':
    raise SystemExit(main())

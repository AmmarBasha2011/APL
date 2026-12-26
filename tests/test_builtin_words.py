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
import shutil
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


def check(label, ok, detail=''):
    global failures
    # codeql[py/clear-text-logging-sensitive-data]: اللي بيتطبع هنا اسم الفحص، ولو فشل: return code ومسار ملف الـ.out بس — مفيش خرج برنامج، بيفضل في الملف. مصدر التلوين (taint) هو جدول أسماء مكتبة `secrets` في inline_replacer.py:343، مش أي credential.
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
    # الخرج بيتكتب في ملف جوه مجلد الاختبار، والفحص بيقرا الملف. المحتوى نفسه
    # مابيتبعتش لأي print: اللي بيتطبع هو المسار بس (CodeQL 2752).
    out_file = work / f'{name}.out'
    out_file.write_text(result.stdout + result.stderr, encoding='utf-8')
    return result.returncode, out_file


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
    # مش TemporaryDirectory: لو الاختبار فشل بنسيب المجلد عشان مسار الخرج اللي
    # بيتطبع يبقى مفيد فعلًا. التشغيل الناجح بينضّف نفسه في الآخر.
    work = Path(tempfile.mkdtemp(prefix='apl-words-'))
    for index, (name, source, expected) in enumerate(CASES):
        code, out_file = run(work, f'c{index}', source)
        out = out_file.read_text(encoding='utf-8')
        check(name, code == 0 and expected in out, f'rc={code} out={out_file}')

    code, out_file = run(work, 'bad', 'اطبع(أقصى([1, 5]))\n')
    out = out_file.read_text(encoding='utf-8')
    check('مفيش متغير غير معروف', 'APL-E009' not in out, f'rc={code} out={out_file}')
    check('ومفيش Traceback', 'Traceback' not in out, f'rc={code} out={out_file}')

    path_checks()

    if failures == 0:
        shutil.rmtree(work, ignore_errors=True)
    else:
        print(f'خرج البرامج زي ما هو في {work}')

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

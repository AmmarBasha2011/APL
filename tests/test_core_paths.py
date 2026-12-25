"""core/ نضيف من المسارات المبنية على قيمة مش معروفة — والقاعدة نفسها بتشتغل.

القاعدة المقلوبة من CLAIMS: أي `Path(...)` أو `join(...)` أو `open(...)` وسيطه
اسم مش باراميتر للدالة ومش ثابت على مستوى الوحدة. المسح على المستودع كله لقى
18 موضع: ولا واحد في core/، والباقي في الفحص والأدوات وخط الأنابيب (مجلدات
مؤقتة وملفات بيسّمّيها المستخدم).

النطاق هنا core/ بس، بالقصد: ده الكود اللي بيشتغل عند الناس. الباقي بره النطاق
بسبب مكتوب، ومش بسبب إنه عدّى.

وفي نفس الملف فحص تاني بيزرع مخالفة في مجلد مؤقت ويتأكد إن المسح بيلقطها —
عشان مسح مكسور مايبقاش أخضر.
"""
import importlib.util
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location('survey_paths', ROOT / 'tools' / 'survey_paths.py')
assert _spec and _spec.loader
survey = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(survey)

failures = 0


def check(label, ok, detail=''):
    global failures
    print(('PASS  ' if ok else 'FAIL  ') + label + (('\n  ' + str(detail)) if not ok and detail else ''))
    if not ok:
        failures += 1


def scan(root):
    found = []
    for path in sorted(Path(root).rglob('*.py')):
        if survey.SKIP & set(path.relative_to(root).parts):
            continue
        found.extend(survey.scan_file(path, Path(root)))
    return found


def main():
    found = scan(ROOT / 'core')
    detail = '\n  '.join(f'{item["path"]}:{item["line"]}  {item["source"][:80]}' for item in found)
    check('core/ مفيش فيه مسار من قيمة مش معروفة', not found, detail)
    check('العدد اللي اتفحص مش صفر', len(list((ROOT / 'core').rglob('*.py'))) > 50)

    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        (root / 'mod.py').write_text(
            'from pathlib import Path\n\n\ndef read():\n    return Path(pasted).read_text()\n',
            encoding='utf-8')
        planted = scan(root)
        check('مخالفة مزروعة بتتلقط', len(planted) == 1, planted)
        (root / 'mod.py').write_text(
            'from pathlib import Path\n\n\ndef read(raw):\n    return Path(raw).read_text()\n',
            encoding='utf-8')
        check('باراميتر مابيتحسبش مخالفة', not scan(root))

    print('كله نجح' if failures == 0 else f'{failures} فشل')
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())

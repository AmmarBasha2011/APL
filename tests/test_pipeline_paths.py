"""خط الأنابيب: عضو من ملفات حزمة مابيقراش بره مجلد التسطيب."""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location('safe_paths', ROOT / 'pipeline' / 'safe_paths.py')
assert _spec and _spec.loader
safe_paths = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(safe_paths)
under = safe_paths.under
identifier = safe_paths.identifier

failures = 0


def check(label, ok, detail=''):
    global failures
    print(('PASS  ' if ok else 'FAIL  ') + label + (('  ' + str(detail)) if not ok and detail else ''))
    if not ok:
        failures += 1


def main():
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp) / 'site-packages'
        (root / 'pkg' / 'sub').mkdir(parents=True)
        (root / 'pkg' / 'sub' / 'mod.py').write_text('x = 1\n', encoding='utf-8')
        (Path(temp) / 'secret.txt').write_text('secret\n', encoding='utf-8')

        target, why = under(root, 'pkg/sub/mod.py')
        check('ملف جوه الجذر بيتقرا', target is not None and target.is_file(), why)
        check('الملف الجوهري بيرجع محتواه',
              target is not None and target.read_text(encoding='utf-8') == 'x = 1\n')

        hostile, why = under(root, '../../secret.txt')
        check('عضو بيطلع بره الجذر بيترفض', hostile is None, why)
        check('الرفض بيقول السبب', 'بره' in why, why)

        absolute, why = under(root, str(Path(temp) / 'secret.txt'))
        check('مسار مطلق بره الجذر بيترفض', absolute is None, why)

        check('اسم عادي يعدّي', identifier('requests') and identifier('zope.interface'))
        check('اسم فيه شحطة يعدّي', identifier('ruamel-yaml'))
        check('اسم فيه / مابيعدّيش', not identifier('../../etc/passwd'))
        check('نقطتين مابيعدّيوش', not identifier('..'))
        check('اسم فاضي مابيعدّيش', not identifier(''))

        source = (ROOT / 'pipeline' / '1_screen.py').read_text(encoding='utf-8')
        check('الفحص بيمر على under', 'under(root, fp)' in source)
        check('الفحص بيمر على identifier', 'identifier(lib)' in source)

    print('كله نجح' if failures == 0 else f'{failures} فشل')
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())

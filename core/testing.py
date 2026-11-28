"""عمار اختبار: نظام اختبارات جوه اللغة.

ملف الاختبار اسمه `اختبار_*.apl` أو `*_اختبار.apl` أو `test_*.apl` أو `*_test.apl`.
كل دالة اسمها يبدأ بـ `اختبار_` أو `test_` هي اختبار. الاختبار ينجح لو خلص
من غير خطأ، ويفشل لو `تأكد` أو أي خطأ طلع منه.

مساعدين جاهزين جوه ملف الاختبار:
    تأكد_يساوي(الفعلي, المتوقع)   تأكد_مختلف(أ, ب)   تأكد_خطأ(دالة)
    تأكد_قريب(أ, ب, فرق=1e-9)    تأكد_فيه(عنصر, مجموعة)
"""
import sys
import time
import traceback
from pathlib import Path

PREFIXES = ('اختبار_', 'test_')
FILE_PREFIXES = ('اختبار_', 'test_')
FILE_SUFFIXES = ('_اختبار', '_test')


def is_test_file(path: Path) -> bool:
    if path.suffix != '.apl':
        return False
    stem = path.stem
    return stem.startswith(FILE_PREFIXES) or stem.endswith(FILE_SUFFIXES)


def discover(targets):
    """Test files under the given files/folders (default: current folder)."""
    found = []
    for target in targets or ['.']:
        path = Path(target)
        if path.is_file():
            found.append(path)
        elif path.is_dir():
            found.extend(sorted(p for p in path.rglob('*.apl')
                                if is_test_file(p) and '.git' not in p.parts))
    return found


def _helpers():
    def تأكد_يساوي(الفعلي, المتوقع):
        if الفعلي != المتوقع:
            raise AssertionError(f'المتوقع {المتوقع!r} لكن الفعلي {الفعلي!r}')

    def تأكد_مختلف(أ, ب):
        if أ == ب:
            raise AssertionError(f'المفروض مختلفين لكن الاتنين {أ!r}')

    def تأكد_خطأ(دالة, نوع=Exception):
        try:
            دالة()
        except نوع:
            return
        raise AssertionError('المتوقع إن الدالة تطلّع خطأ ومطلعتش')

    def تأكد_قريب(أ, ب, فرق=1e-9):
        if abs(أ - ب) > فرق:
            raise AssertionError(f'{أ!r} مش قريب من {ب!r} (الفرق أكبر من {فرق})')

    def تأكد_فيه(عنصر, مجموعة):
        if عنصر not in مجموعة:
            raise AssertionError(f'{عنصر!r} مش موجود في {مجموعة!r}')

    return {k: v for k, v in locals().items() if k.startswith('تأكد_')}


def _line_of(error, compilation, filename):
    from core.runner.source import source_line
    line = None
    for frame in traceback.extract_tb(error.__traceback__):
        if frame.filename == filename:
            line = source_line(compilation.python, frame.lineno)
    return line


def run_file(path: Path, verbose=False, out=print):
    """Run one test file. Returns (passed, failed)."""
    from core.runner.execution import Compilation, diagnostic, project_imports
    from core.runner.main import _RUNTIME
    source = path.read_text(encoding='utf-8')
    try:
        compilation = Compilation(source, str(path.resolve()))
    except Exception as error:
        out(f'✗ {path}: الملف فيه خطأ')
        out(diagnostic(error, None, source, str(path)))
        return 0, 1
    namespace = {'__name__': '__apl_test__', '__file__': str(path.resolve())}
    namespace.update(_helpers())
    old_path = sys.path[:]
    sys.path.insert(0, str(path.resolve().parent))
    try:
        with project_imports(path.resolve().parent):
            exec(compile(_RUNTIME, '<apl-runtime>', 'exec'), namespace)
            exec(compilation.code, namespace)
    except Exception as error:
        out(f'✗ {path}: فشل تحميل الملف')
        out(diagnostic(error, compilation, source, str(path.resolve())))
        sys.path[:] = old_path
        return 0, 1
    tests = [(n, f) for n, f in namespace.items()
             if n.startswith(PREFIXES) and callable(f)]
    passed = failed = 0
    for name, func in tests:
        start = time.perf_counter()
        try:
            func()
        except BaseException as error:
            if isinstance(error, KeyboardInterrupt):
                raise
            failed += 1
            line = _line_of(error, compilation, str(path.resolve()))
            where = f' (سطر {line})' if line else ''
            msg = str(error) or ('التأكد فشل' if isinstance(error, AssertionError) else type(error).__name__)
            out(f'  ✗ {name}{where}: {msg}')
            if verbose:
                traceback.print_exc()
        else:
            passed += 1
            ms = (time.perf_counter() - start) * 1000
            if verbose:
                out(f'  ✓ {name} ({ms:.1f} ms)')
    if not tests:
        out(f'  تنبيه: مفيش دوال اختبار في {path} (اسمها لازم يبدأ بـ اختبار_ أو test_)')
    out(f'{"✓" if not failed else "✗"} {path}: نجح {passed}، فشل {failed}')
    sys.path[:] = old_path
    return passed, failed


def main(args):
    verbose = any(a in ('-v', '--تفصيل', '--verbose') for a in args)
    targets = [a for a in args if not a.startswith('-')]
    files = discover(targets)
    if not files:
        print('مفيش ملفات اختبار. الاسم لازم يكون اختبار_*.apl أو *_اختبار.apl '
              '(أو test_*.apl / *_test.apl).', file=sys.stderr)
        return 1
    total_pass = total_fail = 0
    for file in files:
        p, f = run_file(file, verbose=verbose)
        total_pass += p
        total_fail += f
    print(f'\nالنتيجة: {total_pass} نجح، {total_fail} فشل، في {len(files)} ملف')
    return 1 if total_fail else 0

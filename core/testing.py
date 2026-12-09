"""عمار اختبار: نظام اختبارات جوه اللغة.

ملف الاختبار اسمه `اختبار_*.apl` أو `*_اختبار.apl` أو `test_*.apl` أو `*_test.apl`.
كل دالة اسمها يبدأ بـ `اختبار_` أو `test_` هي اختبار. الاختبار ينجح لو خلص
من غير خطأ، ويفشل لو `تأكد` أو أي خطأ طلع منه.

مساعدين جاهزين جوه ملف الاختبار:
    تأكد_يساوي(الفعلي, المتوقع)   تأكد_مختلف(أ, ب)   تأكد_خطأ(دالة)
    تأكد_قريب(أ, ب, فرق=1e-9)    تأكد_فيه(عنصر, مجموعة)
    تأكد_يرفع(دالة, نص=None, نوع=Exception)   لازم ترفع خطأ، ولو النص اتحدد لازم يكون جواه
    تخطى(السبب='')                الاختبار بيتخطى من غير فشل، وبيتحسب في التقرير
    متوقع_يفشل(دالة, السبب=None)   الفشل متوقع: لو دالة فشلت الاختبار يعدي، ولو نجحت يبقى فشل
"""
import json
import sys
import time
import traceback
from pathlib import Path
from core.runner.source import read_source

PREFIXES = ('اختبار_', 'test_')
FILE_PREFIXES = ('اختبار_', 'test_')
FILE_SUFFIXES = ('_اختبار', '_test')


class SkipTest(Exception):
    """اتخطى: الاختبار اتخطى عن قصد، وبيتحسب في التقرير على إنه متخطى."""


class ExpectedFailure(Exception):
    """متوقع_يفشل: الاختبار فشل زي ما كان متوقع، فمش فشل حقيقي."""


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

    def تأكد_يرفع(دالة, نص=None, نوع=Exception):
        try:
            دالة()
        except نوع as خطأ:
            if نص is not None and str(نص) not in str(خطأ):
                raise AssertionError(f'الخطأ اللي طلع مش فيه "{نص}": {خطأ}') from None
            return
        raise AssertionError('المتوقع إن الدالة تطلّع خطأ ومطلعتش')

    def تأكد_فيه(عنصر, مجموعة):
        if عنصر not in مجموعة:
            raise AssertionError(f'{عنصر!r} مش موجود في {مجموعة!r}')

    def تخطى(السبب=''):
        raise SkipTest(السبب or 'اتخطى')

    def متوقع_يفشل(دالة, السبب=None):
        try:
            دالة()
        except SkipTest:
            raise
        except Exception as خطأ:
            raise ExpectedFailure(السبب or str(خطأ) or type(خطأ).__name__) from None
        raise AssertionError('الاختبار ده كان متوقع يفشل لكنه نجح')

    return {k: v for k, v in locals().items()
            if k.startswith('تأكد_') or k in ('تخطى', 'متوقع_يفشل')}


def _line_of(error, compilation, filename):
    from core.runner.source import source_line
    line = None
    for frame in traceback.extract_tb(error.__traceback__):
        if frame.filename == filename:
            line = source_line(compilation.python, frame.lineno)
    return line


def run_file(path: Path, verbose=False, out=print, pattern=None):
    """Run one test file. Returns (passed, failed, records).

    `pattern` keeps only tests whose name contains it. `records` holds one dict
    per test (name, ok, ms, message) so `--json` and the timing summary can use
    the same data.
    """
    from core.runner.execution import Compilation, diagnostic, project_imports
    from core.runner.main import _RUNTIME
    source = read_source(path)
    try:
        compilation = Compilation(source, str(path.resolve()))
    except Exception as error:
        out(f'✗ {path}: الملف فيه خطأ')
        out(diagnostic(error, None, source, str(path)))
        return 0, 1, [{'name': str(path), 'ok': False, 'ms': 0.0, 'message': 'الملف فيه خطأ'}]
    namespace = {'__name__': '__apl_test__', '__file__': str(path.resolve())}
    namespace.update(_helpers())
    old_path = sys.path[:]
    sys.path.insert(0, str(path.resolve().parent))
    try:
        with project_imports(path.resolve().parent):
            from core.runner.cache import runtime_code as _runtime_code
            exec(_runtime_code(_RUNTIME), namespace)
            exec(compilation.code, namespace)
    except Exception as error:
        out(f'✗ {path}: فشل تحميل الملف')
        out(diagnostic(error, compilation, source, str(path.resolve())))
        sys.path[:] = old_path
        return 0, 1, [{'name': str(path), 'ok': False, 'ms': 0.0, 'message': 'فشل تحميل الملف'}]
    tests = [(n, f) for n, f in namespace.items()
             if n.startswith(PREFIXES) and callable(f)]
    if pattern:
        tests = [(n, f) for n, f in tests if pattern in n]
    passed = failed = 0
    records = []
    for name, func in tests:
        start = time.perf_counter()
        try:
            func()
        except SkipTest as خطأ:
            ms = (time.perf_counter() - start) * 1000
            msg = str(خطأ) or 'اتخطى'
            out(f'  - {name}: اتخطى — {msg}')
            records.append({'name': name, 'ok': True, 'status': 'skipped', 'ms': round(ms, 1),
                            'message': msg})
        except ExpectedFailure as خطأ:
            ms = (time.perf_counter() - start) * 1000
            msg = str(خطأ) or 'فشل متوقع'
            out(f'  ~ {name}: فشل متوقع — {msg}')
            records.append({'name': name, 'ok': True, 'status': 'xfail', 'ms': round(ms, 1),
                            'message': msg})
        except Exception as error:
            failed += 1
            ms = (time.perf_counter() - start) * 1000
            line = _line_of(error, compilation, str(path.resolve()))
            where = f' (سطر {line})' if line else ''
            msg = str(error) or ('التأكد فشل' if isinstance(error, AssertionError) else type(error).__name__)
            out(f'  ✗ {name}{where}: {msg}')
            records.append({'name': name, 'ok': False, 'status': 'failed', 'ms': round(ms, 1),
                            'message': msg, 'line': line})
            if verbose:
                traceback.print_exc()
        else:
            passed += 1
            ms = (time.perf_counter() - start) * 1000
            records.append({'name': name, 'ok': True, 'status': 'ok', 'ms': round(ms, 1), 'message': ''})
            if verbose:
                out(f'  ✓ {name} ({ms:.1f} ms)')
    if not tests:
        out(f'  تنبيه: مفيش دوال اختبار في {path} (اسمها لازم يبدأ بـ اختبار_ أو test_)')
    counts = ''
    skipped = sum(1 for r in records if r['status'] == 'skipped')
    xfailed = sum(1 for r in records if r['status'] == 'xfail')
    if skipped:
        counts += f'، اتخطى {skipped}'
    if xfailed:
        counts += f'، فشل متوقع {xfailed}'
    out(f'{"✓" if not failed else "✗"} {path}: نجح {passed}، فشل {failed}{counts}')
    sys.path[:] = old_path
    return passed, failed, records


def main(args):
    """عمار اختبار [مسار] [--تفصيل] [--json] [--مرشح نص]"""
    verbose = any(a in ('-v', '--تفصيل', '--verbose') for a in args)
    as_json = any(a in ('--json', '--جيسون') for a in args)
    pattern = None
    for flag in ('--مرشح', '--filter', '--name'):
        if flag in args:
            index = args.index(flag)
            if index + 1 < len(args):
                pattern = args[index + 1]
            args = [a for at, a in enumerate(args)
                    if at != index and not (at == index + 1 and pattern)]
    targets = [a for a in args if not a.startswith('-')]
    files = discover(targets)
    if not files:
        message = ('مفيش ملفات اختبار. الاسم لازم يكون اختبار_*.apl أو *_اختبار.apl '
                   '(أو test_*.apl / *_test.apl).')
        if as_json:
            print(json.dumps({'files': [], 'passed': 0, 'failed': 0, 'error': message},
                             ensure_ascii=True, indent=2), file=sys.__stdout__)
        else:
            print(message, file=sys.stderr)
        return 1
    total_pass = total_fail = total_skip = total_xfail = 0
    report = []
    slowest = (-1.0, '')
    # في وضع --json المخرَج لازم يفضل JSON صافي، فالتفاصيل بتتكتب على stderr.
    sink = (lambda text='': print(text, file=sys.stderr)) if as_json else print
    for file in files:
        p, f, records = run_file(file, verbose=verbose, pattern=pattern, out=sink)
        total_pass += p
        total_fail += f
        skipped = sum(1 for r in records if r['status'] == 'skipped')
        xfailed = sum(1 for r in records if r['status'] == 'xfail')
        total_skip += skipped
        total_xfail += xfailed
        report.append({'path': str(file), 'passed': p, 'failed': f,
                       'skipped': skipped, 'xfailed': xfailed, 'tests': records})
        for record in records:
            if record['ms'] > slowest[0]:
                slowest = (record['ms'], record['name'])
    if as_json:
        # JSON بحروف ASCII: طبقة اتجاه العربي بتحط علامات حوالين أي سطر فيه
        # عربي، وده بيكسر JSON لأي أداة بتقراه. القيم نفسها بتفضل عربية لما
        # الأداة تفك الترميز.
        print(json.dumps({'files': report, 'passed': total_pass, 'failed': total_fail,
                          'skipped': total_skip, 'xfailed': total_xfail,
                          'slowest': {'name': slowest[1], 'ms': slowest[0]}},
                         ensure_ascii=True, indent=2), file=sys.__stdout__)
        return 1 if total_fail else 0
    counts = ''
    if total_skip:
        counts += f'، اتخطى {total_skip}'
    if total_xfail:
        counts += f'، فشل متوقع {total_xfail}'
    print(f'\nالنتيجة: {total_pass} نجح، {total_fail} فشل{counts}، في {len(files)} ملف')
    if slowest[1]:
        print(f'أبطأ اختبار: {slowest[1]} ({slowest[0]:.1f} ms)')
    return 1 if total_fail else 0

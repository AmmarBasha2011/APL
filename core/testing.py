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
    حالات(دالة, صفوف, أسماء=None)  اختبار بمعاملات: الدالة بتتنادى مرة لكل صف، وكل صف بيتحسب اختبار
    بديل_وهمي(دالة, بيرجع=None, بيرفع=None)  بديل بيسجّل النداءات ويرجّع قيمة أو يرفع خطأ
    بديل_مكتبة(مكتبة, "الاسم", ...)  يستبدل دالة في مكتبة بالبديل، وبيرجع الأصل بعد الاختبار
"""
import json
import os
import signal
import sys
import threading
import time
import traceback
from pathlib import Path
from core.runner.source import read_source

PREFIXES = ('اختبار_', 'test_')
FILE_PREFIXES = ('اختبار_', 'test_')
FILE_SUFFIXES = ('_اختبار', '_test')


#: سقف الوقت للاختبار الواحد بالثواني، عشان حلقة مالهاش نهاية ما تعلّقش الـCI.
DEFAULT_TIMEOUT = 30.0

#: البدائل اللي لسه مركّبة على مكتبات: (المكتبة, الاسم, الأصل). بترجع لأصلها بعد
#: كل اختبار، فاختبار مش بيسرّب تعديله للاختبار اللي بعده.
_PATCHES = []


def _restore_patches():
    """يرجّع كل دالة مكتبة اتستبدلت ببديل وهمي لأصلها."""
    while _PATCHES:
        module, name, original = _PATCHES.pop()
        try:
            setattr(module, name, original)
        except Exception:
            pass


class TestTimeout(Exception):
    """الاختبار عدّى المهلة، فاتوقف واتحسب فشل بدل ما يعلّق التشغيل."""


class SkipTest(Exception):
    """اتخطى: الاختبار اتخطى عن قصد، وبيتحسب في التقرير على إنه متخطى."""


class ExpectedFailure(Exception):
    """متوقع_يفشل: الاختبار فشل زي ما كان متوقع، فمش فشل حقيقي."""


def _run_with_timeout(func, seconds):
    """Run one test with a wall-clock cap.

    On a POSIX main thread an interval timer interrupts it wherever it is, so a
    `طالما صواب` loop really stops. Elsewhere (Windows) the test runs in a
    daemon thread and is abandoned when the cap passes: the run continues and
    the test is reported as a timeout.
    """
    if not seconds or seconds <= 0:
        return func()
    main_thread = threading.current_thread() is threading.main_thread()
    if hasattr(signal, 'SIGALRM') and main_thread:
        def fire(signum, frame):
            raise TestTimeout(seconds)
        previous = signal.signal(signal.SIGALRM, fire)
        signal.setitimer(signal.ITIMER_REAL, seconds)
        try:
            return func()
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous)
    box = {}

    def target():
        try:
            box['value'] = func()
        except BaseException as error:      # noqa: BLE001 - reported to the caller
            box['error'] = error

    worker = threading.Thread(target=target, daemon=True)
    worker.start()
    worker.join(seconds)
    if worker.is_alive():
        raise TestTimeout(seconds)
    if 'error' in box:
        raise box['error']
    return box.get('value')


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
    #: حالات الاختبارات اللي ليها معاملات: id(الدالة) -> الصفوف وأسماءها.
    cases = {}

    def حالات(الدالة, صفوف, أسماء=None):
        """اختبار بمعاملات: الدالة بتتنادى مرة لكل صف في الجدول.

        كل صف بيتحسب اختبار لوحده، فالنجاح والفشل بيتعدّوا لكل حالة. `أسماء`
        اختياري: اسم لكل صف يظهر في التقرير بدل رقمه.
        """
        rows = [tuple(row) if isinstance(row, (list, tuple)) else (row,) for row in (صفوف or [])]
        cases[id(الدالة)] = {'func': الدالة, 'rows': rows, 'names': list(أسماء or [])}
        return الدالة

    globals()['_PARAM_CASES'] = cases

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

    def بديل_وهمي(الأصلي=None, بيرجع=None, بيرفع=None, اسم=None):
        """بديل وهمي: بيسجّل كل نداء، ويرجّع `بيرجع` أو يرفع `بيرفع`.

        لو `بيرجع` دالة، بتتنادى بنفس الوسائط ونتيجتها هي اللي بترجع. النداءات
        محفوظة في `البديل.نداءات` (كل نداء: قاموس فيه وسائط ومسمّاة).
        """
        نداءات_البديل = []

        def الوهمي(*وسائط, **مسمّاة):
            نداءات_البديل.append({'وسائط': وسائط, 'مسمّاة': dict(مسمّاة)})
            if بيرفع is not None:
                raise بيرفع
            if callable(بيرجع):
                return بيرجع(*وسائط, **مسمّاة)
            return بيرجع

        الوهمي.نداءات = نداءات_البديل
        الوهمي.الأصلي = الأصلي
        الوهمي.__name__ = اسم or getattr(الأصلي, '__name__', 'بديل_وهمي')
        return الوهمي

    def بديل_مكتبة(المكتبة, الاسم, بيرجع=None, بيرفع=None):
        """يستبدل `المكتبة.الاسم` ببديل وهمي، وبيرجّع الأصل بعد الاختبار.

        بيرجّع البديل، فتقدر تقرا نداءاته: `البديل.نداءات`.
        """
        if not hasattr(المكتبة, الاسم):
            raise AttributeError(f'{getattr(المكتبة, "__name__", المكتبة)} مفيهوش {الاسم}')
        الأصل = getattr(المكتبة, الاسم)
        البديل = بديل_وهمي(الأصل, بيرجع=بيرجع, بيرفع=بيرفع, اسم=الاسم)
        setattr(المكتبة, الاسم, البديل)
        _PATCHES.append((المكتبة, الاسم, الأصل))
        return البديل

    def نداءات_البديل(البديل):
        """قايمة النداءات: كل واحدة قاموس {'وسائط': (...), 'مسمّاة': {...}}."""
        return list(getattr(البديل, 'نداءات', []))

    def عدد_النداءات(البديل):
        return len(getattr(البديل, 'نداءات', []))

    def آخر_نداء(البديل):
        نداءات_البديل = getattr(البديل, 'نداءات', [])
        return نداءات_البديل[-1] if نداءات_البديل else None

    def استرجع_الأصل(البديل):
        """يرجّع الدالة الأصلية بدل البديل على طول، من غير ما تستنى آخر الاختبار."""
        global _PATCHES
        for entry in list(_PATCHES):
            module, name, original = entry
            if getattr(module, name, None) is البديل:
                setattr(module, name, original)
                _PATCHES.remove(entry)
        return getattr(البديل, 'الأصلي', None)

    names = ('تخطى', 'متوقع_يفشل', 'حالات', 'بديل_وهمي', 'بديل_مكتبة',
             'نداءات_البديل', 'عدد_النداءات', 'آخر_نداء', 'استرجع_الأصل')
    return {k: v for k, v in locals().items()
            if k.startswith('تأكد_') or k in names}


def _line_of(error, compilation, filename):
    from core.runner.source import source_line
    line = None
    for frame in traceback.extract_tb(error.__traceback__):
        if frame.filename == filename:
            line = source_line(compilation.python, frame.lineno)
    return line


def run_file(path: Path, verbose=False, out=print, pattern=None, timeout=DEFAULT_TIMEOUT):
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
        return 0, 1, [{'name': str(path), 'ok': False, 'status': 'failed', 'ms': 0.0,
                       'message': 'الملف فيه خطأ'}]
    namespace = {'__name__': '__apl_test__', '__file__': str(path.resolve())}
    namespace.update(_helpers())
    old_path = sys.path[:]
    sys.path.insert(0, str(path.resolve().parent))
    try:
        with project_imports(path.resolve().parent):
            from core.runner.cache import runtime_code as _runtime_code

            def load():
                exec(_runtime_code(_RUNTIME), namespace)
                exec(compilation.code, namespace)

            _run_with_timeout(load, timeout)
    except TestTimeout:
        out(f'✗ {path}: الملف نفسه عدّى المهلة ({timeout:g} ثانية)')
        sys.path[:] = old_path
        return 0, 1, [{'name': str(path), 'ok': False, 'status': 'timeout', 'ms': 0.0,
                       'message': f'الملف عدّى المهلة ({timeout:g} ثانية)'}]
    except Exception as error:
        out(f'✗ {path}: فشل تحميل الملف')
        out(diagnostic(error, compilation, source, str(path.resolve())))
        sys.path[:] = old_path
        return 0, 1, [{'name': str(path), 'ok': False, 'status': 'failed', 'ms': 0.0,
                       'message': 'فشل تحميل الملف'}]
    tests = [(n, f) for n, f in namespace.items()
             if n.startswith(PREFIXES) and callable(f)]
    if pattern:
        tests = [(n, f) for n, f in tests if pattern in n]
    # اختبار بمعاملات: كل صف في الجدول بيتحسب اختبار لوحده
    from functools import partial
    cases = globals().get('_PARAM_CASES') or {}
    expanded = []
    for name, func in tests:
        entry = cases.get(id(func))
        if not entry:
            expanded.append((name, func))
            continue
        if not entry['rows']:
            def _no_cases():
                raise SkipTest('مفيش حالات للاختبار ده')
            expanded.append((f'{name}[مفيش حالات]', _no_cases))
            continue
        for index, row in enumerate(entry['rows'], 1):
            label = entry['names'][index - 1] if index - 1 < len(entry['names']) else str(index)
            expanded.append((f'{name}[{label}]', partial(func, *row)))
    tests = expanded
    passed = failed = 0
    records = []
    for name, func in tests:
        start = time.perf_counter()
        try:
            _run_with_timeout(func, timeout)
        except TestTimeout:
            failed += 1
            ms = (time.perf_counter() - start) * 1000
            msg = f'اتجاوز المهلة ({timeout:g} ثانية)'
            out(f'  ⏱ {name}: {msg}')
            records.append({'name': name, 'ok': False, 'status': 'timeout', 'ms': round(ms, 1),
                            'message': msg})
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
        finally:
            # البدائل الوهمية بترجع لأصلها بعد كل اختبار، فاختبار مش بيسرّب تعديله.
            _restore_patches()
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


#: أقصى عدد عمليات متوازية، عشان تشغيل 200 ملف ما يفتحش 200 عملية مرة واحدة.
MAX_WORKERS = 8

#: التشغيل المتوازي بيتفعّل بـ--عمّال. الافتراضي لسه ملف ورا ملف: اتنين من
#: ملفات اختبار المبتدئ ممكن يكتبوا نفس الملف المؤقت أو يفتحوا نفس المنفذ،
#: والتشغيل المتوازي بيحوّل ده لفشل متقطّع مش مفهوم. بعد ما نسمع من مستخدمين
#: حقيقيين، الافتراضي بيتقلب.
DEFAULT_WORKERS = 1


def default_workers(count, workers=None):
    """عدد العمليات: اللي المستخدم طلبه، أو الافتراضي التسلسلي.

    مش بنحدّه بعدد الأنوية: الجهاز اللي بيقول نواة واحدة (حاويات كثيرة كده)
    لسه بيستفيد من التوازي في الاختبارات اللي بتستنى شبكة أو ملفات، والمستخدم
    اللي طلب رقم بياخده.
    """
    if workers is None:
        workers = DEFAULT_WORKERS
    if workers <= 1 or count <= 1:
        return 1
    return max(1, min(workers, count, MAX_WORKERS))


def _run_one(payload):
    """عملية فرعية: تشغّل ملف واحد وترجّع سطور تقريره مع سجلاته.

    الدالة على مستوى الوحدة عشان تتبعت للعملية الفرعية (pickling)، والسطور
    بترجع بدل ما تتطبع عشان الترتيب يفضل زي الترتيب التسلسلي.
    """
    path_str, verbose, pattern, timeout = payload
    lines = []
    start = time.perf_counter()
    passed, failed, records = run_file(Path(path_str), verbose=verbose,
                                       pattern=pattern, out=lines.append,
                                       timeout=timeout)
    elapsed_ms = (time.perf_counter() - start) * 1000
    return path_str, passed, failed, records, lines, elapsed_ms


def _timed_out(payload, timeout):
    """نتيجة ملف عدّى المهلة من ناحية الوالد (العملية الفرعية اتقتلت)."""
    path_str = payload[0]
    message = f'الملف عدّى المهلة ({timeout:g} ثانية)'
    record = {'name': path_str, 'ok': False, 'status': 'timeout', 'ms': 0.0,
              'message': message}
    return (path_str, 0, 1, [record], [f'✗ {path_str}: {message}'], timeout * 1000)


def _kill_pool(pool):
    """يقتل عمليات التشغيل المتوازي بدل ما يستنى حلقة مالهاش نهاية.

    على ويندوز مفيش SIGALRM، فالمهلة جوه العملية الفرعية بتسيب الحلقة بتلف في
    الخلفية. الوالد هو اللي بيقدر يوقفها فعلاً.
    """
    try:
        pool.shutdown(wait=False, cancel_futures=True)
    except Exception:
        pass
    for process in list(getattr(pool, '_processes', {}).values()):
        try:
            process.terminate()
        except Exception:
            pass


def run_files(files, workers=None, verbose=False, pattern=None,
              timeout=DEFAULT_TIMEOUT, out=print):
    """يشغّل ملفات الاختبار، على عمليات متوازية لما workers > 1.

    بيرجّع [(المسار, نجح, فشل, السجلات, مدة الملف بالمللي)] بنفس ترتيب `files`،
    فالتقرير في التشغيل المتوازي بيطلع بنفس شكل التشغيل التسلسلي بالحرف.
    """
    files = list(files)
    workers = default_workers(len(files), workers)
    if workers <= 1 or len(files) <= 1:
        results = []
        for file in files:
            start = time.perf_counter()
            passed, failed, records = run_file(file, verbose=verbose, pattern=pattern,
                                               out=out, timeout=timeout)
            results.append((str(file), passed, failed, records,
                            (time.perf_counter() - start) * 1000))
        return results
    payloads = [(str(file), verbose, pattern, timeout) for file in files]
    outcomes = None
    try:
        from concurrent.futures import ProcessPoolExecutor, TimeoutError as FuturesTimeout
        outcomes = []
        remaining = list(payloads)
        # الوالد بيدّي كل ملف مهلة أطول شوية من مهلة الاختبار نفسه. لو العملية
        # الفرعية علّقت (ويندوز بيسيب الحلقة بتلف)، بيقتلها ويكمّل في عمليات جديدة.
        deadline = (timeout + 10) if timeout else None
        while remaining:
            pool = ProcessPoolExecutor(max_workers=workers)
            futures = [pool.submit(_run_one, payload) for payload in remaining]
            rest = []
            killed = False
            for position, future in enumerate(futures):
                try:
                    outcomes.append(future.result(timeout=deadline))
                except FuturesTimeout:
                    outcomes.append(_timed_out(remaining[position], timeout))
                    _kill_pool(pool)
                    rest = remaining[position + 1:]
                    killed = True
                    break
            if killed:
                remaining = rest
                continue
            pool.shutdown(wait=True)
            remaining = []
    except Exception as error:
        # مفيش عمليات متوازية في البيئة دي (أو الـpickling اتمنع): بنكمّل تسلسل.
        out(f'تنبيه: التشغيل المتوازي مش متاح ({type(error).__name__})، هنكمّل ملف ورا ملف')
        outcomes = None
    if outcomes is None:
        results = []
        for file in files:
            start = time.perf_counter()
            passed, failed, records = run_file(file, verbose=verbose, pattern=pattern,
                                               out=out, timeout=timeout)
            results.append((str(file), passed, failed, records,
                            (time.perf_counter() - start) * 1000))
        return results
    results = []
    for path_str, passed, failed, records, lines, elapsed_ms in outcomes:
        for line in lines:
            out(line)
        results.append((path_str, passed, failed, records, elapsed_ms))
    return results


def main(args):
    """عمار اختبار [مسار] [--تفصيل] [--json] [--مرشح نص] [--مهلة ثواني]"""
    verbose = any(a in ('-v', '--تفصيل', '--verbose') for a in args)
    as_json = any(a in ('--json', '--جيسون') for a in args)
    junit_path = None
    html_path = None
    if '--junit' in args or '--junit-خرج' in args:
        junit_path = 'test-results.xml'
        if '--junit-خرج' in args:
            index = args.index('--junit-خرج')
            if index + 1 < len(args) and not args[index + 1].startswith('-'):
                junit_path = args[index + 1]
                args = [a for at, a in enumerate(args) if at != index + 1]
        args = [a for a in args if a not in ('--junit', '--junit-خرج')]
    if '--html' in args or '--html-خرج' in args:
        html_path = 'test-report.html'
        if '--html-خرج' in args:
            index = args.index('--html-خرج')
            if index + 1 < len(args) and not args[index + 1].startswith('-'):
                html_path = args[index + 1]
                args = [a for a in args if at != index + 1]
        args = [a for a in args if a not in ('--html', '--html-خرج')]
    timeout = DEFAULT_TIMEOUT
    for flag in ('--مهلة', '--timeout'):
        if flag in args:
            index = args.index(flag)
            value = args[index + 1] if index + 1 < len(args) else ''
            try:
                timeout = max(0.0, float(value))
            except ValueError:
                print(f'مهلة مش مفهومة: {value}. مثال: --مهلة 10', file=sys.stderr)
                return 2
            args = [a for at, a in enumerate(args)
                    if at != index and not (at == index + 1 and value)]
    workers = None
    for flag in ('--عمّال', '--workers'):
        if flag in args:
            index = args.index(flag)
            value = args[index + 1] if index + 1 < len(args) else ''
            if value and not value.startswith('-'):
                try:
                    workers = int(value)
                except ValueError:
                    print(f'عدد عمّال مش مفهوم: {value}. مثال: --عمّال 4', file=sys.stderr)
                    return 2
                if workers < 1:
                    print(f'عدد العمّال لازم يكون 1 أو أكتر: {value}', file=sys.stderr)
                    return 2
                args = [a for at, a in enumerate(args)
                        if at != index and not (at == index + 1 and value)]
            else:
                # --عمّال من غير رقم: عدد أنوية الجهاز (بحد أقصى MAX_WORKERS)
                workers = MAX_WORKERS
                args = [a for a in args if a != flag]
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
    started_at = time.perf_counter()
    total_pass = total_fail = total_skip = total_xfail = 0
    report = []
    slowest = (-1.0, '')
    # في وضع --json المخرَج لازم يفضل JSON صافي، فالتفاصيل بتتكتب على stderr.
    sink = (lambda text='': print(text, file=sys.stderr)) if as_json else print
    results = run_files(files, workers=workers, verbose=verbose, pattern=pattern,
                        out=sink, timeout=timeout)
    serial_ms = sum(entry[4] for entry in results)
    for file, p, f, records, _ms in results:
        total_pass += p
        total_fail += f
        skipped = sum(1 for r in records if r['status'] == 'skipped')
        xfailed = sum(1 for r in records if r['status'] == 'xfail')
        total_skip += skipped
        total_xfail += xfailed
        report.append({'path': str(file), 'passed': p, 'failed': f,
                       'skipped': skipped, 'xfailed': xfailed, 'tests': records,
                       'timeout': timeout})
        for record in records:
            if record['ms'] > slowest[0]:
                slowest = (record['ms'], record['name'])
    elapsed = time.perf_counter() - started_at
    used_workers = default_workers(len(files), workers)
    if used_workers > 1 and len(files) > 1:
        # المكسب = مجموع وقت الملفات لواحدها / الوقت اللي التشغيل خده فعلاً.
        gained = (serial_ms / 1000) / elapsed if elapsed > 0 else 0
        print(f'متوازي: {len(files)} ملف على {used_workers} عمليات في {elapsed:.1f} ثانية، '
              f'تسلسلي كان هياخد {serial_ms / 1000:.1f} ثانية (أسرع {gained:.1f}×)',
              file=sys.stderr if as_json else sys.stdout)
    if junit_path or html_path:
        from core import testreports
        for target, render in ((junit_path, testreports.junit_xml),
                               (html_path, testreports.html_report)):
            if not target:
                continue
            try:
                Path(target).write_text(
                    render(report, total_pass, total_fail, total_skip, total_xfail, elapsed),
                    encoding='utf-8')
                print(f'{target}: اتكتب', file=sys.stderr if as_json else sys.stdout)
            except OSError as error:
                print(f'مش قادر أكتب {target}: {error}', file=sys.stderr)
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

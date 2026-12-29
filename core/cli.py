"""عمار - واجهة سطر الأوامر للغة APL.

الأوامر الأساسية:
    عمار شغل ملف.apl          تشغيل برنامج
    عمار فحص ملف.apl          فحص الصياغة بدون تشغيل
    عمار ترجمة ملف.apl        طباعة كود Python المترجم
    عمار طرفية                موجه تفاعلي (REPL)
    عمار نسخة                 رقم الإصدار
    عمار مساعدة               المساعدة الكاملة
    عمار محطة                 APL Terminal: طرفية للنظام وكود APL (سطر أوامر)
    عمار توثيق                APL Docs: التوثيق بدون نت، ومتزامن مع الريبو
    عمار برامج                لانشر: كل برامج APL في نافذة واحدة (مجمّعة)
    عمار معرض-المكتبات        APL Libraries: صفحة المكتبات المعتمدة
    عمار أمثلة                APL Examples: تصفح الأمثلة وانسخها وشغلها
    عمار قياس                 APL Benchmark: قياس السرعة (--أساس ملف --حد 20 بوابة أداء للـCI)
    عمار مسح-الكاش [مسار]     حذف الترجمات المخزنة (هنا وفي جذر المشروع، أو في المسار)

المشاريع:
    عمار مشروع جديد <اسم>     مجلد مشروع جديد جاهز للتشغيل
    عمار مشروع تشغيل          تشغيل المشروع اللي في المجلد الحالي
    عمار مشروع بيئة           بيئة مكتبات خاصة بالمشروع
    عمار مشروع قفل            apl.lock في جذر المشروع: النسخ اللي المشروع بيستخدمها
    عمار مشروع استعادة        ثبّت النسخ اللي في apl.lock على أي جهاز (بيعمل بيئة لو مش موجودة)

المكتبات:
    عمار مكتبة تحميل <اسم>    تحميل مكتبة إلى مجلد المكتبات
    عمار مكتبة قائمة          المكتبات المثبتة
    عمار مكتبة بحث <كلمة> [فلتر]  البحث في مكتبات APL: --فئة --رخصة --كلمات --حديث --اختبارات
    عمار مكتبة حذف <اسم>      حذف مكتبة محمّلة
    عمار مكتبة قفل            إصدارات المكتبات المثبتة (lockfile)
    عمار مكتبة استعادة        تنزيل المكتبات المسجّلة في القفل بإصداراتها
    عمار مكتبة تحقق <اسم>     المكتبة اللي عندك قديمة ولا لأ، وأمر التحديث
    عمار مكتبة حدّث <اسم>|--الكل  ينزّل النسخة المنشورة، ويرجّع القديمة لو فشل
    عمار مكتبة صلّح [اسم]     يصلّح تسطيب مكسور (ملف ناقص، حزمة اتشالت) بالبصمة المسجّلة
    عمار مكتبة ليه-مش-مقروءة <اسم>  ليه المكتبة مش بتتقرا، ومين المسؤول، والخطوة الجاية
    عمار مكتبة جرّب <اسم>     نداء حقيقي واحد من المكتبة في مجلد مؤقت
    عمار مكتبة اعرض <اسم>     المكتبة بتضيف إيه قبل التسطيب: كلماتها ورخصتها وحزمها
    عمار مكتبة ناقص <اسم>     أسماء في الحزمة اللي المكتبة بتلفها ومفيش كلمة بتوصلها
    عمار مكتبة ثغرات [اسم]    ثغرات معروفة في حزم Python اللي جت مع المكتبات
    عمار مكتبة ولّد <حزمة>    مكتبة APL كاملة من حزمة بايثون (كلمات محوّلة حرفياً، مش مترجمة)
    عمار كلمة <كلمة> --الأكثر  الكلمات اللي بتسأل عنها كتير (عدّ محلي)
    عمار حزمة-بداية --مكتبة <اسم>  مجلد بداية حوالين مكتبة: تسطيب، برنامج شغال، اختبار
    عمار أوفلاين اعمل|ركّب|عرض  حزمة مكتبات وحزمها تتركب في فصل من غير نت
    عمار إكمال bash|zsh|fish|powershell  سكربت إكمال لأوامر عمار في صدفة
    عمار واجب اعمل|سلّم|تقرير  وضع مدرّس: واجب، تسليم، تصحيح، وتقرير (ملفات في مجلد)
    عمار تحقق-تنزيل ملف        يتأكد إن ملف التنزيل مطابق لبصمته (SHA256SUMS.txt)

تثبيت المكتبة بيسطّب حزم Python اللي هي محتاجاها، وبيقولك بالظبط إيه
اللي هيتسطّب قبل ما يبدأ. لو مش عايز استخدم --بدون-اعتمادات.

الأسماء الإنجليزية (run, check, transpile, repl, version, help,
clear-cache, library) تعمل بنفس الطريقة.
"""
# APL - لغة عمار البرمجية
# Copyright (c) 2026 Ammar Elkhateeb (AmmarBasha2011)
# Distributed under the Python Software Foundation License Version 2 (PSF-2.0),
# the same license as Python. See LICENSE and NOTICE.

import json
import os
import re
import sys
from typing import Any, Callable
from pathlib import Path

from core.runner.source import read_source
from .runner.errors import did_you_mean, pick

#: Arabic and English spellings for every command.
ALIASES = {
    'شغل': 'run', 'تشغيل': 'run', 'نفذ': 'run', 'نفّذ': 'run', 'شغّل': 'run',
    'فحص': 'check', 'تحقق': 'check', 'اختبر': 'check',
    'ترجمة': 'transpile', 'حوّل': 'transpile', 'حول': 'transpile',
    'طرفية': 'repl', 'تفاعلي': 'repl', 'موجه': 'repl',
    'نسخة': 'version', 'إصدار': 'version', 'اصدار': 'version',
    'مساعدة': 'help', 'دليل': 'help',
    'مسح-الكاش': 'clear-cache', 'نظف': 'clear-cache',
    'مكتبة': 'library', 'مكتبات': 'library',
    'مثال': 'example', 'أمثلة': 'example', 'امثلة': 'example', 'examples': 'example',
    'تنسيق': 'format', 'نسّق': 'format', 'format': 'format',
    'مسار': 'path', 'المسار': 'path', 'path': 'path',
    'بلاغ': 'report', 'report': 'report',
    'افحص-العطل': 'dissect', 'تشريح': 'dissect', 'dissect': 'dissect',
    'dap': 'dap', 'خادم-التصحيح': 'dap',
    'بناء': 'build', 'ابن': 'build', 'ابنِ': 'build', 'حزّم': 'build',
    'build': 'build', 'exe': 'build',
    'مشروع': 'project', 'مشاريع': 'project', 'project': 'project',
    'تتبع': 'trace', 'تتبّع': 'trace', 'trace': 'trace',
    'محطة': 'app-terminal', 'terminal': 'app-terminal',
    'توثيق': 'app-docs', 'docs': 'app-docs',
    'معرض-المكتبات': 'app-libraries', 'libraries': 'app-libraries',
    'استوديو': 'app-studio', 'studio': 'app-studio',
    'مصحح-نافذة': 'app-debugger', 'debugger': 'app-debugger',
    'حزّام': 'app-packager', 'packager': 'app-packager',
    'تعلم-نافذة': 'app-learn', 'learn-app': 'app-learn',
    'مشاريع-نافذة': 'app-projects', 'projects': 'app-projects',
    'مقياس-سطور': 'app-profiler', 'profiler': 'app-profiler',
    'منسّق': 'app-formatter', 'formatter': 'app-formatter',
    'اختبارات-نافذة': 'app-tests', 'tests': 'app-tests',
    'ألعاب': 'app-games', 'games': 'app-games',
    'متجر': 'app-store', 'store': 'app-store',
    'تحديثات': 'app-update', 'update-app': 'app-update',
    'برامج': 'app-launcher', 'لانشر': 'app-launcher', 'launcher': 'app-launcher', 'apps': 'app-launcher',
    'تحديث': 'update', 'حدّث': 'update', 'حدث': 'update', 'update': 'update',
    'رمل': 'sandbox', 'صندوق': 'sandbox', 'sandbox': 'sandbox',
    'تغطية': 'coverage', 'تغطيه': 'coverage', 'coverage': 'coverage',
    'وصفات': 'recipes', 'وصفة': 'recipes', 'cookbook': 'recipes', 'recipes': 'recipes',
    'طبيب': 'app-repair', 'doctor': 'app-repair',
    'ملعب': 'app-playground', 'playground': 'app-playground',
    'قياس': 'app-benchmark', 'benchmark': 'app-benchmark',
    'إصلاح': 'app-repair', 'اصلاح': 'app-repair', 'repair': 'app-repair',
    'اختبار': 'test', 'اختبارات': 'test', 'test': 'test',
    'مصحح': 'debug', 'مصحّح': 'debug', 'debug': 'debug',
    'فحص-الجودة': 'lint', 'جودة': 'lint', 'lint': 'lint',
    'نظّف-كود': 'clean-code', 'نظف-كود': 'clean-code', 'نضّف-كود': 'clean-code',
    'clean-code': 'clean-code', 'clean': 'clean-code',
    'بروفايل': 'profile', 'تحليل': 'profile', 'profile': 'profile',
    'فحص-أنواع': 'types', 'أنواع': 'types', 'types': 'types',
    'قارن': 'compare', 'مقارنة': 'compare', 'فرق': 'compare',
    'تحويل-أرقام': 'convert-digits', 'حوّل-أرقام': 'convert-digits',
    'تصدير-pdf': 'pdf-export', 'pdf-export': 'pdf-export', 'pdf': 'pdf-export',
    'convert-digits': 'convert-digits', 'digits': 'convert-digits',
    'مثال-عشوائي': 'random-example', 'random-example': 'random-example',
    'compare': 'compare', 'diff': 'compare',
    'من-بايثون': 'from-python', 'من-بايثون-ل-apl': 'from-python', 'حوّل-بايثون': 'from-python',
    'from-python': 'from-python', 'py2apl': 'from-python',
    'تمارين': 'exercises', 'تمرين': 'exercises', 'exercises': 'exercises',
    'ويب': 'web', 'web': 'web', 'صفحة': 'web',
    'شارك': 'share', 'share': 'share',
    'دفتر': 'notebook', 'دفاتر': 'notebook', 'notebook': 'notebook',
    'إضافة': 'plugin', 'اضافة': 'plugin', 'ملحق': 'plugin', 'ملحقات': 'plugin',
    'plugin': 'plugin', 'plugins': 'plugin',
    'وثّق': 'docgen', 'وثق': 'docgen', 'توليد-التوثيق': 'docgen',
    'توثيق-الكود': 'docgen', 'docgen': 'docgen', 'api-docs': 'docgen',
    'شرح-خطأ': 'explain', 'اشرح-خطأ': 'explain', 'شرح': 'explain', 'explain': 'explain',
    'بحث-كلمة': 'word-search', 'word-search': 'word-search',
    'كلمة': 'word-help', 'word-help': 'word-help',
    'متطلبات': 'requirements', 'requirements': 'requirements',
    'حزمة-بداية': 'starter-pack', 'starter-pack': 'starter-pack',
    'أوفلاين': 'offline', 'اوفلاين': 'offline', 'حزمة-أوفلاين': 'offline', 'offline': 'offline',
    'إكمال': 'completion', 'اكمال': 'completion', 'completion': 'completion',
    'واجب': 'homework', 'واجبات': 'homework', 'homework': 'homework',
    'تحقق-تنزيل': 'verify', 'تحقق_تنزيل': 'verify', 'verify': 'verify',
    'درس': 'lesson', 'دروس': 'lesson', 'تعلم': 'lesson', 'تعلّم': 'lesson', 'lesson': 'lesson', 'learn': 'lesson',
    # English spellings
    'run': 'run', 'check': 'check', 'transpile': 'transpile', 'repl': 'repl',
    'version': 'version', 'help': 'help', 'clear-cache': 'clear-cache',
    'library': 'library', 'example': 'example',
}

#: Sub-commands of `عمار مشروع`.
PROJECT_ALIASES = {
    'من-وصف': 'from-description', 'من-وصف-عربي': 'from-description',
    'from-description': 'from-description', 'ai': 'from-description',
    'جديد': 'new', 'إنشاء': 'new', 'انشاء': 'new', 'اعمل': 'new',
    'تشغيل': 'run', 'شغل': 'run', 'نفذ': 'run',
    'ci': 'ci', 'اختبارات-تلقائية': 'ci',
    'بيئة': 'env', 'بيئه': 'env',
    'new': 'new', 'init': 'new', 'create': 'new',
    'run': 'run', 'start': 'run',
    'env': 'env', 'environment': 'env',
    'قفل': 'lock', 'القفل': 'lock', 'lock': 'lock', 'lockfile': 'lock',
    'استعادة': 'restore', 'استرجع': 'restore', 'restore': 'restore', 'sync': 'restore',
}

#: Sub-commands of `عمار مكتبة`.
LIBRARY_ALIASES = {
    'تحميل': 'install', 'نزل': 'install', 'نزّل': 'install', 'ثبت': 'install',
    'قائمة': 'list', 'المثبتة': 'list',
    'الكل': 'list-all', 'متاح': 'list-all',
    'بحث': 'search', 'ابحث': 'search',
    'حذف': 'remove', 'إزالة': 'remove', 'ازالة': 'remove', 'امسح': 'remove',
    'قفل': 'lock', 'القفل': 'lock', 'إصدارات': 'lock',
    'استعادة': 'sync', 'زامن': 'sync', 'زامِن': 'sync',
    'install': 'install', 'download': 'install', 'add': 'install',
    'list': 'list', 'all': 'list-all', 'search': 'search', 'find': 'search',
    'remove': 'remove', 'uninstall': 'remove',
    'lock': 'lock', 'lockfile': 'lock', 'sync': 'sync', 'restore': 'sync',
    'جودة': 'quality', 'quality': 'quality',
    'تحقق': 'stale', 'قديمة': 'stale', 'stale': 'stale', 'verify': 'stale',
    'بصمة': 'fingerprint', 'البصمة': 'fingerprint', 'fingerprint': 'fingerprint',
    'جرّب': 'try', 'جرب': 'try', 'try': 'try',
    'اعرض': 'show', 'عرض': 'show', 'show': 'show', 'about': 'show',
    'حدّث': 'update', 'حدث': 'update', 'تحديث': 'update', 'update': 'update',
    'صلّح': 'repair', 'صلح': 'repair', 'إصلاح': 'repair', 'اصلاح': 'repair',
    'repair': 'repair', 'fix': 'repair',
    'ليه-مش-مقروءة': 'unreadable', 'ليه مش مقروءة': 'unreadable',
    'مش-مقروءة': 'unreadable', 'unreadable': 'unreadable',
    'ناقص': 'gaps', 'ناقصة': 'gaps', 'الناقص': 'gaps', 'gaps': 'gaps', 'missing': 'gaps',
    'ثغرات': 'audit', 'ثغرة': 'audit', 'تدقيق': 'audit', 'audit': 'audit', 'vulns': 'audit',
    'ولّد': 'scaffold', 'ولد': 'scaffold', 'توليد': 'scaffold', 'scaffold': 'scaffold', 'generate': 'scaffold',
}

#: `عمار ثبت <اسم>` (and `apl install <name>`) is `عمار مكتبة ...` without the middle word.
SHORTCUTS = {
    'install': 'install', 'ثبت': 'install', 'ثبّت': 'install', 'حمّل': 'install', 'حمل': 'install',
    'uninstall': 'remove', 'احذف': 'remove', 'ازل': 'remove',
    'search': 'search', 'ابحث': 'search', 'بحث': 'search',
}

#: Where `عمار مكتبة تحميل` fetches a library from.
DEFAULT_SOURCE = ('https://raw.githubusercontent.com/AmmarBasha2011/APL'
                  '/libraries/core/libraries/')
LIBRARY_SOURCE = os.environ.get('APL_LIBRARY_SOURCE', DEFAULT_SOURCE)


def _configure_console():
    """Arabic output on every platform, console or pipe.

    On Windows the default stream encoding is the ANSI code page, which cannot
    represent Arabic at all: printing the library list to a pipe raised
    UnicodeEncodeError. UTF-8 plus the 65001 code page fixes both the console
    and a redirect.
    """
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding='utf-8', errors='replace')
        except (AttributeError, ValueError):
            # A stream without reconfigure (closed, or a wrapper): keep its encoding.
            pass
    # Piped input is UTF-8 everywhere, but a Windows pipe is decoded with the
    # ANSI code page, so an Arabic command (`م` in the stepper, a typed answer
    # to `ادخل`) arrived garbled and was rejected as unknown.
    try:
        if not sys.stdin.isatty():
            sys.stdin.reconfigure(encoding='utf-8', errors='replace')
    except (AttributeError, ValueError, OSError):
        # Stdin is not reconfigurable (closed, or a wrapper): keep the default.
        pass
    if sys.platform == 'win32':
        try:
            import ctypes
            ctypes.windll.kernel32.SetConsoleOutputCP(65001)
            ctypes.windll.kernel32.SetConsoleCP(65001)
        except Exception:
            # No console API (piped output, or not Windows): nothing to set.
            pass
    # The Windows console draws Arabic reversed and unjoined: lay it out
    # ourselves when stdout is a console (files and pipes are left alone).
    from core.console_bidi import install, install_digits
    install()
    # الأرقام الهندية في الخرج لو المستخدم طلبها بـ APL_DIGITS=ar.
    install_digits()


#: الأسماء الرسمية للأوامر (app-store، docgen، ...) بتشتغل مكتوبة زي ما هي،
#: مش بس بالاسم العربي: عمار app-store لازم تشتغل زي عمار متجر.
COMMANDS = frozenset(ALIASES.values())


def _command(word):
    """Resolve a typed word to a command name, or None."""
    found = ALIASES.get(word) or ALIASES.get(word.lower())
    if found:
        return found
    lowered = word.lower()
    return lowered if lowered in COMMANDS else None


def _print_error(text):
    """رسالة خطأ حمرا في الطرفية، عادي في الملفات والأنابيب."""
    from core import colors
    print(colors.لوّن(text, 'خطأ', sys.stderr), file=sys.stderr)


def _error(message):
    _print_error(message)
    return 1


def _catalog_by_name():
    from core.libraries.registry import CATALOG
    return {item['name']: item for item in CATALOG.values()}


def _library_folder():
    from core.libraries.registry import library_home
    return library_home()


def _size(kilobytes):
    return f'{kilobytes} ك.ب' if kilobytes < 1024 else f'{kilobytes / 1024:.1f} م.ب'


# --------------------------------------------------------------------------
# تشغيل وفحص وترجمة
# --------------------------------------------------------------------------

def _run(rest):
    if not rest:
        return _error('حدد الملف. مثال: عمار شغل برنامج.apl')
    file, args = rest[0], list(rest[1:])
    strict = any(flag in args for flag in ('--أمان-صارم', '--strict-safety'))
    no_strict = any(flag in args for flag in ('--بدون-أمان-صارم', '--no-strict-safety'))
    args = [a for a in args
            if a not in ('--أمان-صارم', '--strict-safety',
                         '--بدون-أمان-صارم', '--no-strict-safety')]
    if not strict and not no_strict:
        # apl.toml ممكن يخلّي المشروع صارم افتراضياً؛ العلَمين بيغلبوه.
        from core import project as _project
        try:
            strict = _project.strict_mode()
        except (ValueError, OSError):
            strict = False
    if any(flag in args for flag in ('--رمل', '--sandbox')):
        from core import sandbox
        extra = ['--أمان-صارم'] if strict else []
        return sandbox.main([file, *[a for a in args if a not in ('--رمل', '--sandbox')], *extra])
    debug = '--debug' in args
    if debug:
        args.remove('--debug')
    for flag in ('--راقب', '--watch'):
        if flag in args:
            args.remove(flag)
            from core import watch
            if not Path(file).is_file():
                return _error(f'مفيش ملف اسمه {file}')
            watch.watch(file, args)
            return 0
    from core.runner.execution import diagnostic, execute_file
    try:
        execute_file(file, args, debug, safety_gate=True, strict=strict)
    except OSError as error:
        _print_error(diagnostic(error, filename=file))
        return 1
    return 0


def _compile(file):
    """Compile a file, returning (source, compilation) or raising."""
    from core.runner.execution import Compilation
    source = read_source(file)
    return source, Compilation(source, file)


def _check(rest):
    if not rest:
        return _error('حدد الملف. مثال: عمار فحص برنامج.apl')
    file, source = rest[0], ''
    from core.runner.execution import diagnostic
    try:
        source, _ = _compile(file)
    except Exception as error:
        try:
            text = read_source(file)
        except OSError:
            text = ''
        for note in _lint(text, file):
            print(f'  تنبيه: {note}', file=sys.stderr)
        _print_error(diagnostic(error, None, source, file))
        return 1
    notes = _lint(source, file)
    print(f'سليم: {file}')
    for note in notes:
        print(f'  تنبيه: {note}')
    return 0


def _transpile(rest):
    if not rest:
        return _error('حدد الملف. مثال: عمار ترجمة برنامج.apl')
    file, source = rest[0], ''
    from core.runner.execution import diagnostic
    from core.runner.runtime import _RUNTIME
    try:
        source, compilation = _compile(file)
    except Exception as error:
        _print_error(diagnostic(error, None, source, file))
        return 1
    print(_RUNTIME + '\n' + compilation.python)
    return 0


def _execute_code(rest):
    if not rest:
        return _error('حدد الكود. مثال: عمار -c \'اطبع 1\'')
    source = rest[0]
    from core.runner.execution import Compilation, diagnostic, execute
    compilation = None
    try:
        compilation = Compilation(source, '<command>')
        execute(compilation, {'__name__': '__main__'})
    except Exception as error:
        _print_error(diagnostic(error, compilation, source, '<command>'))
        return 1
    return 0


# --------------------------------------------------------------------------
# المكتبات
# --------------------------------------------------------------------------

PROJECT_FILE = 'apl-project.json'
#: The project file new projects get (legacy apl-project.json still works).
PROJECT_TOML = 'apl.toml'

#: The starting program of `عمار مشروع جديد`.
PROJECT_PROGRAM = """# برنامج APL جديد
# شغّله بـ: عمار شغل main.apl

اطبع("أهلاً بالعالم!")
"""

PROJECT_README = """# {name}

مشروع {lang} مبني على لغة APL.

## التشغيل

```
عمار مشروع تشغيل      # من جوه المجلد ده
عمار شغل main.apl     # أو بالملف مباشرة
عمار فحص main.apl     # فحص الصياغة وتنبيهات التنسيق
```

## المكتبات

المكتبات بتتسطب مرة واحدة للجهاز كله (زي Python)، وبتتسجل في
`~/.apl/lock.json`:

```
عمار مكتبة تحميل <اسم>            # تثبيت
عمار مكتبة قفل                    # إيه المثبت وإصداره
عمار مكتبة استعادة                # رجّع نفس الإصدارات
```

المكتبات اللي المشروع ده محتاجها بتتكتب في `apl.toml` تحت `libraries`.
ولو عايز مكتبات المشروع متسطبة لوحدها (مش للجهاز كله): `عمار مشروع بيئة`.
"""

PROJECT_GITIGNORE = """__pycache__/
*.pyc
dist/
build/
.apl-cache/
"""


PROJECT_TEST = """# اختبار بسيط: بدّله باختبارات برنامجك. شغّله بـ: عمار اختبار
دالة اختبار_البداية():
    تأكد 1 + 1 == 2
"""

PROJECT_CI = """# Runs on every push and pull request: the project's tests and the quality check.
# APL is fetched from its repository; pin `ref` to a release tag (for example
# v1.0.0-alpha.7) to keep results stable.
name: اختبارات
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/checkout@v4
        with:
          repository: AmmarBasha2011/APL
          ref: main
          path: .apl-engine
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: اختبار
        run: python .apl-engine/apl.py test
      - name: فحص الجودة
        run: python .apl-engine/apl.py lint main.apl
"""


def _project_ci():
    """عمار مشروع ci - add .github/workflows/ci.yml to the project in this folder."""
    target = Path('.github') / 'workflows' / 'ci.yml'
    if target.exists():
        return _error(f'{target} موجود بالفعل، ما غيّرتوش.')
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(PROJECT_CI, encoding='utf-8')
    print(f'تم إضافة {target}: بيشغّل عمار اختبار وعمار فحص-الجودة مع كل push.')
    return 0


def _project_env():
    """عمار مشروع بيئة - a library environment that belongs to this project.

    Creates <root>/.apl/libraries. From then on, library installs and runs
    inside the project use that folder (and the project's own lockfile next
    to it) instead of the machine-wide one, so two projects can pin
    different versions.
    """
    from core.project import env_dir, find_root
    root = find_root()
    if root is None:
        return _error('مفيش apl.toml ولا apl-project.json هنا ولا في مجلد أعلى. '
                      'اعمل مشروع: عمار مشروع جديد <اسم>')
    target = env_dir(root)
    if target.is_dir():
        print(f'البيئة موجودة فعلاً: {target}')
        return 0
    target.mkdir(parents=True)
    gitignore = root / '.gitignore'
    if gitignore.is_file():
        lines = gitignore.read_text(encoding='utf-8').splitlines()
        if '.apl/' not in [line.strip() for line in lines]:
            gitignore.write_text(
                gitignore.read_text(encoding='utf-8').rstrip('\n') + '\n.apl/\n',
                encoding='utf-8')
    print(f'تم عمل بيئة للمشروع: {target}')
    print('  المكتبات اللي هتتسطب جوه المشروع ده هتيجي هنا (وفي قفل خاص بيها)،')
    print('  من غير ما تلمس باقي الجهاز. المجلد .apl/ اتضاف للـ .gitignore.')
    return 0


def _project_lock():
    """عمار مشروع قفل - write apl.lock at the project root.

    The project environment lives in `.apl/`, which is gitignored, so its
    lockfile cannot travel with the repo. This one can: it is what another
    machine or a teammate reads to get the same versions.
    """
    from core import project_lock
    from core.project import env_dir, find_root
    root = find_root()
    if root is None:
        return _error('مفيش apl.toml ولا apl-project.json هنا ولا في مجلد أعلى. '
                      'اعمل مشروع: عمار مشروع جديد <اسم>')
    from core.libraries import registry
    registry.refresh()
    env = env_dir(root)
    # The environment's own lock carries the source and the requires; the
    # registry only knows what is on disk. Merge the two so apl.lock says
    # where each library came from, which is what restore needs.
    written = _read_lock()
    entries = {}
    for entry in registry.ENTRIES:
        if not (env / entry['name']).is_dir():
            continue
        merged = dict(entry)
        merged.update({key: value for key, value in (written.get(entry['name']) or {}).items()
                       if value})
        entries[entry['name']] = merged
    if entries:
        data = project_lock.pin(entries)
        source_note = ''
    else:
        # No project environment: the libraries the project actually uses are
        # the machine-wide ones, so pin what is installed there and say so.
        data = project_lock.pin(_read_lock())
        source_note = (
            'تحذير: المشروع ده مالوش بيئة مكتبات، فالقفل ده اتكتب من مكتبات الجهاز كلها مش من '
            'مكتبات المشروع.\n'
            '  يعني ممكن تلاقي فيه مكتبات المشروع مابيستخدمهاش، وممكن تكون ناقصة مكتبات هو محتاجها '
            'ومش متسطبة على الجهاز.\n'
            '  قفل مضبوط: عمار مشروع بيئة، وسطّب اللي المشروع محتاجه، واكتب القفل تاني.')
    if not data:
        return _error('مفيش مكتبات تتقفل. نزّل مكتبة الأول: عمار مكتبة تحميل <اسم>')
    path = project_lock.write(project_lock.lock_path(root), data)
    print(f'اتكتب قفل المشروع ({len(data)}) في: {path}')
    for line in project_lock.describe(data):
        print(line)
    if source_note:
        print(source_note)
    print('على أي جهاز تاني، جوه المشروع: عمار مشروع استعادة')
    return 0


def _env_is_ignored(root):
    """هل .apl/ مكتوب في .gitignore المشروع؟"""
    gitignore = Path(root) / '.gitignore'
    if not gitignore.is_file():
        return False
    lines = [line.strip() for line in gitignore.read_text(encoding='utf-8').splitlines()]
    return '.apl/' in lines or '.apl' in lines


def _ignore_env(root):
    """اعمل .gitignore فيه .apl/، للمشروع اللي مفيش عنده .gitignore خالص.

    ملف الـ .gitignore اللي المستخدم كاتبه مااتلمسش: لو موجود ومفيهوش .apl/
    بنقول له يضيفه، مش بنكتب فيه بالنيابة عنه.
    """
    (Path(root) / '.gitignore').write_text('.apl/\n', encoding='utf-8')


def _make_project_env(root):
    """بيئة مشروع بتحترم .gitignore اللي المستخدم كاتبه.

    عكس `عمار مشروع بيئة`، ده مابيكتبش في .gitignore موجود: لو الملف فيه
    .apl/ خلاص ساكت، ولو مش فيه بيقول للمستخدم يضيفه. بيكتب الملف بنفسه
    بس لما مايكونش موجود خالص.
    """
    from core.project import env_dir
    target = env_dir(root)
    target.mkdir(parents=True, exist_ok=True)
    print(f'  عملت بيئة للمشروع: {target}')
    if not (Path(root) / '.gitignore').is_file():
        _ignore_env(root)
        print('  عملت .gitignore وفيه .apl/ عشان بيئة المشروع ماتتكمّتش.')
    elif not _env_is_ignored(root):
        print('  .apl/ مش متجاهَل في .gitignore بتاعك — ضيفه بنفسك عشان بيئة المشروع ماتتكمّتش.')
    return target


def _project_restore(args):
    """عمار مشروع استعادة [مسار] - install the versions apl.lock pins.

    A fresh clone has no `.apl/libraries`, so this makes the project
    environment when it is missing and says so: otherwise the restore would
    put the project's versions into the machine-wide folder, or refuse.
    """
    from core import project_lock
    from core.project import env_dir, find_root
    root = find_root()
    wanted = [item for item in args if not item.startswith('-')]
    if wanted:
        path = Path(wanted[0]).expanduser()
        if not path.is_file() and root is not None and (root / path).is_file():
            path = root / path
    elif root is not None:
        path = project_lock.lock_path(root)
    else:
        return _error('مفيش apl.lock هنا. حدد مساره: عمار مشروع استعادة مسار/apl.lock')
    if not path.is_file():
        return _error(f'مفيش قفل مشروع في {path}. اعمله في المشروع: عمار مشروع قفل')
    data = project_lock.read(path)
    if not data:
        return _error(f'القفل في {path} فاضي أو مش مقروء.')
    if root is None:
        return _error('القفل مش جوه مشروع. شغّل الأمر من جوه مجلد المشروع.')
    if not env_dir(root).is_dir():
        print('مفيش بيئة للمشروع، فبنعملها عشان النسخ تتثبت جوه المشروع:')
        _make_project_env(root)
    print(f'بنستعيد {len(data)} مكتبة من: {path}')
    return _restore_lock(data)


def _project_from_description(rest):
    """عمار مشروع من-وصف "..." [--اسم اسم] [--نوع نوع]: مشروع من وصف بالعربي."""
    from core import projectgen
    return projectgen.main(rest)


def _project_usage():
    print('الاستخدام: عمار مشروع [جديد|من-وصف|تشغيل|بيئة|قفل|استعادة]')
    print('  عمار مشروع جديد <اسم>   اعمل مجلد مشروع فيه main.apl و README')
    print('  عمار مشروع جديد <اسم> --مكتبات requests tabulate   وسطّب مكتبات معاه')
    print('  عمار مشروع من-وصف "بوت بيرد على أسئلة العملاء"   مشروع من وصف بالعربي')
    print('  عمار مشروع تشغيل        شغّل المشروع اللي في المجلد الحالي')
    print('  عمار مشروع بيئة         بيئة مكتبات خاصة بالمشروع (.apl/libraries)')
    print('  عمار مشروع ci           أضف GitHub Actions جاهز (اختبار + فحص الجودة)')
    print('  عمار مشروع قفل          اكتب apl.lock في جذر المشروع: النسخ اللي المشروع بيستخدمها')
    print('  عمار مشروع استعادة [مسار]  ثبّت النسخ اللي في apl.lock (بيعمل بيئة للمشروع لو مش موجودة)')
    return 0


def _starter_kinds():
    from core import starters
    return ['ويب', 'لعبة', 'بوت', 'أداة', 'بيانات', 'فاضي']


def _project_new(name, kind=None, libs=None):
    """عمار مشروع جديد <اسم> - a folder that runs with one command."""
    name = name.strip().rstrip('/')
    if not name or name in ('.', '..'):
        return _error('حدد اسم المشروع. مثال: عمار مشروع جديد تجريبي')
    from core import starters
    canonical = None
    if kind:
        canonical = starters.kind_of(kind)
        if canonical is None:
            return _error(f'النوع "{kind}" مش معروف. الأنواع: ' + '، '.join(_starter_kinds()))
    folder = Path(name)
    if folder.exists() and any(folder.iterdir()):
        return _error(f'المجلد {folder} موجود وفيه ملفات. اختار اسم تاني.')
    folder.mkdir(parents=True, exist_ok=True)
    from core.project import write_toml
    if canonical in starters.FILES:
        for rel, text in starters.FILES[canonical].items():
            (folder / rel).write_text(text, encoding='utf-8')
    else:
        (folder / 'main.apl').write_text(PROJECT_PROGRAM, encoding='utf-8')
    readme = PROJECT_README.format(name=name, lang='APL')
    if libs:
        readme += ('\n## مكتبات المشروع\n\n'
                   + ''.join(f'- `{lib}`\n' for lib in libs)
                   + '\nلو بتشتغل على جهاز تاني، سطّبهم بأمر واحد:\n\n```\n'
                   + 'عمار ثبت ' + ' '.join(libs) + '\n```\n')
    (folder / 'README.md').write_text(readme, encoding='utf-8')
    (folder / '.gitignore').write_text(PROJECT_GITIGNORE, encoding='utf-8')
    write_toml(folder / PROJECT_TOML, name)
    if canonical not in starters.FILES:
        (folder / 'اختبار_رئيسي.apl').write_text(PROJECT_TEST, encoding='utf-8')
    ci = folder / '.github' / 'workflows' / 'ci.yml'
    ci.parent.mkdir(parents=True, exist_ok=True)
    ci.write_text(PROJECT_CI, encoding='utf-8')
    print(f'تم عمل مشروع {name} في {folder.resolve()}')
    print('  main.apl         البرنامج')
    print(f'  {PROJECT_TOML}   اسم المشروع والملف اللي بيتشغل')
    print('  README.md        طريقة التشغيل')
    print('  اختبار_رئيسي.apl   اختبار مبدئي (عمار اختبار)')
    print('  .gitignore')
    print('  .github/workflows/ci.yml   اختبارات تلقائية على GitHub')
    print()
    if canonical in starters.FILES:
        print(f'  النوع: {starters.TITLES[canonical]}')
        print(f'ابدأ بـ: cd {folder} ثم {starters.RUN_HINT[canonical]}')
        print('واختبره بـ: عمار اختبار')
    else:
        print(f'ابدأ بـ: cd {folder} ثم عمار مشروع تشغيل')
    if libs:
        print()
        print('بنسطّب المكتبات اللي طلبتها (بتتسطب للجهاز كله، مش للمشروع بس):')
        if _library_install_many(libs) != 0:
            print('بعض المكتبات ماتسطّبتش. المشروع اتعمل عادي، وتقدر تعيد: عمار ثبت ' + ' '.join(libs))
    return 0


def _project_run():
    """عمار مشروع تشغيل - run the entry file of the project in this folder."""
    from core.project import load_config
    try:
        config_name, config = load_config(Path.cwd())
    except FileNotFoundError:
        return _error('مفيش apl.toml ولا apl-project.json هنا. اعمل مشروع: عمار مشروع جديد <اسم>')
    except ValueError as error:
        return _error(f'ملف المشروع مش سليم: {error}')
    entry = config.get('entry') or 'main.apl'
    if not Path(entry).is_file():
        return _error(f'الملف {entry} المذكور في {config_name} مش موجود.')
    libraries = [item for item in (config.get('libraries') or []) if isinstance(item, str)]
    if libraries:
        from core.libraries.registry import ENTRIES
        installed = {item['name'] for item in ENTRIES}
        missing = [item for item in libraries if item not in installed]
        if missing:
            print('محتاج مكتبات مش متسطبة: ' + '، '.join(missing))
            print('سطّبها بـ: ' + ' ثم '.join(
                f'عمار مكتبة تحميل {item}' for item in missing))
    return _run([entry])


def _project(rest):
    if not rest:
        return _project_run()
    action = PROJECT_ALIASES.get(rest[0]) or PROJECT_ALIASES.get(rest[0].lower())
    args = rest[1:]
    if action == 'new':
        if not args:
            return _error('حدد اسم المشروع. مثال: عمار مشروع جديد تجريبي')
        kind = None
        rest_args = list(args)
        libs = []
        for flag in ('--مكتبات', '--libs'):
            if flag in rest_args:
                at = rest_args.index(flag)
                end = at + 1
                while end < len(rest_args) and not rest_args[end].startswith('--'):
                    end += 1
                libs = rest_args[at + 1:end]
                if not libs:
                    return _error('حدد اسم مكتبة واحدة على الأقل بعد --مكتبات. مثال: --مكتبات requests tabulate')
                del rest_args[at:end]
        for flag in ('--نوع', '--type'):
            if flag in rest_args:
                at = rest_args.index(flag)
                if at + 1 >= len(rest_args):
                    return _error('حدد النوع بعد --نوع. الأنواع: ' + '، '.join(_starter_kinds()))
                kind = rest_args[at + 1]
                del rest_args[at:at + 2]
        if not rest_args:
            return _error('حدد اسم المشروع. مثال: عمار مشروع جديد تجريبي --نوع بوت')
        return _project_new(rest_args[0], kind, libs)
    if action == 'from-description':
        return _project_from_description(args)
    if action == 'run':
        return _project_run()
    if action == 'ci':
        return _project_ci()
    if action == 'env':
        return _project_env()
    if action == 'lock':
        return _project_lock()
    if action == 'restore':
        return _project_restore(args)
    return _project_usage()


def _library_usage():
    print('الاستخدام: عمار مكتبة [تحميل|قائمة|بحث|حذف]')
    print('  عمار مكتبة تحميل <اسم>            تحميل مكتبة من GitHub')
    print('  عمار مكتبة تحميل <اسم عربي>       عنوان المكتبة أو كلمة من كلماتها، زي «ملفات غير متزامنة»')
    print('  عمار مكتبة تحميل <مالك/ريبو>      تحميل من ريبو معيّن')
    print('  عمار مكتبة تحميل <رابط>           تحميل من رابط GitHub كامل')
    print('  عمار مكتبة قائمة                  المكتبات المثبتة')
    print('  عمار مكتبة بحث <كلمة> [فلتر]       البحث في المثبتة وعلى GitHub')
    print('      فلاتر: --فئة ويب، --رخصة MIT، --كلمات 100، --حديث 6 (شهور)، --اختبارات')
    print('  عمار مكتبة حذف <اسم>              حذف مكتبة مثبتة')
    print('  عمار مكتبة قفل                    إصدارات المكتبات المثبتة')
    print('  عمار مكتبة استعادة                تنزيل المكتبات المسجّلة في القفل')
    print('  عمار مكتبة تحقق <اسم>             المكتبة اللي عندك قديمة ولا لأ، وأمر التحديث')
    print('  عمار مكتبة جرّب <اسم>             نداء حقيقي واحد من المكتبة في مجلد مؤقت')
    print('  عمار مكتبة اعرض <اسم>             المكتبة بتضيف إيه قبل ما تسطّبها: كلماتها ورخصتها وحزمها')
    print('  عمار مكتبة حدّث <اسم>|--الكل [--جاف]  ينزّل النسخة المنشورة، ويرجّع القديمة لو فشل')
    print('  عمار مكتبة ليه-مش-مقروءة <اسم>     ليه المكتبة مش بتتقرا، ومين المسؤول، والخطوة الجاية')
    print('  عمار مكتبة صلّح [اسم] [--جاف]     يصلّح تسطيب مكسور: ملف ناقص، حزمة بايثون اتشالت،'
          ' أو محتوى اتغيّر')
    print('  عمار مكتبة ناقص <اسم>             أسماء في الحزمة اللي المكتبة بتلفها ومفيش كلمة عربية بتوصلها')
    print('  عمار مكتبة ثغرات [اسم]            ثغرات معروفة في حزم Python اللي جت مع المكتبات (قاعدة OSV)')
    print('  عمار مكتبة ولّد <حزمة>            مكتبة APL كاملة من حزمة بايثون: apl-library.json وجدول كلمات وREADME')
    print('  عمار مكتبة جودة [--الكل|--خرج]     جودة كل مكتبة: ترخيص، README، اختبارات، CI')
    print('  عمار مكتبة تحميل <اسم> --بدون-اعتمادات  من غير تسطيب حزم Python')
    return 0


# --------------------------------------------------------------------------
# مدير الحزم: كل مكتبة ريبو GitHub مستقل فيه apl-library.json وكودها
# --------------------------------------------------------------------------

DEFAULT_OWNER = 'AmmarBasha2011'
DEFAULT_PREFIX = 'apl-'


def _split_source(spec):
    """Turn what the user typed into (owner, repo), or None for a local path.

    numpy                     -> AmmarBasha2011/apl-numpy
    someone/mylib             -> someone/mylib
    https://github.com/a/b    -> a/b
    ./مكتبتي  or /path/lib    -> None (installed from disk)
    """
    text = spec.strip().rstrip('/')
    if not text:
        return None
    if text.startswith(('http://', 'https://')):
        parts = [part for part in text.split('/') if part]
        if 'github.com' in parts:
            index = parts.index('github.com')
            rest = parts[index + 1:]
            if len(rest) >= 2:
                return rest[0], rest[1].removesuffix('.git')
        return None
    if _is_local_library(text):
        return None
    if text.count('/') == 1:
        owner, repo = text.split('/')
        return owner, repo.removesuffix('.git')
    return DEFAULT_OWNER, text if text.startswith(DEFAULT_PREFIX) else DEFAULT_PREFIX + text


def _download_tarball(owner, repo, refs=None):
    """Fetch a repository tarball; returns bytes, or None when not found."""
    import urllib.error
    import urllib.request
    for ref in (refs or ('HEAD', 'refs/heads/main', 'refs/heads/master')):
        url = f'https://codeload.github.com/{owner}/{repo}/tar.gz/{ref}'
        request = urllib.request.Request(url, headers={'User-Agent': 'APL-package-manager'})
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code == 404:
                continue
            raise
        except (urllib.error.URLError, OSError) as error:
            raise RuntimeError(str(error)) from error
    return None


def _unpack(data, target):
    """Extract a GitHub tarball and return the folder holding the project."""
    import io
    import tarfile
    root = Path(target).resolve()
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
        for member in archive.getmembers():
            name = member.name.replace('\\', '/')
            parts = [part for part in name.split('/') if part not in ('', '.')]
            if (not parts or name.startswith('/') or '..' in parts
                    or ':' in parts[0]):
                raise ValueError('أرشيف غير آمن')
            if member.issym() or member.islnk():
                continue
            if root not in (root / name).resolve().parents:
                raise ValueError('أرشيف غير آمن')
            if hasattr(tarfile, 'data_filter'):
                archive.extract(member, target, filter='data')
            else:
                archive.extract(member, target)  # nosec B202
    roots = [path for path in Path(target).iterdir() if path.is_dir()]
    return roots[0] if len(roots) == 1 else Path(target)


def _read_package(folder):
    """Read apl-library.json from a library folder, or None when absent."""
    path = Path(folder) / 'apl-library.json'
    if not path.is_file():
        return None
    try:
        meta = json.loads(path.read_text(encoding='utf-8'))
    except ValueError as error:
        raise ValueError(f'apl-library.json مش JSON سليم: {error}') from error
    if not isinstance(meta, dict):
        raise ValueError('apl-library.json لازم يكون كائن JSON')
    return meta


def _lock_path():
    """The lockfile: exactly what is installed, from where, at which version.

    Inside a project environment (`عمار مشروع بيئة`) the lock belongs to the
    project, next to its own library folder.
    """
    from core.project import project_env
    env = project_env()
    if env is not None:
        return env.parent / 'lock.json'
    return Path.home() / '.apl' / 'lock.json'


def _read_lock():
    try:
        data = json.loads(_lock_path().read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_lock(name, entry):
    data = _read_lock()
    if entry is None:
        data.pop(name, None)
    else:
        data[name] = entry
    path = _lock_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + '\n',
                        encoding='utf-8')
    except OSError:
        # Settings are best-effort: a read-only home keeps the current values.
        pass


def _split_version(spec):
    """`numpy@1.0.0` and `numpy==1.0.0` both pin a version."""
    for marker in ('==', '@'):
        if marker in spec:
            name, _, version = spec.partition(marker)
            name, version = name.strip(), version.strip()
            if name and version:
                return name, version
    return spec.strip(), None


def _pip_command():
    """The command used to install a library's Python packages.

    APL_PIP_CMD overrides it, for a virtualenv's pip, uv, or a test stub.
    """
    import shlex
    override = os.environ.get('APL_PIP_CMD', '').strip()
    if override:
        # A Windows path keeps its backslashes: POSIX splitting would eat them
        # and pip would never start ("cannot find the file specified").
        parts = shlex.split(override, posix=(os.name != 'nt'))
        if os.name == 'nt':
            parts = [part[1:-1] if len(part) > 1 and part[0] == part[-1]
                     and part[0] in '"\'' else part for part in parts]
        return parts
    from core import pyenv
    try:
        return pyenv.pip_command()
    except Exception as error:
        print(f'  تعذر تجهيز Python الخاص بـ APL: {error}', file=sys.stderr)
        raise OSError(str(error))


_PIP_SPEC = re.compile(
    r'^[A-Za-z0-9][A-Za-z0-9._-]*(\[[A-Za-z0-9,._-]+\])?'
    r'((==|>=|<=|~=|!=|>|<)[A-Za-z0-9.*+!_-]+(,(==|>=|<=|~=|!=|>|<)[A-Za-z0-9.*+!_-]+)*)?$')


_DIST_METADATA = re.compile(r'^(?P<name>.+?)-(?P<version>\d[^-]*)\.(?:dist-info|egg-info)$')


def _normalize_dist(name):
    """The name pip and importlib compare distributions by (PEP 503)."""
    return re.sub(r'[-_.]+', '-', name).lower()


def _version_key(text):
    """Sort key for versions without pulling in packaging: 1.10 beats 1.9."""
    key = []
    for part in re.split(r'[._-]', text):
        if part.isdigit():
            key.append((1, int(part), ''))
        elif part:
            key.append((0, 0, part))
    return key


def _metadata_owns_files(meta):
    """Whether a metadata folder still has the files its RECORD lists."""
    try:
        lines = (meta / 'RECORD').read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return True
    checked = 0
    present = 0
    for line in lines:
        path = line.split(',')[0].strip()
        if not path or path.endswith('/'):
            continue
        checked += 1
        if (meta.parent / path).exists():
            present += 1
    return checked == 0 or present * 2 > checked


def _prune_stale_dist_infos(folder=None):
    """Drop the metadata an older version left behind in the target folder.

    pip installs into a target directory with --upgrade, so a new version lands
    next to the old dist-info instead of replacing it. The leftover folder then
    claims files the newer version owns, and anything that asks which version is
    installed reads the stale one. A folder whose files are really still on disk
    is left alone: that is a second install, not a leftover, and it is reported
    instead of deleted.

    Returns the names of the folders it removed.
    """
    import shutil
    if folder is None:
        from core import pyenv
        root = pyenv.site_dir()
    else:
        root = Path(folder)
    if not root.is_dir():
        return []
    found = {}
    for entry in root.iterdir():
        if not entry.is_dir():
            continue
        match = _DIST_METADATA.match(entry.name)
        if not match:
            continue
        found.setdefault(_normalize_dist(match.group('name')), []).append(
            (match.group('version'), entry))
    removed = []
    for versions in found.values():
        if len(versions) < 2:
            continue
        versions.sort(key=lambda pair: _version_key(pair[0]), reverse=True)
        newest = versions[0][0]
        for version, meta in versions[1:]:
            if version == newest or _metadata_owns_files(meta):
                continue
            shutil.rmtree(meta, ignore_errors=True)
            removed.append(meta.name)
    return sorted(removed)


_SHADOW_IGNORED = {'test'}   # many packages ship a stray top-level "test": not a shadow worth a skip


def _dist_top_levels(meta):
    """Top-level import names a dist-info says it installs."""
    tops = set()
    top_file = meta / 'top_level.txt'
    if top_file.is_file():
        tops |= {line.strip() for line in top_file.read_text(errors='ignore').splitlines() if line.strip()}
    if not tops:
        record = meta / 'RECORD'
        if record.is_file():
            for line in record.read_text(errors='ignore').splitlines():
                path = line.split(',', 1)[0].strip()
                head = path.split('/', 1)[0]
                if not head or head.startswith(('.', '..')) or head.endswith(('.dist-info', '.egg-info')):
                    continue
                tops.add(head[:-3] if head.endswith('.py') else head)
    return tops


def _quarantine_stdlib_shadows(folder=None, owner=None):
    """Move aside a dist whose top-level module has a standard-library name.

    A package named like a stdlib module (enum34 ships `enum`, argparse ships
    `argparse`) wins on sys.path and breaks Python itself, not only the
    library that wanted it. It is a dependency pip pulled in, so it can only
    be found after pip ran: the files and the dist-info move to a `quarantine`
    folder beside the packages folder, and one warning names the dist and the
    module it would have shadowed. The install itself carries on.

    A folder without __init__.py is a namespace portion and never beats the
    stdlib package, so it is left alone. Returns [(dist, module), ...].
    """
    import shutil
    if folder is None:
        from core import pyenv
        root = pyenv.site_dir()
    else:
        root = Path(folder)
    if not root.is_dir():
        return []
    stdlib = set(getattr(sys, 'stdlib_module_names', ())) - _SHADOW_IGNORED
    moved = []
    for meta in sorted(root.iterdir()):
        if not meta.is_dir() or not _DIST_METADATA.match(meta.name) or not meta.name.endswith('.dist-info'):
            continue
        hits = []
        for top in sorted(_dist_top_levels(meta) & stdlib):
            as_dir, as_file = root / top, root / (top + '.py')
            if (as_dir.is_dir() and (as_dir / '__init__.py').is_file()) or as_file.is_file():
                hits.append(top)
        if not hits:
            continue
        target = root.parent / 'quarantine'
        target.mkdir(exist_ok=True)
        for top in hits:
            for source in (root / top, root / (top + '.py')):
                if source.exists():
                    destination = target / (source.name + '-' + meta.name.rsplit('.', 1)[0])
                    shutil.rmtree(destination, ignore_errors=True) if destination.is_dir() else None
                    shutil.move(str(source), str(destination))
            moved.append((meta.name.rsplit('.', 1)[0], top))
        destination = target / meta.name
        shutil.rmtree(destination, ignore_errors=True)
        shutil.move(str(meta), str(destination))
        where = f'مكتبة {owner}: ' if owner else ''
        print(f'  تحذير: {where}الحزمة {meta.name.rsplit(".", 1)[0]} اسمها زي وحدة من مكتبة Python القياسية '
              f'({"، ".join(hits)}) فاتشالت من الطريق عشان ما تكسرش Python', file=sys.stderr)
    return moved


def _pip_spec_head(spec: str) -> 'str | None':
    """The head of a dotted requirement, with its extras and version kept.

    'oslo.context' -> 'oslo', 'numpy.char>=1.20' -> 'numpy>=1.20'. None when the name has no dot,
    because then there is nothing to fall back to.
    """
    text = spec.strip()
    if not _PIP_SPEC.match(text):
        return None
    match = re.match(r'^[A-Za-z0-9][A-Za-z0-9._-]*', text)
    if not match:
        return None
    name = match.group(0)
    if '.' not in name:
        return None
    return name.split('.')[0] + text[len(name):]


def _install_with_head_fallback(item: str, run_pip: 'Callable[[str], Any]',
                                owner: 'str | None' = None,
                                say: 'Callable[[str], object] | None' = None,
                                warn: 'Callable[[str], object] | None' = None,
                                ) -> 'tuple[bool, Any]':
    """Install one requirement, retrying its head only if the full name fails.

    Full name first, always (main, 26 Dec): a package that exists under its full name must never be
    swapped for its head because the head installed more easily. The retry exists for the other
    case - a manifest that names a submodule path of a real package (numpy.char) - and it is loud
    on purpose: every fallback names the requirement, the head that worked and the library, because
    a silent fallback is a bug that has learned to hide, and the row is what needs fixing.

    Returns (ok, last_result). run_pip takes a spec and returns an object with .returncode.
    """
    result = run_pip(item)
    if result.returncode == 0:
        return True, result
    head = _pip_spec_head(item)
    if not head:
        return False, result
    retry = run_pip(head)
    if retry.returncode != 0:
        return False, retry
    where = (' — ' + owner) if owner else ''
    line = '  تحذير: %s مش موجود على PyPI بالاسم الكامل، فاتسطّب %s بدله%s' % (item, head, where)
    if say is not None:
        say(line)
    if warn is not None:
        warn('requirement %s fell back to %s%s' % (item, head, where))
    return True, retry


def _install_python_deps(requires, owner=None):
    """Install a library's Python packages.

    Returns the requirements that are still missing: an empty list means every
    package is in place. A library whose packages did not install is not
    installed, so the caller has to say which one failed instead of reporting
    success and letting the user find out at import time.
    """
    import subprocess
    from core.pipnames import pip_requirements
    requires = pip_requirements(requires)
    # A requirement is data from a manifest: it must be a plain package spec,
    # never something pip would read as an option or a URL/path to fetch.
    bad = [item for item in requires if not _PIP_SPEC.match(item)]
    if bad:
        print('  مش هسطّب حزم من مواصفات مش عادية: ' + '، '.join(bad), file=sys.stderr)
        requires = [item for item in requires if item not in bad]
    if not requires:
        return bad
    print('  بنسطّب حزم Python: ' + '، '.join(requires))
    try:
        from core import pyenv
        result = subprocess.run(_pip_command() + requires, capture_output=True,
                                text=True, encoding='utf-8', errors='replace',
                                env=pyenv.clean_env())
    except OSError as error:
        print(f'  تعذر تشغيل pip: {error}', file=sys.stderr)
        print('  سطّبها بنفسك: pip install ' + ' '.join(requires), file=sys.stderr)
        return list(requires)
    def _run_pip(spec):
        return subprocess.run(_pip_command() + [spec], capture_output=True, text=True,
                              encoding='utf-8', errors='replace', env=pyenv.clean_env())

    if result.returncode != 0 and len(requires) > 1:
        # One package with no build for this Python must not block the rest:
        # retry them one by one and name the ones that failed. A dotted name that fails is retried
        # under its head, loudly (see _install_with_head_fallback).
        failed = []
        for item in requires:
            ok, single = _install_with_head_fallback(item, _run_pip, owner=owner)
            if not ok:
                failed.append(item)
                result = single
        if failed and len(failed) < len(requires):
            print('  اتسطّبت الحزم، ما عدا: ' + '، '.join(failed), file=sys.stderr)
            print('  الحزم دي مش متاحة لـ Python بتاع APL (' + pyenv.DEFAULT_PYTHON
                  + ') أو فيها مشكلة.', file=sys.stderr)
            for line in (result.stderr or result.stdout or '').strip().splitlines()[-2:]:
                print('  ' + line, file=sys.stderr)
            return list(failed)
        requires = failed or requires
    elif result.returncode != 0:
        ok, single = _install_with_head_fallback(requires[0], _run_pip, owner=owner)
        if ok:
            requires = []
            result = single
    if result.returncode != 0:
        print('  فشل تثبيت حزم Python: ' + ' '.join(requires), file=sys.stderr)
        for line in (result.stderr or result.stdout or '').strip().splitlines()[-3:]:
            print('  ' + line, file=sys.stderr)
        return list(requires)
    print('  تم تثبيت حزم Python.')
    stale = _prune_stale_dist_infos()
    if stale:
        print('  شلت بيانات نسخة قديمة: ' + '، '.join(stale))
    _quarantine_stdlib_shadows(owner=owner)
    return []


def _pip_modules(requires):
    """The import names a library's Python packages provide, for a quick check."""
    from core.pipnames import IMPORT_TO_PIP, pip_requirements
    back = {package.lower(): module for module, package in IMPORT_TO_PIP.items()}
    modules = set()
    for name in pip_requirements(requires):
        base = re.split(r'[\[<>=!~]', name, maxsplit=1)[0].strip()
        if not base:
            continue
        modules.add(back.get(base.lower(), base.replace('-', '_')))
    return sorted(modules)


def _deps_present(requires):
    """True when every Python package a library needs can already be imported."""
    import importlib.util
    for module in _pip_modules(requires):
        try:
            if importlib.util.find_spec(module) is None:
                return False
        except (ImportError, ValueError):
            return False
    return True


def _valid_library_name(name):
    """A library name is one plain word: it becomes a folder name.

    A leading digit is allowed (2captcha_python): the loader imports a library
    from its file path under a synthetic module name, so the name never has to
    be a Python identifier. Anything that could escape the folder, or that
    collides with the reserved dunder names, stays rejected.
    """
    return (isinstance(name, str) and 0 < len(name) <= 64
            and not name.startswith('__')
            and all(ch.isalnum() or ch == '_' for ch in name))


def _is_inside(path, root):
    """True when `path` resolves to somewhere under `root` (not `root` itself)."""
    try:
        resolved, base = Path(path).resolve(), Path(root).resolve()
    except (OSError, RuntimeError):
        return False
    return resolved != base and base in resolved.parents


def _report_library_collisions(name, folder, entry=None):
    """Say when a library word can never work because the language owns the name."""
    try:
        from core import library_collisions
        path = Path(folder) / (entry or f'{name}_funcs.py')
        library_collisions.report(name, path.read_text(encoding='utf-8'))
    except (OSError, ValueError, SyntaxError):
        # The report is a warning only: an entry file that cannot be read here is still
        # installed, and the same check runs again when the library's words are loaded.
        pass


def _rollback_install(name):
    """Undo a library install that landed without its Python packages.

    A library that cannot import its dependencies is not installed: the folder
    and its lock entry go, so nothing is left half-installed and the library is
    not counted as installed.
    """
    import shutil
    from core.libraries import registry
    home = _library_folder()
    target = home / name
    if _is_inside(target, home) and not target.is_symlink():
        shutil.rmtree(target, ignore_errors=True)
    _write_lock(name, None)
    registry.refresh()


def _fail_libraries_missing_deps(names, missing):
    """Roll back the libraries whose own packages are among the ones that failed.

    Used after a shared pip run: a library that landed without a package it
    needs is not installed, and it says which package failed.
    """
    from core.pipnames import pip_requirements
    missing_set = set(missing)
    home = _library_folder()
    rolled = []
    for name in sorted(names):
        meta = _read_package(home / name) or {}
        gone = missing_set & set(pip_requirements(meta.get('requires') or []))
        if not gone:
            continue
        _rollback_install(name)
        print(f'فشل تثبيت مكتبة {name}: الحزم دي مش اتسطبت: ' + '، '.join(sorted(gone)),
              file=sys.stderr)
        rolled.append(name)
    return rolled


def _install_from_folder(source, name_hint=None, origin=None, deps=True, collect=None, force=False,
                         pending=None):
    """Copy one library folder into the library home, without running it."""
    import shutil
    from core.libraries import registry
    source = Path(source)
    meta = _read_package(source)
    if meta is None:
        return _error(f'مفيش apl-library.json في {source}، مش مكتبة APL.')
    raw_name = meta.get('name') or name_hint or source.name
    name = raw_name.strip() if isinstance(raw_name, str) else raw_name
    if not _valid_library_name(name):
        return _error(f'اسم المكتبة "{raw_name}" مش مقبول: لازم يكون اسم واحد '
                      '(حروف وأرقام و_ بس، من غير مسارات أو نقط أو شرطات).')
    entry = meta.get('entry') or f'{name}_funcs.py'
    if (not isinstance(entry, str) or not entry.endswith('.py')
            or Path(entry).is_absolute() or '..' in Path(entry).parts):
        return _error(f'ملف المكتبة "{entry}" مش مقبول: لازم يكون ملف .py جوه '
                      'مجلد المكتبة نفسه.')
    entry_path = source / entry
    if not _is_inside(entry_path, source):
        return _error(f'ملف المكتبة "{entry}" بيطلع بره مجلد المكتبة.')
    if not entry_path.is_file():
        return _error(f'الملف {entry} المذكور في apl-library.json مش موجود في المكتبة.')
    links = [p for p in source.rglob('*') if p.is_symlink() and '.git' not in p.parts]
    if links:
        return _error(f'المكتبة فيها رابط رمزي ({links[0].name})، ومش بنثبّت مكتبات كده.')
    try:
        compile(entry_path.read_text(encoding='utf-8'), str(entry_path), 'exec')
    except SyntaxError as error:
        return _error(f'كود المكتبة فيه خطأ صياغة: {error}')
    home = _library_folder()
    home.mkdir(parents=True, exist_ok=True)
    target = home / name
    # Everything is checked before anything is deleted: the target must be a
    # real folder directly inside the library home, never a link or the home.
    if not _is_inside(target, home) or target.resolve().parent != home.resolve():
        return _error(f'مسار التثبيت لمكتبة "{name}" بيطلع بره مجلد المكتبات.')
    if target.is_symlink():
        return _error(f'"{target}" رابط رمزي، مش هنمسحه ولا نكتب فوقه.')
    # Same version already in place with its Python packages: nothing to do.
    # Reinstalling used to run pip again, which cost seconds for no reason.
    if not force and target.is_dir():
        present = _read_package(target) or {}
        same = (present.get('version') or None) == (meta.get('version') or None)
        if same and _deps_present(meta.get('requires') or []):
            print(f'مكتبة {name} {meta.get("version") or ""} متسطبة بالفعل. '
                  f'للتحديث: عمار مكتبة تحميل {name} --تحديث')
            return 0
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(source, target, ignore=shutil.ignore_patterns('.git', '__pycache__'))
    registry.refresh()
    version = meta.get('version') or '؟'
    from core.library_repair import tree_hash
    _write_lock(name, {
        'version': meta.get('version'),
        'source': origin or str(source),
        'requires': meta.get('requires') or [],
        'libraries': meta.get('libraries') or [],
        # بصمة المحتوى اللي اتسطّب فعلًا: بيها `عمار مكتبة صلّح` يعرف إن المصدر
        # لسه بيقدّم نفس الحاجة قبل ما يعيد التسطيب، ويرفض لو اتغيّر.
        'hash': tree_hash(target),
    })
    title = registry.tidy_title(name, meta.get('title'))
    requires = meta.get('requires') or []
    missing_deps = []
    if requires:
        from core.pipnames import pip_requirements
        print('  محتاجة من Python: ' + '، '.join(pip_requirements(requires)))
        if deps and collect is not None:
            # Several libraries in one command share one pip run at the end.
            collect.extend(requires)
        elif deps:
            missing_deps = _install_python_deps(requires, owner=name)
        else:
            # Installing packages is the user's decision, not a side effect of
            # installing a library: say the command, or offer the flag.
            from core.pipnames import pip_requirements
            print('  اتخطّى تسطيب الحزم (--بدون-اعتمادات). لو مش متسطبة: pip install ' + ' '.join(
                requirement.split('>')[0].split('=')[0] for requirement in pip_requirements(requires)))
    if missing_deps:
        _rollback_install(name)
        print(f'فشل تثبيت مكتبة {name}: الحزم دي مش اتسطبت: '
              + '، '.join(missing_deps), file=sys.stderr)
        print(f'  المكتبة اتشالت ومش متسطبة. بعد ما الحزم تتظبط: عمار مكتبة تحميل {name}',
              file=sys.stderr)
        return 1
    if collect is not None and requires and pending is not None:
        # The packages go in one pip run at the end of the command, so this
        # library is not installed yet: say what happened, not that it landed.
        pending.append(name)
        print(f'تنزيل مكتبة {name} ({version}) تم في {target} — حزم Python هتتسطّب في الآخر')
    else:
        print(f'تم تثبيت مكتبة {name} ({version}) في {target}')
        _report_library_collisions(name, target, entry)
    if title:
        print(f'  {title}')
    libraries = [name for name in (meta.get('libraries') or []) if isinstance(name, str)]
    if libraries:
        from core.libraries.registry import ENTRIES
        installed = {entry['name'] for entry in ENTRIES}
        missing = [name for name in libraries if name not in installed]
        if missing:
            print('  محتاجة مكتبات APL: ' + '، '.join(missing))
            print('  نزّلها بـ: ' + ' ثم '.join(
                f'عمار مكتبة تحميل {name}' for name in missing))
        else:
            print('  محتاجة مكتبات APL (مثبتة): ' + '، '.join(libraries))
    if origin:
        print(f'  المصدر: {origin}')
    requires = meta.get('requires') or []
    if requires:
        print('  تنبيه: المكتبة دي كود بيشتغل بصلاحياتك وقت الاستخدام، '
              'زي أي برنامج بتشغله. راجع كودها لو جاية من مصدر مش معروف.')
    else:
        print('  تنبيه: المكتبة دي كود بيشتغل بصلاحياتك وقت الاستخدام.')
    return 0


def _is_local_library(spec):
    """True when `spec` means a folder on disk, not a library name.

    A bare name that happens to match a sub-folder (a `packaging` folder next to you)
    is still a name, unless that folder really holds an apl-library.json.
    """
    path = Path(str(spec)).expanduser()
    if not path.is_dir():
        return False
    text = str(spec)
    return (path / 'apl-library.json').is_file() or any(c in text for c in '/\\') or text.startswith(('.', '~'))


def _library_install(spec, deps=True, force=False, collect=None, pending=None):
    """عمار مكتبة تحميل <اسم|مالك/ريبو|رابط|مسار>"""
    import shutil
    import tempfile
    local = Path(spec).expanduser()
    if _is_local_library(spec):
        return _install_from_folder(local, deps=deps, collect=collect, force=force,
                                    pending=pending)
    # A plain name that is already installed at its version needs no download
    # and no pip run: that was five seconds for a library with packages.
    if not force and '/' not in spec and '@' not in spec and '==' not in spec:
        from core.libraries import registry
        registry.refresh()
        installed = next((entry for entry in registry.ENTRIES
                          if entry.get('name') == spec.strip()), None)
        if installed:
            meta = _read_package(_library_folder() / spec.strip()) or {}
            if _deps_present(meta.get('requires') or []):
                version = installed.get('version') or ''
                print(f'مكتبة {spec.strip()} {version} متسطبة بالفعل. '
                      f'للتحديث: عمار مكتبة تحميل {spec.strip()} --تحديث')
                return 0
    # A plain name: the shipped index says which repo it is, by library name or
    # by the real Python package it wraps.
    spec, version = _split_version(spec)
    if '/' not in spec and not spec.lower().startswith('http'):
        item = _index_match(spec.strip())
        if item and item.get('repo'):
            owner, _, repo = item['repo'].partition('/')
            if owner and repo:
                spec = item['repo']
    source = _split_source(spec)
    if source is None:
        return _error(f'مش عارف أجيب مكتبة من: {spec}')
    owner, repo = source
    origin = f'https://github.com/{owner}/{repo}'
    refs = None
    if version:
        # codeload wants the tag name itself, not refs/tags/... (a branch ref
        # works either way, a tag ref does not).
        refs = (f'v{version}', version)
    try:
        data = _download_tarball(owner, repo, refs)
    except RuntimeError as error:
        return _error(f'تعذر الاتصال بـ GitHub: {error}')
    if data is None:
        if version:
            return _error(f'مفيش إصدار {version} في {owner}/{repo}. '
                          'الإصدارات بتكون tags زي v1.0.0.')
        return _error(f'مفيش ريبو اسمه {owner}/{repo} على GitHub. '
                      'اتأكد من الاسم، أو استخدم مالك/ريبو.')
    workdir = Path(tempfile.mkdtemp(prefix='apl-lib-'))
    try:
        folder = _unpack(data, workdir)
        hint = repo[len(DEFAULT_PREFIX):] if repo.startswith(DEFAULT_PREFIX) else repo
        return _install_from_folder(folder, hint, origin, deps=deps, collect=collect, force=force,
                                    pending=pending)
    except ValueError as error:
        return _error(str(error))
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def _library_install_many(specs, deps=True, force=False):
    """عدة مكتبات في أمر واحد: تنزيل كل واحدة، وpip بيتشغّل مرة واحدة للكل."""
    import time
    started = time.time()
    collect = [] if deps else None
    failed = []
    pending = []
    for spec in specs:
        if len(specs) > 1:
            print(f'— {spec}')
        if _library_install(spec, deps=deps, force=force, collect=collect,
                            pending=pending) != 0:
            failed.append(spec)
    if collect:
        unique = sorted({item for item in collect})
        print(f'بنسطّب حزم Python للكل مرة واحدة ({len(unique)}): ' + '، '.join(unique))
        missing = _install_python_deps(unique)
        rolled = set(_fail_libraries_missing_deps(pending, missing)) if missing else set()
        failed.extend(sorted(rolled))
        for installed in pending:
            if installed in rolled:
                continue
            meta = _read_package(_library_folder() / installed) or {}
            print(f'تم تثبيت مكتبة {installed} ({meta.get("version") or "؟"})')
            _report_library_collisions(installed, _library_folder() / installed, meta.get('entry'))
    seconds = time.time() - started
    print(f'خلصنا: {len(specs) - len(failed)} من {len(specs)} مكتبة في {seconds:.1f} ثانية'
          + ('، فشل: ' + '، '.join(failed) if failed else ''))
    return 1 if failed else 0


def _library_list(show_all):
    from core.libraries.registry import ENTRIES
    if not ENTRIES:
        print('مفيش مكتبات مثبتة.')
        print(f'مجلد المكتبات: {_library_folder()}')
        print('نزّل واحدة بـ: عمار مكتبة تحميل <اسم>')
        return 0
    print(f'المكتبات المثبتة ({len(ENTRIES)}):')
    for entry in ENTRIES:
        version = entry.get('version') or ''
        title = entry.get('title') or ''
        line = f'  {entry["name"]}'
        if version:
            line += f' {version}'
        if title:
            line += f' — {title}'
        print(line)
    print(f'مجلد المكتبات: {_library_folder()}')
    return 0


def _library_index():
    """The published libraries: GitHub's current list (cached an hour), the saved
    copy, and the list that shipped with this install."""
    from core import library_catalog
    return library_catalog.load()


#: العنوان العربي للمكتبة بيتكتب بشكلين: «مكتبة requests للغة APL» و
#: «مكتبة aiofiles: ملفات غير متزامنة». الاتنين بيتحوّلوا لاسم المكتبة.
_TITLE_WRAPPER = re.compile(r'^\s*مكتبة\s+(.+?)\s*(?:للغة\s+APL)?\s*$')


def _title_forms(title):
    """الأشكال اللي المستخدم ممكن يكتب بيها اسم المكتبة من عنوانها العربي.

    «مكتبة requests للغة APL» بترجّع العنوان زي ما هو، والاسم اللي جواه
    (requests)، والوصف بعد النقطتين لو موجود.
    """
    if not title:
        return []
    text = str(title).strip()
    forms = [text]
    head, _, tail = text.partition(':')
    if tail.strip():
        forms.append(tail.strip())
    match = _TITLE_WRAPPER.match(head)
    inner = (match.group(1) if match else head).strip()
    if inner.startswith('مكتبة '):
        inner = inner[len('مكتبة '):].strip()
    forms.append(inner)
    return [form for form in forms if form]


def _name_keys(word):
    """الأشكال اللي بنقارن بيها الاسم اللي المستخدم كتبه.

    «مكتبة aiofiles» و«aiofiles: ملفات غير متزامنة» و«aiofiles» كلهم بيقارنوا
    بالاسم نفسه، فالكلمة الزايدة «مكتبة» أو الوصف بعد النقطتين مش بيمنعوا المطابقة.
    """
    from core.arabic import normalize
    text = str(word or '').strip()
    keys = set()
    for form in (text, text.partition(':')[0]):
        normalized = normalize(form)
        if not normalized:
            continue
        keys.add(normalized)
        for prefix in ('مكتبه ', 'مكتبة '):
            if normalized.startswith(prefix):
                keys.add(normalized[len(prefix):].strip())
    keys.discard('')
    return keys


def _index_match(word):
    """The published library a name refers to.

    A library answers to its own name, to the real Python package it wraps, to
    its Arabic title (with or without the «للغة APL» wrapper), and to any Arabic
    word one of its tables provides, so `عمار ثبت «ملفات غير متزامنة»` works the
    same as `عمار ثبت aiofiles`.
    """
    from core.arabic import normalize
    keys = _name_keys(word)
    if not keys:
        return None
    items = _library_index()
    for item in items:
        names = {normalize(item.get('name')), normalize(item.get('package'))}
        if names & keys:
            return item
    for item in items:
        forms = {normalize(form) for form in _title_forms(item.get('title'))}
        if forms & keys:
            return item
    # كلمة من جداول المكتبة: «قراءة» بتودّي لمكتبة json، و«ملفات غير متزامنة» لعنوانها.
    from core import library_words
    library = library_words.library_for(str(word).strip())
    if library:
        wanted = normalize(library)
        for item in items:
            if normalize(item.get('name')) == wanted:
                return item
    return None


_SEARCH_FILTERS = {
    '--فئة': 'category', '--فئةة': 'category', '--category': 'category', '--تصنيف': 'category',
    '--رخصة': 'license', '--license': 'license', '--ترخيص': 'license',
    '--كلمات': 'words', '--words': 'words',
    '--حديث': 'newer_than', '--newer': 'newer_than', '--آخر-تحديث': 'newer_than',
}
_SEARCH_FLAGS = {'--اختبارات': 'tests_only', '--tests': 'tests_only'}


def _library_search_args(args):
    """Split a library search into the words and the filters.

    The value of a filter belongs to the filter, not to the search words, so
    `--فئة ويب` must not also search for "ويب".
    """
    filters, words = {}, []
    items = list(args)
    index = 0
    while index < len(items):
        item = items[index]
        key = _SEARCH_FILTERS.get(item) or _SEARCH_FILTERS.get(item.lower())
        if key:
            value = items[index + 1] if index + 1 < len(items) else ''
            if not value or value.startswith('-'):
                _error(f'{item} محتاج قيمة. مثال: عمار مكتبة بحث --فئة ويب')
                return None, None
            if key in ('words', 'newer_than'):
                try:
                    value = int(value)
                except ValueError:
                    _error(f'{item} محتاج رقم. مثال: عمار مكتبة بحث --كلمات 50')
                    return None, None
            filters[key] = value
            index += 2
            continue
        flag = _SEARCH_FLAGS.get(item) or _SEARCH_FLAGS.get(item.lower())
        if flag:
            filters[flag] = True
            index += 1
            continue
        if not item.startswith('-'):
            words.append(item)
        index += 1
    return words, filters


def _library_search(word, filters=None):
    """Search the shipped index and the installed packages, then GitHub.

    Filters read the catalog's metadata: category, licence, last update, word
    count and whether the repo carries tests. A filter alone is a valid search
    ("show me the web libraries updated this year").
    """
    import urllib.error
    import urllib.request
    from core import library_meta
    from core.libraries.registry import ENTRIES
    filters = filters or {}
    needle = (word or '').lower()
    if not needle and not filters:
        return _error('اكتب كلمة تدوّر عليها، أو فلتر زي --فئة ويب. '
                      'مثال: عمار مكتبة بحث --فئة ويب --حديث 6')
    hits = [entry for entry in ENTRIES
            if needle and needle in ' '.join((entry['name'], entry.get('title') or '')).lower()]
    if hits:
        print(f'مثبتة عندك ({len(hits)}):')
        for entry in hits:
            print(f'  {entry["name"]} — {entry.get("title") or ""}')
    meta = library_meta.load()
    catalogue = []
    for item in _library_index():
        if needle and needle not in ' '.join((item.get('name', ''), item.get('title', ''),
                                              item.get('package') or '')).lower():
            continue
        info = library_meta.row(meta, item['name'])
        if not library_meta.matches(info, **filters):
            continue
        catalogue.append((item, info))
    if catalogue:
        print(f'متاحة للتحميل ({len(catalogue)}):')
        shown = catalogue[:50] if filters else catalogue
        for item, info in shown:
            print(f'  {item["name"]} — {item["repo"]}')
            if filters:
                print(f'      {library_meta.describe(info)}')
        if len(catalogue) > len(shown):
            print(f'  ... و{len(catalogue) - len(shown)} مكتبة كمان. ضيّق الفلتر.')
        print('نزّل واحدة بـ: عمار مكتبة تحميل <الاسم>')
        return 0
    if filters:
        print('مفيش مكتبة مطابقة للفلتر ده.')
        return 1
    # الكلمة لازم تتحوّل لصيغة URL: البحث بالعربي (وده الاستخدام الأساسي للغة)
    # كان بيرمي UnicodeEncodeError وبيقول "تعذر البحث" وكأن الشبكة هي المشكلة.
    from urllib.parse import quote
    url = ('https://api.github.com/search/repositories?q=' + quote(word)
           + f'+user:{DEFAULT_OWNER}+in:name&per_page=10')
    request = urllib.request.Request(url, headers={'User-Agent': 'APL-package-manager',
                                                   'Accept': 'application/vnd.github+json'})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            payload = json.loads(response.read().decode('utf-8'))
    except (urllib.error.URLError, OSError, ValueError):
        if not hits:
            print('مفيش نتائج محليًا، وتعذر البحث على GitHub دلوقتي.')
        return 0 if hits else 1
    found = payload.get('items') or []
    if not found:
        print(f'مفيش مكتبة على GitHub فيها: {word}')
        return 0 if hits else 1
    print(f'على GitHub ({len(found)}):')
    for item in found:
        name = item['name']
        if name.startswith(DEFAULT_PREFIX):
            name = name[len(DEFAULT_PREFIX):]
        print(f'  {name} — {item.get("description") or ""}')
    print('نزّل واحدة بـ: عمار مكتبة تحميل <الاسم>')
    return 0


def _library_lock():
    """عمار مكتبة قفل - what is installed, from where, at which version."""
    data = _read_lock()
    if not data:
        print('مفيش قفل لسه. القفل بيتكتب لوحده أول ما تنزّل مكتبة.')
        print(f'مكانه: {_lock_path()}')
        return 0
    from core.libraries import registry
    registry.refresh()
    home = _library_folder()
    installed = {entry['name']: entry for entry in registry.ENTRIES
                 if (home / entry['name']).is_dir()}
    print(f'قفل المكتبات ({len(data)}):')
    for name in sorted(data):
        entry = data[name] or {}
        version = entry.get('version') or 'أحدث نسخة'
        line = f'  {name} {version}'
        if name not in installed:
            line += ' (مش مثبتة دلوقتي)'
        source = entry.get('source')
        if source:
            line += f' — {source}'
        print(line)
        requires = entry.get('requires') or []
        if requires:
            from core.pipnames import pip_requirements
            print('    محتاجة من Python: ' + '، '.join(pip_requirements(requires)))
    print(f'مكان القفل: {_lock_path()}')
    print('رجّع كل حاجة زي ما هي بـ: عمار مكتبة استعادة')
    return 0


def _library_sync():
    """عمار مكتبة استعادة - reinstall everything in the lock at its version.

    The lockfile is what makes an install repeatable: another machine, or the
    same machine after a library folder is gone, gets the same versions back.
    """
    data = _read_lock()
    if not data:
        print('مفيش قفل. نزّل مكتبة الأول، وبعدها القفل هيتكتب لوحده.')
        return 0
    return _restore_lock(data)


def _restore_lock(data):
    """Install every library in `data` at its version, into the active folder.

    Shared by the machine-wide restore and the project restore: same install
    path, same one-shot pip batching for the dependencies of all libraries.
    """
    from core.libraries import registry
    registry.refresh()
    home = _library_folder()
    installed = {entry['name']: entry for entry in registry.ENTRIES
                 if (home / entry['name']).is_dir()}
    status = 0
    done, ok, skipped = 0, 0, 0
    collect = []
    pending = []
    for name in sorted(data):
        entry = data[name] or {}
        version = entry.get('version')
        have = installed.get(name)
        if have and (not version or have.get('version') == version):
            print(f'  {name} {version or ""} — متسطبة بالفعل')
            skipped += 1
            continue
        spec = f'{name}@{version}' if version else name
        print(f'  بننزّل {spec}…')
        code = _library_install(spec, collect=collect, pending=pending)
        done += 1
        if code == 0:
            ok += 1
        else:
            status = 1
    if collect:
        unique = sorted({item for item in collect})
        print(f'بنسطّب حزم Python للكل مرة واحدة ({len(unique)}): ' + '، '.join(unique))
        missing = _install_python_deps(unique)
        rolled = _fail_libraries_missing_deps(pending, missing) if missing else []
        if rolled:
            status = 1
            ok = max(0, ok - len(rolled))
        for restored in pending:
            if restored in rolled:
                continue
            meta = _read_package(_library_folder() / restored) or {}
            print(f'تم تثبيت مكتبة {restored} ({meta.get("version") or "؟"})')
            _report_library_collisions(restored, _library_folder() / restored, meta.get('entry'))
    print(f'خلصنا: {ok} نزلت، {skipped} كانت موجودة'
          + (f'، {done - ok} فشلت' if done - ok else ''))
    return status


def _library_remove(name):
    import shutil
    from core.libraries import registry
    home = _library_folder()
    if not _valid_library_name(name):
        return _error(f'اسم المكتبة "{name}" مش مقبول.')
    folder = home / name
    if folder.is_symlink() or (folder.exists() and not _is_inside(folder, home)):
        return _error(f'"{folder}" مش جوه مجلد المكتبات، مش هنمسحه.')
    _write_lock(name, None)
    if folder.is_dir():
        shutil.rmtree(folder)
    else:
        files = list(home.glob(f'{name}_funcs.py')) if home.is_dir() else []
        if not files:
            return _error(f'مكتبة {name} مش مثبتة أصلاً.')
        for path in files:
            path.unlink()
    registry.refresh()
    print(f'تم حذف مكتبة {name}.')
    return 0


EXAMPLES_REPO = 'AmmarBasha2011/APL-Examples'
EXAMPLES_BRANCH = 'main'


def _examples_index(force=False):
    """The example list published in APL-Examples, cached for an hour."""
    import time
    import urllib.error
    import urllib.request
    cache = _library_folder().parent / 'examples-index.json'
    if not force and cache.is_file() and time.time() - cache.stat().st_mtime < 3600:
        try:
            return json.loads(cache.read_text(encoding='utf-8'))
        except ValueError:
            pass
    url = (f'https://raw.githubusercontent.com/{EXAMPLES_REPO}/{EXAMPLES_BRANCH}/index.json')
    request = urllib.request.Request(url, headers={'User-Agent': 'APL-examples', 'Accept-Encoding': 'gzip'})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            raw = response.read()
            if response.headers.get('Content-Encoding') == 'gzip':
                import gzip
                raw = gzip.decompress(raw)
            data = json.loads(raw.decode('utf-8'))
    except (urllib.error.URLError, OSError, ValueError) as error:
        if cache.is_file():
            try:
                return json.loads(cache.read_text(encoding='utf-8'))
            except ValueError:
                pass
        raise RuntimeError(f'تعذر جلب قائمة الأمثلة: {error}') from error
    try:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    except OSError:
        # The cache only saves work next time; failing to store it changes nothing.
        pass
    return data


def _fetch_example_file(item):
    """Download one example file. Returns (bytes, None) or (None, error)."""
    import urllib.error
    import urllib.parse
    import urllib.request
    url = (f'https://raw.githubusercontent.com/{EXAMPLES_REPO}/{EXAMPLES_BRANCH}/'
           f'examples/{urllib.parse.quote(item["file"])}')
    request = urllib.request.Request(url, headers={'User-Agent': 'APL-examples'})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.read(), None
    except (urllib.error.URLError, OSError) as error:
        return None, error


def _match_example(items, wanted):
    """Find one example by number, exact name, file name or part of the name."""
    wanted = str(wanted).strip()
    lowered = wanted.lower()
    for item in items:
        if str(item.get('number')) == wanted:
            return item
    for item in items:
        if str(item.get('number')).lstrip('0') == wanted.lstrip('0'):
            return item
    if wanted.isdigit():
        # A number is a number: 15 must never fall back to 152 by prefix.
        return None
    for item in items:
        if item.get('file', '').lower() == lowered or item.get('name', '').lower() == lowered:
            return item
    for item in items:
        if lowered in item.get('name', '').lower() or lowered in item.get('file', '').lower():
            return item
    return None


def _path(rest):
    """Add عمار to PATH, so it runs from any folder."""
    action = rest[0] if rest else 'عرض'
    if action in ('عرض', 'show'):
        print('عشان تشغّل "عمار" من أي مجلد، ضيف مجلد المشروع للـ PATH.')
        print('ويندوز: عمار مسار ثبت')
        print('لينكس/ماك: عمار مسار ثبت')
        return 0
    if action not in ('ثبت', 'install', 'اضف', 'أضف'):
        return _error('الاستخدام: عمار مسار [عرض|ثبت]')
    import os
    project = Path(__file__).resolve().parent.parent
    launcher = project / ('عمار.cmd' if os.name == 'nt' else 'عمار')
    if not launcher.is_file():
        return _error(f'مفيش ملف تشغيل في {project}')
    if os.name == 'nt':
        target = Path(os.environ.get('LOCALAPPDATA', Path.home())) / 'APL'
        target.mkdir(parents=True, exist_ok=True)
        wrapper = target / 'عمار.cmd'
        wrapper.write_text(f'@echo off\r\npython "{launcher}" %*\r\n', encoding='utf-8')
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment', 0,
                                winreg.KEY_READ | winreg.KEY_WRITE) as key:
                current, _ = winreg.QueryValueEx(key, 'Path')
                parts = [item for item in current.split(';') if item]
                if str(target) not in parts:
                    parts.append(str(target))
                    winreg.SetValueEx(key, 'Path', 0, winreg.REG_EXPAND_SZ, ';'.join(parts))
                    print(f'تمت إضافة {target} للـ PATH. افتح نافذة جديدة وجرب: عمار نسخة')
                else:
                    print(f'{target} موجود في الـ PATH بالفعل.')
        except OSError as error:
            return _error(f'تعذر تعديل الـ PATH: {error}')
        return 0
    bin_dir = Path.home() / '.local' / 'bin'
    bin_dir.mkdir(parents=True, exist_ok=True)
    link = bin_dir / 'عمار'
    try:
        if link.exists() or link.is_symlink():
            link.unlink()
        # A wrapper, not a symlink: the launcher finds apl.py next to itself, and
        # a symlink would point it at ~/.local/bin.
        link.write_text('#!/bin/sh\nexec python3 "' + str(project / 'apl.py') + '" "$@"\n',
                        encoding='utf-8')
        link.chmod(0o755)
    except OSError as error:
        return _error(f'تعذر إنشاء الملف: {error}')
    print(f'تم إنشاء {link}')
    if str(bin_dir) not in os.environ.get('PATH', ''):
        print(f'ضيف ده لملف ~/.profile:  export PATH="$HOME/.local/bin:$PATH"')
    print('جرب في تيرمنال جديد: عمار نسخة')
    return 0


def _format_text(source: str) -> str:
    """Reindent by structure, trim trailing spaces, squeeze blank lines."""
    lines = source.replace('\r\n', '\n').replace('\t', '    ').split('\n')
    result = []
    blanks = 0
    for line in lines:
        stripped = line.strip()
        if not stripped:
            blanks += 1
            if blanks <= 1:
                result.append('')
            continue
        blanks = 0
        depth = (len(line) - len(line.lstrip(' '))) // 4
        result.append('    ' * depth + stripped)
    while result and not result[-1]:
        result.pop()
    return '\n'.join(result) + '\n'


#: Folders that never hold the user's own source.
SKIP_DIRS = {'.git', '.github', '__pycache__', 'dist', 'build', '.venv', 'venv', 'node_modules'}


def _apl_files(items):
    """Expand the file and folder arguments into a list of .apl files.

    A folder means every .apl file under it, recursively, in a stable order.
    Returns (files, error).
    """
    files = []
    for item in items:
        path = Path(item)
        if path.is_dir():
            files.extend(sorted(p for p in path.rglob('*.apl')
                                if not any(part in SKIP_DIRS for part in p.parts)))
        elif path.is_file():
            files.append(path)
        else:
            return None, f'مفيش مسار بالاسم ده: {item}'
    return files, None


def _same_meaning(original: str, rewritten: str) -> bool:
    """هل النسختين بيتحوّلوا لنفس كود بايثون بالظبط؟ (ضمانة الكلمات المفضّلة)"""
    from core.runner.compiler import transpile
    try:
        return transpile(original) == transpile(rewritten)
    except Exception:
        return False


def _preferred_words_for_here():
    """(التفضيلات السليمة، المشاكل) من apl.toml اللي حوالينا."""
    from core import project as _project
    from core import wordprefs
    try:
        table = _project.preferred_words()
    except (ValueError, OSError):
        return {}, []
    return wordprefs.تحقق(table)


def _format(rest):
    """عمار تنسيق مسار [مسار ...]: ملف أو مجلد، و--تحقق للـ CI."""
    write = '--كتابة' in rest or '--write' in rest
    check = '--تحقق' in rest or '--check' in rest
    show_diff = '--فرق' in rest or '--diff' in rest
    targets = [item for item in rest if not item.startswith('-')]
    if not targets:
        return _error('حدد الملف. مثال: عمار تنسيق برنامج.apl')
    files, problem = _apl_files(targets)
    if problem:
        return _error(problem)
    if not files:
        return _error('مفيش ملفات .apl في المسار ده')
    changed = []
    texts = {}
    for path in files:
        try:
            source = read_source(path)
        except (OSError, UnicodeDecodeError) as error:
            return _error(f'مش قادر أقرا {path}: {error}')
        formatted = _format_text(source)
        from core import wordprefs
        تفضيلات, مشاكل = _preferred_words_for_here()
        for _, مشكلة in مشاكل:
            print(f'تحذير: {مشكلة}', file=sys.stderr)
        if تفضيلات:
            مرشّح, عدد_الكلمات = wordprefs.أعد_كتابة(formatted, تفضيلات)
            if عدد_الكلمات and _same_meaning(source, مرشّح):
                formatted = مرشّح
            elif عدد_الكلمات:
                print(f'تحذير: الكلمات المفضّلة ما اتطبّقتش على {path}: '
                      'الاختيار ده هيغيّر معنى الكود', file=sys.stderr)
        if formatted != source:
            changed.append(path)
            texts[path] = (source, formatted)
    if check:
        # CI mode: no writes, one line per file that needs tidying, exit 1.
        for path in changed:
            print(f'{path} محتاج تنسيق')
        if changed:
            print(f'\n{len(changed)} ملف محتاج تنسيق من {len(files)}')
            return 1
        print(f'تمام: {len(files)} ملف منسّق')
        return 0
    if show_diff:
        import difflib
        for path in changed:
            source, formatted = texts[path]
            sys.stdout.writelines(difflib.unified_diff(
                source.splitlines(True), formatted.splitlines(True),
                fromfile=f'{path} (قبل)', tofile=f'{path} (بعد)'))
        return 0
    if write:
        for path in changed:
            path.write_text(texts[path][1], encoding='utf-8')
        if changed:
            print(f'تم تنسيق {len(changed)} ملف' + (f' من {len(files)}' if len(files) > 1 else ''))
        else:
            print(f'{files[0]} منسّق أصلاً' if len(files) == 1 else f'تمام: {len(files)} ملف منسّق')
        return 0
    if len(files) > 1:
        return _error('أكتر من ملف: استخدم --كتابة للحفظ أو --تحقق للفحص أو --فرق لعرض الفرق')
    sys.stdout.write(texts[files[0]][1] if files[0] in texts else read_source(files[0]))
    return 0


def _share(rest):
    """عمار شارك برنامج.apl: لينك متصفح بيشغّل الكود، وصفحة HTML محلية تشتغل من غير تثبيت."""
    from core.apps import playground
    from core import webexport
    program = next((item for item in rest if not item.startswith('-')), None)
    if not program:
        return _error('اكتب اسم البرنامج. مثال: عمار شارك برنامج.apl')
    path = Path(program)
    if not path.is_file():
        return _error(f'مفيش ملف بالاسم ده: {program}')
    source = read_source(path)
    link = playground.share_link(source)
    if link:
        print(f'لينك المتصفح: {link}')
    else:
        print('البرنامج أطول من إنه يتحوّل للينك (20 ألف حرف)، بس الصفحة المحلية بتشتغل زي ما هي.')
    target = webexport.write(path, path.with_suffix('.html'))
    print(f'صفحة تشتغل على أي جهاز: {target}')
    return 0


def _store_page(rest):
    """عمار متجر --ويب [--خرج store.html] [--نجوم]: صفحة المتجر كملف HTML واحد."""
    from core import library_catalog, store_page
    out = 'store.html'
    for flag in ('--خرج', '--out', '-o'):
        if flag in rest:
            index = rest.index(flag)
            if index + 1 < len(rest):
                out = rest[index + 1]
    items = sorted(library_catalog.load(refresh=False, force=False), key=lambda i: i['name'])
    if not items:
        return _error('مفيش قايمة مكتبات. جرّب تاني لما النت يشتغل.')
    installed = set()
    try:
        from core.libraries import registry
        registry.refresh()
        installed = {entry['name'] for entry in registry.ENTRIES}
    except Exception:
        installed = set()
    stars = store_page.load_stars()
    if '--نجوم' in rest or '--stars' in rest:
        _, added = store_page.fetch_stars(items)
        stars = store_page.load_stars()
        if added:
            print(f'اتجابت نجوم {added} مكتبة من GitHub')
        else:
            print('مفيش نجوم جديدة (حدود GitHub أو مفيش نت) — الصفحة هتتعمل باللي عندنا')
    target = store_page.write(items, out, installed=installed, stars=stars)
    rated = sum(1 for item in items if isinstance(stars.get(item.get('repo') or ''), int))
    print(f'اتعملت {target}: {len(items)} مكتبة، {len(installed)} مثبتة، {rated} بتقييم')
    print(f'افتحها في أي متصفح: {Path(target).resolve()}')
    return 0


def _lint(source: str, path: str) -> list:
    """Cheap, honest checks: they never claim the program is correct."""
    notes = []
    for number, line in enumerate(source.split('\n'), 1):
        if '\t' in line:
            notes.append(f'{path}:{number}: فيه تاب، استخدم مسافات')
        if line.rstrip() != line:
            notes.append(f'{path}:{number}: مسافات زيادة في آخر السطر')
        stripped = line.strip()
        if stripped.startswith('لو ') and re.search(r'(?<![=!<>])=(?!=)', stripped):
            notes.append(f'{path}:{number}: "=" جوه شرط، يمكن تقصد "=="')
        if stripped.startswith('#') and 'TODO' in stripped.upper():
            notes.append(f'{path}:{number}: TODO لسه موجود')
    return notes


#: How many examples a list prints before it summarizes the rest.
LIST_LIMIT = 40


def _search_examples(items, word):
    """Examples whose number, name, file or summary contains the word."""
    needle = str(word).strip().lower()
    if not needle:
        return []
    return [item for item in items
            if needle in ' '.join(str(item.get(key) or '') for key in
                                  ('number', 'name', 'file', 'summary')).lower()]


def _example_usage():
    print('الاستخدام: عمار مثال [حمل|جرب|قائمة] [الرقم أو الاسم]')
    print('  عمار مثال حمل <رقم/اسم>   تنزيل مثال في المجلد الحالي')
    print('  عمار مثال جرب <رقم/اسم>   تنزيل المثال وتشغيله في الرمل (--بدون-رمل يشغّله على جهازك)')
    print('  عمار مثال قائمة           أول 40 مثال (وزيادة --الكل للكل)')
    print('  عمار مثال بحث <كلمة>      الأمثلة اللي اسمها أو وصفها فيه الكلمة')
    print(f'الأمثلة كلها في: https://github.com/{EXAMPLES_REPO}')
    return 0


def _example(rest):
    import urllib.error
    import urllib.request
    if not rest:
        return _example_usage()
    action = rest[0]
    aliases = {'حمل': 'get', 'نزل': 'get', 'تحميل': 'get', 'get': 'get', 'download': 'get',
               'جرب': 'try', 'شغل': 'try', 'شغّل': 'try', 'try': 'try', 'run': 'try',
               'قائمة': 'list', 'list': 'list',
               'بحث': 'search', 'ابحث': 'search', 'دوّر': 'search', 'search': 'search',
               'find': 'search'}
    action = aliases.get(action, action)
    try:
        items = _examples_index()
    except RuntimeError as error:
        return _error(str(error))
    if action == 'list':
        # The repository is thousands of examples now, so the list is a page,
        # not a wall: everything is still one flag away.
        everything = any(word in ('--الكل', '--all') for word in rest[1:])
        shown = items if everything else items[:LIST_LIMIT]
        print(f'الأمثلة ({len(items)}):' if everything
              else f'الأمثلة ({len(items)})، أول {len(shown)}:')
        for item in shown:
            print(f'  {item["number"]}. {item["name"]} — {item["summary"]}')
        if len(shown) < len(items):
            print(f'  … وفيه {len(items) - len(shown)} كمان. '
                  'شوفهم كلهم بـ: عمار مثال قائمة --الكل')
            print('  أو دوّر على حاجة معيّنة بـ: عمار مثال بحث <كلمة>')
        return 0
    if action == 'search':
        if len(rest) < 2:
            return _error('اكتب الكلمة اللي بتدوّر عليها. مثال: عمار مثال بحث مصفوفة')
        found = _search_examples(items, rest[1])
        if not found:
            return _error(f'مفيش مثال فيه: {rest[1]}')
        print(f'أمثلة فيها "{rest[1]}" ({len(found)}):')
        for item in found[:LIST_LIMIT]:
            print(f'  {item["number"]}. {item["name"]} — {item["summary"]}')
        if len(found) > LIST_LIMIT:
            print(f'  … وفيه {len(found) - LIST_LIMIT} كمان، جرّب كلمة أدق.')
        print('شغّل واحد بـ: عمار مثال جرب <الرقم>')
        return 0
    if action not in ('get', 'try'):
        return _example_usage()
    if len(rest) < 2:
        return _error('حدد رقم أو اسم المثال. مثال: عمار مثال حمل 1')
    item = _match_example(items, rest[1])
    if item is None:
        if rest[1].strip().isdigit():
            wanted = int(rest[1])
            nums = [(abs(int(str(e["number"]).lstrip('0') or 0) - wanted), e) for e in items
                    if str(e.get('number')).isdigit()]
            near = [f'{e["number"]} ({e["name"]})' for _, e in sorted(nums, key=lambda x: x[0])[:3]]
            hint = f' أقرب أرقام موجودة: {"، ".join(near)}.' if near else ''
            return _error(f'مفيش مثال برقم {rest[1]}.{hint} شوف الأرقام بـ: عمار مثال قائمة')
        close = [entry['name'] for entry in items if rest[1].lower() in entry['name'].lower()][:3]
        hint = f' يمكن تقصد: {"، ".join(close)}' if close else ''
        return _error(f'مفيش مثال بالرقم أو الاسم ده: {rest[1]}.{hint}')
    data, error = _fetch_example_file(item)
    if data is None and getattr(error, 'code', None) == 404:
        # The index on this machine is older than the repository (the examples
        # were renumbered or renamed): fetch the current index and match again.
        try:
            fresh = _examples_index(force=True)
        except RuntimeError as refresh_error:
            return _error(f'تعذر تنزيل المثال: {error}. وتعذر تحديث القائمة: {refresh_error}')
        again = _match_example(fresh, rest[1])
        if again is None:
            return _error(f'القائمة اتحدّثت ومفيش مثال بالرقم أو الاسم ده: {rest[1]}. '
                          'شوف الأرقام الحالية بـ: عمار مثال قائمة')
        if again.get('file') != item.get('file'):
            print(f'القائمة كانت قديمة واتحدّثت. المثال دلوقتي: {again["number"]}. {again["name"]}')
        item = again
        data, error = _fetch_example_file(item)
    if data is None:
        return _error(f'تعذر تنزيل المثال: {error}')
    target = Path(item['file'])
    target.write_bytes(data)
    print(f'تم تنزيل المثال {item["number"]}. {item["name"]} في {target}')
    print(f'  {item["summary"]}')
    if action == 'try':
        print('--- التشغيل ---')
        # المثال جاي من النت، فبيتشغّل في الرمل افتراضيًا: منع الشبكة والكتابة
        # بره مجلد مؤقت، وسقف للوقت والذاكرة. اللي عايزه على جهازه بيقول كده
        # بكلمة صريحة، والرسالة بتقولها قبل ما يحصل أي حاجة.
        lift = any(word in ('--بدون-رمل', '--بلا-رمل', '--no-sandbox') for word in rest[2:])
        if lift:
            print('بلا رمل: المثال هيتشغّل على جهازك زي أي برنامج عادي، وانت مسؤول عن اللي فيه.')
            return _run([str(target)])
        print('الرمل: المثال محمّل من النت، فبيتشغّل في صندوق مقفول — ممنوع الشبكة '
              'وتشغيل برامج تانية والكتابة بره مجلد مؤقت، وسقف للوقت والذاكرة.')
        print('لو عايزه على جهازك بلا قيود: عمار مثال جرب <الرقم> --بدون-رمل')
        from core import sandbox
        return sandbox.main([str(target)])
    print(f'شغّله بـ: عمار شغل {target.name}')
    return 0


def _lint_command(rest):
    """عمار فحص-الجودة مسار [مسار ...]: ملف أو مجلد، و--json للـ CI. بيطلع 1 لو لقى ملاحظات"""
    from core.runner.execution import Compilation, diagnostic
    from core.runner import linter
    as_json = '--json' in rest or '--جيسون' in rest
    targets = [item for item in rest if not item.startswith('-')]
    if not targets:
        return _error('حدد الملف. مثال: عمار فحص-الجودة برنامج.apl')
    files, problem = _apl_files(targets)
    if problem:
        return _error(problem)
    if not files:
        return _error('مفيش ملفات .apl في المسار ده')
    found = []
    for file in files:
        try:
            source = file.read_text(encoding='utf-8')
        except (OSError, UnicodeDecodeError) as error:
            return _error(f'مش قادر أقرا الملف: {error}')
        try:
            compilation = Compilation(source, str(file))
        except Exception as error:
            if as_json:
                print(json.dumps({'file': str(file), 'error': diagnostic(error, None, source, str(file))},
                                 ensure_ascii=False, indent=2))
            else:
                _print_error(diagnostic(error, None, source, str(file)))
            return 1
        for line, rule, message in linter.lint(compilation, source):
            found.append({'file': str(file), 'line': line, 'rule': rule, 'message': message})
    if as_json:
        print(json.dumps({'notes': found, 'count': len(found), 'files': len(files)},
                         ensure_ascii=False, indent=2))
        return 1 if found else 0
    from core import colors as _colors
    for note in found:
        print(_colors.لوّن(f'{note["file"]}:{note["line"]}: [{note["rule"]}] {note["message"]}', 'تحذير'))
    if found:
        print('\n' + _colors.لوّن(f'{len(found)} ملاحظة', 'تحذير'))
        return 1
    print(_colors.لوّن('تمام: مفيش ملاحظات', 'نجاح'))
    return 0


def _types_command(rest):
    """عمار فحص-أنواع ملف.apl: بيفحص تلميحات الأنواع قبل التشغيل، وبيطلع 1 لو لقى تعارض"""
    from core.runner.execution import Compilation, diagnostic
    from core.runner import typecheck
    files = [item for item in rest if not item.startswith('-')]
    if not files:
        return _error('حدد الملف. مثال: عمار فحص-أنواع برنامج.apl')
    total = 0
    for file in files:
        try:
            source = read_source(file)
        except OSError as error:
            return _error(f'مش قادر أقرا الملف: {error}')
        try:
            compilation = Compilation(source, file)
        except Exception as error:
            _print_error(diagnostic(error, None, source, file))
            return 1
        for line, message in typecheck.check(compilation, source):
            print(f'{file}:{line}: {message}')
            total += 1
        mypy_findings, mypy_status = typecheck.run_mypy(compilation)
        for line, message in mypy_findings:
            print(f'{file}:{line}: {message}')
            total += 1
        if mypy_status:
            print(f'  {mypy_status}')
    if total:
        print(f'\n{total} تعارض في الأنواع')
        return 1
    print('تمام: الأنواع سليمة')
    return 0


def _explain(rest):
    """عمار شرح-خطأ [اسم|رسالة كاملة] [--ملف ملف]: يشرح خطأ شائع بالعربي.

    بيقبل اسم الخطأ (ZeroDivisionError)، أو رسالته، أو رسالة APL كاملة زي اللي
    الطرفية بتطبعها (فيها اسم الخطأ والمكان والسطر) فيشرحها هي كمان.
    """
    from core import explain
    words, pasted = [], None
    listing = False
    index = 0
    while index < len(rest):
        item = rest[index]
        if item in ('--الأكثر', '--الاكثر', '--top'):
            from core import error_counts
            return error_counts.report()
        if item in ('--الأكواد', '--الاكواد', '--codes'):
            listing = True
            index += 1
            continue
        if item == '--ملف' and index + 1 < len(rest):
            pasted = rest[index + 1]
            index += 2
            continue
        if not item.startswith('-'):
            words.append(item)
        index += 1
    text = ''
    if pasted:
        try:
            text = Path(pasted).read_text(encoding='utf-8')
        except OSError as error:
            return _error(f'مش قادر أقرا الملف: {error}')
    else:
        text = ' '.join(words)
    if listing:
        return _error_codes(text)
    if not text.strip():
        print('شرح الأخطاء الشائعة. اكتب: عمار شرح-خطأ <اسم الخطأ أو رسالته أو كوده>')
        print()
        for key in explain.keys():
            codes = explain.codes_for(key)
            tag = f'  [{codes[0]}]' if codes else ''
            print(f'  {key:<22} {explain.TOPICS[key]["name"]}{tag}')
        print()
        print('مثال: عمار شرح-خطأ ZeroDivisionError')
        print('      عمار شرح-خطأ "list index out of range"')
        print('      عمار شرح-خطأ APL-E001')
        print('      عمار شرح-خطأ --الأكواد [APL-E0]  كل الأكواد الثابتة، وتقدر تفلتر بجزء من الكود')
        print('      عمار شرح-خطأ --الأكثر  الأخطاء اللي بتقابلك كتير، مرتبة (عدّ محلي)')
        print('      عمار شرح-خطأ --ملف رسالة-الخطأ.txt')
        print('      الصق رسالة الخطأ كاملة بين علامتي تنصيص، وهو يطلّع المكان والسطر والشرح.')
        return 0
    # رسالة APL كاملة فيها اسم الخطأ والمكان: بتتقري وتتشرح زي الاسم بالظبط.
    if 'APL-' in text:
        trace = explain.parse_trace(text)
        if trace['key'] or trace['file']:
            for line in explain.render_trace(trace):
                print(line)
            if not trace['key']:
                print()
                print('نوع الخطأ ده مش في جدول الشروح. جرّب: عمار شرح-خطأ')
            return 0
    key = explain.resolve(text)
    if not key:
        return _error(f'مش عارف الخطأ: {text}. جرّب: عمار شرح-خطأ')
    if explain._CODE_RE.match(text):
        print(f'الكود: {text.upper()}')
        print()
    for line in explain.render(key):
        print(line)
    return 0


def _error_codes(filter_text=''):
    """عمار شرح-خطأ --الأكواد [جزء من الكود]: كل الأكواد الثابتة اللي بتتكتب في رسايل الأخطاء."""
    from core import explain
    from core.runner import errors
    wanted = (filter_text or '').strip().upper()
    import re as _re
    rows = [(code, errors.code_topic(code) or '', _re.sub(r'\\\d', '…', text))
            for code, text in errors.codes()]
    if wanted:
        rows = [row for row in rows if wanted in row[0]]
    if not rows:
        return _error(f'مفيش كود فيه: {filter_text}. جرّب: عمار شرح-خطأ --الأكواد')
    print(f'{"الكود":<12}{"الخطأ":<20}الرسالة')
    for code, topic, text in rows:
        print(f'{code:<12}{topic:<20}{text}')
    print()
    print('الفلترة: عمار شرح-خطأ --الأكواد APL-E01، والشرح: عمار شرح-خطأ APL-E001')
    return 0


def _lesson(rest):
    """عمار درس [رقم]: بدون رقم يعرض الدروس، ومعاه رقم يشرح الدرس ويشغّل مثاله."""
    from core.runner import lessons
    words = [item for item in rest if not item.startswith('-')]
    # `عمار درس شغّل [أرقام]`: الدروس المكتوبة في docs/tutorials بتتجرّب فعلًا —
    # كل مثال بيتشغّل وناتجه بيتقارن باللي الدرس بيقوله. ده مش نفس الدروس
    # المدمجة فوق: دي الملفات اللي بيتعلم منها الناس على الموقع.
    if words and words[0] in ('شغّل', 'شغل', 'جرّب', 'جرب', 'run', 'تحقق', 'تحقّق'):
        if '--تقدّم' in rest or '--progress' in rest:
            return _lesson_progress(words[1:])
        # `--حلّي ملف.apl`: المستخدم كتب حله، والأمر بيقارنه بناتج المثال المتوقع.
        if '--حلّي' in rest or '--answer' in rest:
            return _lesson_answer(rest)
        # `--تلميح`: المثال بيعلم إيه، بكلام الدرس نفسه.
        if '--تلميح' in rest or '--hint' in rest:
            return _lesson_hint(rest)
        return _lesson_run(words[1:])
    if not words:
        print('دروس APL القصيرة. اختار رقم: عمار درس <رقم>')
        print()
        for number, title in enumerate(lessons.titles(), 1):
            print(f'  {number:>2}. {title}')
        print()
        print('الدروس المكتوبة على الموقع (docs/tutorials): عمار درس شغّل [أرقام]')
        print('  بيشغّل كل مثال في الدرس ويقارن ناتجه باللي الدرس بيقوله، مثال مثال.')
        return 0
    try:
        number = int(words[0])
    except ValueError:
        return _error('اكتب رقم الدرس. مثال: عمار درس 1')
    if not 1 <= number <= len(lessons.LESSONS):
        return _error(f'الدروس من 1 لـ {len(lessons.LESSONS)}')
    for line in lessons.render(number):
        print(line)
    print()
    print('الناتج:')
    from core.runner.execution import execute_file
    import tempfile
    handle, path = tempfile.mkstemp(suffix='.apl')
    try:
        with os.fdopen(handle, 'w', encoding='utf-8') as out:
            out.write(lessons.LESSONS[number - 1]['code'])
        code = execute_file(path)
    finally:
        os.unlink(path)
    print()
    print('جرب بنفسك: ' + lessons.LESSONS[number - 1]['exercise'])
    if number < len(lessons.LESSONS):
        print(f'الدرس الجاي: عمار درس {number + 1}')
    return code or 0


def _lesson_run(numbers):
    """يشغّل أمثلة الدروس المكتوبة ويقارنها بالناتج المتوقع، مثال مثال."""
    from core import tutorials
    paths = tutorials.lesson_paths()
    if not paths:
        return _error('مفيش دروس مكتوبة في docs/tutorials.')
    try:
        picked = [int(item) for item in numbers]
    except ValueError:
        return _error('اكتب أرقام الدروس. مثال: عمار درس شغّل 1 2')
    known = {number for number, _ in paths}
    for number in picked:
        if number not in known:
            return _error('الدرس %d مش موجود. الدروس المكتوبة: %s'
                          % (number, '، '.join(str(item) for item in sorted(known))))
    report = tutorials.run_lessons(picked or None)
    failed = 0
    for number, results in report:
        print('الدرس %d: %d مثال' % (number, len(results)))
        for result in results:
            print('  ' + result.describe(number))
            failed += 0 if result.ok else 1
    total, passed = tutorials.summary(report)
    print()
    print('%d من %d مثال عدّى.' % (passed, total))
    if failed:
        print('الأداة دي بتقرا الدروس وبتشغّلها بس؛ التصليح بيتعمل بإيد في كوميت لوحده.')
        return 1
    return 0


def _lesson_progress(numbers):
    """سطر لكل درس: كام مثال عدّى من كام، وأول مثال وقع لو فيه."""
    from core import tutorials
    try:
        picked = [int(item) for item in numbers]
    except ValueError:
        return _error('اكتب أرقام الدروس. مثال: عمار درس شغّل --تقدّم 1 2')
    rows = tutorials.progress(picked or None)
    if not rows:
        return _error('مفيش دروس مكتوبة في docs/tutorials.')
    for row in rows:
        print(row.line())
    total = sum(row.total for row in rows)
    passed = sum(row.passed for row in rows)
    broken = [row for row in rows if not row.ok]
    print()
    print('%d من %d مثال عدّى في %d درس.' % (passed, total, len(rows)))
    if broken:
        print('دروس فيها أمثلة واقعة: %s' % '، '.join(str(row.number) for row in broken))
        return 1
    return 0
def _lesson_answer(rest):
    """عمار درس شغّل <رقم> --حلّي ملف.apl [--مثال رقم]: يصحّح حل المستخدم."""
    from core import tutorials
    value = None
    exercise = 1
    numbers = []
    items = list(rest[1:])
    index = 0
    while index < len(items):
        item = items[index]
        if item in ('--حلّي', '--answer'):
            value = items[index + 1] if index + 1 < len(items) else None
            index += 2
            continue
        if item in ('--مثال', '--example'):
            try:
                exercise = int(items[index + 1])
            except (IndexError, ValueError):
                return _error('اكتب رقم المثال بعد --مثال. مثال: --مثال 2')
            index += 2
            continue
        if item.isdigit():
            numbers.append(int(item))
        index += 1
    if value is None:
        return _error('اكتب ملف حلك بعد --حلّي. مثال: عمار درس شغّل 1 --حلّي حلي.apl')
    if not numbers:
        return _error('اكتب رقم الدرس. مثال: عمار درس شغّل 1 --حلّي حلي.apl')
    if not Path(value).is_file():
        return _error(f'مفيش ملف بالمسار ده: {value}')
    try:
        ok, line_no, column, want, have = tutorials.check_answer(numbers[0], exercise, value)
    except KeyError:
        return _error('الدرس %d مش موجود.' % numbers[0])
    except (IndexError, ValueError) as error:
        return _error(str(error))
    if ok:
        print('الدرس %d، المثال %d: حلّك طابق الناتج المتوقع. تمام.' % (numbers[0], exercise))
        return 0
    print('الدرس %d، المثال %d: لسه فيه فرق.' % (numbers[0], exercise))
    print('  أول سطر مختلف: %d، العمود: %d' % (line_no, column))
    print('  متوقع: %s' % want)
    print('  وجالك: %s' % have)
    if '--تلميح' in rest or '--hint' in rest:
        _print_hint(numbers[0], exercise)
    return 1


def _print_hint(number, exercise):
    """يطبع تلميح المثال: كلام الدرس نفسه عنه، وأول كلمة فيه."""
    from core import tutorials
    try:
        found = tutorials.hint(number, exercise)
    except KeyError:
        return _error('الدرس %d مش موجود. الدروس المكتوبة: %s'
                      % (number, '، '.join(str(item) for item in sorted(dict(tutorials.lesson_paths())))))
    except (IndexError, ValueError) as error:
        return _error(str(error))
    print()
    print('تلميح — الدرس %d، المثال %d:' % (number, exercise))
    if found['intro']:
        print('  الدرس بيقول: %s' % found['intro'])
    if found['word']:
        print('  المثال بيبدأ بكلمة «%s».' % found['word'])
    return 0


def _lesson_hint(rest):
    """عمار درس شغّل <رقم> --تلميح [--مثال رقم]: تلميح من غير تصحيح."""
    numbers = []
    exercise = 1
    items = list(rest[1:])
    index = 0
    while index < len(items):
        item = items[index]
        if item in ('--مثال', '--example'):
            try:
                exercise = int(items[index + 1])
            except (IndexError, ValueError):
                return _error('اكتب رقم المثال بعد --مثال. مثال: --مثال 2')
            index += 2
            continue
        if item.isdigit():
            numbers.append(int(item))
        index += 1
    if not numbers:
        return _error('اكتب رقم الدرس. مثال: عمار درس شغّل 1 --تلميح')
    return _print_hint(numbers[0], exercise)


def _dissect(rest):
    """عمار افحص-العطل: جلسة على آخر حالة وقت العطل."""
    from core import crash
    from core.runner.main import run_repl
    from core.runner.runtime import _RUNTIME
    from core.runner.cache import runtime_code
    data = crash.load()
    if not data:
        return _error('مفيش عطل متسجّل. افحص-العطل بيفتح آخر حالة وقت عطل، والبلاغ بيسجّلها.')
    print('العطل: %s: %s' % (data.get('type', '?'), data.get('message', '')))
    print()
    print(crash.state_text(data))
    values, shown = crash.restore(data)
    namespace = {'__name__': '__console__'}
    exec(runtime_code(_RUNTIME), namespace)
    namespace.update(values)
    print()
    if values:
        print('رجعت بالجلسة: ' + '، '.join(sorted(values)))
    if shown:
        print('اتعرضت كنص بس (مش قيمة بترجع): ' + '، '.join(str(row.get('name')) for row in shown))
    print('اكتب خروج للخروج.')
    return run_repl(namespace)


def _profile(rest):
    """عمار بروفايل ملف.apl [--أعلى 10] [--ذاكرة]"""
    from core.runner.execution import Compilation
    from core.runner.runtime import _RUNTIME
    from core.runner import profiler
    args, top, index, memory = [], 10, 0, False
    while index < len(rest):
        item = rest[index]
        if item in ('--أعلى', '--top') and index + 1 < len(rest) and rest[index + 1].isdigit():
            top = max(1, int(rest[index + 1]))
            index += 2
            continue
        if item in ('--ذاكرة', '--memory'):
            memory = True
            index += 1
            continue
        if not item.startswith('-'):
            args.append(item)
        index += 1
    if not args:
        return _error('حدد الملف. مثال: عمار بروفايل برنامج.apl')
    file = args[0]
    try:
        source = read_source(file)
    except OSError as error:
        return _error(f'مش قادر أقرا الملف: {error}')
    try:
        compilation = Compilation(source, file)
    except Exception as error:
        from core.runner.execution import diagnostic
        _print_error(diagnostic(error, None, source, file))
        return 1
    namespace = {'__name__': '__main__'}
    from core.runner.cache import runtime_code as _runtime_code
    exec(_runtime_code(_RUNTIME), namespace)
    if memory:
        try:
            objects, sites, peak = profiler.measure_memory(compilation, namespace, top)
        except SystemExit:
            return 1
        except Exception as error:
            from core.runner.execution import diagnostic
            _print_error(diagnostic(error, compilation, source, file))
            return 1
        print()
        print(profiler.memory_report(objects, sites, peak, source.split('\n'), top))
        return 0
    try:
        seconds, hits, total = profiler.measure(compilation, namespace)
    except SystemExit:
        return 1
    except Exception as error:
        from core.runner.execution import diagnostic
        _print_error(diagnostic(error, compilation, source, file))
        return 1
    print()
    print(profiler.report(seconds, hits, total, source.split('\n'), top))
    return 0


def _debug(rest, interactive):
    """عمار تتبع ملف.apl / عمار مصحح ملف.apl [--توقف 3,7] [--راقب "س, ص"]"""
    from core.runner.execution import Compilation
    from core.runner.runtime import _RUNTIME
    from core.runner.debugger import run as trace_run
    args = [item for item in rest if not item.startswith('-')]
    breakpoints = []
    name_stops = []
    watches = []
    index = 0
    while index < len(rest):
        item = rest[index]
        if item in ('--توقف', '--break', '--دالة') and index + 1 < len(rest):
            for piece in rest[index + 1].replace('،', ',').split(','):
                piece = piece.strip()
                if piece.isdigit():
                    breakpoints.append(int(piece))
                elif piece:
                    name_stops.append(piece)   # a function name: stop inside it
            index += 2
            continue
        if item in ('--راقب', '--watch') and index + 1 < len(rest):
            for piece in rest[index + 1].replace('،', ',').split(','):
                piece = piece.strip()
                if piece:
                    watches.append(piece)
            index += 2
            continue
        index += 1
    if not args:
        return _error('حدد الملف. مثال: عمار تتبع برنامج.apl')
    file = args[0]
    try:
        source = read_source(file)
    except OSError as error:
        return _error(f'مش قادر أقرا الملف: {error}')
    try:
        compilation = Compilation(source, file)
    except Exception as error:
        from core.runner.execution import diagnostic
        _print_error(diagnostic(error, None, source, file))
        return 1
    namespace = {'__name__': '__main__'}
    from core.runner.cache import runtime_code as _runtime_code
    exec(_runtime_code(_RUNTIME), namespace)
    # Everything the runtime prologue put there is machinery, not the user's
    # program, so `متغيرات` shows only what the program itself created.
    hidden = frozenset(namespace)
    try:
        return trace_run(compilation, namespace, interactive=interactive,
                         breakpoints=breakpoints, source=source, hidden=hidden,
                         name_stops=name_stops, watch=watches)
    except SystemExit:
        print('اتوقف المصحح.')
        return 0
    except Exception as error:
        from core.runner.execution import diagnostic
        _print_error(diagnostic(error, compilation, source, file))
        return 1


def _build(rest):
    """عمار بناء [ملف.apl] [--اسم اسم] — ملف تنفيذي مستقل.

    بلا ملف: يبني ملف تنفيذي للمفسّر نفسه. مع ملف: يبني ملف تنفيذي للبرنامج،
    ومصدر البرنامج بيكون جواه، فبيشتغل على أي جهاز من غير APL ومن غير بايثون.
    """
    import importlib.util
    script = Path(__file__).resolve().parent.parent / 'tools' / 'build_program.py'
    if not script.is_file():
        return _build_installed(rest)
    spec = importlib.util.spec_from_file_location('apl_build_program', script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not rest:
        return _error('حدد الملف. مثال: عمار بناء برنامج.apl')
    name = None
    args = []
    index = 0
    while index < len(rest):
        item = rest[index]
        if item in ('--اسم', '--name') and index + 1 < len(rest):
            name = rest[index + 1]
            index += 2
            continue
        if not item.startswith('-'):
            args.append(item)
        index += 1
    if not args:
        return _error('حدد الملف. مثال: عمار بناء برنامج.apl')
    target = Path(args[0])
    if not target.is_file():
        return _error(f'مفيش ملف اسمه {target}')
    # الفحص قبل رسالة "بيبني": قبل كده كانت الرسالة بتطلع وبعدها الخطأ،
    # فيبان كأن البناء بدأ وهو لسه واقف.
    if not module.pyinstaller_available():
        return _error(module.MISSING_PYINSTALLER)
    print(f'بيبني ملف تنفيذي من {target}… (بياخد دقيقة تقريبًا)')
    outcome = module.build(target, name=name)
    if not outcome.get('ok'):
        return _error(outcome.get('error') or 'البناء فشل')
    size = outcome.get('size') or 0
    print(f'تم: {outcome["path"]} ({size // 1024} كيلوبايت)')
    print('  الملف ده بيشتغل لوحده على أي جهاز، من غير APL ومن غير بايثون.')
    return 0


def _build_installed(rest):
    """`عمار بناء` from an installed APL (no repo, no PyInstaller): copy this executable
    and append the program to it. See core/standalone.py."""
    from core import standalone
    name = None
    args = []
    extra = []
    index = 0
    while index < len(rest):
        item = rest[index]
        if item in ('--اسم', '--name') and index + 1 < len(rest):
            name = rest[index + 1]
            index += 2
            continue
        if item in ('--ضم', '--include') and index + 1 < len(rest):
            extra.append(rest[index + 1])
            index += 2
            continue
        if not item.startswith('-'):
            args.append(item)
        index += 1
    if not args:
        return _error('حدد الملف. مثال: عمار بناء برنامج.apl')
    target = Path(args[0])
    if not target.is_file():
        return _error(f'مفيش ملف اسمه {target}')
    if not getattr(sys, 'frozen', False):
        return _error('أمر بناء محتاج نسخة الريبو كاملة (مجلد tools) أو APL المثبّت من الـexe/الـpkg.')
    source = target.read_text(encoding='utf-8')
    from core.runner.execution import Compilation
    try:
        Compilation(source, str(target))
    except Exception as error:  # noqa: BLE001 - reported, not raised
        return _error(f'البرنامج فيه خطأ ومش هيتحول: {error}')
    stem = (name or target.stem).strip() or target.stem
    output = Path.cwd() / (stem + ('.exe' if os.name == 'nt' else ''))
    if output.resolve() == Path(sys.executable).resolve():
        return _error('الاسم ده هو نفس ملف APL. اختار اسم تاني.')
    try:
        files, notes = standalone.collect_files(target, extra)
    except ValueError as error:
        return _error(str(error))
    standalone.pack(sys.executable, source, target.name, output, files)
    print(f'تم: {output} ({output.stat().st_size // 1024} كيلوبايت)')
    print('  الملف ده بيشتغل لوحده على أي جهاز، من غير APL ومن غير بايثون.')
    for note in notes:
        print('  تنبيه: ' + note)
    if files:
        print(f'  اتضم {len(files)} ملف: ' + '، '.join(sorted(files)[:8]) + (' ...' if len(files) > 8 else ''))
        print('  بيتفكوا في مجلد مؤقت ويشتغل البرنامج منه (المسار الأصلي في APL_ORIGINAL_CWD).')
        print('  لإضافة ملف أو مجلد بيانات تاني: --ضم مسار')
    return 0


def _library(rest):
    if not rest:
        return _library_usage()
    action = LIBRARY_ALIASES.get(rest[0]) or LIBRARY_ALIASES.get(rest[0].lower())
    args = rest[1:]
    if action in ('install', 'remove', 'search'):
        # An APL library wraps Python packages, so installing the library
        # installs the packages it names too, unless told not to.
        deps = True
        force = False
        plain = []
        for item in args:
            if item in ('--مع-الاعتمادات', '--with-deps', '--تبعيات'):
                deps = True
            elif item in ('--بدون-اعتمادات', '--بدون-تبعيات', '--no-deps'):
                deps = False
            elif item in ('--تحديث', '--update', '--force'):
                force = True
            elif not item.startswith('-'):
                plain.append(item)
        if action == 'search':
            words, filters = _library_search_args(args)
            if words is None:
                return 1
            return _library_search(' '.join(words), filters)
        if not plain:
            return _error(f'حدد اسم المكتبة. مثال: عمار مكتبة {rest[0]} numpy')
        if action == 'install':
            return _library_install_many(plain, deps=deps, force=force)
        return _library_remove(plain[0])
    if action in ('list', 'list-all'):
        return _library_list(action == 'list-all')
    if action == 'lock':
        return _library_lock()
    if action == 'sync':
        return _library_sync()
    if action == 'quality':
        from core import library_quality
        return library_quality.main(args)
    if action == 'stale':
        from core import library_stale
        return library_stale.main(args)
    if action == 'fingerprint':
        from core import library_fingerprint
        return library_fingerprint.main(args)
    if action == 'try':
        from core import library_try
        return library_try.main(args)
    if action == 'show':
        from core import library_show
        return library_show.main(args)
    if action == 'update':
        from core import library_update
        return library_update.main(args)
    if action == 'repair':
        from core import library_repair
        return library_repair.main(args)
    if action == 'unreadable':
        from core import library_unreadable
        return library_unreadable.main(args)
    if action == 'gaps':
        from core import library_gaps
        return library_gaps.main(args)
    if action == 'audit':
        from core import library_audit
        return library_audit.main(args)
    if action == 'scaffold':
        from core import library_scaffold
        return library_scaffold.main(args)
    if action is None:
        # An unknown word after `عمار مكتبة`: say which one was meant.
        import difflib
        close = difflib.get_close_matches(rest[0], list(LIBRARY_ALIASES), n=1, cutoff=.6)
        if close:
            print(pick(f'أمر غير معروف: {rest[0]}.', f'Unknown command: {rest[0]}.'))
            print(did_you_mean(close[0]))
    return _library_usage()


# --------------------------------------------------------------------------


#: أوامر بتطبع مساعدتها بنفسها لما تاخد --help.
_HELP_SELF_HANDLED = frozenset({
    'help', 'version', 'library', 'project', 'coverage', 'sandbox', 'recipes',
    'update', 'docgen', 'explain', 'lesson', 'exercises', 'web', 'notebook',
})

#: سطر مساعدة قصير للأوامر اللي مالهاش مساعدة خاصة بيها.
_SIMPLE_HELP = {
    'run': ("عمار شغل ملف.apl [وسايط] — يشغّل برنامج\n"
            "  عمار شغل ملف.apl --رمل     في صندوق مقفول (من غير كتابة بره مجلد مؤقت ولا شبكة)\n"
            "  عمار شغل ملف.apl --أمان-صارم   يمنع التشغيل لو الكود فيه eval أو os.system أو شبكة\n"
            "  عمار شغل ملف.apl --debug   مع المصحح\n"
            "  عمار شغل ملف.apl --راقب   يعيد التشغيل مع كل تعديل"),
    'check': "عمار فحص ملف.apl — يفحص الصياغة من غير تشغيل",
    'transpile': "عمار ترجمة ملف.apl [--خرج ملف.py] — يطبع كود بايثون اللي بيتولد",
    'build': ("عمار بناء ملف.apl — ملف تنفيذي مستقل\n"
              "  --نافذة    برنامج بواجهة\n"
              "  --خرج      مكان الملف"),
    'format': "عمار تنسيق ملف.apl [--اكتب] — ينسّق الكود (بيفضل يطبع لو مش --اكتب)",
    'clean-code': ("عمار نظّف-كود <ملف.apl> [--جرّب] [--خرج ملف] — حذف الاستيرادات "
                   "والمتغيرات اللي مش مستخدمة\n"
                   "  --جرّب        بيقول هيتشال إيه من غير ما يكتب\n"
                   "  --خرج ملف     بيكتب النتيجة في ملف تاني"),
    'convert-digits': ("عمار تحويل-أرقام <ملف> --إلى-هندية|--إلى-لاتينية [--جرّب] [--خرج ملف] — "
                       "تحويل الأرقام في الكود من غير ما يلمس النصوص والتعليقات"),
    'random-example': ("عمار مثال-عشوائي [--يومي] [--بحث كلمة] [--بذرة رقم] — "
                       "مثال واحد للتمرين اليومي، و--يومي بيثبّته طول اليوم"),
    'pdf-export': ("عمار تصدير-pdf <ملف.apl> [--خرج ملف.pdf] [--عنوان نص] [--خط ملف.ttf] — "
                   "كود عربي من اليمين بخط مدمج، جاهز للطباعة"),
    'lint': "عمار فحص-الجودة ملف.apl — تحذيرات الأسلوب والأخطاء الشائعة",
    'profile': "عمار بروفايل ملف.apl — الأجزاء الأبطأ في البرنامج (--ذاكرة لأكبر الكائنات وأكتر سطر بياكل ذاكرة)",
    'debug': "عمار مصحح ملف.apl — مصحح خطوة بخطوة",
    'trace': "عمار تتبع ملف.apl — تتبع التنفيذ من غير توقف",
    'share': "عمار شارك ملف.apl — لينك متصفح للكود + صفحة HTML محلية",
    'clear-cache': "عمار مسح-الكاش [مسار] — يحذف الترجمات المخزنة",
    'path': "عمار مسار [عرض|ثبت] — مسار APL على PATH",
    'plugin': "عمار إضافة [قائمة|ثبت ملف.py|احذف اسم] — ملحقات بتضيف أوامر",
    'from-python': "عمار من-بايثون ملف.py -o ملف.apl — يحوّل كود بايثون لـ APL",
    'test': ("عمار اختبار [مجلد] — يشغّل ملفات اختبار_*.apl\n"
             "  --مرشح نص     يشغّل الاختبارات اللي اسمها فيه النص\n"
             "  --json        نتيجة كل اختبار للبرامج\n"
             "  --ملخص        نتيجة قصيرة بس\n"
             "  --مهلة ثواني  سقف وقت للاختبار الواحد (الافتراضي 30، و0 بيطفيه)\n"
             "  --junit        تقرير JUnit XML (test-results.xml) لأدوات الـCI\n"
             "  --html         صفحة HTML فيها كل اختبار (test-report.html)\n"
             "  --عمّال [عدد]  يشغّل الملفات على عمليات متوازية (من غير رقم = لحد 8)، وهيتفعّل افتراضي بعد إصدار\n"
             "  جوه الملف: تخطى(\"السبب\") بيتخطى من غير فشل، ومتوقع_يفشل(دالة) للفشل المتوقع\n"
             "              حالات(دالة, صفوف) اختبار بمعاملات: الدالة بتتنادى مرة لكل صف\n"
             "              بديل_وهمي(دالة, بيرجع=قيمة) بديل بيسجّل النداءات، وبديل_مكتبة(مكتبة, \"اسم\") بتركّبه"),
    'types': "عمار فحص-أنواع ملف.apl — فحص الأنواع من غير تشغيل",
    'example': ("عمار مثال — تصفح أمثلة APL وتشغيلها\n"
                "  عمار مثال                 نافذة الأمثلة\n"
                "  عمار مثال --ويب           نفس الحاجة في المتصفح\n"
                "  عمار مثال --ويب --خرج examples.html   صفحة واحدة فيها كل الأمثلة"),
    'compare': ("عمار قارن <الأول> <التاني> [--ملخص] [--سياق N] — مقارنة ناتج "
                "برنامجين أو ملفين سطر بسطر\n"
                "  ملف .apl بيتشغّل وبيتقارن اللي بيطبعه، وأي ملف تاني بيتقارن زي ما هو"),
    'requirements': "عمار متطلبات <ملف.apl> — المكتبات اللي البرنامج محتاجها وأوامر تسطيبها",
    'word-help': "عمار كلمة <كلمة> — شرح كلمة واحدة: مكتبتها، الدالة البايثون، توقيعها، ومثال نداء",
    'word-search': ("عمار بحث-كلمة <كلمة أو جملة> — يدوّر في كلمات كل المكتبات\n"
                    "  --عدد N       عدد النتايج (8)\n"
                    "  --بدون-نت     من الفهرس المحلي بس\n"
                    "  --json        النتايج JSON للسكربتات (مكتبة، كلمات مطابقة، وهدف كل كلمة)\n"
                    "من بايثون: core.wordsearch.find(\"اقرأ ملف\", 8) بيرجع قواميس"),
    'verify': ("عمار تحقق-تنزيل <ملف> — يقارن بصمة SHA-256 للملف بـSHA256SUMS.txt"),
    'homework': ("عمار واجب اعمل <اسم> --تمارين 1 3 5 — واجب من تمارين اللغة (وضع مدرّس)\n"
                 "عمار واجب سلّم <اسم> --طالب اسم --حل ملف.apl — الطالب بيسلّم حله\n"
                 "عمار واجب تقرير <اسم> — جدول درجات الفصل"),
    'completion': ("عمار إكمال <صدفة> [--خرج ملف] — سكربت إكمال لـbash وzsh وfish وPowerShell\n"
                   "عمار إكمال bash        اطبعه، أو اكتبه في ملف بـ--خرج"),
    'offline': ("عمار أوفلاين اعمل <مكتبات...> [--خرج ملف] — حزمة مكتبات بلا نت للفصول\n"
                "عمار أوفلاين ركّب <ملف> — تركيب الحزمة على جهاز من غير نت\n"
                "عمار أوفلاين عرض <ملف> — إيه اللي جوه الحزمة"),
    'starter-pack': "عمار حزمة-بداية [مجلد] — مجلد مشروع APL جاهز (برنامج، اختبار، README)\n"
                    "عمار حزمة-بداية --مكتبة <اسم> [مجلد] — مكتبة مسطّبة، برنامج شغال من كلماتها، واختبار",
    'report': ("عمار بلاغ — بلاغ عن خطأ في APL\n"
               "  عمار بلاغ                 يوري آخر خطأ ويسألك تبعت بلاغ ولا لأ"),
    'dissect': ("عمار افحص-العطل — جلسة على آخر حالة وقت العطل\n"
                "  عمار افحص-العطل           يوري المتغيرات وقت آخر عطل ويفتح طرفية فيها اللي يرجع منها"),
    'dap': ("عمار dap — محوّل التصحيح لـVS Code (DAP على stdio)\n"
            "  عمار dap                  بيشغّله VS Code لوحده؛ مفيش استخدام يدوي"),
}


def _short_help(word, command):
    """مساعدة قصيرة لأمر مالوش مساعدة خاصة."""
    if command in _SIMPLE_HELP:
        return _SIMPLE_HELP[command]
    return (f"عمار {word} — نافذة من نوافذ APL.\n"
            "  عمار مساعدة   قايمة كل الأوامر والنوافذ")


def main(argv=None):
    """نقطة الدخول: يقرأ الأمر وينفذه ويرجع رمز الخروج."""
    _configure_console()
    from core import pyenv as _pyenv
    _pyenv.activate()
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        if sys.stdin.isatty():
            from core.runner.main import run_repl
            run_repl()
            return 0
        from core.runner.main import print_help
        print_help()
        return 0
    first = argv.pop(0)
    if first in ('-h', '--help', '-?'):
        from core.runner.main import print_help
        print_help()
        return 0
    if first in ('--version', '-v'):
        first = 'نسخة'
    if first in ('-c', '--code'):
        return _execute_code(argv)
    if first in SHORTCUTS:
        return _library([SHORTCUTS[first], *argv])
    command = _command(first)
    if command is not None and {'-h', '--help', 'مساعدة'} & set(argv):
        # أوامر كتير كانت بتعامل --help كأنه اسم ملف أو تشغّل نفسها: مثال --help
        # كان بيفتح سيرفر، وبلاغ --help كان بيبدأ بلاغ حقيقي. اللي مالهاش مساعدة
        # خاصة بتاخد سطر استخدام قصير من هنا.
        if command not in _HELP_SELF_HANDLED:
            print(_short_help(first, command))
            return 0
    if command is None:
        # A plugin's command is a real command, so it is looked up here, before
        # a file name or a typo takes over.
        from core import plugins as _plugins
        if first in _plugins.command_map():
            return _plugins.run(first, argv)
        if first.endswith('.apl') or Path(first).is_file():
            return _run([first, *argv])
        import difflib
        close = difflib.get_close_matches(first, list(ALIASES), n=1, cutoff=.6)
        hint = ('\n' + did_you_mean(close[0])) if close else ''
        return _error(pick(f'أمر غير معروف: {first}.', f'Unknown command: {first}.') + hint
                      + '\n' + pick('اكتب: عمار مساعدة', 'Run: عمار مساعدة'))
    if command == 'run':
        return _run(argv)
    if command == 'report':
        from core import crash
        return crash.run(argv)
    if command == 'dissect':
        return _dissect(argv)
    if command == 'dap':
        from core.runner import dap
        return dap.serve()
    if command == 'check':
        return _check(argv)
    if command == 'compare':
        from core import compare
        return compare.main(argv)
    if command == 'transpile':
        return _transpile(argv)
    if command == 'repl':
        from core.runner.main import run_repl
        run_repl()
        return 0
    if command == 'word-search':
        from core import wordsearch
        return wordsearch.main(argv)
    if command == 'word-help':
        from core import wordhelp
        return wordhelp.main(argv)
    if command == 'requirements':
        from core import requirements
        return requirements.main(argv)
    if command == 'starter-pack':
        from core import starterpack
        return starterpack.main(argv)
    if command == 'offline':
        from core import offline_bundle
        return offline_bundle.main(argv)
    if command == 'completion':
        from core import completion
        return completion.main(argv)
    if command == 'verify':
        from core import verify_download
        return verify_download.main(argv)
    if command == 'homework':
        from core import classroom
        return classroom.main(argv)
    if command == 'recipes':
        from core import cookbook
        return cookbook.main(argv)
    if command == 'coverage':
        from core import coverage
        return coverage.main(argv)
    if command == 'sandbox':
        from core import sandbox
        return sandbox.main(argv)
    if command == 'update':
        from core import selfupdate
        return selfupdate.main(argv)
    if command == 'version':
        from core.runner.main import __version__
        from core import release_tag
        # رقمين مختلفين وقصتين مختلفتين: إصدار اللغة اللي في الكود، والإصدار اللي
        # المستخدم نزّله. البناء بيكتب التاني في core/release_tag.py، وعلى نسخة
        # المصدر بيفضل فاضي فبنطبع إصدار اللغة بس.
        release = (getattr(release_tag, "TAG", "") or "").strip()
        if release[:1] in ("v", "V"):
            release = release[1:]
        line = f'APL v{__version__} - لغة عمار البرمجية'
        if release:
            line += f' (إصدار {release})'
        print(line)
        return 0
    if command == 'help':
        from core.runner.main import print_help, print_library_help
        if argv and argv[0] in ('مكتبات', 'libraries'):
            print_library_help()
        else:
            print_help()
        return 0
    if command == 'clear-cache':
        from core.runner.cache import clear, default_roots, project_root
        # An optional path (a program or a folder) names where to look; without
        # one, the current folder and the project root are searched.
        roots = None
        if argv:
            target = Path(argv[0])
            if target.is_file():
                target = target.parent
            if not target.exists():
                return _error(f'مفيش مسار بالاسم ده: {argv[0]}')
            roots = [target]
            found = project_root(target)
            if found is not None and found != target.resolve():
                roots.append(found)
        print(f'تم حذف {clear(roots=roots)} ملف ترجمة مخزنة')
        return 0
    if command == 'library':
        return _library(argv)
    if command == 'project':
        return _project(argv)
    if command.startswith('app-'):
        from core.apps import launch
        if command == 'app-store' and any(a in ('--ويب', '--web', '--html') for a in argv):
            return _store_page(argv)
        return launch(command[4:], argv)
    if command == 'example':
        wants_page = any(a in ('--خرج', '--out', '-o', '-h', '--help', 'مساعدة') for a in argv)
        if wants_page and any(a in ('--ويب', '--web', '--html') for a in argv):
            from core import examples_page
            return examples_page.main(argv)
        if not argv or all(a.startswith('--') for a in argv):
            from core.apps import launch
            return launch('examples', argv)
        return _example(argv)
    if command == 'format':
        return _format(argv)
    if command == 'path':
        return _path(argv)
    if command == 'build':
        return _build(argv)
    if command == 'test':
        from core.testing import main as _test_main
        return _test_main(argv)
    if command == 'lint':
        return _lint_command(argv)
    if command == 'clean-code':
        from core import cleanup
        return cleanup.main(argv)
    if command == 'convert-digits':
        from core import digits
        return digits.main(argv)
    if command == 'random-example':
        from core import random_example
        return random_example.main(argv)
    if command == 'pdf-export':
        from core import pdfexport
        return pdfexport.main(argv)
    if command == 'types':
        return _types_command(argv)
    if command == 'lesson':
        return _lesson(argv)
    if command == 'explain':
        return _explain(argv)
    if command == 'exercises':
        from core import exercises
        return exercises.main(argv)
    if command == 'web':
        from core import webexport
        return webexport.main(argv)
    if command == 'share':
        return _share(argv)
    if command == 'notebook':
        from core import notebook
        return notebook.main(argv)
    if command == 'plugin':
        from core import plugins
        return plugins.main(argv)
    if command == 'docgen':
        from core import docgen
        return docgen.main(argv)
    if command == 'from-python':
        from core.frompython import main as _from_python
        return _from_python(argv)
    if command == 'profile':
        return _profile(argv)
    if command == 'trace':
        return _debug(argv, interactive=False)
    if command == 'debug':
        return _debug(argv, interactive=True)
    return _error(f'أمر غير معروف: {first}')


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except BrokenPipeError:
        sys.stdout.close()
    except KeyboardInterrupt:
        print()
        raise SystemExit(130)

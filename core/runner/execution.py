"""Compilation, source-aware diagnostics and local APL imports."""
import importlib.abc
import importlib.util
import linecache
from pathlib import Path
import sys
import types
import traceback
import warnings
from contextlib import contextmanager

from core.runner.source import read_source, source_line
from .errors import did_you_mean as _dym


class Compilation:
    def _compile(self):
        """بيترجم لبايثون، وتحذير الهوية الحرفية بيطلع عربي.

        «هو» و«مش هو» بيتترجموا لـ`is`/`is not`، وبايثون بيطلّع تحذير على
        أي `is` مع قيمة حرفية. لو سبناه، المستخدم بيشوف مسار ملف بايثون
        ونص إنجليزي بيتكلم عن كلمة `is` هو عمره ما كتبها، والرسالة بتقوله
        «Did you mean ==?» على لغة هو مكتوبهاش.
        """
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always', SyntaxWarning)
            code = compile(self.python, self.filename, 'exec')
        seen = set()
        for item in caught:
            if not issubclass(item.category, SyntaxWarning):
                continue
            line = source_line(self.python, getattr(item, 'lineno', 1) or 1)
            if line in seen:
                continue
            seen.add(line)
            print('%s:%s: تحذير: «هو» و«مش هو» بيقارنوا الهوية مش القيمة — استخدم == لو تقصد القيمة.'
                  % (self.filename, line), file=sys.stderr)
        return code

    def __init__(self, source, filename):
        self.source, self.filename = source, filename
        self.python = ''
        try:
            from core.runner import cache
            path = Path(filename)
            hit, code = False, None
            if path.is_file():
                self.python = cache.load_cached(path, source) or ''
                if self.python:
                    hit = True
                    code = cache.load_code(path, source, filename)
            if not self.python:
                from core.runner.compiler import transpile
                self.python = transpile(source)
            fresh = code is None
            if fresh:
                code = self._compile()
            self.code = code
            if path.is_file():
                if not hit:
                    cache.store(path, source, self.python)
                    cache.prune(path)
                if fresh:
                    cache.store_code(path, source, filename, code)
        except SyntaxError as error:
            if self.python:
                error.lineno = source_line(self.python, error.lineno or 1)
                # Translation changes token widths; never claim a fake column.
                error.offset = 1
            error.filename = filename
            lines = source.splitlines()
            error.text = lines[(error.lineno or 1) - 1] if 0 < (error.lineno or 0) <= len(lines) else ''
            raise


_IMPORT_NAMES = {
    'pillow': 'PIL', 'pyyaml': 'yaml', 'beautifulsoup4': 'bs4', 'opencv-python': 'cv2',
    'scikit-learn': 'sklearn', 'python-dateutil': 'dateutil', 'pycryptodome': 'Crypto',
}


def library_word_owner(name):
    """(اسم المكتبة, الهدف في Python, اسم الجدول) لو الاسم ده كلمة في مكتبة
    مثبتة، وإلا None.

    بتفرق في رسالة الخطأ: "متغير غير معروف" مش helpful لو الاسم كلمة مكتبة
    اتنسى يناديها بأقواس، أو كلمة وسيط مسمّى بتتكتب صيغة="..." مش لوحدها.
    """
    try:
        from core.libraries import registry
        entries = registry.ENTRIES
    except Exception:  # noqa: BLE001 - مفيش مكتبات مثبتة؟ مفيش داعي للفحص
        return None
    for entry in entries:
        try:
            mod = registry.module(entry)
        except Exception:  # noqa: BLE001 - مكتبة مكسورة متوقفش رسالة الخطأ
            continue  # nosec B112 - مكتبة مكسورة تتخطى، ورسالة الخطأ بتطلع وقت الاستخدام
        for attr in dir(mod):
            if not attr.isupper():
                continue
            table = getattr(mod, attr, None)
            if isinstance(table, dict) and isinstance(table.get(name), str):
                return entry.get('name', ''), table[name], attr
    return None


#: الحروف اللي بتفتح وتقفل النص في APL. اللي بينها مش كود، فالسهم ما يقعش جواه.
_أقواس_النص = ('"', "'", '«')


def _سطر_مقنّع(سطر):
    """نسخة بنفس الطول، النصوص والتعليق فيها مسافات.

    المواضع هي المواضع، بس اللي بين الأقواس أو بعد # مش كود، فمش بيتحسب
    مرشّح للسهم.
    """
    out = []
    داخل = False
    for حرف in سطر:
        if داخل:
            if حرف in ('"', "'", '»'):
                داخل = False
            out.append(' ')
            continue
        if حرف == '#':
            out.append(' ' * (len(سطر) - len(out)))
            break
        if حرف in _أقواس_النص:
            داخل = True
            out.append(' ')
            continue
        out.append(حرف)
    return ''.join(out)


def _موضع_فريد(سطر, إبرة, كلمة_كاملة=False):
    """موضع الإبرة (من 1) لو ظهرت مرة واحدة بس في السطر المقنّع، وإلا None.

    قاعدة السهم: لو فيه أكتر من موضع محتمل، السهم بيرجع لأول حرف في السطر.
    سهم واثق في المكان الغلط أسوأ من سهم في أول السطر.
    """
    if not إبرة:
        return None
    # حدود الكلمة بتتفحص على الطرف اللي هو حرف فعلاً: الإبرة «.اسم» بادئتها
    # نقطة، فالحرف اللي قبلها مش جزء منها.
    أول_حرف = إبرة[0].isalnum() or إبرة[0] == '_'
    آخر_حرف = إبرة[-1].isalnum() or إبرة[-1] == '_'
    مواضع = []
    بداية = 0
    while True:
        i = سطر.find(إبرة, بداية)
        if i < 0:
            break
        if كلمة_كاملة:
            قبل = سطر[i - 1] if i > 0 else ' '
            بعد = سطر[i + len(إبرة)] if i + len(إبرة) < len(سطر) else ' '
            if (أول_حرف and (قبل.isalnum() or قبل == '_')) or \
                    (آخر_حرف and (بعد.isalnum() or بعد == '_')):
                بداية = i + 1
                continue
        مواضع.append(i)
        if len(مواضع) > 1:
            return None
        بداية = i + len(إبرة)
    return مواضع[0] + 1 if مواضع else None


def _missing_name(error):
    """اسم المتغير الناقص في NameError، من غير ما نفترض نسخة بايثون.

    `NameError.name` اتضاف في 3.10، وAPL بتشتغل من 3.9 (CONTRIBUTING)، فلو
    الخاصية مش موجودة بنقرا الاسم من رسالة الخطأ نفسها بدل ما نوقع بـ
    AttributeError جوانا.
    """
    name = getattr(error, 'name', None)
    if name:
        return name
    import re
    match = re.search(r"name '([^']+)' is not defined", str(error))
    return match.group(1) if match else None


def _عمود_الخطأ(error, سطر):
    """عمود الخطأ في السطر العربي، أو None لو مفيش مرشّح واحد واضح.

    مفيش عمود من بايثون لخطأ وقت التشغيل، والسطر العربي مش بنفس عروض
    السطر المترجم، فالإبرة هنا مش إبرة بايثون: هي اسم الخطأ نفسه (اسم
    متغير، أو صفة، أو موديول) أو علامة العملية اللي رميت. لو ظهر واحد
    بس منها في السطر، السهم عليه؛ لو ظهر أكتر من واحد، السهم بيرجع لأول
    حرف في السطر بدل ما يخمّن.
    """
    مقنّع = _سطر_مقنّع(سطر)
    اسم = _missing_name(error)
    نوع = type(error).__name__
    if نوع == 'ZeroDivisionError':
        # عمليات القسمة اللي ممكن ترمي: / و // و %
        مواضع = [i for i, حرف in enumerate(مقنّع) if حرف in '/%']
        return مواضع[0] + 1 if len(مواضع) == 1 else None
    if نوع in ('IndexError', 'KeyError'):
        return _موضع_فريد(مقنّع, '[')
    if نوع == 'AttributeError' and اسم:
        موضع = _موضع_فريد(مقنّع, '.' + اسم, كلمة_كاملة=True)
        if موضع:
            return موضع
        # المستخدم كتب الكلمة العربية، والاسم في الخطأ هو اللي بعد التحويل.
        from core.runner.errors import arabic_word as _arabic_word
        عربي = _arabic_word(اسم)
        return _موضع_فريد(مقنّع, '.' + عربي, كلمة_كاملة=True) if عربي else None
    if نوع == 'NameError' and اسم:
        return _موضع_فريد(مقنّع, اسم, كلمة_كاملة=True)
    if نوع in ('ModuleNotFoundError', 'ImportError') and اسم:
        return _موضع_فريد(مقنّع, اسم.split('.')[0], كلمة_كاملة=True)
    return None


# حروف بتتكتب بشكل قريب من بعض على الشاشة: التشكيل والتطويل، وأشكال الألف
# والياء والتاء المربوطة والكاف الفارسية. لو الاقتراح بيختلف عن الاسم في دول
# بس، الفرق مش باين للقارئ، والاقتراح بيقول له إنه غلط وهو شايفه صح.
_تشكيل = dict.fromkeys(map(ord, '\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652\u0670\u0640'), None)
# بس الحروف اللي ليها نفس الرسم بالظبط. الهمزة (أ/إ/آ) والقصر (ى) والتاء
# المربوطة (ة) ليها شكل مختلف وبيبان، فمش هنا: غلطة فيهم اقتراحها مفيد.
_أشكال = str.maketrans({'ی': 'ي', 'ک': 'ك'})


def _بلا_تشكيل(اسم):
    return اسم.translate(_تشكيل).translate(_أشكال)


def _متشابه_على_الشاشة(اسم, اقتراح):
    """الاسم والاقتراح بيتفرقوا في حاجة القارئ مش شايفها؟"""
    return bool(اسم) and bool(اقتراح) and _بلا_تشكيل(اسم) == _بلا_تشكيل(اقتراح)


def _حرف_من_نص_تاني(اسم):
    """(رقم الحرف, الحرف) لأول حرف من نص مختلف عن نص الاسم، وإلا None.

    `nظّف` (n لاتينية) و`نظّف` (ن عربية) ليهم نفس الشكل تقريبًا على الشاشة،
    فالرسالة لازم تقول إن فيه حرف من نص تاني وتقول رقمه، بدل ما تقترح اسم
    شكله مطابق للغلط.
    """
    عربي = [i for i, حرف in enumerate(اسم) if '\u0600' <= حرف <= '\u06ff' and حرف.isalpha()]
    لاتيني = [i for i, حرف in enumerate(اسم) if حرف.isascii() and حرف.isalpha()]
    if not عربي or not لاتيني:
        return None
    # الأقل هو الغريب، ولو الاتنين متساويين الغريب هو اللي مش في أول الاسم.
    if len(عربي) <= len(لاتيني):
        i = عربي[0]
    else:
        i = لاتيني[0]
    return i + 1, اسم[i]


def _داخل_نص(سطر, اسم):
    """عمود الاسم (من 1) لو ظهر جوه نص بين قوسين، وإلا None.

    النص في APL بيتفسّر زي f-string، فـ`{الاسم}` جوه نص بيتحوّل لمتغير. لو
    المتغير مش موجود، الرسالة لازم تقول ده وتشاور على `{{ }}`، مش تدوّر على
    مكتبة بالاسم.
    """
    if not اسم:
        return None
    i, طول = 0, len(سطر)
    while i < طول:
        حرف = سطر[i]
        if حرف == '#':
            return None
        if حرف in ('"', "'"):
            علامة = حرف * 3 if سطر[i:i + 3] == حرف * 3 else حرف
            j = i + len(علامة)
            while j < طول and not سطر.startswith(علامة, j):
                if سطر[j] == '\\':
                    j += 2
                    continue
                if سطر[j] == '{':
                    k = j + 1
                    while k < طول and سطر[k] == ' ':
                        k += 1
                    بعد = k + len(اسم)
                    if سطر.startswith(اسم, k) and (
                            بعد >= طول or not (سطر[بعد].isalnum() or سطر[بعد] == '_')):
                        return k + 1
                j += 1
            i = j + len(علامة)
            continue
        if حرف == '»':
            i += 1
            continue
        i += 1
    return None


def _فيه_عربي(سطر):
    """فيه حروف عربي في السطر؟ بيحدد لغة الاقتراح."""
    return any('\u0600' <= حرف <= '\u06ff' and حرف.isalpha() for حرف in سطر or '')


def _preferred_word(word):
    """الكلمة المفضّلة في apl.toml لو المشروع اختار واحدة، وإلا الكلمة زي ما هي."""
    try:
        from core import project as _project
        from core import wordprefs
        return wordprefs.المفضّل(word, _project.preferred_words())
    except Exception:
        # الاقتراح بس: أي مشكلة في قراءة الإعدادات ما تمنعش عرض الخطأ.
        return word


def diagnostic(error, compilation=None, source='', filename='<apl>'):
    import difflib
    from core.runner.errors import arabic_word, code_for, describe, fix_hint
    line, column = 1, 1
    if compilation:
        source, filename = compilation.source, compilation.filename
    if isinstance(error, SyntaxError):
        line, column = error.lineno or 1, error.offset or 1
        filename = error.filename or filename
    elif compilation:
        for frame in traceback.extract_tb(error.__traceback__):
            if frame.filename == filename:
                line = source_line(compilation.python, frame.lineno)
    lines = source.splitlines()
    excerpt = lines[line - 1] if 0 < line <= len(lines) else ''
    # Column is the first source token for rewritten statements. Python token
    # offsets cannot be reused after Arabic -> Python translation.
    if isinstance(error, SyntaxError) and column > 1:
        pass  # عمود بايثون صالح: الخطأ نحوي، والترجمة مش بتغيّر عرض السطر
    else:
        محدد = _عمود_الخطأ(error, excerpt)
        if not محدد and isinstance(error, NameError):
            # الاسم اللي جوه نص مش موجود في الكود المقنّع، فالسهم بيقع على
            # أول السطر. الأفضل يشاور على الاسم نفسه جوه النص.
            محدد = _داخل_نص(excerpt, _missing_name(error))
        column = محدد if محدد else len(excerpt) - len(excerpt.lstrip()) + 1
    missing = _missing_name(error)
    hint = fix_hint(error)
    # رسالة الاسم غير المعروف: تقول الموضع والسبب. الاقتراح («هل تقصد») بيتشال
    # لما الاسم جوه نص، أو فيه حرف من نص تاني، أو الاقتراح نفسه مش باين فرقه.
    داخل_نص = _داخل_نص(excerpt, missing) if isinstance(error, NameError) else None
    حرف_غريب = _حرف_من_نص_تاني(missing) if isinstance(error, NameError) and missing else None
    if isinstance(error, NameError) and missing:
        owner = library_word_owner(missing)
        if داخل_نص:
            hint = ("الحل: الأقواس { } جوه النص بتتفسّر كمتغير، زي f-string. "
                    "لو عايز قوس حرفي اكتب {{ }}، ولو عايز تحط القيمة عرّف "
                    f"«{missing}» قبل السطر.")
            owner = None
        elif حرف_غريب:
            رقم, حرف = حرف_غريب
            نص_الحرف = 'لاتيني' if حرف.isascii() else 'عربي'
            hint = (f"الحل: الاسم «{missing}» فيه حرف {نص_الحرف} «{حرف}» (الحرف رقم "
                    f"{رقم} في الاسم) وسط حروف من نص تاني. الحرفين شكلهم قريب على "
                    "الشاشة، فالمشكلة في الحرف نفسه: اكتب الاسم كله بنفس النص.")
            owner = None
        if owner and owner[2].endswith('_KWARGS'):
            hint = (f"الحل: «{missing}» كلمة وسيط مسمّى في مكتبة {owner[0]}، "
                    f"بتتكتب {missing}=\"...\" جوه نداء، مش لوحدها.")
        elif owner:
            hint = (f"الحل: «{missing}» كلمة من مكتبة {owner[0]}، وبتتنادى زي الدالة: "
                    f"{missing}(...). الحل هنا إنك تناديها بأقواس أو تسند ناتج النداء لمتغير.")
    try:
        from core import error_counts
        error_counts.bump(code_for(error))
    except Exception:
        # مقصود: عدّ الأخطاء مش مهم للدرجة اللي تمنع طباعة الخطأ نفسه.
        pass
    # لو الخطأ وقع جوه مكتبة، السطر بيقول كده فوق الرسالة. الرسالة القديمة
    # زي ما هي تحته: اللي اتعوّد عليها مايتغيّرش عليه حاجة.
    owner_note = ''
    # سطر المكتبة بيتشال لما الاسم جوه نص أو فيه حرف من نص تاني: الاسم في
    # الحالتين دول مش كلمة مكتبة، والسطر بيودّي المستخدم يدوّر على مكتبة.
    if not (داخل_نص or حرف_غريب):
        try:
            from core import library_owner
            owner_note = library_owner.note(error)
        except Exception:
            # مقصود: تحديد صاحب الخطأ إضافة، ومش سبب لسقوط رسالة الخطأ نفسها.
            owner_note = ''
    described = describe(error)
    # الخاصية بتتسمّى بالكلمة اللي المستخدم كتبها. `س.علوي()` كانت بتطلع
    # «'upper'» — اسم مش في كوده، فالرسالة بتدوّره على حاجة مش موجودة.
    if isinstance(error, AttributeError) and getattr(error, 'name', None):
        عربي = arabic_word(error.name)
        if عربي and عربي in excerpt:
            described = described.replace(f"'{error.name}'", f"'{عربي}'")
    text = (owner_note + '\n' if owner_note else '') + \
        f'APL-{type(error).__name__}: {filename}:{line}:{column}\n{described}\n'
    if hint:
        text += hint + '\n'
    text += f'{excerpt}\n' + ' ' * (column - 1) + '^'
    if isinstance(error, NameError) and missing:
        import re
        names = set(re.findall(r'[^\W\d]\w*', source)) - {missing}
        # Words of the language itself and the program's own names, so a typo of اطبع is caught.
        from core.runner.interactive import KEYWORDS
        names |= set(KEYWORDS)
        try:
            names |= {n for n in vars(__import__('builtins')) if not n.startswith('_')}
        except Exception:
            # مقصود: الخطأ هنا مش مؤثر، فبنكمّل من غير ما نوقف البرنامج.
            pass
        # The language's own builtin words (طول, نطاق, صواب, the type words ...),
        # which become Python names only after translation and so are in no source.
        try:
            from core.runner import patterns as _P
            for table in (_P._INLINE_FUNCS, _P._IO_ALIASES, _P.TYPE_ALIASES, _P._CONSTANTS):
                names |= {w for w in table if isinstance(w, str) and w.isidentifier()}
        except Exception:
            # مقصود: الاقتراح بس، ومش لازم يوقف عرض الخطأ.
            pass
        names -= {missing}
        matches = difflib.get_close_matches(missing, names, n=3, cutoff=.65)
        # الاقتراح بس لما الفرق يبان على الشاشة. اسم جوه نص، أو فيه حرف من نص
        # تاني، أو فيه اسم في البرنامج بيتفرق عن اللي اتكتب في تشكيل/شكل حرف
        # (يعني القارئ شايفه مطابق): مفيش اقتراح.
        if any(_متشابه_على_الشاشة(missing, m) for m in matches):
            matches = []
        if matches and not داخل_نص and not حرف_غريب:
            text += '\n' + _dym(_preferred_word(matches[0]))
    # Did-you-mean for a misspelled attribute or a missing local module.
    if isinstance(error, AttributeError) and getattr(error, 'name', None) \
            and getattr(error, 'obj', None) is not None:
        try:
            options = [n for n in dir(error.obj) if not n.startswith('_')]
        except Exception:
            options = []
        found = difflib.get_close_matches(error.name, options, n=1, cutoff=.6)
        if not found and _فيه_عربي(error.name):
            # الاسم اللي المستخدم كتبه عربي: نقرّبه من الكلمات العربية
            # للأتريبيوتس اللي النوع ده عنده، مش من الأسماء الإنجليزية.
            عربيات = [arabic_word(اسم_ب) for اسم_ب in options]
            عربيات = [كلمة for كلمة in عربيات if كلمة]
            found = difflib.get_close_matches(error.name, عربيات, n=1, cutoff=.7)
        if found:
            اقتراح = found[0]
            # الاقتراح بيتقال بالكلمة العربية بس لو الاسم اللي المستخدم كتبه
            # عربي. اللي كتب `uppr` عايز `upper`، مش `علوي`.
            if _فيه_عربي(error.name):
                عربي = arabic_word(اقتراح)
                if عربي:
                    اقتراح = عربي
            text += '\n' + _dym(اقتراح)
    if isinstance(error, SyntaxError):
        # A misspelled keyword at the start of the line is the usual cause.
        import re
        from core.runner.interactive import KEYWORDS
        first = re.match(r'\s*([^\W\d]\w*)', excerpt)
        if first and first.group(1) not in KEYWORDS:
            found = difflib.get_close_matches(first.group(1), KEYWORDS, n=1, cutoff=.75)
            if found:
                text += '\n' + _dym(found[0])
    if isinstance(error, ModuleNotFoundError) and error.name:
        try:
            here = Path(filename).resolve().parent
            local = [p.stem for p in here.glob('*.apl')] + \
                    [p.name for p in here.iterdir() if p.is_dir() and (p / '__init__.apl').is_file()]
        except (OSError, ValueError):
            local = []
        # Also the standard library, so a misspelled `import jsn` finds json.
        import sys as _sys
        stdlib = [m for m in getattr(_sys, 'stdlib_module_names', ()) if not m.startswith('_')]
        found = difflib.get_close_matches(error.name.split('.')[0], local, n=1, cutoff=.6) \
            or difflib.get_close_matches(error.name.split('.')[0], stdlib, n=1, cutoff=.75)
        if found:
            text += '\n' + _dym(found[0])
    # `from json import dupms`: suggest a name the module really has.
    if type(error) is ImportError and getattr(error, 'name', None):
        import re as _re
        import sys as _sys
        wanted = _re.search(r"cannot import name '([^']+)'", str(error))
        module = _sys.modules.get(error.name)
        if wanted and module is not None:
            found = difflib.get_close_matches(
                wanted.group(1), [n for n in dir(module) if not n.startswith('_')], n=1, cutoff=.6)
            if found:
                text += '\n' + _dym(found[0])
    # مكتبة مش عارفة تستورد الحزمة اللي بتلفها: نقول نسخة بايثون المطلوبة واللي شغال.
    try:
        from core import importerrors
        library_reason = importerrors.explain(error)
    except Exception:  # noqa: BLE001 - شرح إضافي، ومش لازم يوقف عرض الخطأ
        library_reason = ''
    if library_reason:
        text += '\n' + library_reason
    # A word that belongs to a library says which one, so the fix is an install
    # rather than a rewrite. The language itself ships no vocabulary.
    from core.library_words import hint as _library_hint
    missing = None
    name = _missing_name(error)
    if isinstance(error, NameError) and name and not (داخل_نص or حرف_غريب):
        # الاسم جوه نص أو فيه حرف من نص تاني مش كلمة مكتبة: سطر المكتبة
        # بيودّي المستخدم يدوّر على حاجة ملهاش لازمة.
        missing = _library_hint(name)
    elif isinstance(error, AttributeError):
        import re
        match = re.search(r"has no attribute '([^']+)'", str(error))
        if match:
            missing = _library_hint(match.group(1))
    if missing:
        text += '\n' + missing
    # Some Python packages are imported under another name than they install
    # as, and people write the package name.
    if isinstance(error, ModuleNotFoundError) and error.name:
        real = _IMPORT_NAMES.get(error.name.lower())
        if real:
            text += f'\nالحزمة دي بتتستورد باسم {real}: استورد {real}'
    # كلمة المكتبة اللي اللغة واخداها: النداء راح لكلمة اللغة، فالسطر اللي
    # فشل بيقول كده بدل ما يسيب المستخدم يفكر إن المكتبة غلط.
    if not isinstance(error, SyntaxError):
        try:
            from core import library_collisions
            shadow = library_collisions.shadow_hint(excerpt)
        except Exception:
            shadow = ''
        if shadow:
            text += '\n' + shadow
    return text


def execute(compilation, namespace):
    from core.runner.runtime import _RUNTIME
    from core.runner.cache import runtime_code as _runtime_code
    exec(_runtime_code(_RUNTIME), namespace)
    # Keep original source for traceback/debug consumers, generated code for maps.
    linecache.cache[compilation.filename] = (len(compilation.source), None,
                                            compilation.source.splitlines(True), compilation.filename)
    exec(compilation.code, namespace)


class APLLoader(importlib.abc.Loader):
    def __init__(self, path):
        self.path = path

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        source = read_source(self.path)
        compilation = Compilation(source, str(self.path))
        module.__file__ = str(self.path)
        try:
            # The runtime is already installed by the importing program; running
            # it again here would wrap builtins.print a second time.
            exec(compilation.code, module.__dict__)
        except Exception as error:
            # Preserve the failing module's source context through caller frames.
            error.add_note(diagnostic(error, compilation))
            raise


class APLFinder(importlib.abc.MetaPathFinder):
    def __init__(self, root):
        self.root = str(root)

    def find_spec(self, fullname, path=None, target=None):
        name = fullname.rsplit('.', 1)[-1]
        for entry in path if path is not None else [self.root]:
            base = Path(entry)
            package = base / name / '__init__.apl'
            file = base / (name + '.apl')
            if package.is_file():
                return importlib.util.spec_from_file_location(fullname, package, loader=APLLoader(package), submodule_search_locations=[str(package.parent)])
            if file.is_file():
                return importlib.util.spec_from_file_location(fullname, file, loader=APLLoader(file))
        return None


@contextmanager
def project_imports(root):
    finder = APLFinder(root)
    sys.meta_path.insert(0, finder)
    try:
        yield
    finally:
        sys.meta_path.remove(finder)


def execute_file(filepath, args=(), debug=False, safety_gate=False, strict=False):
    path = Path(filepath).resolve()
    source = read_source(path)
    compilation = None
    module = None
    old_argv, old_path = sys.argv[:], sys.path[:]
    try:
        compilation = Compilation(source, str(path))
        # الفحص الأمني بيمشي على البايثون اللي المترجم طلعه خلاص، مش ترجمة تانية.
        if safety_gate:
            from core import safety
            blocked = safety.gate_python(compilation.python, strict=strict)
            if blocked:
                raise SystemExit(blocked)
        sys.argv = [str(path), *args]
        sys.path.insert(0, str(path.parent))
        # Python 3.14 makes forkserver the default start method on Linux. A
        # forkserver child re-imports __main__ with runpy, and a .apl source
        # is not Python, so a program that opens a Pool dies with a
        # SyntaxError inside the child instead of running its function. fork
        # inherits the already-compiled main module instead of re-importing
        # it, which is what a .apl program needs. A caller that set a start
        # method itself keeps it: set_start_method refuses to overwrite.
        if path.suffix != '.py':
            import multiprocessing
            try:
                multiprocessing.set_start_method('fork')
            except (RuntimeError, ValueError):
                # A caller that already chose a start method keeps it: set_start_method
                # refuses to overwrite, and that refusal is the outcome we want.
                pass
        # A real module registered as __main__, not a bare dict: multiprocessing
        # pickles a function by looking it up on its module, so a program that
        # uses a process pool needs __main__ to actually hold the function.
        module = types.ModuleType('__main__')
        module.__file__ = str(path)
        module.__package__ = None
        module.__spec__ = None
        previous_main = sys.modules.get('__main__')
        sys.modules['__main__'] = module
        try:
            with project_imports(path.parent):
                execute(compilation, module.__dict__)
        finally:
            if previous_main is None:
                sys.modules.pop('__main__', None)
            else:
                sys.modules['__main__'] = previous_main
    except Exception as error:
        if debug:
            traceback.print_exc()
        from core import colors
        print(colors.لوّن(diagnostic(error, compilation, source, str(path)), 'خطأ', sys.stderr),
              file=sys.stderr)
        for note in getattr(error, '__notes__', ()):
            print(note, file=sys.stderr)
        from core import crash
        crash.record(error, state=crash.snapshot(module.__dict__) if module is not None else [])
        raise SystemExit(1) from None
    finally:
        sys.argv, sys.path = old_argv, old_path

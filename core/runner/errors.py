"""Arabic text for the errors an APL program can raise.

APL_LANG picks the language of the error body: ar (default), en, or both.
"""
import os

_AR_MESSAGES = (
    # (code, Python pattern, Arabic text). The code belongs to the message text,
    # so two patterns that produce the same text share it, and an existing code
    # never moves: a new message gets the next free number at the end.
    ('APL-E001', '^division by zero$', 'قسمة على صفر'),
    ('APL-E001', '^integer division or modulo by zero$', 'قسمة على صفر'),
    ('APL-E002', '^list index out of range$', 'الفهرس خارج حدود القائمة'),
    ('APL-E003', '^tuple index out of range$', 'الفهرس خارج حدود المجموعة'),
    ('APL-E004', '^string index out of range$', 'الفهرس خارج حدود النص'),
    ('APL-E005', "^'([^']+)' object is not subscriptable$", "'\\1' مش ممكن يتفهرس بالأقواس"),
    ('APL-E006', "^'([^']+)' object is not iterable$", "'\\1' مش ممكن نلف عليه"),
    ('APL-E007', "^'([^']+)' object is not callable$", "'\\1' مش دالة"),
    ('APL-E008', "^'([^']+)' object has no attribute '([^']+)'$", "'\\1' ماعندوش الخاصية '\\2'"),
    ('APL-E009', "^name '([^']+)' is not defined$", "الاسم '\\1' مش معرّف"),
    ('APL-E010', "^unsupported operand type\\(s\\) for (.+?): '([^']+)' and '([^']+)'$", "عملية \\1 مش مسموحة بين '\\2' و'\\3'"),
    ('APL-E011', '^can only concatenate str \\(not "(.+?)"\\) to str$', 'مش ممكن نجمع نص مع \\1'),
    ('APL-E012', "^invalid literal for int\\(\\) with base 10: '(.+)'$", "'\\1' مش رقم صحيح"),
    ('APL-E013', "^could not convert string to float: '(.+)'$", "'\\1' مش رقم"),
    ('APL-E014', '^math domain error$', 'القيمة خارج نطاق العملية الرياضية'),
    ('APL-E015', '^math range error$', 'الناتج أكبر من نطاق العملية الرياضية'),
    ('APL-E016', '^EOF when reading a line$', 'البرنامج طلب إدخال ومفيش إدخال موجود'),
    ('APL-E017', '^<urlopen error \\[Errno -2\\] Name or service not known>$', 'مفيش اتصال: اسم العنوان مش معروف'),
    ('APL-E018', '^<urlopen error (.+)>$', 'فشل الاتصال: \\1'),
    ('APL-E019', "^\\[Errno 2\\] No such file or directory: '(.+)'$", "الملف مش موجود: '\\1'"),
    ('APL-E020', "^\\[Errno 13\\] Permission denied: '(.+)'$", "مفيش صلاحية للوصول: '\\1'"),
    ('APL-E021', '^not enough values to unpack.*$', 'عدد القيم أقل من المطلوب'),
    ('APL-E022', '^too many values to unpack.*$', 'عدد القيم أكبر من المطلوب'),
    ('APL-E023', '^maximum recursion depth exceeded.*$', 'الاستدعاء المتكرر أعمق من المسموح'),
    ('APL-E024', "^object of type '(.+?)' has no len\\(\\)$", "'\\1' ماعندهاش طول"),
    ('APL-E025', '^empty separator$', 'الفاصل فاضي'),
    ('APL-E026', '^invalid syntax$', 'الصياغة مش مفهومة هنا. راجع السطر: قوس ناقص، علامة ناقصة، أو كلمة مكتوبة غلط'),
    ('APL-E027', '^invalid syntax\\. Perhaps you forgot a comma\\?$', 'الصياغة مش مفهومة. يمكن نسيت فاصلة (،) بين العناصر'),
    ('APL-E028', "^'([\\(\\[\\{])' was never closed$", "القوس '\\1' اتفتح ومااتقفلش"),
    ('APL-E029', "^unmatched '(.)'$", "القوس '\\1' زيادة ومعاهوش قوس فتح"),
    ('APL-E030', "^closing parenthesis '(.)' does not match opening parenthesis '(.)'.*$", "القوس '\\1' مش بيقفل القوس '\\2'"),
    ('APL-E031', '^unterminated string literal.*$', 'النص اتفتح بعلامة تنصيص ومااتقفلش'),
    ('APL-E032', '^unterminated triple-quoted string literal.*$', 'النص المتعدد الأسطر اتفتح ومااتقفلش'),
    ('APL-E033', "^expected ':'$", 'ناقص نقطتين (:) في آخر السطر'),
    ('APL-E034', '^expected an indented block.*$', 'ناقص مسافة بادئة (إزاحة) تحت السطر ده'),
    ('APL-E035', '^unexpected indent$', 'مسافة بادئة زيادة في السطر ده'),
    ('APL-E036', '^unindent does not match any outer indentation level$', 'المسافة البادئة مش مطابقة لأي مستوى قبلها'),
    ('APL-E037', "^cannot assign to (.+?) here\\. Maybe you meant '==' instead of '='\\?$", 'مش ممكن نسند قيمة لـ \\1 هنا. لو قصدك المقارنة استخدم =='),
    ('APL-E038', "^'=' expected after المتغير$", 'بعد كلمة المتغير لازم اسم ثم علامة ='),
    ('APL-E008', "^'(.+?)' object has no attribute '(.+?)'$", "'\\1' ماعندوش الخاصية '\\2'"),
    ('APL-E010', "^unsupported operand type\\(s\\) for (.+?): '(.+?)' and '(.+?)'$", "عملية \\1 مش مسموحة بين '\\2' و'\\3'"),
    ('APL-E039', "^can't multiply sequence by non-int of type '(.+?)'$", "مش ممكن نضرب نص أو قائمة في '\\1'"),
    ('APL-E040', '^can only concatenate (?:str|list|tuple) \\(not \\"(.+?)\\"\\) to (str|list|tuple)$', 'مش ممكن نجمع \\2 مع \\1'),
    ('APL-E041', '^(\\w+)\\(\\) takes (\\d+) positional arguments? but (\\d+) (?:was|were) given$', 'الدالة \\1 بتاخد \\2 قيمة بس، وإنت مدخل \\3'),
    ('APL-E042', '^(\\w+)\\(\\) missing (\\d+) required positional arguments?: (.+)$', 'الدالة \\1 ناقصها قيمة: \\3'),
    ('APL-E043', "^unhashable type: '(.+?)'$", "'\\1' مش ممكن يبقى مفتاح أو عنصر في مجموعة"),
    ('APL-E044', '^(list|tuple|str) indices must be integers or slices, not (.+)$', 'فهرس \\1 لازم يبقى رقم صحيح، مش \\2'),
    ('APL-E012', "^'(.+?)' object cannot be interpreted as an integer$", "'\\1' مش رقم صحيح"),
    ('APL-E045', "^'(.+?)' not supported between instances of '(.+?)' and '(.+?)'$", "مش ممكن نقارن بـ \\1 بين '\\2' و'\\3'"),
    ('APL-E046', "^local variable '(.+?)' referenced before assignment$", "المتغير '\\1' اتستخدم قبل ما ياخد قيمة"),
    ('APL-E046', "^cannot access local variable '(.+?)' where it is not associated with a value$", "المتغير '\\1' اتستخدم قبل ما ياخد قيمة"),
    ('APL-E047', "^No module named '(.+?)'$", "مفيش وحدة باسم '\\1'"),
    ('APL-E048', "^unsupported format spec '(.+?)' in '(.+?)'$",
     "مواصفة التنسيق '\\1' في '\\2' مش مدعومة. المدعوم زي >6 و03d و.2f و,.1%"),
    # بايثون بيكتب اسم الدالة `max()`/`min()` جوه الرسالة، والمستخدم كتب «أقصى»
    # و«أدنى»؛ الرسالة لازم تسمّي الكلمة اللي هو كتبها.
    # بايثون 3.14 غيّر نص الرسالة من "arg is an empty sequence" لـ
    # "iterable argument is empty"، والنمط لازم يقبل الاتنين وإلا الخطأ
    # بيرجع للنمط العام وبيقول حل مالهوش علاقة بالقائمة الفاضية.
    ('APL-E049', '^max\\(\\) (arg is an empty sequence|iterable argument is empty)$',
     '«أقصى» مالقاش حاجة ياخد منها أكبر قيمة — القائمة فاضية'),
    ('APL-E050', '^min\\(\\) (arg is an empty sequence|iterable argument is empty)$',
     '«أدنى» مالقاش حاجة ياخد منها أصغر قيمة — القائمة فاضية'),
    ('APL-E051', '^must be str or None, not (.+)$',
     'لازم نص أو لا_شيء، مش \\1'),
    ('APL-E052', '^slice step cannot be zero$',
     'خطوة التقطيع مش ممكن تبقى صفر'),
    ('APL-E053', '^list assignment index out of range$',
     'الفهرس خارج حدود القائمة — مفيش عنصر عند الفهرس ده عشان تسند له'),
    # بايثون بيحط مسار ملف الوحدة في الرسالة، والمستخدم عمره ما هيحتاجه.
    ('APL-E054', "^cannot import name '(.+?)' from '(.+?)' \\(.*\\)$",
     "مفيش اسم '\\1' في الوحدة '\\2'"),
    ('APL-E054', "^cannot import name '(.+?)' from '(.+?)'$",
     "مفيش اسم '\\1' في الوحدة '\\2'"),
    # الإسناد لعنصر في نوع ثابت: بايثون بيقول item assignment وإحنا بنقول
    # إن النوع ده مش بيتغيّر بالطريقة دي، بالكلمة اللي المستخدم عارفها.
    ('APL-E055', "^'(.+?)' object does not support item assignment$",
     "'\\1' مش ممكن نغيّر فيه بالإسناد — النوع ده ثابت، اعمل واحد جديد"),
    ('APL-E056', '^string indices must be integers.*$',
     'فهرس النص لازم يبقى رقم صحيح'),
    # التحويل بـ`صحيح`/`عشري` بـقيمة مش نص ولا رقم، و`ضم` على حاجة مش قائمة.
    # بايثون بيكتب اسم الدالة بالإنجليزي جوه الرسالة.
    ('APL-E057', "^int\\(\\) argument must be a string, a bytes-like object or a real number, not '(.+?)'$",
     '«صحيح» بياخد نص أو رقم، مش \\1'),
    ('APL-E058', "^float\\(\\) argument must be a string or a real number, not '(.+?)'$",
     '«عشري» بياخد نص أو رقم، مش \\1'),
    ('APL-E059', '^can only join an iterable$',
     '«ضم» بياخد قائمة من النصوص، مش قيمة واحدة'),
)

#: Python type names in the Arabic words a beginner knows.
# كود ثابت لكل نوع خطأ، لما الرسالة نفسها مش في الجدول فوق
_CLASS_CODES = {
    "SyntaxError": "APL-E101",
    "NameError": "APL-E102",
    "TypeError": "APL-E103",
    "ValueError": "APL-E104",
    "IndexError": "APL-E105",
    "KeyError": "APL-E106",
    "ZeroDivisionError": "APL-E107",
    "FileNotFoundError": "APL-E108",
    "ImportError": "APL-E109",
    "AttributeError": "APL-E110",
    "EOFError": "APL-E111",
    "IndentationError": "APL-E112",
    "RuntimeError": "APL-E113",
    "PermissionError": "APL-E114",
    "OSError": "APL-E115",
    "ConnectionError": "APL-E116",
    "ModuleNotFoundError": "APL-E117",
    "OverflowError": "APL-E118",
    "JSONDecodeError": "APL-E119",
    "UnicodeDecodeError": "APL-E120",
    "FileExistsError": "APL-E121",
    "IsADirectoryError": "APL-E122",
    "NotADirectoryError": "APL-E123",
}


# كود الخطأ بيشاور على نوع الخطأ اللي بيشرحه core/explain.py
_CODE_TOPICS = {
    "APL-E001": "ZeroDivisionError",
    "APL-E002": "IndexError",
    "APL-E003": "IndexError",
    "APL-E004": "IndexError",
    "APL-E005": "TypeError",
    "APL-E006": "TypeError",
    "APL-E007": "TypeError",
    "APL-E008": "AttributeError",
    "APL-E009": "NameError",
    "APL-E010": "TypeError",
    "APL-E011": "TypeError",
    "APL-E012": "ValueError",
    "APL-E013": "ValueError",
    "APL-E014": "ValueError",
    "APL-E015": "OverflowError",
    "APL-E016": "EOFError",
    "APL-E017": "ConnectionError",
    "APL-E018": "ConnectionError",
    "APL-E019": "FileNotFoundError",
    "APL-E020": "PermissionError",
    "APL-E021": "ValueError",
    "APL-E022": "ValueError",
    "APL-E023": "RecursionError",
    "APL-E024": "TypeError",
    "APL-E025": "ValueError",
    "APL-E026": "SyntaxError",
    "APL-E027": "SyntaxError",
    "APL-E028": "SyntaxError",
    "APL-E029": "SyntaxError",
    "APL-E030": "SyntaxError",
    "APL-E031": "SyntaxError",
    "APL-E032": "SyntaxError",
    "APL-E033": "SyntaxError",
    "APL-E034": "IndentationError",
    "APL-E035": "IndentationError",
    "APL-E036": "IndentationError",
    "APL-E037": "SyntaxError",
    "APL-E038": "SyntaxError",
    "APL-E039": "TypeError",
    "APL-E040": "TypeError",
    "APL-E041": "TypeError",
    "APL-E042": "TypeError",
    "APL-E043": "TypeError",
    "APL-E044": "TypeError",
    "APL-E045": "TypeError",
    "APL-E046": "UnboundLocalError",
    "APL-E047": "ModuleNotFoundError",
    "APL-E048": "ValueError",
    "APL-E049": "ValueError",
    "APL-E050": "ValueError",
    "APL-E051": "TypeError",
    "APL-E052": "ValueError",
    "APL-E053": "IndexError",
    "APL-E054": "ImportError",
    "APL-E055": "TypeError",
    "APL-E056": "TypeError",
    "APL-E057": "TypeError",
    "APL-E058": "TypeError",
    "APL-E059": "TypeError",
    "APL-E101": "SyntaxError",
    "APL-E102": "NameError",
    "APL-E103": "TypeError",
    "APL-E104": "ValueError",
    "APL-E105": "IndexError",
    "APL-E106": "KeyError",
    "APL-E107": "ZeroDivisionError",
    "APL-E108": "FileNotFoundError",
    "APL-E109": "ImportError",
    "APL-E110": "AttributeError",
    "APL-E111": "EOFError",
    "APL-E112": "IndentationError",
    "APL-E113": "RuntimeError",
    "APL-E114": "PermissionError",
    "APL-E115": "OSError",
    "APL-E116": "ConnectionError",
    "APL-E117": "ModuleNotFoundError",
    "APL-E118": "OverflowError",
    "APL-E119": "JSONDecodeError",
    "APL-E120": "UnicodeDecodeError",
    "APL-E121": "FileExistsError",
    "APL-E122": "IsADirectoryError",
    "APL-E123": "NotADirectoryError",
}


_TYPE_NAMES = {
    "int": "رقم_صحيح", "float": "رقم_عشري", "str": "نص", "list": "قائمة", "dict": "قاموس",
    "tuple": "مجموعة_ثابتة", "set": "مجموعة", "bool": "منطقي", "NoneType": "لا_شيء",
    "function": "دالة", "bytes": "بايتات",
}


def _arabic_types(text):
    import re as _re
    return _re.sub(r"(?<=['\s])(int|float|str|list|dict|tuple|set|bool|NoneType|function|bytes)(?=['\s]|$)",
                   lambda m: _TYPE_NAMES[m.group(1)], text)


UNKNOWN_CODE = "APL-E000"


def code_for(error):
    """الكود الثابت لرسالة الخطأ، عشان تقدر تفلتر بيه وتدوّر عليه."""
    return message_for(error)[0]


def message_for(error):
    """(الكود، النص العربي) لأول نمط بيطابق رسالة بايثون، وإلا كود مجهول والنص زي ما هو."""
    import re as _re
    text = error.args[0] if error.args and isinstance(error.args[0], str) else str(error)
    for code, pattern, replacement in _AR_MESSAGES:
        if _re.match(pattern, text):
            return code, _arabic_types(_re.sub(pattern, replacement, text))
    return _CLASS_CODES.get(type(error).__name__, UNKNOWN_CODE), text


def code_topic(code):
    """نوع الخطأ اللي الكود بيشاور عليه، أو None لو الكود مش معروف."""
    return _CODE_TOPICS.get((code or "").strip().upper())


def codes():
    """كل الأكواد الثابتة ونص الرسالة العربي بتاعها، مرتبة."""
    seen = {}
    for code, _pattern, replacement in _AR_MESSAGES:
        seen.setdefault(code, replacement)
    for name, code in _CLASS_CODES.items():
        seen.setdefault(code, name)
    return sorted(seen.items())


def _ar_message(error):
    # ترجم أشهر رسائل بايثون، وغير المعروف يفضل زي ما هو
    return message_for(error)[1]


def _get_error_ar(e: Exception) -> str:
    name = type(e).__name__
    ar_name = {
        "SyntaxError": "خطأ في الصياغة",
        "NameError": "خطأ: متغير غير معروف",
        "TypeError": "خطأ في نوع البيانات",
        "ValueError": "خطأ في القيمة",
        "IndexError": "خطأ: الفهرس خارج النطاق",
        "KeyError": "خطأ: المفتاح غير موجود",
        "ZeroDivisionError": "خطأ: القسمة على صفر",
        "FileNotFoundError": "خطأ: الملف غير موجود",
        "ImportError": "خطأ: استيراد فاشل",
        "AttributeError": "خطأ: الخاصية غير موجودة",
        "EOFError": "خطأ: لا توجد بيانات إدخال",
        "IndentationError": "خطأ: مشكلة في المسافات",
        "RuntimeError": "خطأ في التشغيل",
        "PermissionError": "خطأ: صلاحية مرفوضة",
        "OSError": "خطأ: نظام التشغيل",
        "ConnectionError": "خطأ: فشل الاتصال",
        "ModuleNotFoundError": "خطأ: الوحدة غير موجودة",
        "OverflowError": "خطأ: تجاوز السعة",
        "JSONDecodeError": "خطأ: نص JSON غير صالح",
        "UnicodeDecodeError": "خطأ: ترميز النص غير مفهوم",
        "FileExistsError": "خطأ: الملف موجود بالفعل",
        "IsADirectoryError": "خطأ: ده مجلد مش ملف",
        "NotADirectoryError": "خطأ: ده ملف مش مجلد",
    }.get(name, name)
    code, message = message_for(e)
    return f"[{code}] {ar_name}: {message}"


_LANGUAGES = ("ar", "en", "both")


def language():
    """لغة رسائل الخطأ من APL_LANG: ar (الافتراضي) أو en أو both."""
    value = (os.environ.get("APL_LANG") or "ar").strip().lower()
    return value if value in _LANGUAGES else "ar"


def pick(ar, en, lang=None):
    """نص حسب APL_LANG: عربي، إنجليزي، أو الاتنين مع بعض."""
    lang = lang or language()
    if lang == "en":
        return en
    if lang == "both":
        return ar + "\n" + en
    return ar


_ARABIC_WORD_CACHE = None


def arabic_word(python_name):
    """الكلمة العربية اللي بتتحوّل لـ`python_name`، أو '' لو مفيش.

    المستخدم بيكتب `س.علوي()`، فلو الرسالة قالت «'upper'» فهو بيدوّر على حاجة
    مش في كوده. الجدول العكسي بيتبني مرة واحدة من جداول اللغة نفسها.
    """
    global _ARABIC_WORD_CACHE
    if _ARABIC_WORD_CACHE is None:
        table = {}
        try:
            from core.runner import patterns as _patterns
            tables = (_patterns._METHOD_ALIASES, _patterns._ATTRIBUTE_ALIASES,
                      _patterns._INLINE_FUNCS, _patterns.TYPE_ALIASES,
                      _patterns._CONSTANTS)
            for source in tables:
                for arabic, english in source.items():
                    if isinstance(english, str) and english:
                        table.setdefault(english, arabic)
        except Exception:  # noqa: BLE001 - الرسالة نفسها مش سبب لسقوط الخطأ
            table = {}
        _ARABIC_WORD_CACHE = table
    return _ARABIC_WORD_CACHE.get(python_name or '', '')


def did_you_mean(word, note_ar="", note_en="", lang=None):
    """سطر «هل تقصد» حسب APL_LANG، ومعاه ملاحظة اختيارية بلغة كل سطر."""
    return pick(f"هل تقصد: {word}؟" + note_ar, f"Did you mean: {word}?" + note_en, lang)


def english_message(error):
    """رسالة الخطأ كما كتبها بايثون، بنوعها، ومعه الكود الثابت."""
    text = error.args[0] if error.args and isinstance(error.args[0], str) else str(error)
    name = type(error).__name__
    body = f"{name}: {text}" if text else name
    return f"[{code_for(error)}] {body}"


def describe(error, lang=None):
    """رسالة الخطأ حسب APL_LANG: عربي، إنجليزي، أو الاتنين مع بعض."""
    lang = lang or language()
    if lang == "en":
        return english_message(error)
    if lang == "both":
        return _get_error_ar(error) + "\n" + english_message(error)
    return _get_error_ar(error)


def fix_hint(error, lang=None):
    """سطر الحل المقترح للخطأ، أو '' لو الخطأ مش من الأخطاء الشائعة."""
    from core.explain import hint_for
    return hint_for(error, lang or language())

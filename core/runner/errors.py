"""Arabic text for the errors an APL program can raise.

APL_LANG picks the language of the error body: ar (default), en, or both.
"""
import os

_AR_MESSAGES = (
    (r"^division by zero$", "قسمة على صفر"),
    (r"^integer division or modulo by zero$", "قسمة على صفر"),
    (r"^list index out of range$", "الفهرس خارج حدود القائمة"),
    (r"^tuple index out of range$", "الفهرس خارج حدود المجموعة"),
    (r"^string index out of range$", "الفهرس خارج حدود النص"),
    (r"^'([^']+)' object is not subscriptable$", r"'\1' مش ممكن يتفهرس بالأقواس"),
    (r"^'([^']+)' object is not iterable$", r"'\1' مش ممكن نلف عليه"),
    (r"^'([^']+)' object is not callable$", r"'\1' مش دالة"),
    (r"^'([^']+)' object has no attribute '([^']+)'$",
     r"'\1' ماعندوش الخاصية '\2'"),
    (r"^name '([^']+)' is not defined$", r"الاسم '\1' مش معرّف"),
    (r"^unsupported operand type\(s\) for (.+?): '([^']+)' and '([^']+)'$",
     r"عملية \1 مش مسموحة بين '\2' و'\3'"),
    (r'^can only concatenate str \(not "(.+?)"\) to str$',
     r"مش ممكن نجمع نص مع \1"),
    (r"^invalid literal for int\(\) with base 10: '(.+)'$", r"'\1' مش رقم صحيح"),
    (r"^could not convert string to float: '(.+)'$", r"'\1' مش رقم"),
    (r"^math domain error$", "القيمة خارج نطاق العملية الرياضية"),
    (r"^math range error$", "الناتج أكبر من نطاق العملية الرياضية"),
    (r"^EOF when reading a line$", "البرنامج طلب إدخال ومفيش إدخال موجود"),
    (r"^<urlopen error \[Errno -2\] Name or service not known>$", "مفيش اتصال: اسم العنوان مش معروف"),
    (r"^<urlopen error (.+)>$", r"فشل الاتصال: \1"),
    (r"^\[Errno 2\] No such file or directory: '(.+)'$", r"الملف مش موجود: '\1'"),
    (r"^\[Errno 13\] Permission denied: '(.+)'$", r"مفيش صلاحية للوصول: '\1'"),
    (r"^not enough values to unpack.*$", "عدد القيم أقل من المطلوب"),
    (r"^too many values to unpack.*$", "عدد القيم أكبر من المطلوب"),
    (r"^maximum recursion depth exceeded.*$", "الاستدعاء المتكرر أعمق من المسموح"),
    (r"^object of type '(.+?)' has no len\(\)$", r"'\1' ماعندهاش طول"),
    (r"^empty separator$", "الفاصل فاضي"),
    # Syntax errors: the beginner sees these first.
    (r"^invalid syntax$", "الصياغة مش مفهومة هنا. راجع السطر: قوس ناقص، علامة ناقصة، أو كلمة مكتوبة غلط"),
    (r"^invalid syntax\. Perhaps you forgot a comma\?$", "الصياغة مش مفهومة. يمكن نسيت فاصلة (،) بين العناصر"),
    (r"^'([\(\[\{])' was never closed$", r"القوس '\1' اتفتح ومااتقفلش"),
    (r"^unmatched '(.)'$", r"القوس '\1' زيادة ومعاهوش قوس فتح"),
    (r"^closing parenthesis '(.)' does not match opening parenthesis '(.)'.*$", r"القوس '\1' مش بيقفل القوس '\2'"),
    (r"^unterminated string literal.*$", "النص اتفتح بعلامة تنصيص ومااتقفلش"),
    (r"^unterminated triple-quoted string literal.*$", "النص المتعدد الأسطر اتفتح ومااتقفلش"),
    (r"^expected ':'$", "ناقص نقطتين (:) في آخر السطر"),
    (r"^expected an indented block.*$", "ناقص مسافة بادئة (إزاحة) تحت السطر ده"),
    (r"^unexpected indent$", "مسافة بادئة زيادة في السطر ده"),
    (r"^unindent does not match any outer indentation level$", "المسافة البادئة مش مطابقة لأي مستوى قبلها"),
    (r"^cannot assign to (.+?) here\. Maybe you meant '==' instead of '='\?$", r"مش ممكن نسند قيمة لـ \1 هنا. لو قصدك المقارنة استخدم =="),
    (r"^'=' expected after المتغير$", "بعد كلمة المتغير لازم اسم ثم علامة ="),
    (r"^'(.+?)' object has no attribute '(.+?)'$", r"'\1' ماعندوش الخاصية '\2'"),
    (r"^unsupported operand type\(s\) for (.+?): '(.+?)' and '(.+?)'$", r"عملية \1 مش مسموحة بين '\2' و'\3'"),
    (r"^can't multiply sequence by non-int of type '(.+?)'$", r"مش ممكن نضرب نص أو قائمة في '\1'"),
    (r"^can only concatenate (?:str|list|tuple) \(not \"(.+?)\"\) to (str|list|tuple)$", r"مش ممكن نجمع \2 مع \1"),
    (r"^(\w+)\(\) takes (\d+) positional arguments? but (\d+) (?:was|were) given$", r"الدالة \1 بتاخد \2 قيمة بس، وإنت مدخل \3"),
    (r"^(\w+)\(\) missing (\d+) required positional arguments?: (.+)$", r"الدالة \1 ناقصها قيمة: \3"),
    (r"^unhashable type: '(.+?)'$", r"'\1' مش ممكن يبقى مفتاح أو عنصر في مجموعة"),
    (r"^(list|tuple|str) indices must be integers or slices, not (.+)$", r"فهرس \1 لازم يبقى رقم صحيح، مش \2"),
    (r"^'(.+?)' object cannot be interpreted as an integer$", r"'\1' مش رقم صحيح"),
    (r"^'(.+?)' not supported between instances of '(.+?)' and '(.+?)'$", r"مش ممكن نقارن بـ \1 بين '\2' و'\3'"),
    (r"^local variable '(.+?)' referenced before assignment$", r"المتغير '\1' اتستخدم قبل ما ياخد قيمة"),
    (r"^cannot access local variable '(.+?)' where it is not associated with a value$", r"المتغير '\1' اتستخدم قبل ما ياخد قيمة"),
    (r"^No module named '(.+?)'$", r"مفيش وحدة باسم '\1'"),
)

#: Python type names in the Arabic words a beginner knows.
_TYPE_NAMES = {
    "int": "رقم_صحيح", "float": "رقم_عشري", "str": "نص", "list": "قائمة", "dict": "قاموس",
    "tuple": "مجموعة_ثابتة", "set": "مجموعة", "bool": "منطقي", "NoneType": "لا_شيء",
    "function": "دالة", "bytes": "بايتات",
}


def _arabic_types(text):
    import re as _re
    return _re.sub(r"(?<=['\s])(int|float|str|list|dict|tuple|set|bool|NoneType|function|bytes)(?=['\s]|$)",
                   lambda m: _TYPE_NAMES[m.group(1)], text)


def _ar_message(error):
    # ترجم أشهر رسائل بايثون، وغير المعروف يفضل زي ما هو
    import re as _re
    text = error.args[0] if error.args and isinstance(error.args[0], str) else str(error)
    for pattern, replacement in _AR_MESSAGES:
        if _re.match(pattern, text):
            return _arabic_types(_re.sub(pattern, replacement, text))
    return text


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
    return f"{ar_name}: {_ar_message(e)}"


_LANGUAGES = ("ar", "en", "both")


def language():
    """لغة رسائل الخطأ من APL_LANG: ar (الافتراضي) أو en أو both."""
    value = (os.environ.get("APL_LANG") or "ar").strip().lower()
    return value if value in _LANGUAGES else "ar"


def english_message(error):
    """رسالة الخطأ كما كتبها بايثون، بنوعها."""
    text = error.args[0] if error.args and isinstance(error.args[0], str) else str(error)
    name = type(error).__name__
    return f"{name}: {text}" if text else name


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

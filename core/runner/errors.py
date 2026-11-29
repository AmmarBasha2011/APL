"""Arabic text for the errors an APL program can raise."""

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
    (r"^\[Errno 2\] No such file or directory: '(.+)'$", r"الملف مش موجود: '\1'"),
    (r"^\[Errno 13\] Permission denied: '(.+)'$", r"مفيش صلاحية للوصول: '\1'"),
    (r"^not enough values to unpack.*$", "عدد القيم أقل من المطلوب"),
    (r"^too many values to unpack.*$", "عدد القيم أكبر من المطلوب"),
    (r"^maximum recursion depth exceeded.*$", "الاستدعاء المتكرر أعمق من المسموح"),
    (r"^object of type '(.+?)' has no len\(\)$", r"'\1' ماعندهاش طول"),
    (r"^empty separator$", "الفاصل فاضي"),
)


def _ar_message(error):
    # ترجم أشهر رسائل بايثون، وغير المعروف يفضل زي ما هو
    import re as _re
    text = error.args[0] if error.args and isinstance(error.args[0], str) else str(error)
    for pattern, replacement in _AR_MESSAGES:
        if _re.match(pattern, text):
            return _re.sub(pattern, replacement, text)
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

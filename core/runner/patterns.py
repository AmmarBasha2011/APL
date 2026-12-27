"""
APL - Patterns & Constants
All regex patterns, type aliases, and transpilation mappings
"""

import re

__all__ = [
    "TYPE_ALIASES", "_TYPE_PATTERN",
    "_INLINE_FUNCS", "_INLINE_FUNC_PATTERN",
    "_METHOD_ALIASES", "_METHOD_PATTERN",
    "_ATTRIBUTE_ALIASES", "_ATTRIBUTE_PATTERN",
    "_TYPE_NAMES", "_CONSTANTS", "_CONSTANT_PATTERN",
    "_LOGICAL_PATTERNS", "_LANGUAGE_LOGIC_WORDS", "_KW_ALIASES", "_KW_ALIASES_CALL",
    "_IO_ALIASES", "_IO_PATTERN",
    "_UDF_NAMES",
]

# Names of user-defined functions (protected from library-pattern rewriting)
_UDF_NAMES: set = set()

# Type aliases - أنواع البيانات
TYPE_ALIASES = {
    "صحيح": "int", "نص": "str", "عشري": "float", "منطق": "bool",
    "قائمة": "list", "مجموعة": "tuple", "مصفوفة": "set",
    "قاموس": "dict", "بايت": "bytes",
}
_TYPE_PATTERN = re.compile(r"(?<!\w)(" + "|".join(TYPE_ALIASES.keys()) + r")\s*\(")

# Inline functions - الدوال المضمنة
_INLINE_FUNCS = {"نطاق": "range", "طول": "len", "سوبر": "super",
                   "أقصى": "max", "أدنى": "min", "مرتب": "sorted"}
# (?<!\w) مقصود: كلمة زي "اطلب" فيها "طلب" جواها، ومش عايزين alias
# يمسك جزء من كلمة أطول ويطلّع اسم داخلي مش معرّف.
_INLINE_FUNC_PATTERN = re.compile(r"(?<!\w)(" + "|".join(_INLINE_FUNCS.keys()) + r")\s*\(")

# Method aliases - أسماء الدوال البديلة
_METHOD_ALIASES = {
    "عدد": "count",
    "تقسيم": "split", "أضف": "append", "ضم": "join",
    "عكس": "reverse", "فرز": "sort", "حذف": "pop",
    "نسخ": "copy", "عد": "count", "بحث": "index",
    "أزل": "remove", "وسع": "extend", "أدخل": "insert",
    "استبدال": "replace", "علوي": "upper", "سفلي": "lower",
    "بداية": "startswith", "نهاية": "endswith", "تقليم": "strip",
    "اتحاد": "union", "تقاطع": "intersection", "فرق": "difference",
    # Strings
    "تقليم_يمين": "rstrip", "تقليم_يسار": "lstrip",
    "ابحث": "find", "ابحث_يمين": "rfind", "تنسيق": "format",
    "حروف_عنوان": "title", "كبّر_الأول": "capitalize", "بدّل_الحالة": "swapcase",
    # الباني: "سوبر().دالة_إنشاء(5)" لازم توصل __init__. الكلمة كانت بتتحوّل
    # في سطر التعريف بس، فالوراثة اللي بتنادي باني الأب كانت بتفشل برسالة
    # "super ماعندوش الخاصية دالة_إنشاء".
    "دالة_إنشاء": "__init__",
    "تقسيم_أسطر": "splitlines", "تقسيم_يمين": "rsplit", "تقسيم_ثلاثي": "partition",
    "ملء_أصفار": "zfill", "وسّط": "center",
    "محاذاة_يسار": "ljust", "محاذاة_يمين": "rjust",
    "هل_رقمي": "isdigit", "هل_حرفي": "isalpha", "هل_حرفي_رقمي": "isalnum",
    "هل_مسافة": "isspace", "هل_علوي": "isupper", "هل_سفلي": "islower",
    "ترميز_بايت": "encode", "فك_الترميز": "decode",
    "إزالة_بادئة": "removeprefix", "إزالة_لاحقة": "removesuffix",
    # Lists, dictionaries and sets
    "مسح_الكل": "clear",
    # functools caches: .cache_info() and .cache_clear()
    "معلومات_الكاش": "cache_info", "امسح_الكاش": "cache_clear",
    "المفاتيح": "keys", "القيم": "values", "العناصر": "items",
    "اجلب": "get", "حدّث_القاموس": "update", "أضف_افتراضي": "setdefault",
    "فرق_متماثل": "symmetric_difference", "جزء_من": "issubset",
    "يحوي_كل": "issuperset", "منفصلة": "isdisjoint", "تجاهل_عنصر": "discard",
}
# Attribute aliases (no call parentheses). The English names keep working.
_ATTRIBUTE_ALIASES = {
    "إصابات": "hits", "إخفاقات": "misses",
    "أقصى_حجم": "maxsize", "الحجم_الحالي": "currsize",
}
_ATTRIBUTE_PATTERN = re.compile(r"\.(" + "|".join(_ATTRIBUTE_ALIASES) + r")(?![\w\u0600-\u06FF])")
_METHOD_PATTERN = re.compile(r"\." + "(" + "|".join(_METHOD_ALIASES.keys()) + r")\s*\(")

# Type names for isinstance()
_TYPE_NAMES = {
    "صحيح": "int", "نص": "str", "عشري": "float", "منطق": "bool",
    "قائمة": "list", "مجموعة": "tuple", "مصفوفة": "set",
    "قاموس": "dict", "بايت": "bytes",
}

# Constants - الثوابت
_CONSTANTS = {
    "صواب": "True", "خطأ": "False", "لا_شيء": "None",
    "ط": "math.pi", "ه": "math.e",
    "تاو": "math.tau", "لانهائي_موجب": "math.inf",
}
_CONSTANT_PATTERN = re.compile(r"(?<!\w)(" + "|".join(_CONSTANTS.keys()) + r")(?!\w)")

# Logical patterns - العوامل المنطقية
# كلمات عربية بتبدأ بـ و ومش معناها "and" - الكلمة بتسيب زي ما هي
_WAW_WORDS = ("وإلا", "والا", "والا_لو", "وإلا_لو", "ولد", "ولّد", "ولد_من", "ولّد_من")

# الأسماء اللي البرنامج نفسه بيعرّفها (متغيرات، متغيرات حلقة، بارامترات، دوال).
# البرنامج بيحطها هنا قبل أي تحويل، عشان اسم زي «وصول» يفضل زي ما هو.
_BOUND_NAMES: set = set()


def _known_waw_word(word: str) -> bool:
    """هل الكلمة اللي بتبدأ بـ و كلمة معروفة (مش "و" + كلمة)؟"""
    if word in _WAW_WORDS or word in _BOUND_NAMES:
        return True
    try:
        from core.library_words import table
    except ImportError:  # pragma: no cover - standalone use
        return False
    return word in table()


def _attached_and(match: "re.Match") -> str:
    """و الملتصقة بكلمة = "and" إلا لو الكلمة نفسها معروفة (زي وسيط أو وقت)."""
    word = match.group(0)
    if _known_waw_word(word):
        return word
    return " and " + word[1:]


_LOGICAL_PATTERNS = [
    # Attached form: و ملتصقة بالكلمة التالية تعني "and" (مثل: حرف >= "a" وحرف <= "z")
    # بشرط إن اللي قبلها قيمة خلصت، والكلمة نفسها مش كلمة معروفة بتبدأ بـ و.
    (re.compile(r"(?<=[^\s=+\-*/%<>!&|,(\[]\s)و[\w\u0600-\u06FF]+"), _attached_and),
    # Spaced / standalone form
    (re.compile(r"(?<![\w\u0600-\u06FF])و(?![\w\u0600-\u06FF])"), "and"),
    (re.compile(r"(?<![\w\u0600-\u06FF])أو(?![\w\u0600-\u06FF])"), "or"),
    (re.compile(r"(?<![\w\u0600-\u06FF])ليس(?![\w\u0600-\u06FF])"), "not"),
    (re.compile(r"(?<![\w\u0600-\u06FF])مثل(?![\w\u0600-\u06FF])"), "as"),
    (re.compile(r"(?<![\w\u0600-\u06FF])في(?![\w\u0600-\u06FF])"), "in"),
    # فلترة داخل القوائم: [س لكل س في نطاق(9) لو س % 2 == 0]
    (re.compile(r"(?<=[\w\)\]\u0600-\u06FF])\s+لو\s+"), " if "),
    # async/await:  س = ترقب ف()  ->  s = await f()
    (re.compile(r"(?<![\w\u0600-\u06FF])ترقب(?![\w\u0600-\u06FF])"), "await"),
]

# كلمات اللغة المنطقية والشرطية نفسها. مكتبة ممنوع تاخد كلمة من دول:
# الكلمة بتاعة اللغة أهم من كلمة المكتبة، ولو الاتنين اتساووا بيطلع كود مش صالح.
_LANGUAGE_LOGIC_WORDS = ("و", "أو", "ليس", "مثل", "في", "لو", "والا", "وإلا", "ترقب")

# Keyword arguments - حجج الكلمات المفتاحية
_KW_ALIASES = {
    "ترميز": "encoding",
    "معكوس": "reverse",
    "ترتيب_مفتاح": "key",
    "بداية_الفهرس": "start",
    "نهاية_الفهرس": "end",
    "تأكد_من_ascii": "ensure_ascii",
    "مسافة_بادئة": "indent",
}

# أسماء الحجج الشائعة في نداءات المكتبات. دي بتترجم جوه نداء بس (بعد ( أو ,)،
# مش في أي مكان: عشان متغير اسمه «عرض» يفضل زي ما هو، والترجمة تحصل في f(عرض=3).
# أي كلمة هنا ممنوعة على أي مكتبة، زي أي كلمة في الجدول اللي فوق.
_KW_ALIASES_CALL = {
    "عكسي": "reverse",
    "رؤوس": "headers",
    "مهلة": "timeout",
    "جدول_تنسيق": "tablefmt",
    "ترميز_خط": "charset",
    "بيانات": "data",
    "مصدر": "source",
    "هدف": "target",
    "ملف": "file",
    "حد": "limit",
    "عمق": "depth",
    "ارتفاع": "height",
    "لون": "color",
    "بادئة": "prefix",
    "لاحقة": "suffix",
}

# I/O aliases - إدخال/إخراج
_IO_ALIASES = {
    "ادخل": "_apl_input",
    "اقرأ_سطر": "_apl_input",
    "اقرأ": "_apl_read",
    "اكتب": "_apl_write",
    "اغلق": "_apl_close",
    "طلب": "_apl_fetch",
    "فتح": "open",
}
_IO_PATTERN = re.compile(r"(?<!\w)(" + "|".join(_IO_ALIASES.keys()) + r")\s*\(")

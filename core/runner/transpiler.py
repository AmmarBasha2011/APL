"""
APL - Transpile Dispatch
"""

import re
from core.runner.patterns import _TYPE_NAMES, _CONSTANTS, _CONSTANT_PATTERN
from core.runner.inline_replacer import _inline_replace, decorator_target, replace_bare_word

# Arabic decorator names -> Python decorators
# Bare "@اسم" (no call parens) on a function is a pass-through decorator.
_APL_IDENTITY = "_apl_passthrough_decorator"

# Decorators that require a function argument, so a bare @اسم cannot use them
_NEEDS_FUNC_ARG = {"functools.wraps", "functools.total_ordering",
                   "functools.singledispatch", "functools.cached_property"}


_DECORATOR_ALIASES = {
    "يلتف": "functools.wraps",
    "تغليف_دالة": "functools.wraps",
    "كاش_دالة": "functools.cache",
    "كاش_مؤقت_دالة": "functools.lru_cache",
    "ترتيب_كامل": "functools.total_ordering",
    "توزيع_فردي": "functools.singledispatch",
    "خاصية_مخزنة_دالة": "functools.cached_property",
    "فئة_بيانات": "dataclass",
    "dataclass": "dataclass",
}


# True while transpiling the body of a `match` statement, so the
# same `حالة` spelling can act as a `case`.
_IN_MATCH = False


def _property_name(rest: str) -> str:
    """اسم الخاصية من «اسم:» أو «اسم(ذات, قيمة):» — اللي قبل القوس أو النقطتين."""
    return rest.split("(", 1)[0].rstrip(":").strip()


def _property_decorator(indent: str, line: str) -> str:
    """«@خاصية» و«@محدد ع»: سطر المزخرف بس، والدالة بتيجي في السطر اللي بعده.

    الفرق عن الشكل من غير @ إن ده مزخرف زي أي `@اسم` تاني: مابيعرّفش الدالة،
    عشان `دالة ع(ذات, قيمة):` اللي بعده يبقى هو التعريف.
    """
    if _kw(line, "خاصية"):
        return f"{indent}@property"
    keyword = "محدد_حذف" if _kw(line, "محدد_حذف") else "محدد"
    name = _property_name(line[len(keyword):])
    if not name:
        raise SyntaxError("محدد محتاجة اسم الخاصية: اكتب «@محدد اسم» أو «محدد اسم:»")
    return f"{indent}@{name}.{'deleter' if keyword == 'محدد_حذف' else 'setter'}"



def _split_statements(line: str) -> list:
    """قسّم السطر على الفواصل المنقوطة خارج النصوص الحرفية.

    قبل الإصلاح كان `المتغير س = "a;b"` يُترجم إلى `س = "a` + سطر جديد +
    `b"` لأن التقسيم كان يتم على كل `;` بما فيها اللي جوه النص. ده كان
    يكسر أي نص فيه فاصلة منقوطة (مثل سلاسل ملفات تعريف الارتباط).
    """
    parts = []
    buf = []
    i = 0
    n = len(line)
    while i < n:
        ch = line[i]
        if ch in "\"'":
            quote = ch
            triple = line[i:i + 3] == ch * 3
            buf.append(ch)
            i += 1
            if triple:
                buf.append(line[i:i + 2])
                i += 2
                while i < n:
                    if line[i] == "\\" and i + 1 < n:
                        buf.append(line[i:i + 2])
                        i += 2
                        continue
                    buf.append(line[i])
                    if line[i:i + 3] == quote * 3:
                        buf.append(line[i + 1:i + 3])
                        i += 3
                        break
                    i += 1
            else:
                while i < n:
                    if line[i] == "\\" and i + 1 < n:
                        buf.append(line[i:i + 2])
                        i += 2
                        continue
                    buf.append(line[i])
                    if line[i] == quote:
                        i += 1
                        break
                    i += 1
            continue
        if ch == ";":
            parts.append("".join(buf))
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    parts.append("".join(buf))
    return parts


def _apl_split_comment(text: str) -> tuple:
    """Split a trailing "# ..." comment off an expression.

    Without this, `اطبع مربع(5)  # 25` became `print(مربع(5)  # 25)` — the
    comment landed INSIDE the call parentheses and Python choked.
    """
    depth = 0
    quote = None
    i = 0
    while i < len(text):
        ch = text[i]
        if quote:
            if ch == "\\" :
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in ("'", '"'):
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == "#" and depth == 0:
            return text[:i].rstrip(), text[i:]
        i += 1
    return text, ""


_KW_CONT = {"اطبع": ("_بدون",)}


def _kw(line: str, kw: str) -> bool:
    """True when `line` starts with keyword `kw` as a whole word.

    `لوغاريتم(...)` must not be read as `لو` (if), and `اطبع_معلومات(...)` must
    not be read as `اطبع` (print): a keyword is only a keyword when it is not
    glued to more letters/underscore (except explicit continuations).
    """
    if not line.startswith(kw):
        return False
    rest = line[len(kw):]
    if rest and (rest[0] == "_" or "\u0600" <= rest[0] <= "\u06FF"):
        return any(rest.startswith(c) for c in _KW_CONT.get(kw, ()))
    return True


def _signature_defaults(rest):
    """الثوابت في قيم الوسائط: `ق=لا_شيء` و`@dataclass(order=صواب)`.

    التوقيع بيتبني هنا مش في `_inline_replace`، فـ`لا_شيء` و`صواب` كانوا بيوصلوا
    بايثون بالعربي ويرفعوا E009، وهم شغالين في أي تعبير عادي.

    دي بتتنادى على قيم بس: القيمة الافتراضية لوسيط، أو وسيط ديكوريتور. متتنداش
    على توقيع كامل، لأن اسم الوسيط مش قيمة (شوف `_signature_params`).
    """
    return _CONSTANT_PATTERN.sub(lambda m: _CONSTANTS[m.group(1)], rest)


def _split_signature(rest):
    """`اسم(وسائط) ذيل` -> (الاسم، الوسائط، الذيل).

    الأقواس جوه الوسائط متوازنة (`ق=نطاق(1, 2)` وسيط واحد مش اتنين)، فالقوس
    القافل هو اللي بيرجّع العدّاد لصفر، مش أول `)` في السطر.
    """
    opened = rest.find("(")
    if opened == -1:
        return rest, None, ""
    depth = 0
    quote = None
    i = opened
    while i < len(rest):
        ch = rest[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return rest[:opened], rest[opened + 1:i], rest[i + 1:]
        i += 1
    return rest, None, ""


def _split_top_level(text, sep=","):
    """يقسم على الفواصل اللي بره الأقواس والنصوص."""
    parts = []
    buf = []
    depth = 0
    quote = None
    i = 0
    while i < len(text):
        ch = text[i]
        if quote:
            buf.append(ch)
            if ch == "\\" and i + 1 < len(text):
                buf.append(text[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
            buf.append(ch)
        elif ch in "([{":
            depth += 1
            buf.append(ch)
        elif ch in ")]}":
            depth -= 1
            buf.append(ch)
        elif ch == sep and depth == 0:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
        i += 1
    parts.append("".join(buf))
    return parts


def _default_at(param):
    """مكان `=` اللي بيبدأ القيمة الافتراضية في وسيط، أو -1.

    `==` و`!=` و`<=` و`>=` و`:=` مش بداية قيمة افتراضية.
    """
    depth = 0
    quote = None
    i = 0
    n = len(param)
    while i < n:
        ch = param[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == "=" and depth == 0:
            prev = param[i - 1] if i else ""
            nxt = param[i + 1] if i + 1 < n else ""
            if nxt == "=":
                i += 2
                continue
            if prev in "=!<>:":
                i += 1
                continue
            return i
        i += 1
    return -1


def _signature_params(rest):
    """توقيع دالة، والثوابت بتتحوّل في القيم الافتراضية بس.

    قبل كده كانت الثوابت بتتحوّل على التوقيع كله، فوسيط اسمه `ط` (أو `ه`) كان
    بيطلع `def ف(math.pi):` — `SyntaxError` في دالة سليمة، والأمثلة اللي بتسمي
    وسيط `ط` وقعت كلها. الاسم مش قيمة: `ط` في مكان الاسم اسم، و`ط` بعد `=` هي
    الثابت. نفس الحكاية للتعليق النوعي `س: نص` والرجوع `-> نص`.
    """
    head, params, tail = _split_signature(rest)
    if params is None:
        return rest
    translated = []
    for param in _split_top_level(params):
        cut = _default_at(param)
        if cut == -1:
            translated.append(param)
        else:
            translated.append(param[:cut + 1] + _signature_defaults(param[cut + 1:]))
    return f"{head}({','.join(translated)}){tail}"


def _اقسم_السبب(نص):
    """(الخطأ, السبب) لو فيه « من » على المستوى الأعلى، وإلا None.

    `ارفع ValueError("س") من TypeError("أصل")` -> raise ... from ...
    القسمة بتتجاهل اللي جوه الأقواس والنصوص، عشان `ValueError("من هنا")`
    ميتقسمش غلط.
    """
    عمق = 0
    علامة = ''
    i = 0
    while i < len(نص):
        حرف = نص[i]
        if علامة:
            if حرف == '\\':
                i += 2
                continue
            if حرف == علامة:
                علامة = ''
        elif حرف in ('"', "'"):
            علامة = حرف
        elif حرف in '([{':
            عمق += 1
        elif حرف in ')]}':
            عمق = max(0, عمق - 1)
        elif عمق == 0 and نص.startswith(' من ', i):
            خطأ = نص[:i].strip()
            سبب = نص[i + 4:].strip()
            if خطأ and سبب:
                return خطأ, سبب
            return None
        i += 1
    return None


def transpile_line(line: str) -> str:
    """Translate a single line of APL code to Python"""
    global _IN_MATCH
    # «،» و«؛» زي الفاصلة والفاصلة المنقوطة: اللي بيكتب عربي بيكتبهم من غير تفكير.
    # الاستبدال حرف بحرف، فعمود الخطأ بيفضل صح. اللي جوه النصوص بيتساب زي ما هو.
    from core.arabic import ascii_separators
    line = ascii_separators(line)
    indent = line[: len(line) - len(line.lstrip())]
    stripped = line.strip()

    if not stripped or stripped.startswith("#"):
        return line

    # Handle context managers FIRST (before any library patterns)
    if stripped.startswith(("مع ", "with ", "ضمنياً ", "ضمني ")):
        match = re.match(r'(?:مع|with|ضمنياً|ضمني)\s+(.+?)\s+(?:مثل|as|كـ|يساوي)\s+(\w+)\s*:', stripped)
        if match:
            expr = _inline_replace(match.group(1).strip())
            var = _inline_replace(match.group(2).strip())
            return f"{indent}with {expr} as {var}:"
    
    # Handle generators (yield/yield from)
    if stripped.startswith(("ولد ", "ولّد ", "yield ")):
        rest = stripped.split(" ", 1)[1] if " " in stripped else "None"
        return f"{indent}yield {_inline_replace(rest)}"
    if stripped.startswith(("ولد_من ", "yield_from ", "ولّد_من ")):
        rest = stripped.split(" ", 1)[1] if " " in stripped else ""
        return f"{indent}yield from {_inline_replace(rest)}"
    
    # Handle semicolons - split multiple statements on one line
    if ";" in stripped and not stripped.startswith(("اطبع", "#", "'''", '"""')):
        parts = _split_statements(stripped)
        if len(parts) > 1:
            results = []
            for part in parts:
                if part.strip():
                    # Recursively transpile each part (with the original indent, so
                    # "المتغير س = 5; اطبع س" inside a block stays aligned)
                    results.append(transpile_line(indent + part.strip()))
            return "\n".join(results)

    # Remove trailing semicolon if present
    if stripped.endswith(";"):
        stripped = stripped[:-1].strip()

    if stripped.startswith("اطبع_بدون"):
        rest, _cmt = _apl_split_comment(stripped[len('اطبع_بدون'):].strip())
        args = _inline_replace(rest)
        if args.startswith("(") and args.endswith(")"):
            args = args[1:-1]
        return f"{indent}print({args}, end='')"

    if _kw(stripped, "اطبع"):
        rest, _cmt = _apl_split_comment(stripped[4:].strip())
        rest = _inline_replace(rest)
        if rest.startswith("(") and rest.endswith(")"):
            rest = rest[1:-1]
        return f"{indent}print({rest})"

    if _kw(stripped, "الا لو"):
        return f"{indent}elif {_inline_replace(stripped[6:].strip())}"
    if _kw(stripped, "الا"):
        rest = _inline_replace(stripped[3:].strip())
        return f"{indent}else{rest}"

    # Class methods: "اسم(self, ...):" -> "def اسم(self, ...):"
    m = re.match(r"^(\w+)\s*\((self|\s*self)\s*(.*)\)\s*:\s*$", stripped)
    if m and not stripped.startswith((" def", "def", "if", "for", "while", "return", "print")):
        name, params, rest = m.group(1), m.group(2), m.group(3)
        rest = re.sub(r"\bself\b", "self", rest)
        return f"{indent}def {name}({params}{rest}):"

    # Block-level conditional keywords (before generic inline substitution)
    # else-if is checked before plain else: "والا لو شرط" starts with "والا ",
    # so the else branch below would swallow it and emit a bare "else".
    # "وإلا" (with hamza) is the same keyword as "والا"; people type both.
    if stripped.startswith(("والا_لو", "والا لو", "وإلا_لو", "وإلا لو",
                            "الا_لو", "الا لو")):
        cond = stripped.split("لو", 1)[1].strip().rstrip(":").strip()
        return f"{indent}elif {_inline_replace(cond)}:"
    if stripped in ("والا", "وإلا") or stripped.startswith(
            ("والا:", "والا ", "وإلا:", "وإلا ")):
        rest = stripped[4:].strip()
        return f"{indent}else{':' if not rest or rest == ':' else rest}"

    if stripped.startswith("س إذا"):
        rest = stripped.split("شرط", 1)[1].strip() if "شرط" in stripped else stripped[4:].strip()
        return f"{indent}elif {_inline_replace(rest)}"
    if stripped.startswith("سإذا"):
        rest = stripped.split("شرط", 1)[1].strip() if "شرط" in stripped else stripped[4:].strip()
        return f"{indent}elif {_inline_replace(rest)}"
    if _kw(stripped, "إذا"):
        rest = stripped[3:].strip()
        return f"{indent}if {_inline_replace(rest)}"
    if _kw(stripped, "لو"):
        return f"{indent}if {_inline_replace(stripped[2:].strip())}"
    if _kw(stripped, "طالما"):
        return f"{indent}while {_inline_replace(stripped[6:].strip())}"

    if _kw(stripped, "لكل"):
        rest = stripped[4:].strip()
        if "في" in rest:
            parts = rest.split("في", 1)
            return f"{indent}for {parts[0].strip()} in {_inline_replace(parts[1].strip().lstrip(':').strip())}"
        return f"{indent}for {rest}"

    # Python-style definitions keep their NAME verbatim (only the parameter list
    # is translated): `async def رئيسي():` must not become `async def
    # unittest.main():` just because رئيسي happens to be a library word.
    m = re.match(r"^((?:async\s+)?def\s+)([^\s(]+)(\(.*)$", stripped)
    if m:
        _head, _name, _rest = m.groups()
        return f"{indent}{_head}{_name}{_inline_replace(_rest)}"
    m = re.match(r"^(class\s+)([^\s(:]+)(\()(.*)$", stripped)
    if m:
        _head, _name, _open, _rest = m.groups()
        return f"{indent}{_head}{_name}{_open}{_inline_replace(_rest)}"

    # Decorators: @اسم  ->  @python_name
    if stripped.startswith("@"):
        name = stripped[1:].strip()
        # خاصية/محدد/محدد_حذف بيتكتبوا من غير @ كمان، و«@خاصية» لازم تبقى
        # property مش مزخرف من عند المستخدم (كانت بتطلع NameError).
        if "(" not in name and (_kw(name, "خاصية") or _kw(name, "محدد_حذف")
                                or _kw(name, "محدد")):
            return _property_decorator(indent, name)
        if "(" in name:
            head, _, tail = name.partition("(")
            mapped = _DECORATOR_ALIASES.get(head, head)
            if mapped == head:
                mapped = decorator_target(head) or head
            return f"{indent}@{mapped}({_signature_defaults(tail.rstrip(')'))})"
        _lib_dec = decorator_target(name)
        if _lib_dec:
            return f"{indent}@{_lib_dec}"
        if name in _DECORATOR_ALIASES:
            mapped = _DECORATOR_ALIASES[name]
            if mapped in _NEEDS_FUNC_ARG:
                return f"{indent}@{_APL_IDENTITY}"
            return f"{indent}@{mapped}"
        # user-defined decorator: the @اسم refers to their own function
        return f"{indent}@_APL_UDF_{name}"

    if _kw(stripped, "محدد_حذف"):
        rest = stripped[len('محدد_حذف'):].strip()
        name = _property_name(rest)
        if not name:
            raise SyntaxError("محدد_حذف محتاجة اسم الخاصية: اكتب «محدد_حذف اسم:»")
        return f"{indent}@{name}.deleter\n{indent}def {name}(ذات):"
    if _kw(stripped, "محدد"):
        rest = stripped[len('محدد'):].strip()
        # "محدد اسم:" is the setter of the property اسم، و«محدد اسم(ذات, قيمة):»
        # نفس الحاجة بالتوقيع مكتوب. التوقيع اللي بين القوسين بيتشال، لأن
        # السطر بيتحول لدالة كاملة بتوقيعها هو.
        name = _property_name(rest)
        if not name:
            raise SyntaxError("محدد محتاجة اسم الخاصية: اكتب «محدد اسم:»")
        return f"{indent}@{name}.setter\n{indent}def {name}(ذات, قيمة):"
    if _kw(stripped, "خاصية"):
        rest = stripped[len('خاصية'):].strip()
        if not rest:
            return f"{indent}@property"
        if rest.endswith(":"):
            name = rest.rstrip(":").strip()
            return f"{indent}@property\n{indent}def {name}(ذات):"
        return f"{indent}@property {rest}"

    # Async function:  دالة_غير_متزامنة اسم(...):  ->  async def اسم(...):
    # Paired with the inline keyword ترقب (await) in patterns._LOGICAL_PATTERNS.
    if _kw(stripped, "دالة_غير_متزامنة"):
        rest = stripped[len("دالة_غير_متزامنة"):].strip()
        if not rest or rest.startswith("("):
            # nameless "دالة_غير_متزامنة(...)" is not a valid definition
            return f"{indent}pass"
        # Translate type hints in function signature
        for arabic_type, english_type in _TYPE_NAMES.items():
            rest = re.sub(rf':\s*{arabic_type}(?=[^\w])', f': {english_type}', rest)
            rest = re.sub(rf'->\s*{arabic_type}(?=[^\w])', f'-> {english_type}', rest)
        return f"{indent}async def {_signature_params(rest)}"
    if ((stripped.startswith("دالة_") or stripped.startswith("_apl_udf_دالة_"))
            and "(" in stripped) or stripped.startswith("دالة ") \
            or (stripped.startswith("دالة(") and False):
        # "دالة_اسم(...)" / "_apl_udf_دالة_اسم(...)" keep the full identifier;
        # "دالة اسم(...)" strips the keyword.
        if stripped.startswith("دالة "):
            rest = stripped[4:].strip()
        elif stripped.startswith("دالة_"):
            rest = stripped
        else:
            rest = stripped
        if not rest or rest.startswith("("):
            # nameless "دالة(...)" is not a valid definition
            return f"{indent}pass"
        # constructor:  دالة_إنشاء(ذات, ...)  ->  def __init__(self, ...)
        if rest.startswith("دالة_إنشاء(") or rest.startswith("دالة إنشاء("):
            body = rest[rest.index("(") + 1:rest.rindex(")")]
            params = body.strip()
            if not params.startswith("ذات") and not params.startswith("self"):
                params = ("ذات, " + params) if params else "ذات"
            return f"{indent}def __init__({params}):"
        # Translate type hints in function signature
        for arabic_type, english_type in _TYPE_NAMES.items():
            rest = re.sub(rf':\s*{arabic_type}(?=[^\w])', f': {english_type}', rest)
            rest = re.sub(rf'->\s*{arabic_type}(?=[^\w])', f'-> {english_type}', rest)
        return f"{indent}def {_signature_params(rest)}"
    if stripped in ("فراغ", "فراغ:"):
        # "فراغ" هي كلمة pass: بلوك مفيش فيه حاجة. من غيرها كلاس فاضي أو فرع
        # مفيش فيه كود بيرمي IndentationError، والمستخدم مالوش شكل يكتبه.
        return f"{indent}pass"
    if stripped.startswith("ارجع"):
        rest = stripped[4:].strip()
        return f"{indent}return {_inline_replace(rest)}" if rest else f"{indent}return"

    if stripped.startswith("ارفع"):
        # رفع خطأ: `ارفع ValueError("رسالة")` -> raise ValueError("رسالة")
        # ومع سبب: `ارفع ValueError("رسالة") من TypeError("أصل")` -> raise ... from ...
        rest = stripped[4:].strip()
        if not rest:
            return f"{indent}raise"
        مقسوم = _اقسم_السبب(rest)
        if مقسوم:
            خطأ, سبب = مقسوم
            return f"{indent}raise {_inline_replace(خطأ)} from {_inline_replace(سبب)}"
        return f"{indent}raise {_inline_replace(rest)}"

    if stripped.startswith("توقف"):
        return f"{indent}break"
    if stripped.startswith("اكمل"):
        return f"{indent}continue"

    if stripped.startswith("حاول"):
        return f"{indent}try:{stripped[5:]}"
    if stripped.startswith("أخيراً") or stripped.startswith("أخيرا") or stripped.startswith("في_الاخير"):
        rest = stripped.split(":", 1)[1] if ":" in stripped else ""
        return f"{indent}finally:{rest}"
    for _ekw in ("إمسك", "امسك", "خطأ_في", "استثناء"):
        # `_kw` مش `startswith`: «استثناءات = [...]» بتبدأ بـ«استثناء» وهي متغير
        # عادي، والحد اللي بيفرق الكلمة عن اللي مغرّقة فيها هو `_kw`.
        if _kw(stripped, _ekw):
            rest = stripped[len(_ekw):].strip()
            # "إمسك مثل خطأ:" -> "except Exception as خطأ:"
            # Capture the Arabic name BEFORE inline replacement: خطأ is a core
            # constant (False), so _inline_replace would turn the binding name
            # into `except Exception as False` — a hard SyntaxError.
            # "امسك مثل ValueError ك خطأ:" -> نوع معيّن + الاسم اللي بيتربط.
            # قبل كده كان يا نوع من غير ربط، يا ربط لكل الأنواع، فـ
            # `except ValueError as e` مكانش ليه شكل في اللغة.
            m2 = re.match(
                r"^مثل\s+(.+?)\s+(?:ك|كـ|اسـ|as)\s+([\w\u0600-\u06FF]+)\s*:?$", rest
            )
            if m2:
                caught = m2.group(1).strip()
                name = m2.group(2)
                caught = "Exception" if caught in ("خطأ", "استثناء") else _inline_replace(caught)
                return (f"{indent}except {caught} as _apl_caught:\n"
                        f"{indent}    {name} = _apl_exception(_apl_caught)")
            m = re.match(
                r"^(?:مثل|كـ|اسـ|as)\s+([\w\u0600-\u06FF]+)\s*:?$", rest
            )
            if m:
                # Bind the caught error to a wrapper whose text is Arabic, so
                # `اطبع خطأ` reads as a sentence and not as Python's wording.
                name = m.group(1)
                return (f"{indent}except Exception as _apl_caught:\n"
                        f"{indent}    {name} = _apl_exception(_apl_caught)")
            # "استثناء ValueError:" / "خطأ_في ValueError:" / "امسك ValueError:":
            # النوع قبل النقطتين، والنقطتين علينا نضيفها. الكود القديم كان بياخد
            # اللي بعد النقطتين بس، فـ`استثناء ValueError:` كانت بتطلع `except`
            # لوحدها — بايثون غلط.
            rest = rest.rstrip(":").strip()
            m3 = re.match(r"^(.+?)\s+(?:ك|كـ|اسـ|as)\s+([\w\u0600-\u06FF]+)$", rest)
            if m3:
                caught = m3.group(1).strip()
                caught = ("Exception" if caught in ("خطأ", "استثناء")
                          else _inline_replace(caught))
                return (f"{indent}except {caught} as _apl_caught:\n"
                        f"{indent}    {m3.group(2)} = _apl_exception(_apl_caught)")
            rest = _inline_replace(rest)
            if not rest:
                return f"{indent}except:"
            return f"{indent}except {rest}:"

    if stripped.startswith("استورد"):
        return f"{indent}import {stripped[7:].strip()}"
    if stripped.startswith("من") and "استورد" in stripped:
        parts = stripped.split("استورد", 1)
        return f"{indent}from {parts[0][2:].strip()} import {parts[1].strip()}"

    if _kw(stripped, "تأكد"):
        rest = _inline_replace(stripped[len('تأكد'):].strip())
        if len(rest) >= 2 and rest.startswith("(") and rest.endswith(")"):
            rest = rest[1:-1]
        return f"{indent}assert {rest}"

    if stripped == "اخرج":
        return f"{indent}exit()"
    if stripped.startswith("اخرج") and not stripped.startswith("اخرج(") and stripped[4:5] == " ":
        rest = _inline_replace(stripped[5:].strip())
        return f"{indent}exit({rest})"

    # match/case -------------------------------------------------------
    # "قيمة <pattern>:"  -- must be followed by space/colon, never "="
    _apl_case = re.match(r"^قيمة(?:\s+(.*))?\s*:\s*$", stripped)
    if _apl_case or stripped.rstrip() == "قيمة:":
        rest = _inline_replace((_apl_case.group(1) if _apl_case else "").strip())
        if not rest:
            return f"{indent}case _:"
        # Support guard clauses: "قيمة ن لو ن > 0:" -> "case ن if ن > 0:"
        if "لو" in rest:
            parts = rest.split("لو", 1)
            pattern = parts[0].strip()
            guard = parts[1].strip().rstrip(":")
            return f"{indent}case {pattern} if {guard}:"
        return f"{indent}case {rest}:"
    if stripped.rstrip() in ("افتراضي:", "افتراضي :"):
        return f"{indent}case _:{stripped.split(':', 1)[1] if ':' in stripped else ''}"

    # "حالة <expr>:" opens a match; inside a match body the same spelling is
    # used for a case. _IN_MATCH is set by the line loop in main.transpile.
    if _IN_MATCH and re.match(r"^حالة\s+.+:\s*$", stripped):
        _pat = stripped[len("حالة"):].strip().rstrip(":").strip()
        return f"{indent}case {_inline_replace(_pat)}:"
    _apl_match = re.match(r"^حالة(?:\s+(.*?))?\s*:\s*$", stripped)
    if _apl_match:
        expr = (_apl_match.group(1) or "").strip()
        _IN_MATCH = True
        return f"{indent}match {_inline_replace(expr)}:"

    if stripped.startswith("مع") and "مثل" in stripped:
        parts = stripped[3:].strip().split("مثل", 1)
        left = _inline_replace(parts[0].strip())
        right = parts[1].strip().rstrip(":")
        return f"{indent}with {left} as {right}:"

    if stripped.startswith("المتغير"):
        rest = stripped[7:].strip()
        if "=" in rest:
            parts = rest.split("=", 1)
            name = parts[0].strip()
            value = parts[1].strip()
            # Lambda on the right: "(س) => نص"  ->  "lambda س: نص"
            _lam = re.match(r"^\(\s*([^)]*?)\s*\)\s*=>\s*(.+)$", value)
            if _lam:
                value = (
                    f"lambda {_inline_replace(_lam.group(1))}: "
                    f"{_inline_replace(_lam.group(2).strip())}"
                )
            else:
                value = _inline_replace(value)
            return f"{indent}{name} = {value}"
        raise SyntaxError("'=' expected after المتغير")

    # data classes: "صنف بيانات اسم(الحقل: نوع = افتراضي, ...):" بيطلع
    # @dataclass، فالمقارنة والطباعة بيجوا من غير كود زيادة. الحقول بتتكتب في
    # الأقواس والجسم بعدها للدوال.
    _d = re.match(r"^صنف\s+بيانات\s+([^\s:(]+)(?:\(([^)]*)\))?\s*:\s*$", stripped)
    if _d:
        fields = []
        for raw in (_d.group(2) or "").split(","):
            raw = raw.strip()
            if not raw:
                continue
            if ":" not in raw:
                raise SyntaxError(
                    f"الحقل «{raw}» محتاج نوع: صحيح، نص، عشري، أو منطق")
            name, rest = raw.split(":", 1)
            name = name.strip()
            kind, tail = rest, ""
            if "=" in rest:
                kind, default = rest.split("=", 1)
                tail = " = " + _inline_replace(default.strip())
            type_name = _TYPE_NAMES.get(kind.strip(), kind.strip())
            fields.append(f"{indent}    {name}: {type_name}{tail}")
        header = f"{indent}@_apl_dataclass\n{indent}class {_d.group(1)}:"
        return header + "\n" + ("\n".join(fields) if fields else f"{indent}    pass")

    # class definitions: "صنف اسم:" or "قاعدة اسم:" (a class database helper)
    # The base name is a bare word, so a library's call pattern never reaches it:
    # "صنف اختبار(حالة_اختبار):" must still become class اختبار(unittest.TestCase).
    _m = re.match(r"^(صنف|قاعدة)\s+([^\s:(]+)(?:\(([^)]*)\))?\s*:\s*$", stripped)
    if _m:
        _bases = [replace_bare_word(b.strip()) for b in (_m.group(3) or "").split(",") if b.strip()]
        if _bases:
            return f"{indent}class {_m.group(2)}({', '.join(_bases)}):"
        return f"{indent}class {_m.group(2)}:"
    if stripped.startswith("تمرير"):
        return f"{indent}pass"

    if stripped.startswith("خاص المتغير"):
        inner = stripped[11:].strip()
        if "=" in inner:
            parts = inner.split("=", 1)
            return f"{indent}__{parts[0].strip()} = {_inline_replace(parts[1].strip())}"
    if stripped.startswith("خاص دالة"):
        return f"{indent}def __{stripped[len('خاص دالة'):].strip()}"
    if stripped.startswith("عام المتغير"):
        inner = stripped[11:].strip()
        if "=" in inner:
            parts = inner.split("=", 1)
            return f"{indent}{parts[0].strip()} = {_inline_replace(parts[1].strip())}"
    if stripped.startswith("عام دالة"):
        return f"{indent}def {stripped[len('عام دالة'):].strip()}"

    if stripped.startswith("مولد"):
        rest = stripped[4:].strip()
        return f"{indent}yield {_inline_replace(rest)}" if rest else f"{indent}yield"
    if stripped == "حذف" or stripped.startswith("حذف ") or stripped.startswith("حذف\t"):
        return f"{indent}del {stripped[3:].strip()}"
    if stripped.startswith("أبدا"):
        return f"{indent}while True:{stripped[5:]}"

    if _kw(stripped, "عالمي"):
        # «عالمي س» كانت بتطلع سطر مش مفهوم. الكلمة معلنة في قوايم الكلمات
        # (build_grammar CONTROL)، فلازم تشتغل فعلًا أو تتشال.
        rest = stripped[len("عالمي"):].strip()
        if not rest:
            raise SyntaxError("«عالمي» محتاجة اسم متغير: عالمي س")
        return f"{indent}global {rest}"
    if _kw(stripped, "غير_محلي"):
        rest = stripped[len("غير_محلي"):].strip()
        if not rest:
            raise SyntaxError("«غير_محلي» محتاجة اسم متغير: غير_محلي س")
        return f"{indent}nonlocal {rest}"

    if stripped.startswith("نسخ ملف"):
        rest = _inline_replace(stripped[len('نسخ ملف'):].strip())
        if "إلى" in rest:
            parts = rest.split("إلى", 1)
            return f"{indent}shutil.copy({parts[0].strip()}, {parts[1].strip()})"
    if stripped.startswith("نقل ملف"):
        rest = _inline_replace(stripped[len('نقل ملف'):].strip())
        if "إلى" in rest:
            parts = rest.split("إلى", 1)
            return f"{indent}shutil.move({parts[0].strip()}, {parts[1].strip()})"
    if stripped.startswith("احذف ملف"):
        return f"{indent}os.remove({stripped[9:].strip()})"
    if stripped.startswith("انشئ مجلد"):
        return f"{indent}os.mkdir({stripped[9:].strip()})"

    return f"{indent}{_inline_replace(stripped)}"

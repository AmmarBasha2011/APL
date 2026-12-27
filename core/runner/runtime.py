"""The APL runtime prologue.

Every compiled program is prefixed with this text and it is exec'd into the
program's own namespace, which is why it is a string and why the modules it
imports are listed by hand in tools/build_program.py and tools/build_exe.py.
"""

_RUNTIME = """
import os
import sys
import builtins
import dataclasses as _apl_dataclasses
import pathlib
import enum
import operator


class _apl_LazyMod:
    # Standard-library modules a program may name without importing them. They
    # load on first use: importing all of them cost ~15 ms on every start.
    __slots__ = ('_apl_name', '_apl_mod')

    def __init__(self, name):
        object.__setattr__(self, '_apl_name', name)
        object.__setattr__(self, '_apl_mod', None)

    def _apl_load(self):
        mod = object.__getattribute__(self, '_apl_mod')
        if mod is None:
            import importlib
            mod = importlib.import_module(object.__getattribute__(self, '_apl_name'))
            object.__setattr__(self, '_apl_mod', mod)
        return mod

    def __getattr__(self, attr):
        return getattr(_apl_LazyMod._apl_load(self), attr)

    def __dir__(self):
        return dir(_apl_LazyMod._apl_load(self))

    def __repr__(self):
        return repr(_apl_LazyMod._apl_load(self))


# الثوابت المحجوزة (`ط` = pi، `ه` = e، `تاو`، `لانهائي_موجب`) بتتحوّل في
# الترجمة لـ`math.pi` وشبهها، فالموديول لازم يكون موجود في مساحة البرنامج.
math = _apl_LazyMod('math')
zoneinfo = _apl_LazyMod('zoneinfo')
decimal = _apl_LazyMod('decimal')
fractions = _apl_LazyMod('fractions')
string = _apl_LazyMod('string')
secrets = _apl_LazyMod('secrets')
getpass = _apl_LazyMod('getpass')
pprint = _apl_LazyMod('pprint')

_apl_orig_print = getattr(builtins.print, '_apl_orig', builtins.print)

def _apl_passthrough_decorator(func):
    # Bare Arabic decorator with no call parentheses: returns func unchanged.
    return func

class _apl_db:
    # Placeholder for Flask-SQLAlchemy style db.* keys; a real app assigns its own.
    Model = None
    session = None
    add = None
    delete = None
    commit = None
    rollback = None
    close = None
    flush = None
    refresh = None
    query = None
    cr = None

_apl_flask_db = _apl_db
_apl_db.session = _apl_db
_apl_db_placeholder = _apl_db

def _apl_bytes_to_text(b):
    # Render bytes as a readable string (base64 payloads are ASCII-safe)
    try:
        return b.decode("utf-8")
    except (UnicodeDecodeError, AttributeError):
        return b.decode("latin-1")


# --- batch-2 library runtime helpers -------------------------------------
def _D(x):
    import decimal as _dc
    return x if isinstance(x, _dc.Decimal) else _dc.Decimal(str(x))

def _apl_decimal_add(a, b): return _D(a) + _D(b)
def _apl_decimal_sub(a, b): return _D(a) - _D(b)
def _apl_decimal_mul(a, b): return _D(a) * _D(b)
def _apl_decimal_div(a, b, places=10):
    import decimal as _dc
    q = _dc.Decimal(1).scaleb(-places)
    return (_D(a) / _D(b)).quantize(q)
def _apl_decimal_mod(a, b): return _D(a) % _D(b)
def _apl_decimal_pow(a, b): return _D(a) ** _D(b)
def _apl_decimal_sqrt(a): return _D(a).sqrt()
def _apl_decimal_cmp(a, b): return (_D(a) > _D(b)) - (_D(a) < _D(b))
def _apl_decimal_copy(a): return +_D(a)
def _apl_decimal_quantize(a, places=2):
    import decimal as _dc
    return _D(a).quantize(_dc.Decimal(1).scaleb(-places))
def _apl_decimal_fma(a, b, c): return _D(a) * _D(b) + _D(c)

def _apl_secret_int(low, high=None):
    import secrets as _sc
    if high is None:
        return _sc.randbelow(low)
    return _sc.randbelow(high - low) + low

def _apl_fraction_value(f): return float(f)
def _apl_fraction_recip(f):
    import fractions as _fr
    return _fr.Fraction(1, 1) / f

def _apl_zone_from_key(key): return zoneinfo.ZoneInfo(key)

def _apl_operator_all(iterable): return builtins.all(iterable)
def _apl_operator_any(iterable): return builtins.any(iterable)
def _apl_operator_invert(n): return ~n
def _apl_operator_pow(a, b): return a ** b

def _apl_json_load_file(path, encoding="utf-8"):
    import json as _j
    with open(path, "r", encoding=encoding) as f:
        return _j.load(f)

def _apl_json_dump_file(obj, path, encoding="utf-8", indent=2):
    import json as _j
    with open(path, "w", encoding=encoding) as f:
        return _j.dump(obj, f, ensure_ascii=False, indent=indent)

def _apl_ap_add_argument(parser, *args, **kwargs):
    return parser.add_argument(*args, **kwargs)

def _apl_ap_add_argument_group(parser, *args, **kwargs):
    return parser.add_argument_group(*args, **kwargs)

def _apl_ap_parse_args(parser, args=None, namespace=None):
    return parser.parse_args(args, namespace)

def _apl_ap_parse_known_args(parser, args=None, namespace=None):
    return parser.parse_known_args(args, namespace)

def _apl_ap_format_help(parser):
    return parser.format_help()

def _apl_ap_print_help(parser):
    return parser.print_help()

def _apl_ap_parser_copy(parser):
    return parser

def _apl_super_init(*args, **kwargs):
    # استدعاء_الأب(صنف_الأب, ذات, ...) invokes the parent's __init__ directly.
    # A plain super() cannot be used here: the zero-argument form needs the
    # __class__ closure cell, which is only available inside a class body.
    if args and isinstance(args[0], type) and len(args) > 1 and not isinstance(args[1], type):
        صنف_الأب, rest = args[0], args[2:]
    elif len(args) > 1 and isinstance(args[1], type):
        صنف_الأب, rest = args[1], args[2:]
    else:
        صنف_الأب, rest = None, args[1:] if args else ()
    if صنف_الأب is None:
        return object.__init__(args[0]) if args else None
    return صنف_الأب.__init__(args[1] if len(args) > 1 and args[0] is صنف_الأب else args[0], *rest, **kwargs)

def _apl_path_exists(p):
    return pathlib.Path(p).exists()

def _apl_path_unlink(p):
    return pathlib.Path(p).unlink()

def _APL_SELF(method, *args, **kwargs):
    # Standalone form of a method alias: علوي("x") -> "x".upper()
    if not args:
        return method
    obj, rest = args[0], args[1:]
    if rest and isinstance(rest[0], str) and method in (str.split, str.startswith, str.endswith, str.replace):
        return getattr(obj, method)(rest[0], *rest[1:], **kwargs)
    return getattr(obj, method)(*rest, **kwargs)

def _apl_has_arabic(v):
    return any('\\u0600' <= c <= '\\u06FF' or '\\u0750' <= c <= '\\u07FF' or '\\u08A0' <= c <= '\\u08FF' or '\\uFB50' <= c <= '\\uFDFF' for c in str(v))

def _apl_marks_off():
    # APL_BIDI=0 بيشيل علامتي الاتجاه (U+202B وU+202C) من الخرج، زي ما بيوقف
    # الشكل البصري في الكونسول. مفيد لما الخرج بيتقارن نص أو بيتقرا ببرنامج.
    return (os.environ.get('APL_BIDI') or '').strip().lower() in ('0', 'off', 'false', 'لا')


def _apl_print(*args, **kwargs):
    if _apl_marks_off() or not any(_apl_has_arabic(a) for a in args):
        _apl_orig_print(*args, **kwargs)
    else:
        _apl_orig_print('\\u202B', *args, '\\u202C', **kwargs)

_apl_print._apl_orig = _apl_orig_print
builtins.print = _apl_print

def _apl_input(prompt=""):
    # اقرأ سطر واحد من المستخدم
    try:
        return builtins.input(prompt)
    except EOFError:
        return ""


def _apl_import_path(path, target=None):
    # مكان الملف المستورد: نسبي لمكان البرنامج اللي بيستورد.
    import pathlib
    candidate = pathlib.Path(path)
    if not candidate.is_absolute() and target is not None:
        base = pathlib.Path(target.get("__file__") or ".").parent
        if (base / candidate).is_file():
            candidate = base / candidate
    return candidate


def _apl_import_file(path, target=None):
    # شغّل ملف APL تاني جوه نفس النطاق
    candidate = _apl_import_path(path, target)
    if not candidate.is_file():
        raise FileNotFoundError(path)
    from core.runner.execution import Compilation
    from core.runner.source import read_source
    namespace = target if target is not None else {}
    namespace.setdefault("__name__", candidate.stem)
    namespace["__file__"] = str(candidate)
    compilation = Compilation(read_source(candidate), str(candidate))
    exec(compilation.code, namespace)
    return namespace


def _apl_import_file_as(path, alias, target=None):
    # استورد "ملف.apl" مثل اسم: الملف بيتنفّذ في نطاقه هو، والأسماء بتوصل
    # بالبادئة بس (اسم.دالة)، فمفيش اسم بيدخل مساحة البرنامج من غير ما تقصد.
    import types
    candidate = _apl_import_path(path, target)
    if not candidate.is_file():
        raise FileNotFoundError(path)
    module = types.ModuleType(candidate.stem)
    module.__file__ = str(candidate)
    _apl_import_file(str(candidate), module.__dict__)
    if target is not None:
        target[alias] = module
    return module


def _apl_ar_message(error):
    from core.runner.main import _ar_message as _translate
    return _translate(error)


class _apl_error(Exception):
    # The object bound by "امسك مثل خطأ:". It is a real exception (so re-raising
    # works) whose message is the Arabic text of the error it wraps.
    def __init__(self, error):
        self.original = error
        super().__init__(_apl_ar_message(error))
        # السبب (raise ... from ...) لازم يبان من الغلاف. `__cause__` خاصية
        # حقيقية على الاستثناء، فـ__getattr__ مش بيتنادى عليها، وكانت بترجع None.
        self.__cause__ = getattr(error, '__cause__', None)

    def __getattr__(self, name):
        return getattr(self.__dict__.get("original"), name)


def _apl_exception(error):
    return _apl_error(error)


def _apl_error_text(error):
    # رسالة(خطأ) - النص العربي للخطأ الممسوك
    return _apl_ar_message(error)


_ERROR_AR = {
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
    "StopIteration": "تم التوقف",
    "RuntimeError": "خطأ في التشغيل",
    "PermissionError": "خطأ: صلاحية مرفوضة",
    "TimeoutError": "خطأ: انتهاء الوقت",
    "ConnectionError": "خطأ: فشل الاتصال",
    "OSError": "خطأ: نظام التشغيل",
    "OverflowError": "خطأ: تجاوز السعة",
    "RecursionError": "خطأ: استدعاء متكرر عميق",
    "ModuleNotFoundError": "خطأ: الوحدة غير موجودة",
    "AssertionError": "خطأ: التأكيد فشل",
    "JSONDecodeError": "خطأ: نص JSON غير صالح",
    "UnicodeDecodeError": "خطأ: ترميز النص غير مفهوم",
    "FileExistsError": "خطأ: الملف موجود بالفعل",
    "IsADirectoryError": "خطأ: ده مجلد مش ملف",
    "NotADirectoryError": "خطأ: ده ملف مش مجلد",
    "KeyboardInterrupt": "توقف بواسطة المستخدم",
}

_old_excepthook = sys.excepthook
def _apl_excepthook(typ, val, tb):
    name = _ERROR_AR.get(typ.__name__, typ.__name__)
    import traceback
    traceback.print_exception(typ, val, tb)
    sys.stderr.write(f"\\u202B{name}: {_apl_ar_message(val)}\\u202C\\n")
sys.excepthook = _apl_excepthook

_apl_dataclass = _apl_dataclasses.dataclass


def _apl_enum(name, spec, base=None):
    # تعداد("الحالة", "نشط، معطل، pending") -> a real enum class.
    # Members are numbered from 1 in the order given; the Arabic member names
    # are valid Python identifiers, so the class exposes them directly.
    import enum as _enum
    members = {}
    for i, raw in enumerate(str(spec).replace("\u060c", ",").split(","), 1):
        key = raw.strip()
        if not key:
            continue
        members[key] = i
    _base = base or _enum.Enum
    return _enum.Enum(name, members, type=_base) if _base is not _enum.Enum \
        else _enum.Enum(name, members)

def _apl_enum_value(cls, key):
    return cls[key].value

def _apl_enum_all_names(cls):
    return [m.name for m in cls]

def _apl_enum_all_values(cls):
    return [m.value for m in cls]

def _apl_enum_has_value(cls, v):
    return v in [m.value for m in cls]

def _apl_read(target, mode="r", encoding="utf-8"):
    # اقرأ(file) or اقرأ(open_handle)
    if hasattr(target, "read"):
        return target.read()
    with open(target, mode, encoding=encoding) as _f:
        return _f.read()

def _apl_write(target, s, mode="w", encoding="utf-8"):
    # اكتب(file, s) or اكتب(open_handle, s)
    if hasattr(target, "write"):
        return target.write(s)
    with open(target, mode, encoding=encoding) as _f:
        return _f.write(s)

def _apl_close(target=None):
    if target is not None and hasattr(target, "close"):
        return target.close()

def _apl_fetch(url):
    return urllib.request.urlopen(url).read().decode("utf-8")


# --- xml.etree.ElementTree helpers --------------------------------------
# Every helper imports the module lazily, so an APL program that never touches
# XML never pays for the ElementTree import.
def _apl_xml_et():
    import xml.etree.ElementTree as _ET
    return _ET

def _apl_xml_parse(source, parser=None):
    # اقرأ_إكس_إم_إل("ملف.xml") -> جذر الشجرة (ElementTree.parse)
    return _apl_xml_et().parse(source, parser=parser)

def _apl_xml_safe_parse(source, parser=None):
    # نفس القراءة لكن ترفض أي مرجع خارجي (حماية من هجمات XXE)
    return _apl_xml_et().parse(source, parser=_apl_xml_et().XMLParser())

def _apl_xml_fromstring(text, parser=None):
    return _apl_xml_et().fromstring(text, parser=parser)

def _apl_xml_fromstringlist(sequence, parser=None):
    return _apl_xml_et().fromstringlist(sequence, parser=parser)

def _apl_xml_tostring(element, encoding="unicode", **kwargs):
    # النص العربي يجب أن يبقى عربياً: encoding="unicode" افتراضياً
    return _apl_xml_et().tostring(element, encoding=encoding, **kwargs)

def _apl_xml_tostring_raw(element, encoding="utf-8", **kwargs):
    return _apl_xml_et().tostring(element, encoding=encoding, **kwargs)

def _apl_xml_tolist(element, encoding="unicode", **kwargs):
    # قائمة أجزاء النص (str افتراضياً، حتى يبقى العربي مقروءاً)
    return _apl_xml_et().tostringlist(element, encoding=encoding, **kwargs)

def _apl_xml_canonicalize(xml_data=None, **kwargs):
    return _apl_xml_et().canonicalize(xml_data, **kwargs)

def _apl_xml_save(element, path, encoding="utf-8", **kwargs):
    # احفظ_إكس_إم_إل(جذر, "ملف.xml") — يقبل Element أو ElementTree
    _t = _apl_xml_et()
    tree = element if isinstance(element, _t.ElementTree) else _t.ElementTree(element)
    tree.write(path, encoding=encoding, **kwargs)
    return path

def _apl_xml_dump(element, **kwargs):
    print(_apl_xml_tostring(element, **kwargs))
    return element

def _apl_xml_element(tag, attrib=None, **kwargs):
    return _apl_xml_et().Element(tag, attrib if attrib is not None else {}, **kwargs)

def _apl_xml_subelement(parent, tag, attrib=None, **kwargs):
    # SubElement ينشئ الابن ويضيفه للأب في خطوة واحدة (makeelement لا يضيف)
    return _apl_xml_et().SubElement(parent, tag, attrib if attrib is not None else {}, **kwargs)

def _apl_xml_tree(element=None, file=None):
    _t = _apl_xml_et()
    return _t.ElementTree(element) if element is not None else _t.ElementTree(file=file)

def _apl_xml_treebuilder(element_factory=None):
    _t = _apl_xml_et()
    return _t.TreeBuilder(element_factory=element_factory) if element_factory else _t.TreeBuilder()

def _apl_xml_pull_parser(events=None):
    _t = _apl_xml_et()
    return _t.XMLPullParser(events=events or ("end",))

def _apl_xml_children(element, tag=None):
    return list(element) if tag is None else list(element.findall(tag))

def _apl_xml_count(element, tag=None):
    return len(element) if tag is None else len(element.findall(tag))

def _apl_xml_text(element):
    return "".join(element.itertext())

def _apl_xml_path(root, element):
    # احسب_المسار(الجذر, العنصر) -> مسار مطلق بصيغة /أب/ابن
    index = {child: parent for parent in root.iter() for child in parent}

    def _segment(node):
        tag = node.tag if isinstance(node.tag, str) else str(node.tag)
        parent = index.get(node)
        siblings = [c for c in (list(parent) if parent is not None else []) if c.tag == node.tag]
        if len(siblings) <= 1:
            return tag
        return tag + "[" + str(siblings.index(node) + 1) + "]"

    parts = []
    node = element
    while node is not None:
        parts.append(_segment(node))
        node = index.get(node)
    # المسار يبدأ دائماً بالجذر: /طلاب/طالب[1]
    return "/" + "/".join(reversed(parts))

def _apl_xml_by_id(element, target):
    for node in element.iter():
        if node.get("id") == target:
            return node
    return None

def _apl_xml_copy(element):
    tmpl = element.makeelement(element.tag, dict(element.attrib))
    tmpl.text = element.text
    tmpl.tail = element.tail
    for child in element:
        tmpl.append(_apl_xml_copy(child))
    return tmpl

def _apl_xml_namespace(tag):
    if isinstance(tag, str) and tag.startswith("{"):
        end = tag.find("}")
        return tag[1:end] if end > 0 else ""
    return ""

def _apl_xml_register_namespace(prefix, uri):
    _apl_xml_et().register_namespace(prefix, uri)
    return prefix

def _apl_xml_get(element, key, default=None):
    # اقرأ_خاصية(عنصر, "الاسم") — الصيغة الحرة لعنصر.اقرأ_خاصية("الاسم")
    return element.get(key, default)

def _apl_xml_set(element, key, value):
    # عين_خاصية(عنصر, "الاسم", "قيمة") — الصيغة الحرة لعنصر.عين_خاصية(...)
    element.set(key, value)
    return element

def _apl_xml_find(element, path, namespaces=None):
    # الصيغة الحرة لعنصر.ابحث_عنصر: تجد(الجذر, "كتاب")
    return element.find(path, namespaces) if namespaces else element.find(path)

def _apl_xml_findall(element, path, namespaces=None):
    return element.findall(path, namespaces) if namespaces else element.findall(path)

def _apl_xml_findtext(element, path, default=None, namespaces=None):
    return element.findtext(path, default, namespaces)

def _apl_xml_append(parent, child):
    parent.append(child)
    return child

def _apl_xml_remove(parent, child):
    parent.remove(child)
    return parent

def _apl_xml_clear(element):
    element.clear()
    return element

def _apl_xml_set_text(element, text):
    element.text = text
    return element

def _apl_xml_set_tail(element, text):
    element.tail = text
    return element

def _apl_xml_event_start(tag, attrs):
    # باني.ابدأ("صنف", {"سعر": "2"}) — حدث بداية وسم للباني
    if hasattr(tag, "start"):
        return tag.start(tag, attrs)
    return (tag, attrs)

def _apl_xml_event_end(tag):
    # باني.أنهِ("صنف")
    if hasattr(tag, "end"):
        return tag.end(tag)
    return tag

def _apl_xml_indent(tree, space="  ", level=0):
    # رتّب_الشجرة(الجذر) — إخراج مُزاح بصرياً (ElementTree.indent من 3.9+)
    _t = _apl_xml_et()
    target = tree.getroot() if isinstance(tree, _t.ElementTree) else tree
    if hasattr(_t, "indent"):
        _t.indent(target, space=space, level=level)
    return tree

def _apl_xml_pretty(element, space="  "):
    # نسخة منسّقة من الشجرة (لا تعدّل الأصل) ثم إرجاع النص
    copy = _apl_xml_copy(element.getroot() if isinstance(element, _apl_xml_et().ElementTree) else element)
    _apl_xml_indent(copy, space)
    return _apl_xml_tostring(copy)

def _apl_xml_strip(element):
    # أزل_المسافات(عنصر) — حذف النصوص والذيل المكوّنة من مسافات فقط
    for node in element.iter():
        if node.text is not None and not node.text.strip():
            node.text = None
        if node.tail is not None and not node.tail.strip():
            node.tail = None
    return element

def _apl_xml_set_tag(element, tag):
    element.tag = tag
    return element

def _apl_xml_set_attrib(element, attrib):
    element.attrib.clear()
    element.attrib.update(attrib)
    return element

def _apl_xml_check(text, parser=None):
    # تحقق_من_عنصر(نص) -> صحيح/خطأ (مناسب للاستخدام مباشرة داخل لو)
    try:
        _apl_xml_et().fromstring(text, parser=parser)
        return True
    except Exception:
        return False

def _apl_xml_check_message(text, parser=None):
    # خطأ_التحقق(نص) -> رسالة الخطأ، أو نص فارغ إن كانت الصياغة صحيحة
    try:
        _apl_xml_et().fromstring(text, parser=parser)
        return ""
    except Exception as exc:
        return str(exc)

# --- archive / compression helpers (zipfile, tarfile, gzip, bz2, lzma) ------
# --- archive / compression helpers (zipfile, tarfile, gzip, bz2, lzma) ------
# Same rule as the XML helpers: each one imports its module inside its body so
# a program that never touches an archive pays nothing at startup.
def _apl_archive_bytes(data):
    if isinstance(data, str):
        return data.encode("utf-8")
    return data

def _apl_archive_text(data):
    if isinstance(data, (bytes, bytearray)):
        return bytes(data).decode("utf-8", "replace")
    return data

def _apl_archive_as_list(items):
    if items is None:
        return []
    if isinstance(items, (str, bytes)):
        return [items]
    return list(items)

def _apl_archive_safe_name(name):
    # رفض أي عضو يحاول الخروج عن مجلد الاستخراج (zip-slip)
    norm = str(name).replace("\\\\", "/")
    if norm.startswith("/") or (len(norm) > 1 and norm[1] == ":"):
        raise ValueError("عضو غير آمن (مسار مطلق): " + str(name))
    if ".." in norm.split("/"):
        raise ValueError("عضو غير آمن (خروج عن المجلد): " + str(name))
    return name

def _apl_file_size(path):
    import os
    return os.path.getsize(path)

def _apl_size_human(size, decimals=1):
    units = ["بايت", "ك.ب", "م.ب", "ج.ب", "ت.ب"]
    value = float(size)
    index = 0
    while value >= 1024 and index < len(units) - 1:
        value /= 1024.0
        index += 1
    if index == 0:
        return "%d بايت" % int(value)
    return ("%." + str(int(decimals)) + "f %s") % (value, units[index])

def _apl_compression_ratio(original, compressed):
    original = float(original)
    if original <= 0:
        return 0.0
    return round(float(compressed) / original * 100.0, 2)

# ---------- ZIP ----------
def _apl_zip_open(path, mode="r", compression=None, compresslevel=None):
    import zipfile
    kwargs = {}
    if mode[:1] in ("w", "x"):
        kwargs["compression"] = zipfile.ZIP_DEFLATED if compression is None else compression
    elif compression is not None:
        kwargs["compression"] = compression
    if compresslevel is not None:
        kwargs["compresslevel"] = compresslevel
    return zipfile.ZipFile(path, mode, **kwargs)

def _apl_zip_read_open(path, **kwargs):
    return _apl_zip_open(path, "r", **kwargs)

def _apl_zip_is(path):
    import zipfile
    return zipfile.is_zipfile(path)

def _apl_zip_names(path):
    import zipfile
    with zipfile.ZipFile(path) as archive:
        return archive.namelist()

def _apl_zip_count(path):
    return len(_apl_zip_names(path))

def _apl_zip_contains(path, member):
    return member in _apl_zip_names(path)

def _apl_zip_info(path, member):
    import zipfile
    with zipfile.ZipFile(path) as archive:
        return archive.getinfo(member)

def _apl_zip_read_bytes(path, member, pwd=None):
    import zipfile
    with zipfile.ZipFile(path) as archive:
        if pwd is not None:
            archive.setpassword(_apl_archive_bytes(pwd))
        return archive.read(member)

def _apl_zip_read(path, member, pwd=None):
    return _apl_archive_text(_apl_zip_read_bytes(path, member, pwd))

def _apl_zip_uncompressed(path):
    with_open = _apl_zip_open(path, "r")
    with with_open as archive:
        return sum(info.file_size for info in archive.infolist())

def _apl_zip_stats(path):
    with _apl_zip_open(path, "r") as archive:
        infos = archive.infolist()
        raw = sum(info.file_size for info in infos)
        packed = sum(info.compress_size for info in infos)
    return {
        "عدد_الأعضاء": len(infos),
        "الحجم_الأصلي": raw,
        "الحجم_المضغوط": packed,
        "نسبة_الضغط": _apl_compression_ratio(raw, packed),
        "الحجم_المقروء": _apl_size_human(packed),
    }

def _apl_zip_summary(path):
    with _apl_zip_open(path, "r") as archive:
        infos = archive.infolist()
        lines = []
        raw = 0
        packed = 0
        for info in infos:
            raw += info.file_size
            packed += info.compress_size
            lines.append(
                "%s  |  %s ← %s" % (
                    info.filename,
                    _apl_size_human(info.compress_size),
                    _apl_size_human(info.file_size),
                )
            )
        lines.append(
            "الإجمالي: %d عضواً | %s مضغوط من %s (%.2f%%)" % (
                len(infos), _apl_size_human(packed), _apl_size_human(raw),
                _apl_compression_ratio(raw, packed),
            )
        )
        return lines

def _apl_zip_print(path):
    lines = _apl_zip_summary(path)
    for line in lines:
        print(line)
    return lines

def _apl_zip_create(path, items=None, compresslevel=None):
    import os
    import zipfile
    entries = _apl_archive_as_list(items)
    kwargs = {"compression": zipfile.ZIP_DEFLATED}
    if compresslevel is not None:
        kwargs["compresslevel"] = compresslevel
    with zipfile.ZipFile(path, "w", **kwargs) as archive:
        for entry in entries:
            if os.path.isdir(entry):
                base = os.path.dirname(os.path.abspath(entry))
                for root, dirs, files in os.walk(entry):
                    dirs.sort()
                    for name in sorted(files):
                        full = os.path.join(root, name)
                        archive.write(full, os.path.relpath(full, base))
            elif os.path.exists(entry):
                archive.write(entry, os.path.basename(entry))
            else:
                raise FileNotFoundError("العنصر غير موجود: " + str(entry))
    return path

def _apl_zip_add(path, items, compresslevel=None):
    import os
    import zipfile
    entries = _apl_archive_as_list(items)
    kwargs = {}
    if compresslevel is not None:
        kwargs["compresslevel"] = compresslevel
    with zipfile.ZipFile(path, "a", **kwargs) as archive:
        for entry in entries:
            if os.path.isdir(entry):
                base = os.path.dirname(os.path.abspath(entry))
                for root, dirs, files in os.walk(entry):
                    dirs.sort()
                    for name in sorted(files):
                        full = os.path.join(root, name)
                        archive.write(full, os.path.relpath(full, base))
            elif os.path.exists(entry):
                archive.write(entry, os.path.basename(entry))
            else:
                raise FileNotFoundError("العنصر غير موجود: " + str(entry))
    return path

def _apl_zip_remove(path, members):
    import os
    import zipfile
    names = set(_apl_archive_as_list(members))
    temp = str(path) + ".tmp"
    with zipfile.ZipFile(path) as source:
        with zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_DEFLATED) as target:
            for info in source.infolist():
                if info.filename in names:
                    continue
                target.writestr(info, source.read(info.filename))
    os.replace(temp, path)
    return sorted(names)

def _apl_zip_extract(path, dest=".", members=None, pwd=None):
    import os
    import zipfile
    names = members if members is not None else None
    if isinstance(names, (str, bytes)):
        names = [names]
    with zipfile.ZipFile(path) as archive:
        targets = list(names) if names is not None else archive.namelist()
        for name in targets:
            _apl_archive_safe_name(name)
        if pwd is not None:
            archive.setpassword(_apl_archive_bytes(pwd))
        os.makedirs(dest, exist_ok=True)
        archive.extractall(dest, members=names)
        return targets

# ---------- TAR ----------
def _apl_tar_open(path, mode="r:*"):
    import tarfile
    return tarfile.open(path, mode)

def _apl_tar_is(path):
    import tarfile
    return tarfile.is_tarfile(path)

def _apl_tar_names(path):
    import tarfile
    with tarfile.open(path, "r:*") as archive:
        return archive.getnames()

def _apl_tar_members(path):
    import tarfile
    with tarfile.open(path, "r:*") as archive:
        return archive.getmembers()

def _apl_tar_info(path, member):
    import tarfile
    with tarfile.open(path, "r:*") as archive:
        return archive.getmember(member)

def _apl_tar_read(path, member):
    import tarfile
    with tarfile.open(path, "r:*") as archive:
        handle = archive.extractfile(member)
        if handle is None:
            raise ValueError("العضو ليس ملفاً عادياً: " + str(member))
        return _apl_archive_text(handle.read())

def _apl_tar_create(path, items=None, mode="w:gz"):
    import os
    import tarfile
    entries = _apl_archive_as_list(items)
    with tarfile.open(path, mode) as archive:
        for entry in entries:
            if os.path.exists(entry):
                archive.add(entry, arcname=os.path.basename(entry))
            else:
                raise FileNotFoundError("العنصر غير موجود: " + str(entry))
    return path

def _apl_tar_add(path, items, mode="a"):
    import os
    import tarfile
    entries = _apl_archive_as_list(items)
    with tarfile.open(path, mode) as archive:
        for entry in entries:
            if os.path.exists(entry):
                archive.add(entry, arcname=os.path.basename(entry))
            else:
                raise FileNotFoundError("العنصر غير موجود: " + str(entry))
    return path

def _apl_tar_extract(path, dest=".", members=None):
    import os
    import tarfile
    names = members
    if isinstance(names, (str, bytes)):
        names = [names]
    with tarfile.open(path, "r:*") as archive:
        targets = list(names) if names is not None else archive.getnames()
        for name in targets:
            _apl_archive_safe_name(name)
        os.makedirs(dest, exist_ok=True)
        kwargs = {}
        try:
            import inspect
            if "filter" in inspect.signature(archive.extractall).parameters:
                kwargs["filter"] = "data"
        except Exception:
            kwargs = {}
        archive.extractall(dest, members=names, **kwargs)
        return targets

# ---------- gzip / bz2 / lzma ----------
def _apl_gzip_compress(data, compresslevel=9):
    import gzip
    return gzip.compress(_apl_archive_bytes(data), compresslevel=int(compresslevel))

def _apl_gzip_decompress(data):
    import gzip
    return _apl_archive_text(gzip.decompress(_apl_archive_bytes(data)))

def _apl_bz2_compress(data, compresslevel=9):
    import bz2
    return bz2.compress(_apl_archive_bytes(data), compresslevel=int(compresslevel))

def _apl_bz2_decompress(data):
    import bz2
    return _apl_archive_text(bz2.decompress(_apl_archive_bytes(data)))

def _apl_lzma_compress(data, compresslevel=None):
    import lzma
    preset = 6 if compresslevel is None else int(compresslevel)
    return lzma.compress(_apl_archive_bytes(data), preset=preset)

def _apl_lzma_decompress(data):
    import lzma
    return _apl_archive_text(lzma.decompress(_apl_archive_bytes(data)))

def _apl_gz_read_file(path):
    import gzip
    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as handle:
        return handle.read()

def _apl_gz_write_file(path, text):
    import gzip
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        handle.write(_apl_archive_text(text))
    return path

def _apl_gz_file(source, dest=None):
    import gzip
    import shutil
    target = dest or (str(source) + ".gz")
    with open(source, "rb") as reader, gzip.open(target, "wb") as writer:
        shutil.copyfileobj(reader, writer)
    return target

def _apl_gz_unfile(source, dest=None):
    import gzip
    import shutil
    target = dest or (str(source)[:-3] if str(source).endswith(".gz") else str(source) + ".out")
    with gzip.open(source, "rb") as reader, open(target, "wb") as writer:
        shutil.copyfileobj(reader, writer)
    return target

def _apl_bz2_read_file(path):
    import bz2
    with bz2.open(path, "rt", encoding="utf-8", errors="replace") as handle:
        return handle.read()

def _apl_bz2_write_file(path, text):
    import bz2
    with bz2.open(path, "wt", encoding="utf-8") as handle:
        handle.write(_apl_archive_text(text))
    return path

def _apl_lzma_read_file(path):
    import lzma
    with lzma.open(path, "rt", encoding="utf-8", errors="replace") as handle:
        return handle.read()

def _apl_lzma_write_file(path, text):
    import lzma
    with lzma.open(path, "wt", encoding="utf-8") as handle:
        handle.write(_apl_archive_text(text))
    return path

def _apl_archive_detect(path):
    import os
    import zipfile
    try:
        import tarfile
        if tarfile.is_tarfile(path):
            return "TAR"
    except Exception:
        pass
    if zipfile.is_zipfile(path):
        return "ZIP"
    lower = str(path).lower()
    for suffix, kind in ((".tar.gz", "TAR"), (".tgz", "TAR"), (".tar.bz2", "TAR"),
                         (".tar.xz", "TAR"), (".tar", "TAR"), (".gz", "GZIP"),
                         (".bz2", "BZ2"), (".xz", "XZ"), (".lzma", "LZMA"),
                         (".zip", "ZIP")):
        if lower.endswith(suffix):
            return kind
    return "غير معروف"

def _apl_archive_open(path, mode="r"):
    import zipfile
    if zipfile.is_zipfile(path):
        return zipfile.ZipFile(path, mode)
    import tarfile
    tar_mode = mode if mode not in ("r", "w") else ("r:*" if mode == "r" else "w:gz")
    return tarfile.open(path, tar_mode)

# --- network helpers (socket, ssl, email, smtp, imap, ftp) -------------------
# Same contract as the archive helpers: every import happens inside the body,
# so a program that never touches the network imports nothing here.
def _apl_net_close(conn):
    # أغلق_مقبس(م) works for a socket object and for a raw file descriptor.
    import socket
    if hasattr(conn, "close"):
        return conn.close()
    return socket.close(conn)

def _apl_net_bytes(data, encoding="utf-8"):
    # أرسل_بيانات("نص") is accepted just like bytes.
    if isinstance(data, str):
        return data.encode(encoding)
    return data

def _apl_net_text(data, encoding="utf-8"):
    if isinstance(data, (bytes, bytearray)):
        return bytes(data).decode(encoding, "replace")
    return data

def _apl_net_addr(address):
    # Accepts ("host", port), "host:port" or ["host", port] and returns a tuple.
    if isinstance(address, str):
        host, _, port = address.rpartition(":")
        return (host or "127.0.0.1", int(port))
    return tuple(address)

def _apl_net_send(conn, data):
    import socket
    sock = conn if hasattr(conn, "sendall") else socket.socket(fileno=conn)
    payload = _apl_net_bytes(data)
    sock.sendall(payload)
    return len(payload)

def _apl_net_recv(conn, size=4096):
    import socket
    sock = conn if hasattr(conn, "recv") else socket.socket(fileno=conn)
    return _apl_net_text(sock.recv(size))

def _apl_net_send_text(conn, data, encoding="utf-8"):
    payload = _apl_net_bytes(data, encoding)
    conn["socket"].sendall(payload) if isinstance(conn, dict) else conn.sendall(payload)
    return len(payload)

def _apl_ssl_context(cafile=None, capath=None, cadata=None, تحقق=True):
    # سياق_آمن_افتراضي() with an Arabic switch:
    #   سياق_آمن_افتراضي(تحقق = خطأ)  -> no certificate check (local testing)
    # The parameter name is Arabic on purpose: the call site already reads
    # `تحقق = خطأ`, so no keyword mapping is needed.
    import ssl
    context = ssl.create_default_context(cafile=cafile, capath=capath, cadata=cadata)
    if not تحقق:
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
    return context

def _apl_email_attach(message, data, filename=None, subtype=None, cid=None):
    # أضف_مرفقاً(بايتات, اسم_الملف = "...") without guessing the MIME type.
    import mimetypes
    import os
    if isinstance(data, str) and os.path.isfile(data):
        filename = filename or os.path.basename(data)
        with open(data, "rb") as handle:
            data = handle.read()
    guess_name = filename or "attachment.bin"
    mime, _ = mimetypes.guess_type(guess_name)
    maintype, _, sub = (mime or "application/octet-stream").partition("/")
    message.add_attachment(data, maintype=maintype, subtype=subtype or sub, filename=filename, cid=cid)
    return message

def _apl_email_body_list(message):
    # أجزاء_الرسالة(ر) -> قائمة الأجزاء المفكوكة، مفيدة لكل جزء في ...
    return list(message.walk())

def _apl_http_status(response):
    return int(response.status)

def _apl_http_text(response, encoding="utf-8"):
    return response.read().decode(encoding, "replace")

def _apl_http_json(response):
    import json
    return json.loads(_apl_http_text(response))

def عدد_الأنوية():
    # عدد أنوية المعالج، عشان تعرف تقسّم على كام.
    import os
    return os.cpu_count() or 1

def متوازي(دالة, عناصر, خيوط=None):
    # نفّذ دالة على كل عنصر على خيوط متوازية، ورجّع النتايج بنفس الترتيب.
    # خيوط مش عمليات: مفيش pickling وبتشتغل على كل الأنظمة، لكن بايثون بتقفل
    # الـGIL على الحساب الخالص، فالمكسب الحقيقي في اللي مستني (شبكة، ملفات،
    # مهلة). للحساب الخالص استخدم multiprocessing مع دالة معرّفة في الملف نفسه.
    from concurrent.futures import ThreadPoolExecutor
    عناصر = list(عناصر)
    if not عناصر:
        return []
    عدد = خيوط or min(32, (عدد_الأنوية() or 1) + 4)
    with ThreadPoolExecutor(max_workers=عدد) as pool:
        return list(pool.map(دالة, عناصر))


# --- العدد والمعدود -------------------------------------------------------
# العربية بتغيّر شكل الكلمة مع العدد: كتاب واحد، كتابين، 3 كتب، 11 كتابًا،
# 100 كتاب. جمع التكسير مالوش قاعدة تتقاس، فالجدول ده بيغطي الشائع، والباقي
# بياخد جمعًا صوتيًا لو ينفع (زجاجة -> زجاجات)، وغير كده بيرجع للمفرد. اللي
# عايز جمعًا مختلف بيبعته بنفسه: عدد_ومعدود(3, "كتاب", "أسفار").
_APL_PLURALS = {
    "كتاب": "كتب", "قلم": "أقلام", "طالب": "طلاب", "طالبة": "طالبات",
    "ولد": "أولاد", "بنت": "بنات", "بيت": "بيوت", "يوم": "أيام",
    "شهر": "شهور", "سنة": "سنين", "ساعة": "ساعات", "دقيقة": "دقايق",
    "كلمة": "كلمات", "جملة": "جمل", "صفحة": "صفحات", "درس": "دروس",
    "سؤال": "أسئلة", "جواب": "أجوبة", "مشكلة": "مشاكل", "حل": "حلول",
    "ملف": "ملفات", "مجلد": "مجلدات", "برنامج": "برامج", "مكتبة": "مكتبات",
    "صورة": "صور", "رسالة": "رسايل", "خبر": "أخبار", "رأي": "آراء",
    "شخص": "أشخاص", "راجل": "رجالة", "ست": "ستات", "عيل": "عيال",
    "مدينة": "مدن", "بلد": "بلاد", "شارع": "شوارع", "باب": "أبواب",
    "كوباية": "كوبايات", "طبق": "أطباق", "عربية": "عربيات", "حاجة": "حاجات",
    "مثال": "أمثلة", "اختبار": "اختبارات", "خطأ": "أخطاء", "نتيجة": "نتايج",
}


def _apl_plural(مفرد, جمع=None):
    # الجمع: اللي المستخدم بعته، وإلا الجدول، وإلا جمع صوتي لو ينفع.
    if جمع:
        return جمع
    if مفرد in _APL_PLURALS:
        return _APL_PLURALS[مفرد]
    if مفرد.endswith("ة"):
        return مفرد[:-1] + "ات"
    return مفرد


def عدد_ومعدود(عدد, مفرد, جمع=None, مؤنث=False):
    # «3 كتب» / «كتاب واحد» / «كتابين» / «11 كتابًا» / «100 كتاب».
    # مؤنث=True بيخلّي الواحد «واحدة» والمثنى «تين» (مكتبة -> مكتبتين).
    try:
        رقم = int(عدد)
    except (TypeError, ValueError):
        return f"{عدد} {مفرد}"
    if رقم != عدد:
        # الكسور الشائعة بالكلام: «كتاب ونصف»، «ربع كتاب»، «3 كتب ونصف».
        # أي كسر تاني بيفضل زي ما هو، لأن «فاصلة» مش صيغة عدّ.
        نص = ('%.6f' % float(عدد)).rstrip('0').rstrip('.')
        صحيح, _, عشري = نص.partition('.')
        كسر = {'5': 'نصف', '25': 'ربع', '75': 'ثلاثة أرباع'}.get(عشري)
        if not كسر:
            return f"{عدد} {مفرد}"
        if صحيح.startswith('-'):
            # «سالب نصف كتاب»، زي «سالب خمسة» في بالحروف.
            return 'سالب ' + عدد_ومعدود(-عدد, مفرد, جمع, مؤنث)
        if صحيح in ('0', ''):
            return f"{كسر} {مفرد}"
        if صحيح == '1':
            return f"{مفرد} و{كسر}"
        return f"{عدد_ومعدود(int(صحيح), مفرد, جمع, مؤنث)} و{كسر}"
    if رقم == 0:
        return f"مفيش {مفرد}"
    if رقم < 0:
        # العدد السالب بياخد صيغة الجمع حسب مقداره، بنفس عُرف بالحروف: «سالب خمسة».
        return 'سالب ' + عدد_ومعدود(-رقم, مفرد, جمع, مؤنث)
    if رقم == 1:
        return f"{مفرد} " + ("واحدة" if مؤنث else "واحد")
    if رقم == 2:
        if جمع:
            return جمع if جمع.endswith("ين") else f"{مفرد}ين"
        if مفرد.endswith("ة"):
            return مفرد[:-1] + "تين"
        return f"{مفرد}ين"
    if 3 <= رقم <= 10:
        return f"{رقم} {_apl_plural(مفرد, جمع)}"
    if 11 <= رقم <= 99:
        # من 11 لـ99 المفرد منصوب: 11 كتابًا، و«مكتبة» بتفضل زي ما هي.
        return f"{رقم} {مفرد}" if مفرد.endswith(("ة", "ى", "ا")) else f"{رقم} {مفرد}ًا"
    return f"{رقم} {مفرد}"

# --- التواريخ الهجرية -----------------------------------------------------
# تقويم حسابي (دورة 30 سنة: الكبيسة 2 و5 و7 و10 و13 و16 و18 و21 و24 و26 و29)،
# مش رؤية هلال، فممكن يفرق يوم عن تقويم أم القرى في أول الشهر. اليوم نفسه
# مابيتغيّرش: 2024-03-11 هجريًا 1 رمضان 1445 في التقويم ده وفي أم القرى.
_شهور_هجرية = ("محرم", "صفر", "ربيع الأول", "ربيع الآخر", "جمادى الأولى",
               "جمادى الآخرة", "رجب", "شعبان", "رمضان", "شوال",
               "ذو القعدة", "ذو الحجة")
_عصر_هجري = 1948440   # اليوم اليولياني لأول محرم سنة 1هـ (19 يوليو 622م)


def _ميلادي_ليوم_يولياني(سنة, شهر, يوم):
    a = (14 - شهر) // 12
    y = سنة + 4800 - a
    m = شهر + 12 * a - 3
    return يوم + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045


def _يوم_يولياني_لميلادي(رقم):
    a = رقم + 32044
    b = (4 * a + 3) // 146097
    c = a - (146097 * b) // 4
    d = (4 * c + 3) // 1461
    e = c - (1461 * d) // 4
    m = (5 * e + 2) // 153
    يوم = e - (153 * m + 2) // 5 + 1
    شهر = m + 3 - 12 * (m // 10)
    سنة = 100 * b + d - 4800 + m // 10
    return سنة, شهر, يوم


def _هجري_ليوم_يولياني(سنة, شهر, يوم):
    return (يوم + (29 * (شهر - 1) + شهر // 2) + (سنة - 1) * 354
            + (3 + 11 * سنة) // 30 + _عصر_هجري - 1)


def _يوم_يولياني_لهجري(رقم):
    سنة = (30 * (رقم - _عصر_هجري) + 10646) // 10631
    while _هجري_ليوم_يولياني(سنة, 1, 1) > رقم:
        سنة -= 1
    while _هجري_ليوم_يولياني(سنة + 1, 1, 1) <= رقم:
        سنة += 1
    شهر = 1
    while شهر < 12 and _هجري_ليوم_يولياني(سنة, شهر + 1, 1) <= رقم:
        شهر += 1
    return سنة, شهر, رقم - _هجري_ليوم_يولياني(سنة, شهر, 1) + 1


def _طول_شهر_هجري(سنة, شهر):
    if شهر < 12:
        return _هجري_ليوم_يولياني(سنة, شهر + 1, 1) - _هجري_ليوم_يولياني(سنة, شهر, 1)
    return _هجري_ليوم_يولياني(سنة + 1, 1, 1) - _هجري_ليوم_يولياني(سنة, 12, 1)


class تاريخ_هجري:
    # «1 رمضان 1445 هـ»: سنة وشهر ويوم، بيتقارن، بيتزاد عليه أيام، وبيرجع ميلادي.
    __slots__ = ("سنة", "شهر", "يوم")

    def __init__(self, سنة, شهر, يوم):
        سنة, شهر, يوم = int(سنة), int(شهر), int(يوم)
        if سنة < 1:
            raise ValueError(f"السنة الهجرية بتبدأ من 1، مش {سنة}")
        if not 1 <= شهر <= 12:
            raise ValueError(f"الشهر الهجري من 1 لـ12، مش {شهر}")
        طول = _طول_شهر_هجري(سنة, شهر)
        if not 1 <= يوم <= طول:
            raise ValueError(f"{_شهور_هجرية[شهر - 1]} {سنة} فيه {طول} يوم، مش {يوم}")
        self.سنة, self.شهر, self.يوم = سنة, شهر, يوم

    def __str__(self):
        return f"{self.يوم} {_شهور_هجرية[self.شهر - 1]} {self.سنة} هـ"

    def __repr__(self):
        return str(self)

    def __eq__(self, تاني):
        return (isinstance(تاني, تاريخ_هجري)
                and (self.سنة, self.شهر, self.يوم) == (تاني.سنة, تاني.شهر, تاني.يوم))

    def __lt__(self, تاني):
        if not isinstance(تاني, تاريخ_هجري):
            return NotImplemented
        return (self.سنة, self.شهر, self.يوم) < (تاني.سنة, تاني.شهر, تاني.يوم)

    def __le__(self, تاني):
        return self == تاني or self < تاني

    def __hash__(self):
        return hash((self.سنة, self.شهر, self.يوم))

    def __add__(self, أيام):
        import datetime
        return هجري(self.ميلادي() + datetime.timedelta(days=int(أيام)))

    def __sub__(self, تاني):
        import datetime
        if isinstance(تاني, تاريخ_هجري):
            return (self.ميلادي() - تاني.ميلادي()).days
        return هجري(self.ميلادي() - datetime.timedelta(days=int(تاني)))

    def ميلادي(self):
        import datetime
        سنة, شهر, يوم = _يوم_يولياني_لميلادي(
            _هجري_ليوم_يولياني(self.سنة, self.شهر, self.يوم))
        return datetime.date(سنة, شهر, يوم)

    def رقمي(self):
        # «1445-09-01»: الشكل اللي ينفع يتخزن في ملف أو يترتب نصيًا.
        # ماسمّهاش نص() لأن نص() دالة اللغة اللي بتحوّل أي حاجة لنص.
        return f"{self.سنة:04d}-{self.شهر:02d}-{self.يوم:02d}"


def هجري(تاريخ=None):
    # تاريخ هجري من ميلادي: date أو datetime أو نص «سنة-شهر-يوم»، ومن غير وسيط النهارده.
    import datetime
    if isinstance(تاريخ, تاريخ_هجري):
        return تاريخ
    if تاريخ is None:
        تاريخ = datetime.date.today()
    elif isinstance(تاريخ, str):
        try:
            تاريخ = datetime.date.fromisoformat(تاريخ.strip())
        except ValueError:
            raise ValueError(
                f"مش فاهم التاريخ «{تاريخ}»؛ اكتبه سنة-شهر-يوم زي 2024-03-11") from None
    elif isinstance(تاريخ, datetime.datetime):
        تاريخ = تاريخ.date()
    elif not isinstance(تاريخ, datetime.date):
        raise TypeError(f"هجري() بتاخد تاريخ أو نص، مش {type(تاريخ).__name__}")
    سنة, شهر, يوم = _يوم_يولياني_لهجري(
        _ميلادي_ليوم_يولياني(تاريخ.year, تاريخ.month, تاريخ.day))
    return تاريخ_هجري(سنة, شهر, يوم)


def ميلادي(تاريخ):
    # datetime.date من تاريخ هجري، أو من نص هجري زي «1445-09-01».
    import datetime
    if isinstance(تاريخ, str):
        أجزاء = تاريخ.strip().split("-")
        # الترتيب سنة-شهر-يوم زي ISO؛ لو الشهر أو اليوم مش في مداهما فالشكل نفسه غلط
        # (زي «31-9-1445» اللي هو يوم-شهر-سنة) والرسالة لازم تقول الشكل الصح.
        if (len(أجزاء) != 3 or not all(جزء.isdigit() for جزء in أجزاء)
                or not 1 <= int(أجزاء[1]) <= 12 or not 1 <= int(أجزاء[2]) <= 31):
            raise ValueError(
                f"مش فاهم التاريخ الهجري «{تاريخ}»؛ اكتبه سنة-شهر-يوم زي 1445-09-01")
        تاريخ = تاريخ_هجري(*(int(جزء) for جزء in أجزاء))
    if not isinstance(تاريخ, تاريخ_هجري):
        raise TypeError(f"ميلادي() بتاخد تاريخ هجري، مش {type(تاريخ).__name__}")
    سنة, شهر, يوم = _يوم_يولياني_لميلادي(
        _هجري_ليوم_يولياني(تاريخ.سنة, تاريخ.شهر, تاريخ.يوم))
    return datetime.date(سنة, شهر, يوم)
# --- الأرقام بالحروف -------------------------------------------------------
# العربية بتكتب العدد بالحروف من الأكبر للأصغر وبـ«و» بين الأجزاء:
# 125 -> «مئة وخمسة وعشرون». والدالة العكسية بتقرا النص وترجّعه رقم.
_Apl_ONES = ['صفر', 'واحد', 'اثنان', 'ثلاثة', 'أربعة', 'خمسة', 'ستة', 'سبعة',
             'ثمانية', 'تسعة', 'عشرة', 'أحد عشر', 'اثنا عشر', 'ثلاثة عشر',
             'أربعة عشر', 'خمسة عشر', 'ستة عشر', 'سبعة عشر', 'ثمانية عشر',
             'تسعة عشر']
_Apl_TENS = {2: 'عشرون', 3: 'ثلاثون', 4: 'أربعون', 5: 'خمسون', 6: 'ستون',
             7: 'سبعون', 8: 'ثمانون', 9: 'تسعون'}
_Apl_HUNDREDS = {1: 'مئة', 2: 'مئتان', 3: 'ثلاثمئة', 4: 'أربعمئة', 5: 'خمسمئة',
                 6: 'ستمئة', 7: 'سبعمئة', 8: 'ثمانمئة', 9: 'تسعمئة'}
_Apl_SCALES = (
    (10 ** 9, 'مليار', 'ملياران', 'مليارات', 'مليارًا'),
    (10 ** 6, 'مليون', 'مليونان', 'ملايين', 'مليونًا'),
    (1000, 'ألف', 'ألفان', 'آلاف', 'ألفًا'),
)
_Apl_WORD_VALUES = {}
for _i, _w in enumerate(_Apl_ONES):
    _Apl_WORD_VALUES[_w] = _i
_Apl_WORD_VALUES.update({'واحدة': 1, 'اثنين': 2, 'اثنتان': 2, 'أربع': 4,
                         'خمس': 5, 'ست': 6, 'سبع': 7, 'ثمان': 8, 'تسع': 9})
for _t, _w in _Apl_TENS.items():
    _Apl_WORD_VALUES[_w] = _t * 10
    if _w.endswith('ون'):
        _Apl_WORD_VALUES[_w[:-2] + 'ين'] = _t * 10
for _h, _w in _Apl_HUNDREDS.items():
    _Apl_WORD_VALUES[_w] = _h * 100
_Apl_WORD_VALUES.update({'مائة': 100, 'مئتين': 200, 'ثلاثمائة': 300,
                         'أربعمائة': 400, 'خمسمائة': 500, 'ستمائة': 600,
                         'سبعمائة': 700, 'ثمانمائة': 800, 'تسعمائة': 900,
                         'ألفان': 2000, 'ألفين': 2000,
                         'مليونان': 2000000, 'مليونين': 2000000,
                         'ملياران': 2000000000, 'مليارين': 2000000000})
_Apl_SCALE_WORDS = {}
for _v, _one, _two, _few, _many in _Apl_SCALES:
    for _w in (_one, _few, _many):
        _Apl_SCALE_WORDS[_w] = _v
_Apl_SCALE_WORDS['ألفا'] = 1000
_Apl_SCALE_WORDS['مليونا'] = 10 ** 6
_Apl_SCALE_WORDS['مليارا'] = 10 ** 9
_Apl_TEEN_STARTS = {'أحد', 'احد', 'إحدى', 'اثنا', 'اثني', 'اثنتا', 'اثنتي'}
_Apl_DIGIT_MAP = {}
for _i, _d in enumerate('٠١٢٣٤٥٦٧٨٩'):
    _Apl_DIGIT_MAP[_d] = str(_i)


def _بلا_واو(كلمة):
    # بتشيل «و» العطف من أول الكلمة لو الباقي كلمة معروفة: «وخمسة» -> «خمسة»،
    # و«واحد» بتفضل زي ما هي.
    كلمة = str(كلمة).strip()
    if كلمة == 'و':
        # «و» لوحدها بين مسافتين: «مئة و خمسة».
        return ''
    معروف = (set(_Apl_WORD_VALUES) | set(_Apl_SCALE_WORDS) | _Apl_TEEN_STARTS
              | {'نصف', 'ربع', 'أرباع'})
    if كلمة in معروف:
        return كلمة
    if كلمة.startswith('و') and كلمة[1:] in معروف:
        return كلمة[1:]
    return كلمة


def _أجزاء_الثلاثة(عدد):
    # 0..999 كأجزاء كلام: 125 -> ['مئة', 'خمسة', 'عشرون'].
    أجزاء = []
    مئات, باقي = divmod(عدد, 100)
    if مئات:
        أجزاء.append(_Apl_HUNDREDS[مئات])
    if باقي:
        if باقي < 20:
            أجزاء.append(_Apl_ONES[باقي])
        else:
            عشرات, آحاد = divmod(باقي, 10)
            if آحاد:
                أجزاء.append(_Apl_ONES[آحاد])
            أجزاء.append(_Apl_TENS[عشرات])
    return أجزاء


def _كسر_عربي(جزء):
    # «5» -> «نصف»، «25» -> «ربع»، «75» -> «ثلاثة أرباع»، وأي كسر تاني
    # بيتقرا «فاصلة» + الجزء العشري بالحروف.
    معروف = {'5': 'نصف', '25': 'ربع', '75': 'ثلاثة أرباع'}
    return معروف.get(جزء, 'فاصلة ' + بالحروف(int(جزء)))


def بالحروف(عدد):
    # 125 -> «مئة وخمسة وعشرون»، و-5 -> «سالب خمسة».
    try:
        رقم = int(عدد)
    except (TypeError, ValueError):
        raise ValueError(f'مش رقم: «{عدد}»')
    if رقم != عدد:
        # الكسور: 3.5 -> «ثلاثة ونصف»، 0.25 -> «ربع»، 3.14 -> «ثلاثة فاصلة
        # أربعتاشر». الأصفار في آخر الجزء العشري بتتشال الأول.
        نص = ('%.6f' % float(عدد)).rstrip('0').rstrip('.')
        سالب = نص.startswith('-')
        نص = نص.lstrip('-')
        صحيح, _, عشري = نص.partition('.')
        if not عشري:
            return ('سالب ' if سالب else '') + بالحروف(int(صحيح))
        كسر = _كسر_عربي(عشري)
        if صحيح == '0':
            أساس = ''
        elif كسر.startswith('فاصلة'):
            أساس = بالحروف(int(صحيح)) + ' '
        else:
            أساس = بالحروف(int(صحيح)) + ' و'
        return ('سالب ' if سالب else '') + أساس + كسر
    if رقم == 0:
        return 'صفر'
    if رقم < 0:
        return 'سالب ' + بالحروف(-رقم)
    if رقم >= 10 ** 12:
        raise ValueError(f'الرقم «{عدد}» كبير أوي على الحروف')
    قطع = []
    for قيمة, مفرد, مثنى, جمع, منصوب in _Apl_SCALES:
        مجموعة, رقم = divmod(رقم, قيمة)
        if not مجموعة:
            continue
        if مجموعة == 1:
            قطع.append(مفرد)
        elif مجموعة == 2:
            قطع.append(مثنى)
        elif 3 <= مجموعة <= 10:
            قطع.append(' و'.join(_أجزاء_الثلاثة(مجموعة)) + ' ' + جمع)
        else:
            # من 11 لـ99 المفرد منصوب (أحد عشر ألفًا)، وفوق كده بيبقى مفرد
            # (مئة ألف، خمسمئة ألف).
            آخر = مجموعة % 100
            قطع.append(' و'.join(_أجزاء_الثلاثة(مجموعة)) + ' '
                       + (منصوب if 11 <= آخر <= 99 else مفرد))
    if رقم:
        قطع.append(' و'.join(_أجزاء_الثلاثة(رقم)))
    return ' و'.join(قطع)


def بالأرقام(نص):
    # بتقرا العدد المكتوب بالحروف وترجّعه رقم: «مئة وخمسة وعشرون» -> 125.
    # الرقم المكتوب بالأرقام بيتقري زي ما هو: «42» -> 42.
    نص = str(نص).strip()
    if not نص:
        raise ValueError('النص فاضي، مفيش رقم')
    نص = ''.join(_Apl_DIGIT_MAP.get(حرف, حرف) for حرف in نص)
    نص = نص.replace('،', ' ').replace(',', ' ')
    if 'فاصلة' in نص:
        # «ثلاثة فاصلة أربعتاشر» -> 3.14، و«سالب ثلاثة فاصلة خمسة» -> -3.5.
        صحيح_نص, _, عشري_نص = نص.partition('فاصلة')
        صحيح = بالأرقام(صحيح_نص or '0')
        عشري = بالأرقام(عشري_نص)
        return float('%d.%d' % (int(صحيح), int(عشري)))
    مكتوب = نص.replace(' ', '')
    إشارة = 1
    if مكتوب.startswith('-') or مكتوب.startswith('−'):
        إشارة = -1
        مكتوب = مكتوب[1:]
    if مكتوب.isdigit():
        return إشارة * int(مكتوب)
    كلمات = [_بلا_واو(كلمة) for كلمة in نص.split() if _بلا_واو(كلمة)]
    سالب = False
    if كلمات and كلمات[0] in ('سالب', 'ناقص'):
        سالب = True
        كلمات = كلمات[1:]
    # الكسور بالكلام: «ونصف» و«وربع» و«وثلاثة أرباع».
    كسر = 0.0
    if len(كلمات) >= 2 and كلمات[-2:] == ['ثلاثة', 'أرباع']:
        كسر, كلمات = 0.75, كلمات[:-2]
    elif كلمات and كلمات[-1] == 'نصف':
        كسر, كلمات = 0.5, كلمات[:-1]
    elif كلمات and كلمات[-1] == 'ربع':
        كسر, كلمات = 0.25, كلمات[:-1]
    # «أحد عشر» و«اثنا عشر» و«تسعة عشر» كلمتين، فبنجمعهم في كلمة واحدة.
    موحّد = []
    موضع = 0
    while موضع < len(كلمات):
        كلمة = كلمات[موضع]
        تالي = كلمات[موضع + 1] if موضع + 1 < len(كلمات) else ''
        if تالي == 'عشر' and كلمة in ('أحد', 'احد', 'إحدى', 'اثنا', 'اثني', 'اثنتا'):
            موحّد.append(11 if كلمة in ('أحد', 'احد', 'إحدى') else 12)
            موضع += 2
            continue
        if تالي == 'عشر' and 3 <= _Apl_WORD_VALUES.get(كلمة, 0) <= 9:
            موحّد.append(10 + _Apl_WORD_VALUES[كلمة])
            موضع += 2
            continue
        موحّد.append(كلمة)
        موضع += 1
    مجموع = 0
    حالي = 0
    for كلمة in موحّد:
        if isinstance(كلمة, int):
            حالي += كلمة
        elif كلمة in _Apl_SCALE_WORDS:
            مجموع += (حالي or 1) * _Apl_SCALE_WORDS[كلمة]
            حالي = 0
        elif كلمة in _Apl_WORD_VALUES:
            حالي += _Apl_WORD_VALUES[كلمة]
        elif كلمة == 'عشر':
            حالي += 10
        else:
            raise ValueError(f'مش عارف أقرا «{كلمة}» كجزء من رقم')
    مجموع += حالي
    if كسر:
        نتيجة = مجموع + كسر
        return -نتيجة if سالب else نتيجة
    return -مجموع if سالب else مجموع

# --- تعداد: قيم ثابتة مسمّاة ------------------------------------------------
# تعداد("الحالة", "نشط، معطل") بيعمل صنف تعداد حقيقي: الحالة.نشط و الحالة.معطل،
# وكل عضو له .name و .value، والأعضاء بيتقارنوا ببعض ومابيتغيّروش.
class _AplEnum:
    # الدوال دي على الصنف نفسه، مش على العضو: الحالة.أسماء() مش الحالة.نشط.أسماء().
    @classmethod
    def أسماء(cls):
        return [عضو.name for عضو in cls]

    @classmethod
    def قيم(cls):
        return [عضو.value for عضو in cls]

    @classmethod
    def فيه(cls, اسم):
        return str(اسم).strip() in cls.__members__

    @classmethod
    def من_الاسم(cls, اسم):
        اسم = str(اسم).strip()
        if اسم not in cls.__members__:
            معروف = '، '.join(cls.__members__)
            raise ValueError(f'مفيش عضو اسمه «{اسم}» في {cls.__name__}؛ الأسماء: {معروف}')
        return cls.__members__[اسم]


def تعداد(اسم, قيم):
    # تعداد("الحالة", "نشط، معطل") -> صنف؛ والقيم بتتكتب مفصولة بفاصلة عربية
    # أو إنجليزية، والأرقام بتبدأ من 1 بترتيب الكتابة.
    اسم = str(اسم).strip()
    if not اسم or not اسم.isidentifier():
        raise ValueError(f'اسم التعداد «{اسم}» مش اسم صالح')
    if not str(قيم).strip():
        raise ValueError('التعداد لازم يكون فيه عضو واحد على الأقل')
    return _apl_enum(اسم, قيم, _AplEnum)
# --- تطبيع النص العربي للبحث -----------------------------------------------
# البحث في العربية بيغلط لأن نفس الكلمة بتتكتب بأشكال: التشكيل، وأ/إ/آ،
# وى/ي، وة/ه. الدوال دي بتوحّد الشكل قبل المقارنة من غير ما تغيّر النص نفسه.
_Apl_TASHKEEL = (
    '\u0610\u0611\u0612\u0613\u0614\u0615\u0616\u0617\u0618\u0619\u061a'
    '\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652\u0653\u0654\u0655'
    '\u0656\u0657\u0658\u0659\u065a\u065b\u065c\u065d\u065e\u065f\u0670'
    '\u06d6\u06d7\u06d8\u06d9\u06da\u06db\u06dc\u06df\u06e0\u06e1\u06e2'
    '\u06e3\u06e4\u06e7\u06e8\u06ea\u06eb\u06ec\u06ed'
)
_Apl_NORMALIZE = {
    'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ٱ': 'ا',
    'ى': 'ي', 'ة': 'ه',
    '\u0640': '',
    '\u200f': '', '\u200e': '', '\u202a': '', '\u202b': '', '\u202c': '',
}


def تطبيع(نص):
    # «مُحَمَّد» -> «محمد»، و«أحمد» -> «احمد»، و«مدرسة» -> «مدرسه».
    نص = str(نص)
    for علامة in _Apl_TASHKEEL:
        نص = نص.replace(علامة, '')
    نص = ''.join(_Apl_NORMALIZE.get(حرف, حرف) for حرف in نص)
    return ' '.join(نص.split())


def نفس_النص(أ, ب):
    # مقارنة بعد التطبيع: نفس_النص("أحمد", "احمد") -> True.
    return تطبيع(أ) == تطبيع(ب)


def فيه_عربي(النص, المطلوب):
    # بحث جوه نص بعد التطبيع: فيه_عربي("مُحَمَّد علي", "محمد") -> True.
    مطلوب = تطبيع(المطلوب)
    if not مطلوب:
        raise ValueError('الكلمة اللي بتدوّر عليها فاضية')
    return مطلوب in تطبيع(النص)
# --- مدقّق همزات وإملاء عربي ------------------------------------------------
# الأخطاء الشائعة اللي شكلها محسوم: همزة قطع مكان همزة وصل والعكس، وهمزة على
# نبرة في آخر الكلمة، وتاء مربوطة مكتوبة هاء. القايمة مقصورة على اللي مافيهوش
# خلاف، عشان المدقّق ما يبلّغش عن كلام سليم.
_Apl_SPELL = {
    'إنشاء الله': ('إن شاء الله', 'همزة قطع، والكلمتين منفصلتين'),
    'انشاء الله': ('إن شاء الله', 'همزة قطع، والكلمتين منفصلتين'),
    'إنشالله': ('إن شاء الله', '«شاء الله» بتتكتب كلمتين'),
    'إسم': ('اسم', 'همزة وصل مش قطعة'),
    'إسمه': ('اسمه', 'همزة وصل مش قطعة'),
    'إسمها': ('اسمها', 'همزة وصل مش قطعة'),
    'إبن': ('ابن', 'همزة وصل مش قطعة'),
    'إبنة': ('ابنة', 'همزة وصل مش قطعة'),
    'إبنه': ('ابنه', 'همزة وصل مش قطعة'),
    'لاكن': ('لكن', 'ألف زيادة'),
    'الذى': ('الذي', 'ألف مقصورة في آخر الكلمة'),
    'التى': ('التي', 'ألف مقصورة في آخر الكلمة'),
    'هاذا': ('هذا', 'ألف زيادة'),
    'هاذه': ('هذه', 'ألف زيادة'),
    'هاؤلاء': ('هؤلاء', 'همزة على الواو'),
    'مسئول': ('مسؤول', 'همزة على نبرة مكان واو'),
    'مسئولية': ('مسؤولية', 'همزة على نبرة مكان واو'),
    'شئ': ('شيء', 'همزة متطرفة على نبرة'),
    'شىء': ('شيء', 'همزة متطرفة على نبرة'),
    'إستخدام': ('استخدام', 'همزة وصل مش قطعة'),
    'إجتماع': ('اجتماع', 'همزة وصل مش قطعة'),
    'إنتظار': ('انتظار', 'همزة وصل مش قطعة'),
    'إستمرار': ('استمرار', 'همزة وصل مش قطعة'),
    'إستقبال': ('استقبال', 'همزة وصل مش قطعة'),
    'إحترام': ('احترام', 'همزة وصل مش قطعة'),
    'إبتكار': ('ابتكار', 'همزة وصل مش قطعة'),
    'إنتباه': ('انتباه', 'همزة وصل مش قطعة'),
}


def _apl_harf(حرف):
    # حرف عربي (حروف وتشكيل وتطويل) ولا لأ، عشان نعرف حدود الكلمة.
    if not حرف:
        return False
    if 'ء' <= حرف <= 'ي':
        return True
    if 'ً' <= حرف <= 'ٟ':
        return True
    return حرف in 'ـٰۖۗۘۙۚۛۜ۝۞ۣ۪ۭ۟۠ۡۢۤۧۨ۫۬'


def _apl_mawadi(نص, كلمة):
    # كل المواضع اللي الكلمة فيها كلمة كاملة، مش جوه كلمة أطول.
    مواضع = []
    بداية = نص.find(كلمة)
    while بداية != -1:
        قبل = نص[بداية - 1] if بداية > 0 else ''
        بعد = نص[بداية + len(كلمة)] if بداية + len(كلمة) < len(نص) else ''
        if not _apl_harf(قبل) and not _apl_harf(بعد):
            مواضع.append(بداية)
        بداية = نص.find(كلمة, بداية + 1)
    return مواضع


def _apl_kalimat(نص):
    # الكلمات العربية بمواضعها، عشان نلاقي التكرار.
    كلمات = []
    بداية = None
    for موضع, حرف in enumerate(نص):
        if _apl_harf(حرف):
            if بداية is None:
                بداية = موضع
        elif بداية is not None:
            كلمات.append((بداية, نص[بداية:موضع]))
            بداية = None
    if بداية is not None:
        كلمات.append((بداية, نص[بداية:]))
    return كلمات


def تدقيق(نص):
    # تدقيق("إسم") -> [{الموضع، الكلمة، الاقتراح، السبب}]، مرتبة بالترتيب.
    نص = str(نص)
    لقايا = []
    for غلط in sorted(_Apl_SPELL, key=len, reverse=True):
        صح, سبب = _Apl_SPELL[غلط]
        for موضع in _apl_mawadi(نص, غلط):
            لقايا.append({'الموضع': موضع, 'الكلمة': غلط,
                          'الاقتراح': صح, 'السبب': سبب})
    كلمات = _apl_kalimat(نص)
    for (م1, ك1), (م2, ك2) in zip(كلمات, كلمات[1:]):
        if ك1 == ك2 and not نص[م1 + len(ك1):م2].strip():
            لقايا.append({'الموضع': م2, 'الكلمة': ك1 + ' ' + ك2,
                          'الاقتراح': ك1, 'السبب': 'كلمة مكررة'})
    for موضع, حرف in enumerate(نص):
        if حرف in '،؛:,.!؟?' and موضع and نص[موضع - 1] in ' \t':
            لقايا.append({'الموضع': موضع, 'الكلمة': نص[موضع - 1] + حرف,
                          'الاقتراح': حرف, 'السبب': 'مسافة قبل علامة ترقيم'})
    لقايا.sort(key=lambda خطأ: خطأ['الموضع'])
    return لقايا


def فيه_أخطاء(نص):
    # فيه_أخطاء("إسم") -> True.
    return bool(تدقيق(نص))


def صحّح(نص):
    # بتصلّح الأخطاء المحسومة بس، وبترجع نص جديد؛ النص الأصلي ما بيتغيّرش.
    نص = str(نص)
    تبديلات = []
    for غلط in sorted(_Apl_SPELL, key=len, reverse=True):
        for موضع in _apl_mawadi(نص, غلط):
            تبديلات.append((موضع, len(غلط), _Apl_SPELL[غلط][0]))
    تبديلات.sort(key=lambda ت: ت[0], reverse=True)
    آخر = len(نص) + 1
    for موضع, طول, سليم in تبديلات:
        if موضع + طول > آخر:
            continue
        نص = نص[:موضع] + سليم + نص[موضع + طول:]
        آخر = موضع
    return نص


# --- تشكيل تلقائي -----------------------------------------------------------
# القاموس ده فيه كلمات قراءتها واحدة في أي جملة، عشان الحركة ما تتغيّرش حسب
# موقع الكلمة في الجملة. الكلمة اللي مش في القاموس بتفضل زي ما هي: الدالة ما
# بتخمّنش، والحروف نفسها ما بتتغيّرش، اللي بيتزاد حركات بس.
_Apl_TASHKEEL_KALIMAT = {
    'من': 'مِنْ',
    'في': 'فِي',
    'على': 'عَلَى',
    'إلى': 'إِلَى',
    'عن': 'عَنْ',
    'لا': 'لَا',
    'ما': 'مَا',
    'هو': 'هُوَ',
    'هي': 'هِيَ',
    'هم': 'هُمْ',
    'أنا': 'أَنَا',
    'نحن': 'نَحْنُ',
    'هذا': 'هَذَا',
    'هذه': 'هَذِهِ',
    'هؤلاء': 'هَؤُلَاءِ',
    'ذلك': 'ذَلِكَ',
    'تلك': 'تِلْكَ',
    'الذي': 'الَّذِي',
    'التي': 'الَّتِي',
    'الذين': 'الَّذِينَ',
    'كان': 'كَانَ',
    'كانت': 'كَانَتْ',
    'يكون': 'يَكُونُ',
    'قد': 'قَدْ',
    'ثم': 'ثُمَّ',
    'أو': 'أَوْ',
    'لكن': 'لَكِنْ',
    'هل': 'هَلْ',
    'كيف': 'كَيْفَ',
    'متى': 'مَتَى',
    'أين': 'أَيْن',
    'لماذا': 'لِمَاذَا',
    'نعم': 'نَعَمْ',
    'أيضا': 'أَيْضًا',
    'جدا': 'جِدًّا',
    'فقط': 'فَقَطْ',
    'كل': 'كُلّ',
    'بعض': 'بَعْض',
    'مع': 'مَعَ',
    'عند': 'عِنْدَ',
    'بين': 'بَيْنَ',
    'قبل': 'قَبْلَ',
    'بعد': 'بَعْدَ',
    'فوق': 'فَوْقَ',
    'تحت': 'تَحْتَ',
    'أمام': 'أَمَامَ',
    'خلف': 'خَلْفَ',
    'داخل': 'دَاخِل',
    'خارج': 'خَارِج',
    'هنا': 'هُنَا',
    'هناك': 'هُنَاكَ',
    'الآن': 'الْآنَ',
    'الله': 'اللَّه',
    'كتاب': 'كِتَاب',
    'قلم': 'قَلَم',
    'بيت': 'بَيْت',
    'باب': 'بَاب',
    'ماء': 'مَاء',
    'شمس': 'شَمْس',
    'قمر': 'قَمَر',
    'سماء': 'سَمَاء',
    'أرض': 'أَرْض',
    'رجل': 'رَجُل',
    'بنت': 'بِنْت',
    'طفل': 'طِفْل',
    'يوم': 'يَوْم',
    'أيام': 'أَيَّام',
    'شهر': 'شَهْر',
    'أسبوع': 'أُسْبُوع',
    'ساعة': 'سَاعَة',
    'دقيقة': 'دَقِيقَة',
    'مدرسة': 'مَدْرَسَة',
    'جامعة': 'جَامِعَة',
    'مدينة': 'مَدِينَة',
    'قرية': 'قَرْيَة',
    'طريق': 'طَرِيق',
    'سيارة': 'سَيَّارَة',
    'بحر': 'بَحْر',
    'جبل': 'جَبَل',
    'شجرة': 'شَجَرَة',
    'زهرة': 'زَهْرَة',
    'طعام': 'طَعَام',
    'خبز': 'خُبْز',
    'لحم': 'لَحْم',
    'سكر': 'سُكَّر',
    'ملح': 'مِلْح',
    'قهوة': 'قَهْوَة',
    'شاي': 'شَاي',
    'صباح': 'صَبَاح',
    'مساء': 'مَسَاء',
    'ليل': 'لَيْل',
    'نهار': 'نَهَار',
    'أب': 'أَب',
    'أم': 'أُم',
    'ابن': 'ابْن',
    'ابنة': 'ابْنَة',
    'أخ': 'أَخ',
    'أخت': 'أُخْت',
    'صديق': 'صَدِيق',
    'معلم': 'مُعَلِّم',
    'طالب': 'طَالِب',
    'طبيب': 'طَبِيب',
    'مهندس': 'مُهَنْدِس',
    'كلمة': 'كَلِمَة',
    'جملة': 'جُمْلَة',
    'لغة': 'لُغَة',
    'برنامج': 'بَرْنَامَج',
    'ملف': 'مِلَفّ',
    'شاشة': 'شَاشَة',
    'حاسوب': 'حَاسُوب',
    'رقم': 'رَقَم',
    'عدد': 'عَدَد',
    'سؤال': 'سُؤَال',
    'جواب': 'جَوَاب',
    'رسالة': 'رِسَالَة',
    'بريد': 'بَرِيد',
    'اسم': 'اسْم',
    'وقت': 'وَقْت',
    'بداية': 'بِدَايَة',
    'نهاية': 'نِهَايَة',
    'كبير': 'كَبِير',
    'صغير': 'صَغِير',
    'جميل': 'جَمِيل',
    'جديد': 'جَدِيد',
    'قديم': 'قَدِيم',
    'كثير': 'كَثِير',
    'قليل': 'قَلِيل',
    'سريع': 'سَرِيع',
    'بطيء': 'بَطِيء',
    'سهل': 'سَهْل',
    'صعب': 'صَعْب',
    'طويل': 'طَوِيل',
    'قصير': 'قَصِير',
    'قوي': 'قَوِيّ',
    'ضعيف': 'ضَعِيف',
    'سعيد': 'سَعِيد',
    'حزين': 'حَزِين',
    'غني': 'غَنِيّ',
    'فقير': 'فَقِير',
    'ساخن': 'سَاخِن',
    'بارد': 'بَارِد',
    'نظيف': 'نَظِيف',
    'مفتوح': 'مَفْتُوح',
    'مغلق': 'مُغْلَق',
    'أول': 'أَوَّل',
    'آخر': 'آخِر',
    'أحمر': 'أَحْمَر',
    'أبيض': 'أَبْيَض',
    'أسود': 'أَسْوَد',
    'أخضر': 'أَخْضَر',
    'أزرق': 'أَزْرَق',
}

def _apl_fih_tashkeel(كلمة):
    # فيه حركة في الكلمة؟
    for حرف in كلمة:
        if حرف in _Apl_TASHKEEL:
            return True
    return False


def _apl_shakl_kalima(كلمة):
    # بتشكّل كلمة واحدة، وبترجّعها زي ما هي لو مش عارفة تقراها.
    if _apl_fih_tashkeel(كلمة):
        return كلمة
    if كلمة in _Apl_TASHKEEL_KALIMAT:
        return _Apl_TASHKEEL_KALIMAT[كلمة]
    if كلمة.startswith('ال') and كلمة[2:] in _Apl_TASHKEEL_KALIMAT:
        # أداة التعريف: سكون على اللام، والكلمة بعدها زي ما هي.
        return 'الْ' + _Apl_TASHKEEL_KALIMAT[كلمة[2:]]
    if len(كلمة) > 1 and كلمة[0] in ('و', 'ف'):
        # واو وفاء العطف: الحركة فتحة، والباقي بيتشكّل لوحده.
        بعد = _apl_shakl_kalima(كلمة[1:])
        if بعد != كلمة[1:]:
            return ('وَ' if كلمة[0] == 'و' else 'فَ') + بعد
    return كلمة


def شكّل(نص):
    # شكّل('من البيت') -> 'مِنْ الْبَيْت'. الكلمات المعروفة بس.
    نص = str(نص)
    قطع = []
    آخر = 0
    for موضع, كلمة in _apl_kalimat(نص):
        قطع.append(نص[آخر:موضع])
        قطع.append(_apl_shakl_kalima(كلمة))
        آخر = موضع + len(كلمة)
    قطع.append(نص[آخر:])
    return ''.join(قطع)


def فيه_تشكيل(نص):
    # فيه_تشكيل('مِنْ') -> True، فيه_تشكيل('من') -> False.
    return _apl_fih_tashkeel(str(نص))


def من_غير_تشكيل(نص):
    # بتشيل الحركات بس؛ الحروف زي ما هي.
    خرج = []
    for حرف in str(نص):
        if حرف not in _Apl_TASHKEEL:
            خرج.append(حرف)
    return ''.join(خرج)
# --- قواميس وعدّادات ---------------------------------------------------------
class _apl_قاموس_بافتراضي(dict):
    # قاموس بيرجّع قيمة افتراضية للمفتاح اللي مش موجود، بدل ما يرمي خطأ.
    def __init__(self, افتراضي=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._افتراضي = افتراضي

    def __missing__(self, مفتاح):
        if callable(self._افتراضي):
            return self._افتراضي()
        return self._افتراضي



def قاموس_بافتراضي(افتراضي=None, *args, **kwargs):
    # قاموس_بافتراضي(0)["مش موجود"] -> 0، ولو الافتراضي دالة بتتنادى كل مرة.
    return _apl_قاموس_بافتراضي(افتراضي, *args, **kwargs)


class _apl_عدّاد(dict):
    # قاموس بيعدّ كل عنصر بيتحطّ عليه، والأكثر بيرجّع الأعلى تكرارًا.
    def زد(self, عنصر, بمقدار=1):
        self[عنصر] = self.get(عنصر, 0) + بمقدار
        return self[عنصر]

    def الأكثر(self, عدد=1):
        مرتب = sorted(self.items(), key=lambda زوج: (-زوج[1], str(زوج[0])))
        if not مرتب:
            return None if عدد == 1 else []
        return مرتب[0] if عدد == 1 else مرتب[:عدد]


def عدّاد(عناصر=None):
    # عدّاد(["أ", "ب", "أ"]) -> {"أ": 2, "ب": 1}، وعدّاد("أبأ") بتعدّ الحروف.
    عداد = _apl_عدّاد()
    if عناصر is None:
        return عداد
    if isinstance(عناصر, dict):
        for مفتاح, قيمة in عناصر.items():
            عداد[مفتاح] = قيمة
        return عداد
    for عنصر in عناصر:
        عداد.زد(عنصر)
    return عداد


def عدّ_عناصر(عناصر):
    # عدّ_عناصر(["أ", "ب", "أ"]) -> {"أ": 2, "ب": 1} قاموس عادي.
    return dict(عدّاد(عناصر))

# --- توقيت -------------------------------------------------------------------
def مدة(ثواني):
    # مدة(0.42) -> «420 مللي ثانية»، مدة(65) -> «دقيقة و5 ثواني»
    ثواني = float(ثواني)
    if ثواني <= 0:
        return '0 ثانية'
    if ثواني < 1:
        مللي = int(round(ثواني * 1000))
        if مللي == 1:
            return 'مللي ثانية واحدة'
        return '%d مللي ثانية' % مللي
    دقايق = int(ثواني // 60)
    باقي = ثواني - دقايق * 60
    ساعات = دقايق // 60
    دقايق = دقايق % 60
    قطع = []
    if ساعات:
        قطع.append('ساعة' if ساعات == 1 else ('ساعتين' if ساعات == 2 else '%d ساعات' % ساعات))
    if دقايق:
        قطع.append('دقيقة' if دقايق == 1 else ('دقيقتين' if دقايق == 2 else '%d دقايق' % دقايق))
    if باقي:
        # الكسر بيتقرب لخانة عشرية واحدة، والأعداد الصحيحة بتتكتب من غير .0
        نص = ('%.1f' % باقي).rstrip('0').rstrip('.')
        if نص == '1':
            قطع.append('ثانية')
        elif نص == '2':
            قطع.append('ثانيتين')
        elif '.' not in نص and int(float(نص)) > 10:
            قطع.append('%s ثانية' % نص)
        else:
            قطع.append('%s ثواني' % نص)
    if not قطع:
        return '0 ثانية'
    return ' و'.join(قطع)


class _توقيت:
    # مدير سياق: بيسجّل الوقت عند الدخول وبيطبعه بالعربي عند الخروج.
    def __init__(self, اسم=None, هادئ=False):
        self.الاسم = اسم
        self.هادئ = هادئ
        self.الثواني = None

    def __enter__(self):
        import time as _time
        self._بداية = _time.perf_counter()
        return self

    def __exit__(self, *حالات):
        import time as _time
        self.الثواني = _time.perf_counter() - self._بداية
        if not self.هادئ:
            if self.الاسم:
                print('الوقت (%s): %s' % (self.الاسم, مدة(self.الثواني)))
            else:
                print('الوقت: %s' % مدة(self.الثواني))
        return False


def توقيت(اسم=None, هادئ=False):
    # مع توقيت():
    #     ...كود...
    # بيطبع عند الخروج: الوقت: 3.5 ثواني
    return _توقيت(اسم, هادئ)
# --- ملفات JSON وCSV ---------------------------------------------------------
# كل الدوال دي بتشتغل بـUTF-8، وبتحفظ العربي زي ما هو مش مهرّب.
def _مسار_ملف(مسار):
    from pathlib import Path
    return Path(مسار)


def إلى_json(قيمة, مسافات=2):
    # إلى_json({"اسم": "علي"}) بيرجّع نص JSON فيه العربي زي ما هو.
    import json as _json
    # مسافات=0 يعني سطر واحد: None مش 0، لأن json بيفصل بسطرين مع 0 كمان.
    return _json.dumps(قيمة, ensure_ascii=False, indent=(مسافات or None), sort_keys=False)


def من_json(نص):
    import json as _json
    try:
        return _json.loads(نص)
    except Exception as خطأ:
        raise ValueError('النص مش JSON صالح: %s' % خطأ)


def اقرأ_json(مسار):
    ملف = _مسار_ملف(مسار)
    if not ملف.exists():
        raise ValueError('الملف مش موجود: %s' % مسار)
    return من_json(ملف.read_text(encoding='utf-8-sig'))


def اكتب_json(مسار, قيمة, مسافات=2):
    ملف = _مسار_ملف(مسار)
    ملف.write_text(إلى_json(قيمة, مسافات) + '\\n', encoding='utf-8')
    return str(ملف)


def اقرأ_csv(مسار, ترميز='utf-8-sig'):
    # بيرجّع قايمة قواميس، أول سطر هو أسماء الأعمدة.
    import csv as _csv
    ملف = _مسار_ملف(مسار)
    if not ملف.exists():
        raise ValueError('الملف مش موجود: %s' % مسار)
    with ملف.open(encoding=ترميز, newline='') as مقبض:
        return [dict(صف) for صف in _csv.DictReader(مقبض)]


def اكتب_csv(مسار, صفوف, أعمدة=None, ترميز='utf-8-sig'):
    # اكتب_csv("درجات.csv", [{"الاسم": "علي", "الدرجة": 9}])
    import csv as _csv
    صفوف = list(صفوف)
    if not صفوف:
        raise ValueError('مفيش صفوف تتكتب')
    if أعمدة is None:
        أعمدة = []
        for صف in صفوف:
            if isinstance(صف, dict):
                for مفتاح in صف:
                    if مفتاح not in أعمدة:
                        أعمدة.append(مفتاح)
    ملف = _مسار_ملف(مسار)
    with ملف.open('w', encoding=ترميز, newline='') as مقبض:
        كاتب = _csv.DictWriter(مقبض, fieldnames=أعمدة)
        كاتب.writeheader()
        for صف in صفوف:
            if isinstance(صف, dict):
                كاتب.writerow({عمود: صف.get(عمود, '') for عمود in أعمدة})
            else:
                كاتب.writerow({عمود: قيمة for عمود, قيمة in zip(أعمدة, صف)})
    return str(ملف)


def إلى_csv(صفوف, أعمدة=None):
    # نفس اكتب_csv بس بترجّع النص بدل ما تكتب ملف.
    import csv as _csv
    import io as _io
    صفوف = list(صفوف)
    if أعمدة is None:
        أعمدة = []
        for صف in صفوف:
            if isinstance(صف, dict):
                for مفتاح in صف:
                    if مفتاح not in أعمدة:
                        أعمدة.append(مفتاح)
    مخزن = _io.StringIO()
    كاتب = _csv.DictWriter(مخزن, fieldnames=أعمدة)
    كاتب.writeheader()
    for صف in صفوف:
        if isinstance(صف, dict):
            كاتب.writerow({عمود: صف.get(عمود, '') for عمود in أعمدة})
        else:
            كاتب.writerow({عمود: قيمة for عمود, قيمة in zip(أعمدة, صف)})
    return مخزن.getvalue()


# --- ترتيب عربي ---------------------------------------------------------------
# الترتيب العادي (ترتيب الكود) بيقدّم المشكّل على غيره، لأن الحركة أصغر من أي
# حرف في يونيكود، وبيفرّق بين «أحمد» و«احمد» وبين «فاطمة» و«فاطمه».
# رتّب_عربي بيقارن الحروف بأصلها: بياخد تطبيع() اللي فوق (تشكيل، تطويل،
# علامات اتجاه، أ إ آ ٱ بتبقى ا، ى بتبقى ي، ة بتبقى ه)، وبيزوّد عليه الهمزة على
# واو (ؤ بتبقى و) والهمزة على ياء (ئ بتبقى ي)، والأرقام الهندية (بتبقى لاتينية)،
# والحروف اللاتينية بتتقارن من غير حالة (Ali = ali).
_ترتيب_إضافي = str.maketrans({
    'ؤ': 'و', 'ئ': 'ي',
    '٠': '0', '١': '1', '٢': '2', '٣': '3', '٤': '4',
    '٥': '5', '٦': '6', '٧': '7', '٨': '8', '٩': '9',
})


def مفتاح_عربي(نص):
    # مفتاح_عربي("مُحَمَّد") == مفتاح_عربي("محمد") == "محمد"
    # مفتاح_عربي("أحمد") == "احمد"، ومفتاح_عربي("مسؤول") == "مسوول"
    return تطبيع(نص).translate(_ترتيب_إضافي).lower()


def رتّب_عربي(عناصر, مفتاح=None):
    # رتّب_عربي(["بكر", "أحمد", "إيمان"]) -> ["أحمد", "إيمان", "بكر"]
    # مفتاح اختياري زي مفتاح= في بايثون: رتّب_عربي(طلبة, مفتاح=lambda ط: ط["الاسم"])
    عناصر = list(عناصر)
    if مفتاح is None:
        return sorted(عناصر, key=مفتاح_عربي)
    return sorted(عناصر, key=lambda عنصر: مفتاح_عربي(مفتاح(عنصر)))

"""

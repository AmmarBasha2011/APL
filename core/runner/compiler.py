"""APL -> Python compilation.

This lives outside main.py so the runner's other modules (execution,
interactive) can compile a program without importing main, which imports them.
main.py re-exports everything here for compatibility.
"""
import os
import threading

from core.runner import regex_cache as re
from core.runner import transpiler as _tp
from core.runner import patterns as _pat
from core.runner.patterns import _UDF_NAMES
from core.libraries.registry import imports_for

# Constant folding on by default; APL_NO_FOLD=1 turns it off.
_APL_FOLD = os.environ.get("APL_NO_FOLD", "") not in ("1", "true", "yes")


_USER_NAME_PATTERNS = (
    r"^\s*(?:async\s+)?def\s+([^\s(:]+)",
    r"^\s*class\s+([^\s(:]+)",
    r"^\s*دالة\s+([^\s(]+)",
    r"^\s*دالة_غير_متزامنة\s+([^\s(]+)",
    r"^\s*دالة_([^\s(]+)\s*\(",
    r"^\s*صنف\s+([^\s(:]+)",
    r"^\s*(?:المتغير|عام\s+المتغير|خاص\s+المتغير)\s+([^\s=]+)",
    r"^\s*([\w\u0600-\u06FF]+)\s*=(?!=)",
    r"^\s*لكل\s+([^\s]+)\s+",
    r"^\s*من\s+([^\s]+)\s+استورد",
)


def _collect_user_names(source: str) -> set:
    """Names the program itself defines, so libraries never rewrite them."""
    names = set()
    for line in source.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        for pat in _USER_NAME_PATTERNS:
            m = re.match(pat, stripped)
            if m:
                names.add(m.group(1))
    for statement in source.splitlines():
        match = re.match(r"\s*من\s+\S+\s+استورد\s+(.+)", statement)
        if match:
            for name in match.group(1).split(','):
                names.add(name.strip().split()[-1])
    # الاسم اللي بيتربط في "امسك": الشكل القديم "امسك مثل خطأ" بيربط الاسم اللي
    # بعد "مثل"، والشكل المركّب "امسك مثل ValueError ك خطأ" بيربط اللي بعد "ك".
    # الاسم لازم يتسجل قبل التحويل، وإلا "خطأ" بيتحوّل لـFalse في السطر اللي بعده.
    names.update(re.findall(r"(?:إمسك|امسك|except).*?(?:مثل|as)\s+([^\W\d]\w*)", source))
    names.update(re.findall(r"(?:إمسك|امسك|except).*?(?:^|\s)(?:ك|كـ|as)\s+([^\W\d]\w*)",
                            source, re.M))
    return names

_COMPILE_LOCK = threading.RLock()


def transpile(source: str) -> str:
    # Legacy library tables hold per-compilation name state. Serialize their
    # use and reset on each invocation, including concurrent embedding calls.
    with _COMPILE_LOCK:
        return _transpile(source)


_DIGITS = {ord(c): str(i) for i, c in enumerate('٠١٢٣٤٥٦٧٨٩')}
_DIGITS.update({ord(c): str(i) for i, c in enumerate('۰۱۲۳۴۵۶۷۸۹')})


def _arabic_digits(source: str) -> str:
    """٠١٢٣ and ۰۱۲۳ are digits too.

    Literals are already replaced by placeholders when this runs, so text inside
    strings keeps its own spelling and only real code is normalised.
    """
    return source.translate(_DIGITS)


def _transpile(source: str) -> str:
    # "استورد "ملف.apl"" pulls another APL file into this program. It has to be
    # rewritten before literals are protected, because the path is a literal.
    # A trailing comment is allowed: without it the line fell through to
    # "import "ملف.apl"", which Python rejected as invalid syntax.
    # "استورد "ملف.apl" مثل اسم" بيدخّل الملف تحت اسم: الأسماء بتوصل
    # "اسم.دالة" بدل ما تتناثر في مساحة البرنامج.
    for pattern in (
        r"(?m)^([ \t]*)استورد[ \t]+[\"']([^\"']+\.apl)[\"'][ \t]+(?:مثل|كـ)[ \t]+([^\s#]+)[ \t]*(?:#.*)?$",
        r"(?m)^([ \t]*)استورد[ \t]+([^\s\"']+\.apl)[ \t]+(?:مثل|كـ)[ \t]+([^\s#]+)[ \t]*(?:#.*)?$",
    ):
        source = re.sub(pattern, r'\1_apl_import_file_as("\2", "\3", globals())', source)
    source = re.sub(
        r"(?m)^([ \t]*)استورد[ \t]+[\"']([^\"']+\.apl)[\"'][ \t]*(?:#.*)?$",
        r'\1_apl_import_file("\2", globals())',
        source,
    )
    source = re.sub(
        r"(?m)^([ \t]*)استورد[ \t]+([^\s\"']+\.apl)[ \t]*(?:#.*)?$",
        r'\1_apl_import_file("\2", globals())',
        source,
    )
    from core.runner.source import protect, restore
    source, _literals, _origins = protect(source)
    source = _arabic_digits(source)
    from core.runner import inline_replacer as _ir
    _ir.USER_NAMES = _collect_user_names(source)
    _pat._BOUND_NAMES = _ir.USER_NAMES
    # Pre-scan for user-defined function names so their call sites are protected
    # before any library pattern runs.
    _UDF_NAMES.clear()
    _pat._BOUND_NAMES = set()
    for _ln in source.split("\n"):
        _s = _ln.strip()
        if _s.startswith("دالة") and ("(" in _s) and not _s.startswith("#"):
            # "دالة_اسم(...)" -> the identifier is "دالة_اسم"
            # "دالة اسم(...)"  -> the identifier is "اسم"
            # "دالة_فيب(...)": the identifier is دالة_فيب -> protect "فيب" and re-add prefix
            # "دالة مربع(...)":  the identifier is مربع
            if _s.startswith("دالة_غير_متزامنة"):
                # async def: "دالة_غير_متزامنة" is the KEYWORD; the user name
                # follows it. Registering the keyword itself would
                # placeholder-ise it and transpile_line would miss it.
                _m = re.match(r"^دالة_غير_متزامنة\s+([^\s(:]+)", _s)
                if _m:
                    _UDF_NAMES.add(_m.group(1))
            elif _s.startswith("دالة_"):
                _m = re.match(r"^دالة_([^\s(:]+)", _s)
                # "دالة_إنشاء" is the CONSTRUCTOR keyword, not a user-defined
                # name: registering it made the pre-pass placeholder-ise the
                # constructor, so transpile_line never saw the keyword and
                # emitted "def إنشاء" instead of "def __init__".
                if _m and _m.group(1) not in ("def", "إنشاء", "إنشاء_فئة"):
                    _UDF_NAMES.add(_m.group(1))
            else:
                _m = re.match(r"^([^\s(:]+)", _s[4:].strip())
                if _m and _m.group(1) != "def":
                    _UDF_NAMES.add(_m.group(1))

    # Protect user-defined function names across the WHOLE source before any
    # library pattern can rewrite them.
    # A user-defined name shadows a library key of the same name inside this file.
    # Replace user-defined function names with ASCII placeholders so that no
    # library pattern (which may contain the same Arabic word) can match them.
    _udf_map = {}
    for _i, _nm in enumerate(sorted(_UDF_NAMES)):
        _tok = f"_APL_UDF_{_i}_"
        _udf_map[_tok] = _nm
        # Protect the name at BOTH call sites and definition sites.
        # A definition reads "دالة_اسم(نص):" where the name is directly glued to
        # the "دالة_" prefix, so a normal (?<!\w) guard skips every definition
        # and leaves `def دالة_اسم` unrenamed while calls became `اسم(...)`
        # (this silently broke example 49). Handle the glued case explicitly.
        # (a) glued to the definition/call keyword: "دالة_فيب(" and the
        #     recursive "ارجع دالة_فيب(". No negative lookbehind here — the
        #     preceding char is "_", which IS \w, so a (?<!\w) guard would
        #     block the very match we need. The name may be followed by "("
        #     (a call) or by "," / ")" (passed as a function reference, e.g.
        #     map(دالة_مربع, ...)) — cover both.
        source = re.sub(
            rf"(?<=دالة_){re.escape(_nm)}(?=\s*[\(,)]|$)", _tok, source
        )
        # (a2) decorator lines: "@دالة_مزخرفة" — the char before دالة_ is "@",
        #      so neither lookbehind above can match. Drop the prefix there.
        source = re.sub(rf"(@\s*)دالة_({re.escape(_nm)})", rf"\1\2", source)
        source = re.sub(
            rf"(?<=دالة_){re.escape(_nm)}(?=\s*[\(,)]|$)", _tok, source
        )
        # (b) ordinary call sites: "اطبع فيب(" and bare references such as a
        #     decorator line "@مزخرفة" (no parentheses at all).
        source = re.sub(
            rf"(?<![\w\u0600-\u06FF@]){re.escape(_nm)}(?=\s*[\(,)\s]|$)",
            _tok, source,
        )
    # "دالة_اسم(...)" -> "_APL_UDF_0_(...)" so the transpiler sees a plain call
    # token. A DEFINITION keeps its دالة_ prefix: without it, transpile_line
    # sees "_APL_UDF_0_(ن):" (no "دالة"/"def") and emits a bare tuple, not a
    # function. The def name is normalised in the restore step below.
    _lines = source.split("\n")
    # A definition: "دالة_<anything>(...):" at end of line. Match on the
    # ALREADY-substituted text too, because the placeholder has replaced the
    # name by this point: "دالة_فيب(ن):" -> "دالة__APL_UDF_0_(ن):".
    _is_def = re.compile(r"^\s*دالة_\S*\s*\(.*\)\s*:\s*$")
    for _i, _l in enumerate(_lines):
        if _is_def.match(_l):
            continue
        # Any "دالة_" immediately followed by the placeholder token, at line
        # start OR mid-line ("ارجع دالة__APL_UDF_0_(...)"), loses the prefix.
        _lines[_i] = re.sub(r"دالة_(?=_APL_UDF_)", "", _l)
    source = "\n".join(_lines)


    lines = source.split("\n")
    result = []
    _class_indent = None      # indent of the innermost open class body
    _tp._IN_MATCH = False
    _ir.USER_ATTRIBUTES = set(re.findall(r"ذات\.([^\W\d]\w*)\s*=(?!=)", source))
    _global_names = set(_ir.USER_NAMES)
    _scopes = []
    for _source_index, line in enumerate(lines):
        _indent = len(line) - len(line.lstrip())
        if line.strip() and not line.lstrip().startswith('#'):
            while _scopes and _indent <= _scopes[-1][0]:
                _scopes.pop()
        _signature = re.match(r"\s*(?:دالة\s+|دالة_غير_متزامنة\s+|دالة_|async\s+def\s+|def\s+)[^ (]+\((.*?)\)", line)
        if _signature:
            _local_names = {p.split(':')[0].split('=')[0].strip().lstrip('*')
                            for p in _signature.group(1).split(',') if p.strip()}
            _scopes.append((_indent, _local_names))
        _ir.USER_NAMES = _global_names | set().union(*(names for _, names in _scopes))
        _pat._BOUND_NAMES = _ir.USER_NAMES
        # Comprehension, lambda and exception bindings are user identifiers too.
        for _binding in re.finditer(r"(?:لكل|for|مثل)\s+([^\W\d]\w*)|\(([^()]+)\)\s*=>", line):
            _ir.USER_NAMES.update((_binding.group(1) or _binding.group(2)).replace(' ', '').split(','))
        try:
            _out = _tp.transpile_line(line)
            result.append(" " * _indent + f"# apl-source:{_origins[_source_index]}")
            result.append(_out)
        except SyntaxError as e:
            e.lineno = _origins[_source_index]
            e.offset = _indent + 1
            raise
        # Track class bodies so a method named "دالة_س" becomes "س" (def س).
        # A comment or blank line inside a method must NOT end the class — only
        # a real statement dedented back to column 0 does. (An earlier flag
        # version mis-fired on example 49 and broke a top-level function.)
        _s = _out.strip()
        if re.match(r"^\s*class\s+\S", _out):
            _class_indent = _indent
        elif _class_indent is not None:
            if _s and not _s.startswith("#") and _indent <= _class_indent:
                _class_indent = None
            elif re.match(r"^\s+def\s+", _out) and _indent > _class_indent:
                # strip the دالة_ prefix on methods (recursion is not needed
                # inside a class body, and Python rejects Arabic def names)
                _out = re.sub(r"^(\s+def\s+)دالة_", r"\1", _out)
                result[-1] = _out
        # leaving any match body ends case-context for a following حالة
        if not _s or (_s and not _s.startswith(("case ", "if ")) and _indent == 0):
            _tp._IN_MATCH = False
    code = "\n".join(result)

    needs = imports_for(code)
    if needs:
        code = "\n".join(needs) + "\n\n" + code

    # Restore protected user-defined function names
    for _tok, _nm in _udf_map.items():
        code = code.replace(_tok, _nm)
    code = code.replace("_APL_UDF_", "")
    # Definitions whose name came from a placeholder must lose the دالة_
    # prefix (call sites use the bare name). Recursive top-level functions
    # keep it — a blanket strip broke 14 examples.
    if _udf_map:
        # A definition is emitted as `def دالة_اسم(...)` (recursion-safe: the
        # recursive call site kept the same prefix). Its call sites use the bare
        # `اسم`, so emit an alias right after each such definition instead of
        # renaming it — renaming broke recursion, an alias does not.
        _names = "|".join(re.escape(n) for n in _udf_map.values())
        # The alias must go AFTER the function body, not right after the def
        # line (that split the body and broke indentation).
        _lines = code.split("\n")
        _alias_at = []
        for _i, _l in enumerate(_lines):
            _m = re.match(rf"^(\s*)def\s+دالة_({_names})\b", _l)
            if not _m:
                continue
            _ind = len(_m.group(1))
            _j = _i + 1
            while _j < len(_lines):
                _nxt = _lines[_j]
                if not _nxt.strip() or _nxt.lstrip().startswith("#"):
                    _j += 1
                    continue
                _n_ind = len(_nxt) - len(_nxt.lstrip())
                if _n_ind <= _ind:
                    break
                _j += 1
            _alias_at.append((_j, f"{_m.group(1)}{_m.group(2)} = دالة_{_m.group(2)}"))
        for _pos, _txt in sorted(_alias_at, reverse=True):
            _lines.insert(_pos, _txt)
        code = "\n".join(_lines)

    # Constant folding on the generated Python: pure-literal arithmetic becomes a
    # literal, so e.g. 2 ** 100 costs nothing at run time.
    if _APL_FOLD:
        from core.runner.constfold import fold_code
        code = fold_code(code)

    code = restore(code, _literals)
    # Interpolation expressions are translated during restoration, so discover
    # imports once more after literals have been restored.
    return "\n".join(imports_for(code)) + "\n" + code

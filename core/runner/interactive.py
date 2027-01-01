"""REPL evaluation and optional standard-library line editing."""
import ast
import atexit
from .errors import did_you_mean
from pathlib import Path


#: Words of the language itself, offered by Tab next to the session's own names.
KEYWORDS = (
    "اطبع", "اطبع_بدون", "لو", "إذا", "والا", "والا_لو", "الا", "الا_لو", "لكل", "طالما", "ارجع",
    "توقف", "اكمل", "دالة", "صنف", "دالة_إنشاء", "فراغ", "ذات", "استورد", "من", "حاول", "امسك", "أخيراً",
    "في", "و", "أو", "ليس", "صواب", "خطأ", "لا_شيء", "المتغير", "اقرأ", "اكتب", "ادخل", "طول", "نص",
    # «استثناء» كلمة لغة: except كلمة تحكم في قلب اللغة، ومكتبة مابتقدرش تملكها.
    # المكتبة اللي كانت بتاخدها (fastapi) غيّرت كلمتها (tools/check_libraries.py
    # بيرفض أي كلمة مكتبة تطابق كلمة لغة).
    "عشري", "قائمة", "ارفع", "عالمي", "غير_محلي", "الا_لو", "استثناء",
)


def names(namespace):
    """Everything a user can type as a bare word here: language words and session names."""
    visible = {n for n in namespace if not n.startswith('_')}
    return sorted(visible | set(KEYWORDS))


_LIBRARY_WORDS = {}


def library_words(refresh=False):
    """{'words': [...], 'methods': [...]} from the installed libraries (read once per session)."""
    if _LIBRARY_WORDS and not refresh:
        return _LIBRARY_WORDS
    words, methods = set(), set()
    try:
        from core.libraries import registry
        for entry in list(registry.ENTRIES):
            try:
                mod = registry.module(entry)
                full = entry['name'].upper() + '_'
                for prefix in [full] + registry._short_prefixes(mod, full):
                    for suffix, table_suffix, opens_call in (
                            ('METHOD_PATTERN', 'METHODS', True), ('PROP_PATTERN', 'PROPS', False),
                            ('CONSTANT_PATTERN', 'CONSTANTS', False), ('PATTERN', 'FUNCS', True)):
                        table = getattr(mod, prefix + table_suffix, None)
                        if isinstance(table, dict):
                            (methods if table_suffix in ('METHODS', 'PROPS') else words).update(str(k) for k in table)
            except Exception:  # noqa: BLE001 - one broken library must not break completion
                continue  # nosec B112 - مكتبة مكسورة ماتوقفش الإكمال
    except Exception:  # noqa: BLE001
        pass
    _LIBRARY_WORDS.update(words=sorted(words), methods=sorted(methods))
    return _LIBRARY_WORDS


def method_words():
    from core.runner import patterns
    return sorted(set(patterns._METHOD_ALIASES) | set(patterns._ATTRIBUTE_ALIASES) | set(library_words()['methods']))


def completions(text, namespace):
    """Candidates for the word being typed: `ط` -> طالما, `ع` -> the session's names,
    installed library words, and after a dot the Arabic method names (`ق.أ` -> ق.أضف)."""
    if '.' in text:
        head, _, tail = text.rpartition('.')
        if tail and not tail[0].isascii():
            return [f'{head}.{m}' for m in method_words() if m.startswith(tail)]
        return None     # English attribute completion is left to rlcompleter
    pool = set(names(namespace)) | set(library_words()['words'])
    return sorted(n for n in pool if n.startswith(text))


HELP = """الطرفية التفاعلية:
  Tab         إكمال الكلمات: كلمات اللغة، وأسماء جلستك، وكلمات المكتبات المثبتة
  ق.<Tab>     بعد النقطة: الدوال العربية (أضف، تقسيم، ...) وكلمات المكتبات
  ↑ ↓         الأوامر السابقة (محفوظة بين الجلسات في ~/.apl_history)
  سطر بينتهي بـ ':'   يكمّل على أسطر لحد سطر فاضي
  خروج        للخروج (أو Ctrl+D)"""


def is_help(line):
    return line.strip() in ('?', 'مساعدة', '.مساعدة', 'help()')


def hint(error, namespace):
    """A "did you mean" line for a misspelled name or attribute, or ''."""
    import difflib
    if isinstance(error, NameError) and getattr(error, 'name', None):
        found = difflib.get_close_matches(error.name, names(namespace), n=1, cutoff=.6)
        return did_you_mean(found[0]) if found else ''
    if isinstance(error, AttributeError) and getattr(error, 'name', None) and getattr(error, 'obj', None) is not None:
        try:
            options = [n for n in dir(error.obj) if not n.startswith('_')]
        except Exception:
            return ''
        found = difflib.get_close_matches(error.name, options, n=1, cutoff=.6)
        return did_you_mean(found[0]) if found else ''
    return ''


def needs_more(text):
    """True while a bracket or a triple-quoted string is still open."""
    depth, quote, index = 0, None, 0
    while index < len(text):
        char = text[index]
        if quote:
            if char == '\\':
                index += 1
            elif text.startswith(quote, index):
                index += len(quote) - 1
                quote = None
        elif char == '#':
            while index < len(text) and text[index] != '\n':
                index += 1
        elif char in '"\'':
            quote = char * 3 if text.startswith(char * 3, index) else char
            index += len(quote) - 1
        elif char in '([{':
            depth += 1
        elif char in ')]}':
            depth -= 1
        index += 1
    return depth > 0 or (quote is not None and len(quote) == 3)


def configure(namespace):
    try:
        import readline
        import rlcompleter
        history = Path.home() / '.apl_history'
        try:
            readline.read_history_file(str(history))
        except OSError:
            # First run: there is no history file yet.
            pass
        readline.set_history_length(1000)
        fallback = rlcompleter.Completer(namespace)
        matches = []

        def complete(text, state):
            if state == 0:
                found = completions(text, namespace)
                matches[:] = found if found is not None else []
                if found is None:
                    matches.append(None)
            if matches and matches[0] is None:
                return fallback.complete(text, state)
            return matches[state] if state < len(matches) else None
        readline.set_completer(complete)
        readline.set_completer_delims(' \t\n`~!@#$%^&*()-=+[{]}\\|;:\'",<>/?')
        readline.parse_and_bind('tab: complete')

        def save():
            try:
                history.touch(mode=0o600, exist_ok=True)
                history.chmod(0o600)
                readline.write_history_file(str(history))
            except OSError:
                # History is best-effort: a read-only home must not break the REPL.
                pass
        atexit.register(save)
    except ImportError:
        pass  # Windows/minimal Python: evaluation still works.


def evaluate(source, namespace):
    from core.runner.compiler import transpile
    tree = ast.parse(transpile(source), filename='<repl>', mode='exec')
    expression = tree.body.pop() if tree.body and isinstance(tree.body[-1], ast.Expr) else None
    exec(compile(tree, '<repl>', 'exec'), namespace)
    if expression:
        value = eval(compile(ast.Expression(expression.value), '<repl>', 'eval'), namespace)
        if value is not None:
            print(repr(value))

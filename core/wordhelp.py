"""شرح كلمة واحدة: `عمار كلمة <كلمة>`.

كلمات APL جاية من المكتبات (45 ألف كلمة)، ومفيش طريقة تعرف الكلمة بتعمل إيه من غير
ما تفتح كود المكتبة. الأمر ده بيقرا جداول المكتبة المسطّبة، يلاقي الكلمة، ويقول:
المكتبة، الدالة البايثون اللي بترجم لها، توقيعها لو الحزمة متسطبة، ومثال نداء جاهز.
ولو الكلمة بتتعارض مع كلمة في اللغة بيقولها صريح.

مابيعدّلش أي حاجة ومابيسطّبش حاجة: لو المكتبة مش مسطبة بيقول الأمر اللي يسطّبها.
"""
from __future__ import annotations

import ast
import difflib

from core import library_collisions, library_words, word_counts, wordowner

TABLES = ("FUNCS", "CONSTS", "CONSTANTS", "METHODS", "PROPS")


def _entry(library):
    from core.libraries import registry
    for entry in registry.ENTRIES:
        if entry.get('name') == library or entry.get('module') == library:
            return entry
    return None


def rows(entry):
    """{اسم الجدول: {كلمة: الهدف البايثون}} من ملف المكتبة المسطّبة."""
    from core.libraries import registry
    try:
        source = registry.library_path(entry).read_text(encoding='utf-8')
        tree = ast.parse(source)
    except (OSError, KeyError, TypeError, SyntaxError, ValueError):
        return {}
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict):
            for assigned in node.targets:
                if not isinstance(assigned, ast.Name) or not assigned.id.endswith(TABLES):
                    continue
                pairs = {}
                for key, value in zip(node.value.keys, node.value.values):
                    if isinstance(key, ast.Constant) and isinstance(key.value, str) \
                            and isinstance(value, ast.Constant) and isinstance(value.value, str):
                        pairs[key.value] = value.value
                if pairs:
                    out[assigned.id] = pairs
    return out


def find(word, tables):
    """(اسم الجدول، الهدف) للكلمة، أو (None, None)."""
    for table, pairs in tables.items():
        if word in pairs:
            return table, pairs[word]
    return None, None


def signature_of(entry, target):
    """توقيع الدالة من الحزمة نفسها، أو None لو مش ممكن (حزمة ناقصة أو مش دالة)."""
    if not target:
        return None
    import importlib
    import inspect
    from core.libraries import registry
    try:
        registry.module(entry)          # يستورد ملف المكتبة نفسه، ومابيسطّبش حزم
    except Exception:  # noqa: BLE001 - حزمة ناقصة مش سبب يفشّل الأمر
        return None
    parts = target.split('.')
    for cut in range(len(parts), 0, -1):
        module_name, rest = '.'.join(parts[:cut]), parts[cut:]
        try:
            obj = importlib.import_module(module_name)
        except Exception:  # noqa: BLE001
            continue  # nosec B112 - بنجرّب أقصر اسم، واللي بيفشل استيراده بيتخطى
        try:
            for piece in rest:
                obj = getattr(obj, piece)
            return str(inspect.signature(obj))
        except (AttributeError, TypeError, ValueError):
            return None
    return None


def example(word, signature):
    """نداء جاهز من التوقيع: الوسايط المطلوبة بس."""
    if not signature:
        return word + '()'
    import inspect
    try:
        params = inspect.signature(eval('lambda ' + signature.strip('()') + ': None')).parameters
    except Exception:  # noqa: BLE001
        return word + '()'
    args = []
    for param in params.values():
        if param.kind in (param.VAR_POSITIONAL, param.VAR_KEYWORD) or param.default is not param.empty:
            continue
        if param.kind == param.KEYWORD_ONLY:
            args.append(param.name + '=None')
        else:
            args.append('قيمة')
    return word + '(' + '، '.join(args) + ')'


def explain(word, out=print):
    """يطبع شرح الكلمة. 0 لو لقيتها، 1 لو مش موجودة، 2 لو مفيش كلمة."""
    word = (word or '').strip()
    if not word:
        out('اكتب كلمة. مثال: عمار كلمة اقرأ_ملف')
        return 2
    library = library_words.library_for(word)
    installed_owners = wordowner.owners(word)
    if not library and installed_owners:
        # الكلمة مش في الخريطة المنشورة، بس مكتبة مسطبة بتعرّفها: نبدأ منها.
        library = installed_owners[0]['library']
        out(f'«{word}» مش في خريطة المكتبات المنشورة، بس مكتبة {library} المسطبة بتعرّفها.')
    if not library:
        close = difflib.get_close_matches(word, list(library_words.table()), n=3, cutoff=0.75)
        out(f'«{word}» مش كلمة معروفة في أي مكتبة منشورة.')
        if close:
            out('قريب منها: ' + '، '.join(close))
        out('جرّب: عمار بحث-كلمة ' + word)
        return 1
    out(f'«{word}» من مكتبة {library}.')
    entry = _entry(library)
    if entry is None:
        out(f'  المكتبة مش مسطبة. سطّبها بـ: عمار مكتبة تحميل {library}')
        out('  بعد التسطيب الأمر ده بيقول الدالة البايثون وتوقيعها ومثال نداء.')
        return 0
    tables = rows(entry)
    table, target = find(word, tables)
    if target:
        out(f'  في جدول {table} → {target}')
    else:
        out('  الكلمة في خريطة المكتبة لكن مش في جداولها المسطبة (نسخة أقدم أو أحدث).')
    source = '\n'.join(f'{name} = {pairs!r}' for name, pairs in tables.items())
    dead, _warn = library_collisions.collisions(source) if source else ([], [])
    if word in dead:
        out('  تحذير: اللغة نفسها فيها الكلمة دي، فاللغة بتكسب ونداء المكتبة مش بيوصل.')
    wordowner.explain(word, out)
    sig = signature_of(entry, target)
    if sig:
        out(f'  التوقيع: {word}{sig}')
        out(f'  مثال: {example(word, sig)}')
    elif target:
        out('  التوقيع مش متاح (الحزمة اللي بتلفها المكتبة مش مسطبة، أو الهدف مش دالة).')
        out(f'  مثال: {word}()')
    out(f'  كود المكتبة: https://github.com/AmmarBasha2011/apl-{library}')
    # العدّ قبل السؤال الحالي: صفر معناه إن دي أول مرة، وغير كده بنحسبها معاهم.
    previous = word_counts.count(word)
    word_counts.bump(word)
    out(word_counts.line(word, previous))
    return 0


def main(argv):
    if any(item in ('--الأكثر', '--الاكثر', '--top') for item in argv):
        return word_counts.report()
    words = [item for item in argv if not item.startswith('-')]
    if not words:
        print('الاستخدام: عمار كلمة <كلمة>')
        return 2
    return explain(words[0])

"""Optional type checking before running: `عمار فحص-أنواع ملف.apl` (apl types file.apl).

Type hints are optional. Where a program writes them, this checks what can be known
without running it: a literal passed to a hinted parameter, a literal returned from
a hinted function, and a literal assigned to a hinted variable. Names whose type is
not obvious are skipped, so a report is a real mismatch, never a guess.
Supported hints: int, float, str, bool, list, dict, tuple, set (and None).
"""
from __future__ import annotations

import ast

from core.runner.debugger import _apl_line, line_map

_KINDS = {'int': int, 'float': float, 'str': str, 'bool': bool, 'list': list, 'dict': dict,
          'tuple': tuple, 'set': set}
_AR = {'int': 'رقم صحيح', 'float': 'رقم عشري', 'str': 'نص', 'bool': 'منطقي', 'list': 'قائمة',
       'dict': 'قاموس', 'tuple': 'مجموعة ثابتة', 'set': 'مجموعة', 'None': 'لا شيء'}


def _hint(node):
    """The type a hint names, 'none' for None, or None when we do not check it."""
    if isinstance(node, ast.Constant) and node.value is None:
        return type(None)
    if isinstance(node, ast.Name) and node.id in _KINDS:
        return _KINDS[node.id]
    return None


def _literal(node):
    """Type of an obvious literal, or None when it is not obvious."""
    if isinstance(node, ast.Constant):
        return type(node.value) if node.value is not Ellipsis else None
    if isinstance(node, ast.JoinedStr):
        return str
    if isinstance(node, ast.List) or isinstance(node, ast.ListComp):
        return list
    if isinstance(node, ast.Dict) or isinstance(node, ast.DictComp):
        return dict
    if isinstance(node, ast.Tuple):
        return tuple
    if isinstance(node, ast.Set):
        return set
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        inner = _literal(node.operand)
        return inner if inner in (int, float) else None
    return None


def _ok(actual, wanted):
    if actual is wanted:
        return True
    return wanted is float and actual is int      # an int is fine where a float is wanted


def _name(kind):
    key = kind.__name__ if isinstance(kind, type) else kind
    key = 'None' if key == 'NoneType' else key
    return f"{_AR.get(key, key)} ({key})"


def check(compilation, source: str):
    """List of (apl_line, message), sorted by line."""
    tree = ast.parse(compilation.python)
    mapping = line_map(compilation.python)
    found = {}

    def add(node, message):
        found.setdefault((_apl_line(mapping, node.lineno), message), None)

    functions = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.setdefault(node.name, []).append(node)
    # a name defined twice is ambiguous: only check functions defined once
    functions = {k: v[0] for k, v in functions.items() if len(v) == 1}

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.returns is not None:
            wanted = _hint(node.returns)
            if wanted is None:
                continue
            for inner in ast.walk(node):
                if isinstance(inner, ast.Return) and inner.value is not None:
                    actual = _literal(inner.value)
                    if actual is not None and not _ok(actual, wanted):
                        add(inner, f"الدالة {node.name} المفروض ترجّع {_name(wanted)} لكنها بترجّع {_name(actual)}")
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            wanted = _hint(node.annotation)
            actual = _literal(node.value)
            if wanted is not None and actual is not None and not _ok(actual, wanted):
                target = ast.unparse(node.target)
                add(node, f"المتغير {target} معرّف كـ {_name(wanted)} لكن القيمة {_name(actual)}")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in functions:
            fn = functions[node.func.id]
            params = [a for a in fn.args.args if a.arg not in ('self', 'cls')] if fn.args.args else []
            if fn.args.args and fn.args.args[0].arg in ('self', 'cls'):
                continue
            for arg, param in zip(node.args, params):
                wanted = _hint(param.annotation) if param.annotation is not None else None
                actual = _literal(arg)
                if wanted is not None and actual is not None and not _ok(actual, wanted):
                    add(node, f"الدالة {fn.name}: المعامل {param.arg} المفروض {_name(wanted)} لكن اتبعت {_name(actual)}")
            by_name = {a.arg: a for a in fn.args.args + fn.args.kwonlyargs}
            for keyword in node.keywords:
                param = by_name.get(keyword.arg)
                if param is None or param.annotation is None:
                    continue
                wanted, actual = _hint(param.annotation), _literal(keyword.value)
                if wanted is not None and actual is not None and not _ok(actual, wanted):
                    add(node, f"الدالة {fn.name}: المعامل {param.arg} المفروض {_name(wanted)} لكن اتبعت {_name(actual)}")
    return sorted(found)

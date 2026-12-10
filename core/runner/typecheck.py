"""Optional type checking before running: `عمار فحص-أنواع ملف.apl` (apl types file.apl).

Type hints are optional. Where a program writes them, this checks what can be known
without running it: a value passed to a hinted parameter, a value returned from a
hinted function, and a value assigned to a hinted variable. The value does not have
to be a literal: the checker follows variables from their annotated or literal
assignment, and works out the type of simple expressions (`أ + ب`, `"س" * 3`,
`طول(ق)`, `س > 1`). Anything it cannot work out is skipped, so a report is a real
mismatch, never a guess.

If mypy is installed (`عمار مكتبة تحميل apl-mypy` brings it in), the file is also
run through it, and its findings are reported on the APL line they belong to.
Supported hints: int, float, str, bool, list, dict, tuple, set (and None).
"""
from __future__ import annotations

import ast
import os
import shlex
import subprocess
import sys
import tempfile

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


#: type of a builtin call whose result is obvious
_CALLS = {'len': int, 'int': int, 'float': float, 'str': str, 'bool': bool, 'list': list,
          'dict': dict, 'set': set, 'tuple': tuple, 'sorted': list, 'reversed': list,
          'chr': str, 'ord': int, 'abs': None, 'round': None, 'sum': None, 'min': None,
          'max': None}

_ARITH = {ast.Add, ast.Sub, ast.Mult, ast.FloorDiv, ast.Mod, ast.Pow}


def _numeric(node, types):
    """Type of an arithmetic node, or None when it is not obviously that."""
    left, right = _infer(node.left, types), _infer(node.right, types)
    if isinstance(node.op, ast.Div):
        return float if {left, right} <= {int, float} and left and right else None
    if isinstance(node.op, ast.Mult):
        if left is str and right is int or left is int and right is str:
            return str
        if left is list and right is int or left is int and right is list:
            return list
    if left in (int, float) and right in (int, float):
        return float if float in (left, right) else int
    if left is str and right is str and isinstance(node.op, ast.Add):
        return str
    if left is list and right is list and isinstance(node.op, ast.Add):
        return list
    return None


def _infer(node, types):
    """Type of a node when it can be known without running, else None.

    `types` maps variable names to the types the file already gave them.
    """
    literal = _literal(node)
    if literal is not None:
        return literal
    if isinstance(node, ast.Name):
        return types.get(node.id)
    if isinstance(node, ast.BinOp):
        return _numeric(node, types)
    if isinstance(node, (ast.Compare, ast.BoolOp)):
        return bool
    if isinstance(node, ast.UnaryOp):
        if isinstance(node.op, ast.Not):
            return bool
        return _infer(node.operand, types)
    if isinstance(node, ast.IfExp):
        first, second = _infer(node.body, types), _infer(node.orelse, types)
        return first if first is second else None
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        known = _CALLS.get(node.func.id, 'skip')
        if known is not None and known != 'skip':
            return known
        if known is None and node.args:                 # abs, round, min, max, sum
            return _infer(node.args[0], types)
    return None


def known_types(tree):
    """Variable types the file states itself: annotations, and plain literal assignments.

    A name given two different types is dropped: ambiguous is not known.
    """
    types = {}
    ambiguous = set()
    for node in ast.walk(tree):
        name = value = None
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            name, value = node.target.id, _hint(node.annotation)
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name, value = node.targets[0].id, _literal(node.value)
        if name is None or value is None:
            continue
        if name in types and types[name] is not value:
            ambiguous.add(name)
        types[name] = value
    return {name: kind for name, kind in types.items() if name not in ambiguous}


def function_types(fn, types):
    """Module types, plus this function's own parameters, which shadow them."""
    local = dict(types)
    for param in fn.args.args + fn.args.kwonlyargs:
        local.pop(param.arg, None)
        hinted = _hint(param.annotation) if param.annotation is not None else None
        if hinted is not None:
            local[param.arg] = hinted
    return local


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

    types = known_types(tree)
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
            inside = function_types(node, types)
            for inner in ast.walk(node):
                if isinstance(inner, ast.Return) and inner.value is not None:
                    actual = _infer(inner.value, inside)
                    if actual is not None and not _ok(actual, wanted):
                        add(inner, f"الدالة {node.name} المفروض ترجّع {_name(wanted)} لكنها بترجّع {_name(actual)}")
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            wanted = _hint(node.annotation)
            actual = _infer(node.value, types)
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
                actual = _infer(arg, types)
                if wanted is not None and actual is not None and not _ok(actual, wanted):
                    add(node, f"الدالة {fn.name}: المعامل {param.arg} المفروض {_name(wanted)} لكن اتبعت {_name(actual)}")
            by_name = {a.arg: a for a in fn.args.args + fn.args.kwonlyargs}
            for keyword in node.keywords:
                param = by_name.get(keyword.arg)
                if param is None or param.annotation is None:
                    continue
                wanted, actual = _hint(param.annotation), _infer(keyword.value, types)
                if wanted is not None and actual is not None and not _ok(actual, wanted):
                    add(node, f"الدالة {fn.name}: المعامل {param.arg} المفروض {_name(wanted)} لكن اتبعت {_name(actual)}")
    return sorted(found)


#: سطر mypy زي: /tmp/x.py:3:5: error: Incompatible return value type
_MYPY_LINE = __import__('re').compile(r'^(?P<file>.+?):(?P<line>\d+):(?P<col>\d+:)?\s*'
                                      r'(?P<kind>error|warning):\s*(?P<text>.+)$')


def mypy_command():
    """(الأمر، None) لو mypy متاح، أو (None، السبب) لو مش متاح.

    `APL_MYPY` بيسمح بتحديد أمر تاني (مسار mypy مخصص، أو mypy جوه بيئة تانية).
    """
    custom = (os.environ.get('APL_MYPY') or '').strip()
    if custom:
        # على ويندوز المسارات فيها \، والتقسيم بنمط POSIX بيعتبرها escapes فتتكسر.
        return shlex.split(custom, posix=os.name != 'nt'), None
    import importlib.util
    if importlib.util.find_spec('mypy') is None:
        return None, 'مش مسطّب'
    return [sys.executable, '-m', 'mypy'], None


def run_mypy(compilation):
    """يشغّل mypy على الكود المترجم ويرجّع (الملاحظات، حالة).

    الملاحظات [(سطر APL، النص)]، والحالة سطر قصير يتطبع للمستخدم، أو '' لو mypy
    مش متاح (الفحص الداخلي بيفضل شغّال لوحده).
    """
    command, reason = mypy_command()
    if command is None:
        return [], ''
    mapping = line_map(compilation.python)
    handle = tempfile.NamedTemporaryFile('w', suffix='.py', delete=False, encoding='utf-8')
    try:
        handle.write(compilation.python)
        handle.close()
        done = subprocess.run(command + ['--no-error-summary', '--no-color-output',
                                         '--ignore-missing-imports', handle.name],
                              capture_output=True, text=True, encoding='utf-8', timeout=180)
    except (OSError, subprocess.SubprocessError) as error:
        return [], f'mypy: مش قادر أشغّله ({error.__class__.__name__})'
    finally:
        try:
            os.unlink(handle.name)
        except OSError:
            pass
    found = []
    for line in (done.stdout + done.stderr).splitlines():
        match = _MYPY_LINE.match(line.strip())
        if not match:
            continue
        number = int(match.group('line'))
        found.append((_apl_line(mapping, number), f"mypy: {match.group('text').strip()}"))
    found.sort()
    if found:
        return found, f'mypy: {len(found)} ملاحظة'
    return [], 'mypy: تمام'

"""A small linter for APL programs: finds likely mistakes without running them.

    عمار فحص-الجودة ملف.apl      (apl lint file.apl)

It looks at the translated program but reports APL lines and APL words. Every
rule here is a real mistake or a near-certain one, so a clean file prints
nothing: unused imports and variables, code after return/break, a function
defined twice, a mutable default value, and comparing with None using ==.
"""
from __future__ import annotations

import ast

from core.runner.debugger import _apl_line, line_map

RULES = {
    'unused-import': 'الاستيراد ده مش مستخدم: {name}',
    'unused-variable': 'المتغير ده بياخد قيمة ومش بيتقرا أبداً: {name}',
    'unused-variable-top': 'المتغير {name} على مستوى الملف بياخد قيمة ومش بيتقرا في الملف ده',
    'unreachable': 'الكود ده عمره ما هيتنفذ (بعد ارجع/توقف/اكمل/ارفع)',
    'duplicate-function': 'الدالة {name} متعرفة مرتين، التانية بتمسح الأولى',
    'mutable-default': 'قيمة افتراضية قابلة للتغيير في {name}: بتتشارك بين كل الاستدعاءات',
    'none-compare': 'قارن مع None بـ "هو" مش "==" (س هو None)',
}


def _names_used(tree):
    used = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            used.add(node.id)
        elif isinstance(node, ast.Attribute):
            base = node
            while isinstance(base, ast.Attribute):
                base = base.value
            if isinstance(base, ast.Name):
                used.add(base.id)
    return used


def _blocks(tree):
    for node in ast.walk(tree):
        for field in ('body', 'orelse', 'finalbody'):
            block = getattr(node, field, None)
            if isinstance(block, list) and block and isinstance(block[0], ast.stmt):
                yield block
        if isinstance(node, ast.Try):
            for handler in node.handlers:
                yield handler.body


def lint(compilation, source: str):
    """List of (apl_line, rule, message), sorted by line."""
    tree = ast.parse(compilation.python)
    mapping = line_map(compilation.python)
    lines = source.split('\n')
    found = {}

    def add(node, rule, **info):
        line = _apl_line(mapping, node.lineno)
        found.setdefault((line, rule, tuple(sorted(info.items()))), RULES[rule].format(**info))

    used = _names_used(tree)
    # __all__-style re-exports and generated code are not the user's.
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            apl_line = _apl_line(mapping, node.lineno)
            text = lines[apl_line - 1] if 0 < apl_line <= len(lines) else ''
            if 'استورد' not in text and 'import' not in text:
                continue    # added by a library, not written by the user
            for alias in node.names:
                name = (alias.asname or alias.name).split('.')[0]
                if name != '*' and name not in used:
                    add(node, 'unused-import', name=name)

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith('_apl'):
            loaded = {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
            declared = {name for n in ast.walk(node) if isinstance(n, (ast.Global, ast.Nonlocal)) for name in n.names}
            for stmt in ast.walk(node):
                if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
                    name = stmt.targets[0].id
                    if name not in loaded and name not in declared and not name.startswith('_'):
                        add(stmt, 'unused-variable', name=name)
            for default in [*node.args.defaults, *node.args.kw_defaults]:
                if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                    add(default, 'mutable-default', name=node.name)
        if isinstance(node, ast.Compare):
            for op, right in zip(node.ops, node.comparators):
                if isinstance(op, (ast.Eq, ast.NotEq)) and isinstance(right, ast.Constant) and right.value is None:
                    add(node, 'none-compare')

    # متغيرات مستوى الملف: نفس القاعدة، بس الرسالة بتقول إن الحساب في الملف ده،
    # لأن ملف تاني ممكن يستورد الملف ويقرا المتغير.
    star_import = any(isinstance(n, ast.ImportFrom) and any(a.name == '*' for a in n.names)
                      for n in tree.body)
    if not star_import:
        for node in tree.body:
            if (isinstance(node, ast.Assign) and len(node.targets) == 1
                    and isinstance(node.targets[0], ast.Name)):
                name = node.targets[0].id
                if name not in used and not name.startswith('_'):
                    add(node, 'unused-variable-top', name=name)

    for block in _blocks(tree):
        seen = {}
        for index, stmt in enumerate(block):
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)) and not stmt.name.startswith('_apl'):
                if stmt.name in seen and not stmt.decorator_list:
                    add(stmt, 'duplicate-function', name=stmt.name)
                seen[stmt.name] = stmt
            if isinstance(stmt, (ast.Return, ast.Raise, ast.Break, ast.Continue)) and index + 1 < len(block):
                add(block[index + 1], 'unreachable')

    return sorted((line, rule, message) for (line, rule, _), message in found.items())

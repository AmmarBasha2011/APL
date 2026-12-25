#!/usr/bin/env python3
"""مسح: فين الكود بيبني مسار من قيمة مش باراميتر ومش ثابت على مستوى الوحدة.

ده مش بوابة. ده مسح بيسأل سؤال واحد على المستودع كله:

    Path(<حاجة>) / <حاجة> / os.path.join(...) / open(<حاجة>)
    حيث <حاجة> مش باراميتر للدالة، ومش اسم على مستوى الوحدة، ومش ثابت

النسخة المقلوبة من قاعدة CLAIMS: القاعدة الحالية قايمة أسماء ممنوعة (name,
entry, module, library, lib, item, word, package, filename)، فأي اسم تاني
بيفوت. دي بتبص على الشكل نفسه: من فين القيمة جاية.

الاستخدام:
    python tools/survey_paths.py [--root .] [--json]
"""
from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8', errors='replace')

SKIP = {'.git', '__pycache__', 'node_modules', 'build', 'dist', '.venv', 'venv', 'site-packages'}
PATH_CALLS = {'Path', 'PurePath', 'PosixPath', 'WindowsPath'}
JOIN_CALLS = {'join'}
OPEN_CALLS = {'open'}
MODULE_NAMES = {'os.path.join', 'os.path.abspath', 'os.path.realpath'}


def dotted(node):
    """الاسم الكامل لنداء، زي os.path.join، أو '' لو مش اسم بسيط."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = dotted(node.value)
        return f'{base}.{node.attr}' if base else node.attr
    return ''


def module_names(tree):
    """أسماء على مستوى الوحدة: تعيينات، دوال، كلاسات، استيرادات، معاملات ثابتة."""
    names = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                for item in ast.walk(target):
                    if isinstance(item, ast.Name):
                        names.add(item.id)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                names.add((alias.asname or alias.name).split('.')[0])
        elif isinstance(node, ast.Try):
            for inner in ast.walk(node):
                if isinstance(inner, (ast.Assign, ast.AnnAssign, ast.Import, ast.ImportFrom)):
                    for item in ast.walk(inner):
                        if isinstance(item, ast.Name):
                            names.add(item.id)
    return names


class Scope(ast.NodeVisitor):
    """بيمشي على دالة دالة، وبيجمع الباراميترات المحلية في كل مستوى."""

    def __init__(self, path, names, findings):
        self.path = path
        self.names = names
        self.findings = findings
        self.stack = [set()]
        self.source = ''

    def visit_FunctionDef(self, node):
        params = {arg.arg for arg in node.args.args + node.args.kwonlyargs}
        for inner in ast.walk(node):
            if isinstance(inner, ast.Name) and isinstance(inner.ctx, (ast.Store, ast.Del)):
                params.add(inner.id)
            elif isinstance(inner, ast.arg):
                params.add(inner.arg)
        params |= {arg.arg for arg in getattr(node.args, 'posonlyargs', [])}
        if node.args.vararg:
            params.add(node.args.vararg.arg)
        if node.args.kwarg:
            params.add(node.args.kwarg.arg)
        params.add('self')
        params.add('cls')
        self.stack.append(params)
        self.generic_visit(node)
        self.stack.pop()

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Lambda(self, node):
        self.stack.append({arg.arg for arg in node.args.args})
        self.generic_visit(node)
        self.stack.pop()

    def known(self, name):
        for frame in reversed(self.stack):
            if name in frame:
                return True
        return (name in self.names or name.isupper()
                or name.startswith('__') and name.endswith('__'))

    def record(self, node, call, argument):
        if not isinstance(argument, ast.Name):
            return
        if self.known(argument.id):
            return
        self.findings.append({
            'path': str(self.path),
            'line': getattr(node, 'lineno', 0),
            'call': call,
            'value': argument.id,
            'source': ast.get_source_segment(self.source, node) or '',
        })

    def visit_Call(self, node):
        name = dotted(node.func)
        last = name.split('.')[-1]
        if last in PATH_CALLS and node.args:
            self.record(node, last, node.args[0])
        elif last in JOIN_CALLS and len(node.args) > 1:
            for argument in node.args[1:]:
                self.record(node, 'join', argument)
        elif last in OPEN_CALLS and node.args:
            self.record(node, 'open', node.args[0])
        self.generic_visit(node)


def scan_file(path, root):
    try:
        text = path.read_text(encoding='utf-8')
        tree = ast.parse(text)
    except (OSError, SyntaxError, UnicodeDecodeError):
        return []
    findings = []
    visitor = Scope(path.relative_to(root), module_names(tree), findings)
    visitor.source = text
    visitor.visit(tree)
    return findings


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', default='.')
    parser.add_argument('--json', action='store_true')
    options = parser.parse_args()
    root = Path(options.root).resolve()
    findings = []
    for path in sorted(root.rglob('*.py')):
        if SKIP & set(path.relative_to(root).parts):
            continue
        findings.extend(scan_file(path, root))
    if options.json:
        print(json.dumps(findings, ensure_ascii=False, indent=1))
        return 0
    print(f'مواضع: {len(findings)}')
    for item in findings:
        print(f'{item["path"]}:{item["line"]}  {item["call"]}({item["value"]})  {item["source"][:90]}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

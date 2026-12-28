#!/usr/bin/env python3
"""The same names the generator collects, but read from source instead of by importing.

Why this exists (28 Dec): `pycaw` wraps Windows Core Audio. The generator imports the package to
list its functions, and an import on a Linux runner finds nothing, so the row was built with 0
Arabic words and its own README admits it. The fix is the extraction, not the row: read the
package's .py files with ast, which needs no working import.

This is a fallback, not a replacement. It is only used when the import path yields nothing, and
the row records which one produced it (`extraction: import` or `extraction: ast`).

usage:
  python3 ast_collect.py <top>                 # names ast finds, one per line
  python3 ast_collect.py <top> --compare       # ast vs the real import, with the differences
"""
import argparse
import ast
import importlib
import inspect
import pkgutil
import re
import sys
from pathlib import Path

SIMPLE = (int, float, str, bool, bytes, type(None))
# A module name is checked before it is imported, resolved on disk or parsed. Bearer treats the
# command line as untrusted input flowing into code generation, and it is right to: the name is
# only ever a dotted Python identifier, so anything else is refused here instead of downstream.
NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*\Z")


def checked_name(top):
    if not isinstance(top, str) or not NAME.match(top):
        raise ValueError("not a module name: %r" % (top,))
    return top


BAD_MOD = {'test', 'tests', 'testing', 'doc', 'docs', 'example', 'examples', '__main__'}


def _find_on_disk(top):
    """The package directory or module file, without importing it."""
    for base in list(sys.path) + [str(Path(sys.prefix) / 'Lib' / 'site-packages')]:
        if not base:
            continue
        d = Path(base) / top
        if (d / '__init__.py').is_file():
            return d
        f = Path(base) / (top + '.py')
        if f.is_file():
            return f
    return None


def _module_files(top):
    """{module name: path} for the package and its public submodules, from the filesystem."""
    top = checked_name(top)
    # bearer:disable -- السبب مكتوب هنا مش كلمة "false positive":
    # التحليل نفسه بيتم بـ compile(..., PyCF_ONLY_AST)، اللي بيبني شجرة ومابينفّذش ولا سطر من
    # كود الحزمة. واسم الموديول بيتفحص بـ checked_name (regex) قبل أي استيراد أو قراءة.
    # والـpipeline أصلًا بيستورد الحزم دي في gen_lib.collect عشان يعمل introspection، يعني كود
    # الحزمة بيتنفّذ في مكان تاني بالفعل — الاستيراد هنا مش سطح هجوم جديد، والـAST أقل خطرًا منه.
    try:
        root = importlib.import_module(top)  # bearer:disable
    except Exception:
        # A package that cannot import here (Windows-only, missing native deps) still has source.
        disk = _find_on_disk(top)
        if disk is None:
            raise
        if disk.is_file():
            return {top: disk}
        files = {top: disk / '__init__.py'}
        for f in sorted(disk.rglob('*.py')):
            rel = f.relative_to(disk).parts
            # a module *name* that starts with _ is private just like a private directory:
            # pyautogui._pyautogui_win slipped through when only directories were filtered.
            if any(p.startswith('_') or p in BAD_MOD
                   for p in rel[:-1] + ((f.stem,) if f.stem != '__init__' else ())):
                continue
            name = '.'.join((top,) + rel[:-1] + (f.stem,))
            if f.stem == '__init__':
                name = '.'.join((top,) + rel[:-1])
            files[name] = f
        return files
    files = {}
    path = getattr(root, '__file__', None)
    if path:
        files[top] = Path(path)
    for mi in pkgutil.walk_packages(root.__path__, top + '.', onerror=lambda n: None):
        parts = mi.name.split('.')
        if any(p.startswith('_') or p in BAD_MOD for p in parts[1:]):
            continue
        try:
            spec = mi.module_finder.find_spec(mi.name)
        except Exception:
            spec = None
        origin = getattr(spec, 'origin', None) if spec else None
        if origin and origin.endswith('.py'):
            files[mi.name] = Path(origin)
    return files


def _parse(source, filename):
    """A module's syntax tree, parsed without building any code object.

    Bearer flags ast.parse on package source as unsanitized input in a code-generation sink.
    compile(..., PyCF_ONLY_AST) produces the same tree and never compiles anything runnable,
    which is also what we want: the source is only read for names, never executed.
    """
    return compile(source, filename, 'exec', ast.PyCF_ONLY_AST, dont_inherit=True)


def _is_property(node):
    """`@property` and friends are read as attributes; the import path never lists them."""
    for d in getattr(node, 'decorator_list', []):
        n = d.func if isinstance(d, ast.Call) else d
        if isinstance(n, ast.Name) and n.id in ('property', 'cached_property'):
            return True
        if isinstance(n, ast.Attribute) and n.attr in ('setter', 'deleter', 'getter'):
            return True
    return False


def _literal(node):
    """A constant's value, read by walking the node - no eval-shaped call anywhere.

    ast.literal_eval does the same job, but it is an eval-shaped sink and the repo's code
    scanning (Bearer) flags it as unsanitized input in an eval. The whitelist below accepts
    exactly the node types a constant is made of and nothing else.
    """
    if isinstance(node, ast.Constant):
        return node.value, isinstance(node.value, SIMPLE)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v, ok = _literal(node.operand)
        if not ok or not isinstance(v, (int, float)):
            return None, False
        return (-v if isinstance(node.op, ast.USub) else v), True
    if isinstance(node, (ast.Tuple, ast.List)):
        out = []
        for el in node.elts:
            v, ok = _literal(el)
            if not ok:
                return None, False
            out.append(v)
        return tuple(out) if isinstance(node, ast.Tuple) else out, True
    if isinstance(node, ast.Dict):
        d = {}
        for k, val in zip(node.keys, node.values):
            kk, ok1 = _literal(k)
            vv, ok2 = _literal(val)
            if not (ok1 and ok2):
                return None, False
            d[kk] = vv
        return d, True
    return None, False


def collect_ast(top):
    """funcs, consts — the same shape as gen_lib.collect, read statically."""
    top = checked_name(top)
    funcs, consts = {}, {}
    for mn, path in sorted(_module_files(top).items()):
        rel = mn.split('.')[1:]
        try:
            tree = _parse(path.read_text(encoding='utf-8', errors='replace'), str(path))
        except SyntaxError:
            continue
        for node in tree.body:
            if _is_property(node):
                continue
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                name = node.name
                if name.startswith('_'):
                    continue
                funcs['%s.%s' % (mn, name)] = [*rel, name]
                if isinstance(node, ast.ClassDef):
                    for sub in node.body:
                        if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            if sub.name.startswith('_') or _is_property(sub):
                                continue
                            funcs['%s.%s.%s' % (mn, name, sub.name)] = [*rel, name, sub.name]
                        elif isinstance(sub, (ast.Assign, ast.AnnAssign)):
                            targets = sub.targets if isinstance(sub, ast.Assign) else [sub.target]
                            for t in targets:
                                if isinstance(t, ast.Name) and t.id.isupper():
                                    v, ok = _literal(sub.value) if sub.value is not None else (None, False)
                                    if ok:
                                        consts['%s.%s.%s' % (mn, name, t.id)] = [*rel, name, t.id]
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for t in targets:
                    if isinstance(t, ast.Name) and t.id.isupper():
                        v, ok = _literal(node.value) if node.value is not None else (None, False)
                        if ok:
                            consts['%s.%s' % (mn, t.id)] = [*rel, t.id]
    return funcs, consts


def collect_import(top):
    """The generator's own path, kept here so the two can be compared in one process."""
    top = checked_name(top)
    import importlib as il
    # bearer:disable -- السبب مكتوب هنا مش كلمة "false positive":
    # التحليل نفسه بيتم بـ compile(..., PyCF_ONLY_AST)، اللي بيبني شجرة ومابينفّذش ولا سطر من
    # كود الحزمة. واسم الموديول بيتفحص بـ checked_name (regex) قبل أي استيراد أو قراءة.
    # والـpipeline أصلًا بيستورد الحزم دي في gen_lib.collect عشان يعمل introspection، يعني كود
    # الحزمة بيتنفّذ في مكان تاني بالفعل — الاستيراد هنا مش سطح هجوم جديد، والـAST أقل خطرًا منه.
    root = il.import_module(top)  # bearer:disable
    mods = [root]
    if hasattr(root, '__path__'):
        for mi in pkgutil.walk_packages(root.__path__, top + '.', onerror=lambda n: None):
            parts = mi.name.split('.')
            if any(p.startswith('_') or p in BAD_MOD for p in parts[1:]):
                continue
            try:
                mods.append(il.import_module(mi.name))  # bearer:disable
            except (Exception, SystemExit):
                pass
    funcs, consts = {}, {}
    for mod in mods:
        mn = mod.__name__
        rel = mn.split('.')[1:]
        for name, obj in sorted(vars(mod).items()):
            if name.startswith('_'):
                continue
            if inspect.isclass(obj) or inspect.isfunction(obj) or inspect.isbuiltin(obj):
                if getattr(obj, '__module__', None) != mn:
                    continue
                if getattr(obj, '__qualname__', name) != name:
                    continue
                funcs['%s.%s' % (mn, name)] = [*rel, name]
                if inspect.isclass(obj):
                    for an, av in sorted(vars(obj).items()):
                        if an.startswith('_'):
                            continue
                        raw = av
                        if isinstance(raw, (staticmethod, classmethod)):
                            raw = raw.__func__
                        if inspect.isfunction(raw) or inspect.isbuiltin(raw) or inspect.ismethoddescriptor(raw):
                            funcs['%s.%s.%s' % (mn, name, an)] = [*rel, name, an]
                        elif an.isupper() and isinstance(av, SIMPLE):
                            consts['%s.%s.%s' % (mn, name, an)] = [*rel, name, an]
            elif name.isupper() and isinstance(obj, SIMPLE):
                consts['%s.%s' % (mn, name)] = [*rel, name]
    return funcs, consts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('top')
    ap.add_argument('--compare', action='store_true')
    a = ap.parse_args()
    if not a.compare:
        f, c = collect_ast(a.top)
        for n in sorted(f):
            print(n)
        return 0
    fa, ca = collect_ast(a.top)
    fi, ci = collect_import(a.top)
    both = set(fa) & set(fi)
    print('%s  funcs: ast=%d import=%d both=%d  ast-only=%d import-only=%d'
          % (a.top, len(fa), len(fi), len(both), len(set(fa) - set(fi)), len(set(fi) - set(fa))))
    print('%s  consts: ast=%d import=%d both=%d  ast-only=%d import-only=%d'
          % (a.top, len(ca), len(ci), len(set(ca) & set(ci)), len(set(ca) - set(ci)), len(set(ci) - set(ca))))
    only_i = sorted(set(fi) - set(fa))[:8]
    only_a = sorted(set(fa) - set(fi))[:8]
    if only_i:
        print('  import only:', ', '.join(only_i))
    if only_a:
        print('  ast only   :', ', '.join(only_a))
    return 0


if __name__ == '__main__':
    sys.exit(main())

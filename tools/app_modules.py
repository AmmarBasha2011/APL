"""Modules the frozen executable must bundle for the companion apps.

core/apps/__init__.py starts apps with importlib, so PyInstaller cannot see
them. Derive the list from the tree, so it cannot drift.
"""
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APPS = ROOT / 'core' / 'apps'


def app_modules():
    """Every core.apps module in the tree, plus the package itself."""
    names = ['core.apps']
    names += ['core.apps.' + p.stem for p in sorted(APPS.glob('*.py')) if p.stem != '__init__']
    return names


def imported_modules():
    """Every module the apps import, including imports inside functions."""
    found = set()
    for path in sorted(APPS.glob('*.py')):
        tree = ast.parse(path.read_text(encoding='utf-8'))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                found.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                found.add(node.module)
    return sorted(found)


def hidden_imports():
    """Hidden imports for the apps: the app modules and what they import."""
    stdlib = getattr(sys, 'stdlib_module_names', None)
    extra = []
    for name in imported_modules():
        top = name.split('.')[0]
        if name.startswith('core.') or (stdlib is not None and top in stdlib):
            extra.append(name)
    return sorted(set(app_modules()) | set(extra))

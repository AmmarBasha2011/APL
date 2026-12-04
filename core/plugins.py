"""ملحقات عمار: أوامر بتضيفها انت من غير ما تعدّل اللغة.

الملحق ملف بايثون واحد في `~/.apl/plugins` (أو `$APL_HOME/plugins`):

    # ~/.apl/plugins/تحية.py
    الاسم = "تحية"
    الوصف = "أمر ترحيب بسيط"

    def تحية(argv):
        print("أهلاً " + (" ".join(argv) or "يا صاحبي"))
        return 0

    الأوامر = {"تحية": تحية, "hello": تحية}

`عمار تحية` بيشغّل الأمر، و`عمار إضافة قائمة` بيوري الملحقات وأوامرها،
و`عمار إضافة ثبت ملف.py` بينسخه في المجلد، و`عمار إضافة احذف اسم` بيشيله.

الملحق كود بايثون بيشتغل بصلاحيات المستخدم، فمتثبّتش ملحق مش عارفه. اللغة
بتقرا المجلد ده بس، مش مجلد المشروع، عشان تشغيل مشروع حد تاني ميشغّلش كود
بالغلط.
"""
from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path
from core.homedir import home as _user_home


def folder() -> Path:
    """مجلد الملحقات (بيتعمل لو مش موجود)."""
    import os
    base = Path(os.environ.get('APL_HOME') or (_user_home() / '.apl'))
    path = base / 'plugins'
    path.mkdir(parents=True, exist_ok=True)
    return path


class Plugin:
    """ملحق واحد: اسمه، ملفه، أوامره، ولو فيه مشكلة إيه هي."""

    def __init__(self, name, path, commands=None, description='', error=''):
        self.name = name
        self.path = path
        self.commands = commands or {}
        self.description = description
        self.error = error

    @property
    def ok(self):
        return not self.error


def _load(path: Path) -> Plugin:
    """يحمّل ملف ملحق. أي مشكلة بتترجع في الملحق نفسه مش بتوقف عمار."""
    name = path.stem
    try:
        spec = importlib.util.spec_from_file_location(f'apl_plugin_{name}', path)
        if spec is None or spec.loader is None:
            return Plugin(name, path, error='مش قادر أقرا الملف')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    except Exception as error:  # ملحق مكسور ميوقفش اللغة
        return Plugin(name, path, error=f'{type(error).__name__}: {error}')
    commands = getattr(module, 'الأوامر', None)
    if not isinstance(commands, dict) or not commands:
        single = getattr(module, name, None)
        commands = {name: single} if callable(single) else {}
    clean = {}
    for alias, function in commands.items():
        if callable(function):
            clean[str(alias)] = function
    if not clean:
        return Plugin(name, path, error='مفيش أوامر: عرّف الأوامر = {"اسم": دالة}')
    return Plugin(getattr(module, 'الاسم', name) or name, path, clean,
                  str(getattr(module, 'الوصف', '') or ''))


def discover() -> list:
    """كل الملحقات في المجلد، مرتبة بالاسم، ومعاها المكسور."""
    found = []
    for path in sorted(folder().glob('*.py')):
        if path.name.startswith('_'):
            continue
        found.append(_load(path))
    return found


def command_map() -> dict:
    """{اسم الأمر: الملحق} لكل الأوامر اللي الملحقات بتضيفها."""
    table = {}
    for plugin in discover():
        if not plugin.ok:
            continue
        for alias in plugin.commands:
            table.setdefault(alias, plugin)
    return table


def run(alias, argv) -> int:
    """يشغّل أمر ملحق ويرجّع رمز الخروج."""
    plugin = command_map().get(alias)
    if plugin is None:
        print(f'مفيش ملحق فيه الأمر ده: {alias}')
        return 1
    try:
        result = plugin.commands[alias](list(argv))
    except Exception as error:  # خطأ في الملحق بيتبعت للمستخدم بصراحة
        print(f'الملحق {plugin.name} وقع: {type(error).__name__}: {error}', file=sys.stderr)
        return 1
    return 0 if result is None else int(result)


def install(source) -> tuple:
    """ينسخ ملف ملحق في المجلد. يرجّع (الاسم، رسالة خطأ أو '')."""
    path = Path(source).expanduser()
    if path.is_dir():
        candidate = path / 'plugin.py'
        path = candidate if candidate.is_file() else path
    if not path.is_file():
        return None, f'مفيش ملف بالاسم ده: {source}'
    if path.suffix != '.py':
        return None, 'الملحق لازم يكون ملف بايثون .py'
    target = folder() / path.name
    if target.resolve() != path.resolve():
        shutil.copyfile(path, target)
    plugin = _load(target)
    if not plugin.ok:
        target.unlink(missing_ok=True)
        return None, f'الملحق فيه مشكلة ومتشالش: {plugin.error}'
    return plugin, ''


def remove(name) -> tuple:
    """يشيل ملحق بالاسم أو باسم الملف. يرجّع (تم؟، رسالة)."""
    wanted = str(name).strip()
    for plugin in discover():
        if wanted in (plugin.name, plugin.path.stem, plugin.path.name):
            plugin.path.unlink(missing_ok=True)
            return True, f'اتشال الملحق {plugin.name}'
    return False, f'مفيش ملحق بالاسم ده: {wanted}'


def main(argv=None) -> int:
    """`عمار إضافة [قائمة|ثبت|احذف|مسار]`."""
    argv = list(sys.argv[1:] if argv is None else argv)
    action = argv[0] if argv else 'قائمة'
    rest = argv[1:]
    aliases = {'قائمة': 'list', 'list': 'list', 'الملحقات': 'list',
               'ثبت': 'install', 'نزل': 'install', 'ضيف': 'install', 'install': 'install', 'add': 'install',
               'احذف': 'remove', 'امسح': 'remove', 'شيل': 'remove', 'remove': 'remove', 'rm': 'remove',
               'مسار': 'path', 'path': 'path'}
    action = aliases.get(action, action)
    if action == 'list':
        found = discover()
        if not found:
            print(f'مفيش ملحقات. حط ملف .py في {folder()} أو: عمار إضافة ثبت ملف.py')
            return 0
        print(f'الملحقات في {folder()}:')
        for plugin in found:
            if not plugin.ok:
                print(f'  {plugin.path.stem}: مكسور ({plugin.error})')
                continue
            commands = '، '.join(sorted(plugin.commands))
            print(f'  {plugin.name}: {plugin.description or "من غير وصف"}')
            print(f'    أوامر: {commands}')
        return 0
    if action == 'install':
        if not rest:
            print('اكتب مسار الملف: عمار إضافة ثبت ملف.py')
            return 2
        plugin, error = install(rest[0])
        if error:
            print(error)
            return 1
        joined = '، '.join(sorted(plugin.commands))
        first = sorted(plugin.commands)[0]
        print(f'اتثبت الملحق {plugin.name}: أوامر ({joined})')
        print(f'جرّب: عمار {first}')
        return 0
    if action == 'remove':
        if not rest:
            print('اكتب اسم الملحق: عمار إضافة احذف اسم')
            return 2
        done, message = remove(rest[0])
        print(message)
        return 0 if done else 1
    if action == 'path':
        print(folder())
        return 0
    print('الاستخدام: عمار إضافة [قائمة|ثبت ملف.py|احذف اسم|مسار]')
    return 2

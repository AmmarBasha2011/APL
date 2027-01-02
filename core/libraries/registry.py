"""Library registry: what is installed, and how one library is loaded.

APL itself ships no libraries. This package holds only the machinery: the
folder installed libraries live in, the loader the transpiler uses to read a
library's vocabulary, and the import discovery that a library feeds.

A library is one Python file, `<name>_funcs.py`, holding the Arabic vocabulary
tables for one Python module. It carries its own IMPORT_CHECK,
IMPORT_STATEMENT and `<NAME>_SUBSTITUTE`, so a file dropped into the library
folder is usable without any index. Nothing is bundled with the language.
"""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import sys
import types
from core.homedir import home

_HERE = Path(__file__).resolve().parent


def _data_file(name):
    """Find an optional data file next to this module, or in a frozen build."""
    candidates = [_HERE / name]
    bundle = getattr(sys, '_MEIPASS', None)
    if bundle:
        candidates.append(Path(bundle) / 'core' / 'libraries' / name)
    for path in candidates:
        if path.is_file():
            return path
    return None


def _read_json(name):
    """Read an optional JSON file, returning [] when it is absent or broken."""
    path = _data_file(name)
    if path is None:
        return []
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []


def library_home():
    """Folder that holds installed libraries.

    Order: APL_LIBRARIES, then the project environment (a `.apl/libraries`
    folder under the nearest project root, made by `عمار مشروع بيئة`), then
    the machine-wide folder.
    """
    override = os.environ.get('APL_LIBRARIES')
    if override:
        return Path(override)
    from core.project import project_env
    env = project_env()
    return env if env is not None else home() / '.apl' / 'libraries'


# Optional metadata a library store can ship: index.json (catalog of what the
# store offers) and registry.json (full entry metadata for those files).
CATALOG = {item['module']: item for item in _read_json('index.json')}
_META = {entry['module']: entry for entry in _read_json('registry.json')}


def _discovered(path):
    """Build an entry for a library file that no catalog describes."""
    module = path.stem
    name = module[:-6] if module.endswith('_funcs') else module
    return {'name': name, 'module': module,
            'substitute': f'{name.upper()}_SUBSTITUTE',
            'import_check': None, 'import_statement': None,
            'import_modules': [], 'docs': None, 'bundled': False}


_PACKAGES = None


def packages() -> tuple[dict, str]:
    """إعدادات مكتبات المخزن: (الخريطة, المصدر) والمصدر 'index' أو 'scan'.

    قراءة كل `apl-library.json` مرة لكل عملية، مرتين في الاستيراد الواحد،
    بتكلّف على مخزن فيه آلاف المكتبات. الفهرس بيحفظ النتيجة، والمسار السريع
    بيتحقق منها قبل ما يثق فيها (شوف core/libraries/index_cache.py).
    """
    global _PACKAGES
    if _PACKAGES is None:
        # استيراد جوه الدالة وبالمسار الكامل: core.libraries نفسها بتستورد
        # registry وهي لسه بتتظبط، فـ"from core.libraries import index_cache"
        # بيرمي "partially initialized module". استيراد الوحدة الفرعية
        # بالمسار الكامل بيشتغل في الحالة دي.
        import core.libraries.index_cache as index_cache
        cache_dir = home() / '.apl' / 'cache'
        mapping, source = index_cache.package_meta(library_home(), cache_dir)
        index_cache.announce(source)
        _PACKAGES = (mapping, source)
    return _PACKAGES


def _config_for(folder, mapping: dict):
    """إعداد مجلد مكتبة: من الخريطة لو جوه المخزن، وإلا قراءة مباشرة."""
    folder = Path(folder)
    if folder.parent == Path(library_home()):
        found = mapping.get(folder.name)
        if found is not None:
            return found
    return read_config(folder)


def installed_folders():
    """Folders of installed package libraries, sorted.

    مجلد التسطيب اسمه اسم المكتبة في الكتالوج، وده اللي بيحدد كل حاجة تانية:
    الاسم والموديول بيتقروا من apl-library.json اللي جواه.
    """
    home = library_home()
    if not home.is_dir():
        return []
    return sorted(config.parent for config in home.glob('*/apl-library.json'))


def folder_entry(folder, meta: dict | None = None):
    """Registry entry for one installed package folder, from its own manifest.

    الموديول من المانيفست مش من اسم الملف: مكتبة زي tidylib ملف كلماتها اسمه
    pytidylib_funcs.py، ومكتبة زي agent_control_plane ملفها اسمه حاجة تالتة
    خالص. الاستنتاج من اسم الملف كان بيودّي لدليل تاني، فالتحميل بيدوّر على
    ملف مش موجود ويرمي استثناء بيوقف كل البرامج، مش المكتبة لوحدها.
    """
    folder = Path(folder)
    if meta is None:
        meta = read_config(folder)
    name = str(meta.get('name') or folder.name)
    declared = meta.get('entry') or ''
    module = (Path(declared).stem if isinstance(declared, str) and declared.endswith('.py')
              else f'{name}_funcs')
    return {
        'name': name, 'module': module,
        'substitute': f'{name.upper()}_SUBSTITUTE',
        'import_check': None, 'import_statement': None, 'import_modules': [],
        'docs': None, 'bundled': False, 'folder': str(folder),
        'version': meta.get('version'),
        'title': tidy_title(name, meta.get('title')),
        'requires': meta.get('requires') or [],
    }


def installed_modules():
    """Module files present in the library folder, catalog order first.

    Two layouts are accepted:
      <home>/<name>_funcs.py              one loose file
      <home>/<name>/apl-library.json      a package folder, as the package
                                          manager installs it
    """
    home = library_home()
    found = []
    for module in CATALOG:
        if (home / (module + '.py')).is_file():
            found.append(module)
    if home.is_dir():
        for path in sorted(home.glob('*_funcs.py')):
            if path.stem not in found:
                found.append(path.stem)
        mapping = packages()[0]
        for config in sorted(home.glob('*/apl-library.json')):
            module = package_module(config.parent, mapping.get(config.parent.name))
            if module and module not in found:
                found.append(module)
    return found


def read_config(folder):
    """The apl-library.json of an installed package, or {} when unreadable."""
    path = Path(folder) / 'apl-library.json'
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def package_module(folder, meta: dict | None = None):
    """Module name of a package folder, taken from its config.

    `meta` هو الإعداد لو اللي بيستدعي عنده بالفعل (من الفهرس)، عشان مايتقراش
    الملف تاني.
    """
    if meta is None:
        meta = read_config(folder)
    entry = meta.get('entry') or ''
    if entry.endswith('.py'):
        return Path(entry).stem
    name = meta.get('name') or Path(folder).name
    return f'{name}_funcs'


TITLE_SUFFIX = 'للغة APL'


def tidy_title(name, title):
    """A manifest title as it should be shown.

    A batch of manifests shipped "مكتبة aenum — مكتبة aenum للغة APL للغة APL":
    a template was wrapped around a title that already ended in "للغة APL".
    Collapsing here fixes every surface at once - the installed list, the search
    results, the line printed after an install - and it keeps working for a bad
    manifest that arrives later.

    Only the doubled pattern is collapsed. A descriptive title such as
    "مكتبة prettytable — جداول نصية جميلة للغة APL" comes back untouched, and so
    does a description that merely starts with the word مكتبة.
    """
    if not title:
        return title
    text = ' '.join(str(title).split())
    head, dash, tail = text.partition('—')
    tail = tail.strip()
    doubled = text.count(TITLE_SUFFIX) > 1 or (
        bool(dash) and tail.startswith('مكتبة ') and tail.endswith(TITLE_SUFFIX))
    if not doubled:
        return text
    return 'مكتبة %s %s' % (name, TITLE_SUFFIX)


def library_path(entry):
    """Where one installed library's Python file actually lives."""
    home = library_home()
    if entry.get('folder'):
        # المكتبة مسطّبة كمجلد: الملف جواه، والاسم من مانيفست المجلد نفسه.
        folder = Path(entry['folder'])
        meta = read_config(folder)
        candidate = folder / (meta.get('entry') or (entry['module'] + '.py'))
        try:
            inside = folder.resolve() in candidate.resolve().parents
        except (OSError, RuntimeError):
            inside = False
        if inside and candidate.is_file():
            return candidate
        return candidate
    direct = home / (entry['module'] + '.py')
    if direct.is_file():
        return direct
    for folder in (home / entry.get('name', ''), home / entry['module']):
        meta = read_config(folder)
        if not meta:
            continue
        candidate = folder / (meta.get('entry') or (entry['module'] + '.py'))
        try:
            inside = folder.resolve() in candidate.resolve().parents
        except (OSError, RuntimeError):
            inside = False
        if inside and candidate.is_file():
            return candidate
    return direct


def entries():
    """Registry entries usable right now, package metadata included."""
    result = []
    home = library_home()
    # المجلدات الأول: كل مكتبة مسطّبة كمجلد بتتقري من مانيفستها، فالاسم
    # والموديول مش مستنتجين من اسم ملف.
    folders = installed_folders()
    mapping = packages()[0]
    seen = set()
    for folder in folders:
        entry = folder_entry(folder, mapping.get(Path(folder).name))
        if entry['module'] in seen:
            continue
        seen.add(entry['module'])
        result.append(entry)
    for module in installed_modules():
        if module in seen:
            continue
        entry = _META.get(module) or _discovered(home / (module + '.py'))
        entry = dict(entry, bundled=False)
        for folder in (home / entry.get('name', ''), home / module):
            meta = _config_for(folder, mapping)
            if meta:
                entry.setdefault('name', meta.get('name') or entry['name'])
                entry['version'] = meta.get('version')
                entry['title'] = tidy_title(entry['name'], meta.get('title'))
                entry['requires'] = meta.get('requires') or []
                entry['folder'] = str(folder)
                break
        result.append(entry)
    return result


ENTRIES = entries()


def refresh():
    """Re-read the library folder after an install, without a new process."""
    global ENTRIES, _PACKAGES
    _PACKAGES = None
    ENTRIES = entries()
    return ENTRIES


def module(entry):
    """Import one installed library module."""
    name = 'apl_library.' + entry['module']
    existing = sys.modules.get(name)
    if isinstance(existing, types.ModuleType):
        return existing
    if existing is not None:
        # A lazy proxy registered by core.libraries.lazy: load the real one.
        del sys.modules[name]
    path = library_path(entry)
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        # FileNotFoundError مش ImportError: مكتبة ملفها مش موجود بتتخطى (loaded)،
        # ومكتبة حزمتها مش مسطّبة لازم تفضل تطلع بـModuleNotFoundError عشان
        # رسالة «المكتبة مش قادرة تستورد حزمتها» تشتغل.
        raise FileNotFoundError(f'library file missing: {path}')
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        # Never leave a half-initialized module behind: callers would get it
        # from sys.modules and fail later with AttributeError instead of the
        # real import error.
        del sys.modules[name]
        raise
    # A file without a catalog entry carries its own import metadata.
    entry['import_check'] = entry.get('import_check') or getattr(mod, 'IMPORT_CHECK', None)
    entry['import_statement'] = (entry.get('import_statement')
                                 or getattr(mod, 'IMPORT_STATEMENT', None))
    entry['import_modules'] = (entry.get('import_modules')
                               or list(getattr(mod, 'IMPORT_MODULES', []) or []))
    return mod


def loaded(entry):
    """The module for one entry, or None when it cannot be loaded.

    مكتبة واحدة مكسورة مايصحّش توقف كل البرامج: اللي بيستخدم كلمتها بياخد
    خطأ، والباقي بيشتغل عادي.
    """
    try:
        return module(entry)
    except ImportError:
        # حزمة المكتبة مش مسطّبة: رسالة «المكتبة مش عارفة تستورد حزمتها»
        # بتعتمد على الاستثناء ده، فبيفضل طالع زي ما هو.
        raise
    except Exception as error:
        # الملف مش موجود أو فيه غلطة صياغة أو وقع وهو بيتحمّل: مكتبة معطوبة،
        # وماتوقفش البرنامج وماتتحسبش غلطة في برنامج المستخدم. كانت بتطلع
        # APL-SyntaxError على سطر المستخدم، والبرنامج سليم — ده اللي اتصلّح هنا.
        note_broken(entry, error)
        return None


#: المكتبات اللي مانفعش تتحمّل: الاسم ← السبب. البداية بتحذّر بيها مرة واحدة
#: في كل عملية، والبرنامج بيكمل من غيرها.
BROKEN = {}
_WARNED = set()


def _reason(error, path):
    """سبب مقروء لملف مكتبة مانفعش يتحمّل."""
    if isinstance(error, SyntaxError):
        return 'ملف المكتبة فيه غلطة صياغة في بايثون عند السطر %s' % (error.lineno or '?')
    if isinstance(error, OSError):
        return 'ملف المكتبة مش موجود: %s' % path
    return '%s: %s' % (type(error).__name__, error)


def note_broken(entry, error):
    """سجّل مكتبة معطوبة، وحذّر منها مرة واحدة على stderr."""
    name = entry.get('name') or entry.get('module') or '?'
    reason = _reason(error, library_path(entry))
    BROKEN[name] = reason
    if name in _WARNED:
        return
    _WARNED.add(name)
    print('تحذير: مكتبة «%s» مش قادرة تتحمّل (%s)، وAPL شغال من غيرها.\n'
          '  ده مش خطأ في برنامجك. شيلها أو حمّلها تاني: عمار مكتبة حذف %s'
          % (name, reason, name), file=sys.stderr)


def _vocabulary(mod, prefix):
    """The pattern/table pairs one library module exposes.

    A library declares its Arabic keys as tables plus the regex that finds them:
        MATH_FUNCS = {"جذر": "math.sqrt", ...}      with MATH_PATTERN
        FILE_METHODS = {"اقرأ": "read", ...}        with FILE_METHOD_PATTERN
        TZ_PROPS = {"المنطقة": "key"}               with TZ_PROP_PATTERN
        PI_CONSTANTS = {"ط": "math.pi"}             with PI_CONSTANT_PATTERN
    Nothing about the library is hard-coded in the language: whatever a module
    exposes under its own prefix is applied for every installed library.
    """
    for suffix, table_suffix, opens_call in (
            ('METHOD_PATTERN', 'METHODS', True),
            ('PROP_PATTERN', 'PROPS', False),
            ('CONSTANT_PATTERN', 'CONSTANTS', False),
            ('PATTERN', 'FUNCS', True)):
        pattern = getattr(mod, prefix + suffix, None)
        table = getattr(mod, prefix + table_suffix, None)
        if isinstance(pattern, str) and pattern and isinstance(table, dict) and table:
            yield pattern, table, opens_call


_CORE_VOCABULARY = None


def _core_vocabulary():
    """Words the language itself already defines (core/runner/patterns.py).

    A library word must not take a spelling the core already gives a meaning:
    `x.اجلب(k)` is core's `dict.get`, and a library that also spells its own
    fetch as `اجلب` used to rewrite it to `x.fetch(k)` — which broke every
    dict lookup in every program that had that library installed.
    """
    global _CORE_VOCABULARY
    if _CORE_VOCABULARY is None:
        from core.runner import patterns as _patterns
        words = set()
        for name in ('TYPE_ALIASES', '_INLINE_FUNCS', '_METHOD_ALIASES',
                     '_ATTRIBUTE_ALIASES', '_IO_ALIASES', '_KW_ALIASES', '_KW_ALIASES_CALL'):
            table = getattr(_patterns, name, None)
            if isinstance(table, dict):
                words.update(table)
        _CORE_VOCABULARY = words
    return _CORE_VOCABULARY


def _apply_vocabulary(text, mod, prefix):
    import re as _re
    for pattern, table, opens_call in _vocabulary(mod, prefix):
        try:
            compiled = _re.compile(pattern)
        except _re.error:
            continue

        def replace(match, table=table, opens_call=opens_call):
            if match.groups():
                word = match.group(1)
            else:
                # A pattern without a group matches the whole spelling, e.g.
                # "جذر(" — the table is keyed by the word alone.
                word = match.group(0).strip()
                while word.endswith(('(', ' ')):
                    word = word[:-1].strip()
            target = table.get(word)
            if target is None:
                return match.group(0)
            # A member spelling the core already defines stays core: a library
            # word must never shadow a core builtin (see _core_vocabulary).
            if match.group(0).startswith('.') and word in _core_vocabulary():
                return match.group(0)
            # A member pattern such as r"\.(word)\(" matches the dot too: keep it.
            lead = '.' if match.group(0).startswith('.') and not str(target).startswith('.') else ''
            return f'{lead}{target}(' if opens_call else f'{lead}{target}'

        text = compiled.sub(replace, text)
    return text


def _short_prefixes(mod, full):
    """Prefixes a module really uses, when it is not NAME_ in capitals.

    27 published libraries name their tables with a short prefix (syslib uses
    SYS_FUNCS and SYS_SUBSTITUTE, not SYSLIB_FUNCS). The full prefix is tried
    first; then every prefix found on a *_SUBSTITUTE or *_FUNCS attribute.
    """
    cache = mod.__dict__.setdefault('_apl_short_prefix_cache', {})
    hit = cache.get(full)
    if hit is not None:
        return hit
    found = []
    for attr in dir(mod):
        for tail in ('_SUBSTITUTE', '_FUNCS', '_METHODS', '_PROPS', '_CONSTANTS'):
            if attr.endswith(tail) and attr.isupper() and not attr.startswith('_'):
                prefix = attr[:-len(tail)] + '_'
                if prefix != full and prefix not in found:
                    found.append(prefix)
    cache[full] = found
    return found


#: كلمات كل مكتبة مسطّبة: الاسم ← مجموعة الكلمات اللي بتعرّفها.
#:
#: substitute_all بتتنادى مرة لكل سطر في البرنامج، وكانت بتحمّل كل مكتبة في
#: المخزن في كل سطر: 7,078 مكتبة × عدد السطور. الفهرس بيتحسب مرة واحدة لكل
#: عملية، والسطر بيعمل بحث نصّي رخيص قبل ما يحمّل حاجة.
#:
#: القاعدة الآمنة: مكتبة كلماتها مش معروفة (فشلت تحمّل، أو بتصدّر دالة
#: substitute بدل الجداول) بتتحسب دايمًا ومش بتتخطى. التخطي بيحصل بس لمكتبة
#: كلماتها معروفة ومفيش ولا كلمة منها في النص — والبحث ده substring، يعني
#: أوسع من المطابقة الحقيقية، فمستحيل يفوت كلمة موجودة.
_WORD_INDEX = None


def _entry_words(entry, mod) -> set:
    """الكلمات اللي المكتبة بتعرّفها، من جداولها."""
    words = set()
    full = entry['name'].upper() + '_'
    try:
        prefixes = [full] + _short_prefixes(mod, full)
    except Exception:
        return None
    for prefix in prefixes:
        try:
            for _pattern, table, _opens in _vocabulary(mod, prefix):
                words.update(table.keys())
        except Exception:
            return None
    return words


def word_index() -> dict:
    """{name: set of words} لكل المكتبات، أو None للكلمات المجهولة."""
    global _WORD_INDEX
    if _WORD_INDEX is None:
        index = {}
        for entry in ENTRIES:
            try:
                mod = loaded(entry)
            except Exception:
                mod = None
            if mod is None:
                index[entry['name']] = None
                continue
            index[entry['name']] = _entry_words(entry, mod)
        _WORD_INDEX = index
    return _WORD_INDEX


def substitute_all(text, user_names):
    """Apply every installed library's Arabic vocabulary.

    A library either ships a ready <NAME>_SUBSTITUTE function or the pattern and
    table pairs described in _vocabulary; both are applied here, so a library
    from any repository works without a line of code added to the language.
    """
    # Legacy substitute functions and generic vocabulary tables must both
    # respect identifiers owned by the program. Hide those identifiers from
    # every library pass, including constants on assignment left-hand sides.
    import re as _re
    protected = {}
    if user_names:
        pattern = _re.compile(r'(?<![\w.])(' + '|'.join(
            _re.escape(n) for n in sorted(user_names, key=len, reverse=True)
            if n.isidentifier()) + r')(?!\w)')
        def hide(match):
            token = f'_APL_BOUND_{len(protected)}_'
            protected[token] = match.group(0)
            return token
        text = pattern.sub(hide, text)
    try:
        _index = word_index()
    except Exception:
        _index = None
    for entry in ENTRIES:
        if _index is not None:
            words = _index.get(entry['name'])
            # None يعني كلمات مجهولة: بتتحسب دايمًا. مجموعة فاضية يعني المكتبة
            # مش بتعرّف كلمات (دالة substitute مثلًا): بتتحسب برضه.
            if words and not any(w in text for w in words):
                continue
        mod = loaded(entry)
        if mod is None:
            continue
        substitute = getattr(mod, entry['substitute'], None) if entry.get('substitute') else None
        full = entry['name'].upper() + '_'
        prefixes = [full] + _short_prefixes(mod, full)
        if not callable(substitute):
            for prefix in prefixes[1:]:
                substitute = getattr(mod, prefix + 'SUBSTITUTE', None)
                if callable(substitute):
                    break
        if callable(substitute):
            mod.USER_NAMES = user_names
            # مكتبة بترجّع None معناها إنها مالقيتش حاجة تعملها: النص بيفضل زي
            # ما هو. قبل الفلتر كان ترتيب المكتبات بيخبّي الحالة دي.
            _out = substitute(text)
            if isinstance(_out, str):
                text = _out
            continue
        for prefix in prefixes:
            if any(True for _ in _vocabulary(mod, prefix)):
                _out = _apply_vocabulary(text, mod, prefix)
                if isinstance(_out, str):
                    text = _out
                break
    if protected:
        text = _re.sub(r'_APL_BOUND_\d+_', lambda m: protected.get(m.group(0), m.group(0)), text)
    return text


def imports_for(code):
    """Import lines the generated Python needs for the libraries it mentions."""
    from core.runner import regex_cache as re
    from core.runner.source import protect
    # Module names mentioned in comments or string literals are not imports.
    # Retain only code tokens for dependency discovery.
    code, _, _ = protect(code)
    needs = []
    for entry in ENTRIES:
        check = entry.get('import_check')
        if not check or not re.search(check, code):
            continue
        if entry.get('import_modules'):
            modules = [name for name in entry['import_modules']
                       if re.search(r'(?<![\w.])' + re.escape(name) + r'\.', code)
                       and ('import ' + name) not in code]
            if modules:
                needs.append('import ' + ', '.join(modules))
        elif entry.get('import_statement'):
            needs.append(entry['import_statement'])
    # Names the generated code can mention without any library installed.
    if re.search(r'(?<![\w.])dataclasses\.', code):
        needs.append('import dataclasses')
    for name in ('enum', 'abc', 'json', 'os', 'datetime', 'time', 'shutil'):
        if re.search(r'(?<![\w.])' + name + r'\.', code):
            needs.append('import ' + name)
    if '_apl_fetch' in code:
        needs.append('import urllib.request')
    if '@dataclass' in code:
        needs.append('from dataclasses import dataclass, field, asdict, astuple, replace')
    if '@functools.' in code:
        needs.append('import functools')
    if re.search(r'(?<![\w.])(?:contextlib|tempfile|queue|copy|struct|io|codecs|base64|zipfile|pathlib|secrets)\.', code):
        for name in ('contextlib', 'tempfile', 'queue', 'copy', 'struct', 'io',
                     'codecs', 'base64', 'zipfile', 'pathlib', 'secrets'):
            if re.search(r'(?<![\w.])' + name + r'\.', code):
                needs.append('import ' + name)
    return list(dict.fromkeys(needs))


def symbols():
    """Normalized vocabulary index for editor tools; empty without libraries."""
    for entry in ENTRIES:
        mod = loaded(entry)
        if mod is None:
            continue
        for attr in sorted(dir(mod)):
            value = getattr(mod, attr)
            if attr.isupper() and isinstance(value, dict):
                for name, target in value.items():
                    if isinstance(name, str) and isinstance(target, str):
                        yield {'name': name, 'target': target,
                               'library': entry['name'],
                               'kind': attr.rsplit('_', 1)[-1].lower(),
                               'signature': None, 'docs': entry.get('docs')}

"""مكتبة صلّح: التسطيب المكسور بيتصلّح، مش بيتقال وبس.

المكتبة بتتسطّب مرة وتشتغل، ولحد ما تبوظ: ملف المكتبة يتمسح، التنزيل يقطع في
نصه، حزمة Python تتحذف من تحت المكتبة، أو مجلد التسطيب يفضل فاضي. ساعتها
`عمار استورد` بيرمي خطأ من جوه كود مش بتاع المستخدم، والمستخدم مالوش غير إنه
يقرا الخطأ ويحاول يفهمه. الأمر ده بيفحص المكتبات المثبتة، بيقول إيه المكسور،
وبيصلّحه.

الصلّح بيثق في القفل مش في الشبكة:

- القفل (`~/.apl/lock.json` أو قفل المشروع) بيسجّل مصدر كل مكتبة وبصمة محتواها
  وقت التسطيب. الصلّح بينزّل تاني من نفس المصدر، وبيحسب بصمة اللي نزل، ولو
  ماطابقتش البصمة المسجّلة **ما بيركّبش حاجة**: المصدر بيغيّر محتواه، والصلّح
  اللي بيركّب أي حاجة من الشبكة على طول ثغرة في سلسلة التوريد بلبس ودود.
- مكتبة قديمة اتسطّبت قبل ما البصمات تتسجّل؟ مفيش بصمة، فمفيش إثبات إن المصدر
  لسه بيقدّم نفس الحاجة. الأمر بيقول كده وبيوقف، وبيوري الأمر اللي المستخدم
  بياخده بنفسه لو عايز يعيد التسطيب.
- مكتبة اتسطّبت من مجلد على الجهاز (مش من GitHub) ومجلدها الأصلي راح؟ مفيش
  مصدر تاني، فبيقول كده.
- حزم Python الناقصة هي الحاجة الوحيدة اللي بتتصلّح من غير تنزيل: هي أصلاً
  بتتسطّب بـpip وقت التسطيب، والصلّح بيعيد نفس الخطوة.

الفحص مالوش آثار جانبية: `--جاف` بيقول إيه اللي هيتصلّح من غير ما يلمس حاجة.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

#: مجلدات مش جزء من محتوى المكتبة: لو دخلت البصمة، أي تسطيب بيتغيّر.
SKIP = {'.git', '.mypy_cache', '.pytest_cache', '__pycache__'}


def tree_hash(folder):
    """بصمة محتوى مجلد مكتبة: مسارات مرتّبة + محتوى كل ملف.

    نفس الدالة بتتطبّق على اللي نزل من المصدر وعلى اللي متسطّب، فالمقارنة
    معناها إن المحتوى هو هو بالظبط. المجلدات المؤقتة (`__pycache__` و`.git`)
    وملفات `.pyc` بره البصمة لأنها مش من المكتبة.
    """
    folder = Path(folder)
    if not folder.is_dir():
        return ''
    digest = hashlib.sha256()
    for path in sorted(folder.rglob('*')):
        if not path.is_file() or path.is_symlink():
            continue
        relative = path.relative_to(folder)
        if set(relative.parts) & SKIP or path.suffix == '.pyc':
            continue
        digest.update(relative.as_posix().encode('utf-8'))
        digest.update(b'\0')
        digest.update(path.read_bytes())
        digest.update(b'\0')
    return digest.hexdigest()


def short(digest):
    """أول ١٢ حرف من البصمة، للعرض في الرسالة."""
    return (digest or '')[:12] or '؟'


def entry_name(name, meta):
    """ملف المكتبة اللي apl-library.json بيسمّيه."""
    entry = meta.get('entry') or ''
    if isinstance(entry, str) and entry.endswith('.py'):
        return entry
    return f'{name}_funcs.py'


def problems(folder, name=None):
    """مشاكل مكتبة واحدة: (قايمة وصف، محتاج تنزيل تاني ولا لأ، حزم ناقصة).

    الفحص بيقرا بس: مابيكتبش ومابينزّلش.
    """
    from core.libraries.registry import read_config
    folder = Path(folder)
    found = []
    if not folder.is_dir():
        return ['مجلد المكتبة مش موجود'], True, []
    name = name or folder.name
    meta = read_config(folder)
    if not meta:
        found.append('مفيش apl-library.json (المكتبة ناقصة أو الملف اتشال)')
        return found, True, []
    entry = entry_name(name, meta)
    from core import cli
    # المسار اللي بنقراه جايب من محتوى المجلد نفسه (glob) مش من نص البيان:
    # البيان دخل خارجي، وبنستخدمه للمطابقة بس. ملف بره المجلد أو اسم فيه مسار
    # مش هيتطابق مع أي ملف في القائمة، فبيتقال إنه مش موجود بدل ما يتفتح.
    present = sorted(item for item in folder.glob('*.py')
                     if item.is_file() and not item.is_symlink())
    entry_path = next((item for item in present if item.name == entry), None)
    if entry_path is None:
        found.append(f'ملف المكتبة {entry} مش موجود')
    else:
        try:
            compile(entry_path.read_text(encoding='utf-8'), str(entry_path), 'exec')
        except SyntaxError as error:
            found.append(f'كود المكتبة فيه خطأ صياغة في {entry} سطر {error.lineno}: {error.msg}')
        except OSError as error:
            found.append(f'مش قادر أقرا {entry}: {error}')
    # استيراد حقيقي: الملف بيترجم وممكن يبقى سليم وهو مش بيستورد خالص (كود
    # المكتبة بيعتمد على حزمة اتغيّر شكلها، أو على وحدة مش موجودة). قبل كده
    # كان الفحص بيقول "سليمة" على مكتبة `استورد` بيرمي عليها خطأ.
    imports = _imports(folder, name, meta, entry)
    if imports:
        found.append(imports)

    requires = meta.get('requires') or []
    missing = []
    if isinstance(requires, list) and requires and not cli._deps_present(requires):
        missing = cli._pip_modules(requires)
    if missing:
        found.append('حزم Python ناقصة: ' + '، '.join(missing))
    return found, bool([item for item in found if not item.startswith('حزم Python')]), missing


def _imports(folder, name, meta, entry):
    """استيراد المكتبة وحزمها في عملية منفصلة. بيرجّع وصف المشكلة أو ''.

    بيتشغّل بكود المكتبة نفسه (زي أي استخدام ليها)، وبسقف وقت، وبمجلد المكتبة
    وحزم Python على المسار. مابيكتبش في مجلد المكتبة.
    """
    import json
    import subprocess
    import tempfile
    if not entry:
        return ''
    from core import pyenv
    modules = []
    requires = meta.get('requires') or []
    if isinstance(requires, list) and requires:
        from core import cli
        modules = [m for m in cli._pip_modules(requires) if m]
    module = entry[:-3] if entry.endswith('.py') else entry
    # أسماء الموديولات مش بتوصل للعملية الجديدة كـargv خالص (28 Dec). Bearer بيعلّم على أي
    # قيمة متبنية من مدخلات بتوصل لـsubprocess كـ"OS command"، حتى من غير shell. فالأسماء
    # بتتكتب في ملف مؤقت، والعملية بتقرا منه: اللي بيتبعت ليها مسار ملف اتولد هنا، مش اسم
    # جاي من بره. السلوك زي ما هو.
    script = (
        'import importlib, json, sys\n'
        'spec = json.load(open(sys.argv[1], encoding="utf-8"))\n'
        'sys.path.insert(0, spec["site"])\n'
        'for m in spec["modules"]:\n'
        '    importlib.import_module(m)\n'
        'importlib.import_module(spec["module"])\n'
    )
    python = pyenv.find_python() or sys.executable
    env = dict(os.environ, PYTHONIOENCODING='utf-8', APL_NO_CACHE='1')
    # TemporaryDirectory بيمسح المجلد وكل اللي جواه على الخروج، حتى لو العملية الجديدة رمت
    # أو الوقت خلص: مفيش ملف فيه أسماء موديولات بيفضل في /tmp. والملف نفسه 0600 مش 0644 -
    # مش سر، بس مفيش سبب إن مستخدم تاني على الجهاز يقراه.
    with tempfile.TemporaryDirectory(prefix='apl-import-check-') as tmp:
        spec_path = os.path.join(tmp, 'spec.json')
        fd = os.open(spec_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as fh:
            json.dump({'site': str(pyenv.site_dir()), 'modules': modules, 'module': module}, fh)
        try:
            done = subprocess.run([str(python), '-c', script, spec_path],
                                  capture_output=True, text=True, encoding='utf-8',
                                  errors='replace', cwd=str(folder), env=env, timeout=60)
        except (OSError, subprocess.TimeoutExpired) as error:
            return 'مش قادر أجرّب الاستيراد: %s' % error
    if done.returncode == 0:
        return ''
    last = (done.stderr or done.stdout or '').strip().splitlines()
    detail = last[-1][:200] if last else 'خطأ من غير رسالة'
    # حزمة ناقصة مش عيب في المكتبة: لو الاستيراد وقع على ModuleNotFoundError، السبب في
    # البيئة (حزمة متسطّبتش) زي ما كان قبل الفحص الجديد بالظبط، والمسؤول يفضل انت.
    # الفحص الجديد بيضيف الحالات التانية بس: المكتبة بترمي لسبب جوه كودها.
    if 'ModuleNotFoundError' in detail or 'ImportError' in detail:
        return 'حزم Python ناقصة: ' + detail
    return 'المكتبة مش بتستورد: ' + detail


def _origin_folder(source, name):
    """المجلد اللي هنقارن بيه: مصدر محلي، أو تنزيل من GitHub في مجلد مؤقت.

    بيرجّع (مجلد، دالة تنضيف، رسالة خطأ). دالة التنضيف لازم تتندّه بعدين.
    """
    import shutil
    import tempfile
    from core import cli
    text = (source or '').strip()
    if not text:
        return None, None, 'مفيش مصدر مسجّل في القفل، فمفيش منين أنزّل تاني'
    local = Path(text).expanduser()
    if local.is_dir():
        return local, lambda: None, ''
    # مسار على الجهاز مش موجود: مش ريبو، وممنوع نجرّبه على GitHub بالغلط.
    if local.is_absolute() or text.startswith(('~', '.', os.sep)) or text[:2].endswith(':'):
        return None, None, (f'المصدر المسجّل «{text}» مجلد على الجهاز ومش موجود دلوقتي، '
                            'فمفيش منين أنزّل تاني')
    source_pair = cli._split_source(text)
    if source_pair is None:
        return None, None, f'المصدر المسجّل «{text}» مش مجلد موجود ومش ريبو GitHub'
    owner, repo = source_pair
    try:
        data = cli._download_tarball(owner, repo)
    except RuntimeError as error:
        return None, None, f'تعذر الاتصال بـ GitHub: {error}'
    if data is None:
        return None, None, f'مفيش ريبو اسمه {owner}/{repo} على GitHub'
    workdir = Path(tempfile.mkdtemp(prefix='apl-repair-'))
    try:
        folder = cli._unpack(data, workdir)
    except ValueError as error:
        shutil.rmtree(workdir, ignore_errors=True)
        return None, None, str(error)
    return folder, lambda: shutil.rmtree(workdir, ignore_errors=True), ''


def repair(name, folder, lock_entry, apply=True):
    """يصلّح مكتبة واحدة. بيرجّع (تم، رسالة).

    الترتيب: الحزم الناقصة الأول (مفيش تنزيل)، وبعدين المحتوى — وبس لو القفل
    فيه بصمة والمصدر لسه بيقدّم نفس المحتوى.
    """
    from core import cli
    found, needs_content, missing = problems(folder, name)
    if not found:
        return True, 'سليمة'
    if missing:
        print('  بنسطّب الحزم الناقصة: ' + '، '.join(missing))
        if not apply:
            print('  (جاف: مش هتسطّب حاجة)')
        else:
            left = cli._install_python_deps(
                (cli._read_package(Path(folder)) or {}).get('requires') or [], owner=name)
            if left:
                return False, 'حزم Python لسه ناقصة: ' + '، '.join(left)
    if not needs_content:
        return True, 'اتصلّحت الحزم، والمكتبة سليمة'
    recorded = ''
    source = ''
    if isinstance(lock_entry, dict):
        recorded = str(lock_entry.get('hash') or '')
        source = str(lock_entry.get('source') or '')
    if not recorded:
        return False, ('مفيش بصمة مسجّلة للمكتبة دي في القفل، فمش هعيد تنزيلها وأنا '
                       'مش قادر أثبت إن المصدر لسه بيقدّم نفس المحتوى. لو عايز تعيد '
                       f'تسطيبها بنفسك: عمار مكتبة تحميل {name} --تحديث')
    origin, cleanup, error = _origin_folder(source, name)
    if error:
        return False, error
    try:
        fresh = tree_hash(origin)
        if fresh != recorded:
            return False, (f'اللي في المصدر مش هو اللي اتسطّب: البصمة المسجّلة '
                           f'{short(recorded)} واللي نزل {short(fresh)}. مش هتركّب حاجة. '
                           'لو المصدر ده مقصود، سطّبها بنفسك: '
                           f'عمار مكتبة تحميل {name} --تحديث')
        if not apply:
            print(f'  (جاف: هيعيد التسطيب من {source} بعد ما البصمة طابقت)')
            return True, 'محتاجة إعادة تسطيب، والبصمة مطابقة'
        code = cli._install_from_folder(origin, name, source, force=True)
    finally:
        if cleanup:
            cleanup()
    if code == 0:
        return True, 'اتصلّحت: المحتوى رجع زي ما كان بالبصمة'
    return False, 'إعادة التسطيب فشلت'


def lock_entries():
    """القفل: {اسم: صف}. مصدر الحقيقة للبصمة والمصدر."""
    from core import cli
    data = cli._read_lock()
    return data if isinstance(data, dict) else {}


def installed():
    """(اسم، مجلد) لكل مكتبة متسطّبة."""
    from core.libraries import registry
    registry.refresh()
    rows = []
    for folder in registry.installed_folders():
        from core.libraries.registry import read_config
        meta = read_config(folder)
        rows.append((str(meta.get('name') or folder.name), Path(folder)))
    return rows


def scan() -> list[tuple[str, Path | None, list[str]]]:
    """كل حاجة مكسورة: [(اسم، مجلد أو None، مشاكل)] — مابيلمسش حاجة."""
    lock = lock_entries()
    rows: list[tuple[str, Path | None, list[str]]] = []
    seen = set()
    for name, folder in installed():
        seen.add(name)
        found, _needs, _missing = problems(folder, name)
        if found:
            rows.append((name, folder, found))
    for name, entry in sorted(lock.items()):
        if name in seen:
            continue
        rows.append((name, None, ['مسجّلة في القفل ومجلدها مش موجود']))
    return rows


def main(args):
    names: list[str] = []
    apply, as_json = True, False
    for item in args:
        if item in ('--جاف', '--dry-run', '--جافّ'):
            apply = False
        elif item in ('--json', '--خرج-json'):
            as_json = True
        elif not item.startswith('-'):
            names.append(item.strip())
    broken = scan()
    if names:
        wanted = {name.lower() for name in names}
        broken = [row for row in broken if row[0].lower() in wanted]
        known = {name.lower() for name, _folder in installed()} | set(lock_entries())
        unknown = [name for name in names if name.lower() not in known]
        for name in unknown:
            print(f'مفيش مكتبة اسمها {name} مثبتة ولا مسجّلة في القفل.', file=sys.stderr)
    rows: list[dict[str, object]] = []
    for name, folder, found in broken:
        print(f'المكتبة {name}:')
        for line in found:
            print('  - ' + line)
        if folder is None:
            # مجلدها راح: نعيد التسطيب من القفل لو المصدر والبصمة موجودين.
            code, message = repair(name, _library_folder() / name, lock_entries().get(name), apply)
        else:
            code, message = repair(name, folder, lock_entries().get(name), apply)
        print('  → ' + message)
        rows.append({'name': name, 'problems': found, 'repaired': code, 'message': message})
    if not broken:
        count = len(installed())
        if as_json:
            print(json.dumps({'libraries': count, 'broken': []}, ensure_ascii=False, indent=2))
        elif names:
            print('المكتبات دي سليمة: ' + '، '.join(names))
        elif count:
            print(f'كل المكتبات المثبتة سليمة ({count} مكتبة).')
        else:
            print('مفيش مكتبات مثبتة، فمفيش حاجة تتصلّح. سطّب واحدة: عمار مكتبة تحميل requests')
        return 0 if not unknown_names(names) else 1
    if as_json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        left = [str(row['name']) for row in rows if not row['repaired']]
        if left:
            print(f'لسه مكسور: {"، ".join(left)} — كل واحدة سببها مكتوب فوق.')
        elif apply:
            print(f'اتصلّح: {len(rows)} مكتبة.')
        else:
            print(f'محتاجة صلّح: {len(rows)} مكتبة (جاف: مالمستش حاجة).')
    # في الجاف الحالة لسه مكسورة، فكود الخروج بيقول الحقيقة مش نية الأمر.
    if not apply and rows:
        return 1
    return 1 if any(not row['repaired'] for row in rows) else 0


def unknown_names(names):
    if not names:
        return []
    known = {name.lower() for name, _folder in installed()} | set(lock_entries())
    return [name for name in names if name.lower() not in known]


def _library_folder():
    from core.libraries.registry import library_home
    return library_home()

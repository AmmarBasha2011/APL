"""حزمة بلا نت للفصول: ملف واحد فيه مكتبات وحزم بايثون بتاعتها، يتركب من غير نت.

المدرّس بيجهّز الحزمة في البيت (نت عادي)، والفصل بيركّبها من غير ما يشوف
GitHub ولا PyPI. الملف بيتحوي:

    apl.lock              النسخ والاعتمادات، بنفس شكل قفل المشروع
    libraries/<اسم>/      مجلد كل مكتبة زي ما هو مسطّب
    wheels/*.whl          حزم Python اللي المكتبات محتاجاها
    README.txt            أمر التركيب

التركيب مابيلمسش الشبكة: المكتبات بتتنسخ من المجلد، وحزم Python بتتسطّب من
الـ wheels بـ`--no-index --find-links`، فلو حاجة ناقصة الأمر بيفشل ويقول
إيه الناقص بدل ما ينزّل من النت في نص الفصل.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

BUNDLE_NAME = "apl-offline.tar.gz"

HELP = """عمار أوفلاين — حزمة مكتبات بلا نت للفصول

  عمار أوفلاين اعمل <مكتبات...> [--خرج ملف]   جهّز حزمة من المكتبات المسطّبة
  عمار أوفلاين ركّب <ملف>                     ركّب حزمة على جهاز من غير نت
  عمار أوفلاين عرض <ملف>                      إيه اللي جوه الحزمة قبل ما تركّبها

الحزمة فيها المكتبات زي ما هي، وحزم Python اللي محتاجاها، و apl.lock بالنسخ.
جهّزها على جهاز فيه نت، وركّبها في الفصل من غير نت.
"""

README_TEXT = """حزمة APL بلا نت
================

التركيب على جهاز فيه APL ومن غير نت:

    عمار أوفلاين ركّب {name}

الحزمة فيها المكتبات دي: {libraries}
وحزم Python اللي محتاجاها موجودة جوه الحزمة نفسها، فمفيش حاجة بتتنزّل من النت.

قبل ما تركّب: عمار أوفلاين عرض {name}
"""


def _library_folder():
    from core.libraries.registry import library_home
    return library_home()


def _read_meta(folder):
    try:
        return json.loads((Path(folder) / "apl-library.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def collect(names, home=None):
    """مجلدات المكتبات المطلوبة، أو رسالة خطأ لكل اللي مش مسطّب."""
    folder = Path(home or _library_folder())
    found, missing = [], []
    for name in names:
        target = folder / name
        if (target / "apl-library.json").is_file():
            found.append(target)
        else:
            missing.append(name)
    return found, missing


def requirements(folders):
    """حزم Python اللي المكتبات دي محتاجاها، من غير تكرار."""
    from core.pipnames import pip_requirements
    items = []
    for folder in folders:
        items.extend(pip_requirements(_read_meta(folder).get("requires") or []))
    seen, result = set(), []
    for item in items:
        key = str(item).lower()
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
    return result


def manifest(folders):
    """apl.lock للحزمة: {اسم: {version, source, requires}}."""
    from core import project_lock
    data = {}
    for folder in folders:
        meta = _read_meta(folder)
        name = meta.get("name") or Path(folder).name
        data[name] = project_lock.entry(meta)
    return data


def download_wheels(specs, target, runner=None):
    """تنزيل حزم Python جوه الحزمة. بيرجّع (نجح؟، مخرَج pip)."""
    specs = list(specs)
    if not specs:
        return True, ""
    from core.cli import _pip_command
    command = _pip_command() + ["download", "--dest", str(target), *specs]
    run = runner or subprocess.run
    result = run(command, capture_output=True, text=True)
    output = (getattr(result, "stdout", "") or "") + (getattr(result, "stderr", "") or "")
    return getattr(result, "returncode", 1) == 0, output


def install_command(wheels, specs):
    """أمر pip اللي بيسطّب من الحزمة من غير نت."""
    from core.cli import _pip_command
    return _pip_command() + ["install", "--no-index", "--find-links", str(wheels), *specs]


def build(names, out_path=None, home=None, runner=None):
    """يبني الحزمة ويرجّع مسارها، أو (None، رسالة خطأ)."""
    folders, missing = collect(names, home=home)
    if missing:
        return None, ('مكتبات مش مسطّبة عندك: ' + '، '.join(missing)
                      + '\n  سطّبها الأول: عمار مكتبة تحميل ' + ' '.join(missing))
    if not folders:
        return None, 'حدد مكتبة واحدة على الأقل. مثال: عمار أوفلاين اعمل numpy'
    target = Path(out_path or BUNDLE_NAME).expanduser()
    if target.suffix not in ('.gz', '.tgz'):
        target = target.with_name(target.name + '.tar.gz')
    wanted = requirements(folders)
    work = Path(tempfile.mkdtemp(prefix='apl-offline-'))
    try:
        if wanted:
            ok, output = download_wheels(wanted, work / 'wheels', runner=runner)
            if not ok:
                return None, ('pip مش قادر ينزّل حزم Python اللي المكتبات محتاجاها:\n'
                              + output.strip()[-1500:])
        staging = work / 'bundle'
        (staging / 'libraries').mkdir(parents=True)
        for folder in folders:
            shutil.copytree(folder, staging / 'libraries' / Path(folder).name)
        if wanted and (work / 'wheels').is_dir():
            shutil.copytree(work / 'wheels', staging / 'wheels')
        data = manifest(folders)
        (staging / 'apl.lock').write_text(
            json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + '\n', encoding='utf-8')
        (staging / 'README.txt').write_text(
            README_TEXT.format(name=target.name, libraries='، '.join(sorted(data))),
            encoding='utf-8')
        target.parent.mkdir(parents=True, exist_ok=True)
        with tarfile.open(target, 'w:gz') as archive:
            # recursive=False: rglob already walks every child, and the default
            # would add each folder's contents a second time.
            for item in sorted(staging.rglob('*')):
                archive.add(item, arcname=str(Path('apl-offline') / item.relative_to(staging)),
                            recursive=False)
        return target, ''
    finally:
        shutil.rmtree(work, ignore_errors=True)


def contents(path):
    """إيه اللي جوه الحزمة: (المكتبات، عدد الـ wheels، القفل)."""
    path = Path(path)
    libraries, wheels, lock = [], 0, {}
    if not path.is_file():
        raise ValueError(f"مفيش ملف بالاسم ده: {path}")
    with tarfile.open(path, 'r:gz') as archive:
        for member in archive.getmembers():
            parts = Path(member.name).parts
            if len(parts) == 3 and parts[1] == 'libraries' and member.isdir():
                libraries.append(parts[2])
            elif len(parts) == 3 and parts[1] == 'wheels' and member.name.endswith('.whl'):
                wheels += 1
            elif len(parts) == 2 and parts[1] == 'apl.lock' and member.isfile():
                handle = archive.extractfile(member)
                if handle is not None:
                    try:
                        lock = json.loads(handle.read().decode('utf-8'))
                    except ValueError:
                        lock = {}
    return sorted(set(libraries)), wheels, lock if isinstance(lock, dict) else {}


def _safe_extract(archive, target):
    """يفك الحزمة عضو عضو بعد التحقق منه، بدل extractall.

    الحزمة ملف بيتنقل بين أجهزة، فمش مسلّم إنها نظيفة: مسارات مطلقة، أو `..`
    بيطلع بره، أو لينك، أو ملف جهاز، كلها بتترفض قبل ما تتكتب حاجة على القرص.
    """
    root = Path(target).resolve()
    for member in archive.getmembers():
        name = Path(member.name)
        if name.is_absolute() or '..' in name.parts:
            raise ValueError(f'مسار مش مقبول جوه الحزمة: {member.name}')
        if not (member.isfile() or member.isdir()):
            raise ValueError(f'عضو مش ملف ولا مجلد جوه الحزمة: {member.name}')
        destination = (root / name).resolve()
        if destination != root and root not in destination.parents:
            raise ValueError(f'مسار بيطلع بره الحزمة: {member.name}')
        if member.isdir():
            destination.mkdir(parents=True, exist_ok=True)
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        source = archive.extractfile(member)
        if source is None:
            raise ValueError(f'مش قادر أقرا {member.name} جوه الحزمة')
        destination.write_bytes(source.read())


def install(path, home=None, runner=None, install_folder=None):
    """تركيب حزمة على الجهاز من غير نت. بيرجّع كود خروج."""
    path = Path(path).expanduser()
    if not path.is_file():
        print(f'مفيش ملف بالاسم ده: {path}', file=sys.stderr)
        return 1
    work = Path(tempfile.mkdtemp(prefix='apl-offline-install-'))
    try:
        try:
            with tarfile.open(path, 'r:gz') as archive:
                _safe_extract(archive, work)
        except (tarfile.TarError, OSError, EOFError, ValueError) as error:
            print(f'الملف {path.name} مش حزمة أوفلاين مقروءة: {error}', file=sys.stderr)
            return 1
        root = work / 'apl-offline'
        if not root.is_dir():
            print(f'الملف {path.name} مش حزمة APL أوفلاين.', file=sys.stderr)
            return 1
        libraries = sorted((root / 'libraries').glob('*')) if (root / 'libraries').is_dir() else []
        if not libraries:
            print(f'الحزمة {path.name} مفيهاش مكتبات.', file=sys.stderr)
            return 1
        print(f'بنركّب {len(libraries)} مكتبة من {path.name}، من غير نت.')
        install_one = install_folder
        if install_one is None:
            from core.cli import _install_from_folder
            install_one = _install_from_folder
        status = 0
        for folder in libraries:
            code = install_one(folder, deps=False)
            if code not in (0, None):
                status = 1
        wheels = root / 'wheels'
        specs = [str(item) for item in sorted(wheels.glob('*.whl'))] if wheels.is_dir() else []
        names = requirements(libraries)
        if names:
            if not specs:
                print('الحزمة مفيهاش wheels، وحزم Python اللي المكتبات محتاجاها مش موجودة '
                      'على الجهاز ده. لازم حزمة اتبنت على جهاز فيه نت.', file=sys.stderr)
                return 1
            command = install_command(wheels, names)
            print('بنسطّب حزم Python من الحزمة: ' + '، '.join(names))
            run = runner or subprocess.run
            result = run(command, capture_output=True, text=True)
            if getattr(result, 'returncode', 1) != 0:
                output = (getattr(result, 'stdout', '') or '') + (getattr(result, 'stderr', '') or '')
                print('pip فشل في تركيب حزم Python من الحزمة:\n' + output.strip()[-1500:],
                      file=sys.stderr)
                return 1
        print(f'خلصنا: {len(libraries)} مكتبة اتركّبت من غير نت.')
        return status
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main(argv):
    args = list(argv)
    if not args or any(item in ('-h', '--help', 'مساعدة') for item in args):
        print(HELP)
        return 0 if args else 2
    action = args[0]
    rest = args[1:]
    out_path = None
    for flag in ('--خرج', '--out'):
        if flag in rest:
            at = rest.index(flag)
            if at + 1 >= len(rest):
                print(f'حدد المسار بعد {flag}.', file=sys.stderr)
                return 2
            out_path = rest[at + 1]
            del rest[at:at + 2]
    plain = [item for item in rest if not item.startswith('-')]
    if action in ('اعمل', 'build', 'جهّز'):
        if not plain:
            print('حدد المكتبات. مثال: عمار أوفلاين اعمل numpy tabulate', file=sys.stderr)
            return 2
        target, error = build(plain, out_path=out_path)
        if target is None:
            print(error, file=sys.stderr)
            return 1
        libraries, wheels, lock = contents(target)
        size = target.stat().st_size / (1024 * 1024)
        print(f'اتعملت الحزمة: {target} ({size:.1f} م.ب)')
        print(f'  مكتبات ({len(libraries)}): ' + '، '.join(libraries))
        print(f'  حزم Python: {wheels} ملف')
        if lock:
            print(f'  القفل: {len(lock)} مكتبة بنسخها')
        print(f'  في الفصل: عمار أوفلاين ركّب {target.name}')
        return 0
    if action in ('ركّب', 'install'):
        if not plain:
            print('حدد ملف الحزمة. مثال: عمار أوفلاين ركّب apl-offline.tar.gz', file=sys.stderr)
            return 2
        return install(plain[0])
    if action in ('عرض', 'show', 'محتوى'):
        if not plain:
            print('حدد ملف الحزمة. مثال: عمار أوفلاين عرض apl-offline.tar.gz', file=sys.stderr)
            return 2
        path = Path(plain[0]).expanduser()
        if not path.is_file():
            print(f'مفيش ملف بالاسم ده: {path}', file=sys.stderr)
            return 1
        try:
            libraries, wheels, lock = contents(path)
        except (tarfile.TarError, OSError, EOFError, ValueError) as error:
            print(f'مش قادر أقرا الحزمة {path.name}: {error}', file=sys.stderr)
            return 1
        print(f'الحزمة {path.name}:')
        print(f'  مكتبات ({len(libraries)}): ' + ('، '.join(libraries) or 'مفيش'))
        print(f'  حزم Python: {wheels} ملف')
        for name in sorted(lock):
            item = lock[name] or {}
            print(f'  {name} {item.get("version") or "أحدث نسخة"}')
        return 0
    print(f'أمر غير معروف: {action}', file=sys.stderr)
    print(HELP)
    return 2


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))

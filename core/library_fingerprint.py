"""مكتبة بصمة: ملفات المكتبة المسطبة زي ما الويل المنشور قال، ولا اتغيّرت.

`عمار مكتبة تحقق` بيسأل سؤال رخيص: فيه إصدار أحدث؟ ده بيسأل سؤال تاني: اللي
على الديسك هو نفسه اللي اتنشر؟ الطريق:

  PyPI → digests.sha256 بتاع الويل → تنزيل الويل → التحقق من البصمة
       → قراية RECORD من جوه الويل → مقارنة كل ملف باللي على الديسك

مفيش تسجيل ثقة من أول مرة: البصمة بتتاخد من PyPI نفسه، مش من الريبو ولا من
الملفات اللي عندنا. ولو حاجة من دول مش متاحة، الأمر بيقول «مش متحقق» مش
«سليم» — ده الأمر اللي بيتشغّل لما حد قلقان، فسكوته أخطر من أي حاجة تانية.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

PYPI = 'https://pypi.org/pypi/{package}/{version}/json'


def _pypi_fixture():
    """مسار ملف فيه رد PyPI جاهز، للاختبار من غير نت."""
    return os.environ.get('APL_FINGERPRINT_PYPI') or ''


def _wheel_fixture():
    """مسار ويل محلي بيتحسب مكان التنزيل، للاختبار من غير نت."""
    return os.environ.get('APL_FINGERPRINT_WHEEL') or ''


def _fixture_path(value):
    """(المسار، سبب الرفض). لازم مسار مطلق لملف موجود، والسبب بيقول أنهي شرط وقع."""
    if not value:
        return None, 'مفيش مسار'
    candidate = Path(value)
    if not candidate.is_absolute():
        return None, f'المسار مش مطلق: {value}'
    try:
        if not candidate.is_file():
            return None, f'مفيش ملف بالمسار ده: {value}'
    except OSError as error:
        return None, f'المسار مش مقروء: {value} ({error})'
    return candidate, ''


def _sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for chunk in iter(lambda: handle.read(65536), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _record_hash(data):
    return base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b'=').decode('ascii')


def release(package, version):
    """(رد PyPI، أو None، وسبب مش لاقيينه)."""
    wanted = _pypi_fixture()
    fixture, refusal = _fixture_path(wanted)
    if wanted and fixture is None:
        return None, f'ملف إجابات PyPI: {refusal}'
    if fixture is not None:
        try:
            return json.loads(fixture.read_text(encoding='utf-8')), ''
        except (OSError, ValueError) as error:
            return None, f'ملف إجابات PyPI مش مقروء: {error}'
    url = PYPI.format(package=package, version=version)
    try:
        with urllib.request.urlopen(url, timeout=20) as response:
            return json.loads(response.read().decode('utf-8')), ''
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None, f'PyPI ماعندهاش {package} {version}'
        return None, f'PyPI ردّ بـ{error.code} على {package} {version}'
    except (urllib.error.URLError, OSError) as error:
        return None, f'مش قادرين نوصل لـPyPI: {error}'


def pick_wheel(files):
    """(الويل، أو None، وليه). بيفضّل ويل نقي بايثون، وبعدين أي ويل."""
    wheels = [item for item in files if str(item.get('filename', '')).endswith('.whl')]
    if not wheels:
        sdist = [item for item in files if str(item.get('filename', '')).endswith(('.tar.gz', '.zip'))]
        if sdist:
            return None, 'الإصدار ده عليه sdist بس، مفيش ويل نتحقق منه على المنصة دي'
        return None, 'مفيش أي ملف منشور للإصدار ده على PyPI'
    for item in wheels:
        if str(item.get('filename', '')).endswith('py3-none-any.whl'):
            return item, ''
    return wheels[0], ''


def _download(url, target):
    wanted = _wheel_fixture()
    fixture, refusal = _fixture_path(wanted)
    if wanted and fixture is None:
        return f'ملف الويل المحلي: {refusal}'
    if fixture is not None:
        target.write_bytes(fixture.read_bytes())
        return ''
    try:
        with urllib.request.urlopen(url, timeout=60) as response:
            target.write_bytes(response.read())
        return ''
    except (urllib.error.URLError, OSError) as error:
        return f'مش قادرين ننزّل الويل: {error}'


def record_rows(wheel_path):
    """صفوف RECORD من جوه الويل: [(مسار، هاش base64 أو ''، حجم أو None)]."""
    try:
        with zipfile.ZipFile(wheel_path) as archive:
            names = [name for name in archive.namelist() if name.endswith('.dist-info/RECORD')]
            if not names:
                return None, 'الويل مافيهوش RECORD، فمفيش حاجة نتطابق عليها'
            text = archive.read(names[0]).decode('utf-8', 'replace')
    except (zipfile.BadZipFile, OSError) as error:
        return None, f'الويل مش مقروء: {error}'
    rows = []
    for line in text.splitlines():
        parts = line.split(',')
        if len(parts) < 3 or not parts[0]:
            continue
        digest = parts[1]
        if digest.startswith('sha256='):
            digest = digest[len('sha256='):]
        size = parts[2]
        rows.append((parts[0], digest, int(size) if size.isdigit() else None))
    return rows, ''


def compare(folder, rows):
    """(المطابقات، الاختلافات، اللي مش موجود). المسارات بتتجاب من قراية المجلد."""
    matched, wrong, absent = [], [], []
    for relative, expected, _size in rows:
        if not expected:
            continue
        parts = [part for part in relative.replace('\\', '/').split('/') if part not in ('', '.', '..')]
        if not parts:
            continue
        target = folder
        for part in parts:
            if not target.is_dir():
                break
            found = None
            for item in target.iterdir():
                if item.name == part:
                    found = item
                    break
            if found is None:
                target = None
                break
            target = found
        if target is None or not target.is_file():
            absent.append(relative)
            continue
        actual = _record_hash(target.read_bytes())
        if actual == expected:
            matched.append(relative)
        else:
            wrong.append((relative, expected, actual))
    return matched, wrong, absent


def inspect(name):
    """التقرير كامل: كل اللي اتفحص، وضد إيه، وكل اللي مش متحقق منه."""
    from core.library_show import installed_folder
    from core.libraries.registry import read_config
    folder = installed_folder(name)
    if folder is None:
        return {'name': name, 'state': 'not-installed',
                'message': f'{name} مش مسطبة. سطّبها: عمار مكتبة تحميل {name}'}
    config = read_config(folder)
    version = str(config.get('version') or '')
    package = str(config.get('package') or name)
    if not version:
        return {'name': name, 'state': 'no-version',
                'message': f'مفيش إصدار مكتوب في apl-library.json بتاع {name}، فمش عارفين نقارن بإيه'}
    data, why = release(package, version)
    if data is None:
        return {'name': name, 'state': 'unreachable',
                'message': f'مش متحقق منه: {why}. التسطيب مش متأكد منه.'}
    files = data.get('urls') or []
    wheel, why = pick_wheel(files)
    if wheel is None:
        return {'name': name, 'state': 'no-wheel',
                'message': f'مش متحقق منه: {why}. التسطيب مش متأكد منه.'}
    expected = str((wheel.get('digests') or {}).get('sha256') or '')
    if not expected:
        return {'name': name, 'state': 'no-digest',
                'message': 'مش متحقق منه: PyPI ماعندهاش sha256 للويل ده. التسطيب مش متأكد منه.'}
    import tempfile
    handle, temp = tempfile.mkstemp(suffix='.whl')
    os.close(handle)
    target = Path(temp)
    why = _download(str(wheel.get('url') or ''), target)
    if why:
        return {'name': name, 'state': 'unreachable', 'message': f'مش متحقق منه: {why}'}
    actual = _sha256_file(target)
    if actual != expected:
        try:
            target.unlink()
        except OSError:
            pass
        return {'name': name, 'state': 'wheel-mismatch',
                'message': (f'الويل اللي نزل مش زي اللي PyPI قالت: المتوقع {expected}، '
                            f'اللي نزل {actual}. مفيش مقارنة، والويل مترمي.')}
    rows, why = record_rows(target)
    try:
        target.unlink()
    except OSError:
        pass
    if rows is None:
        return {'name': name, 'state': 'no-record', 'message': f'مش متحقق منه: {why}'}
    hashed = [row for row in rows if row[1]]
    if not hashed:
        return {'name': name, 'state': 'no-hashes',
                'message': 'مش متحقق منه: RECORD في الويل مفيهوش هاشات، فمفيش حاجة نتطابق عليها.'}
    matched, wrong, absent = compare(folder, rows)
    return {'name': name, 'state': 'checked', 'version': version,
            'wheel': str(wheel.get('filename') or ''), 'digest': expected,
            'matched': matched, 'wrong': wrong, 'absent': absent}


def report(info):
    state = info['state']
    if state in ('not-installed', 'no-version'):
        print(info['message'])
        return 1
    if state in ('unreachable', 'no-wheel', 'no-digest', 'no-record', 'no-hashes', 'wheel-mismatch'):
        print(info['message'])
        return 1
    name, version = info['name'], info['version']
    count = len(info['matched'])
    if not info['wrong'] and not info['absent']:
        print(f'{name} {version}: {count} ملف اتطابقوا مع RECORD بتاع {info["wheel"]}، '
              f'والويل sha256 بتاعه زي PyPI ({info["digest"][:12]}…). التسطيب متحقق منه.')
        return 0
    for relative, expected, found in info['wrong']:
        print(f'{relative}: المتوقع {expected}، اللي على الديسك {found}.')
    for relative in info['absent']:
        print(f'{relative}: في RECORD ومش موجود على الديسك.')
    print(f'فيه {len(info["wrong"]) + len(info["absent"])} ملف مش زي الويل. '
          f'رجّعها نضيفة: عمار مكتبة صلّح {name}')
    return 1


def main(args):
    names = [word for word in args if not word.startswith('-')]
    if not names:
        print('حدد اسم المكتبة. مثال: عمار مكتبة بصمة requests')
        return 1
    return report(inspect(names[0]))

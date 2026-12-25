"""مكتبة بصمة: ملفات المكتبة زي ما الويل المنشور قال، ولا اتغيّرت.

الفحوص دي بتشغّل الأمر الحقيقي على مجلد مكتبات مؤقت وعلى ويل حقيقي بيتولّد هنا:
`APL_LIBRARIES` بيوجّه المجلد، `APL_FINGERPRINT_PYPI` بيوجّه رد PyPI،
`APL_FINGERPRINT_WHEEL` بيوجّه التنزيل. مفيش نت، ومفيش تسجيل ثقة من أول مرة:
البصمة جاية من الرد نفسه، والفحص بيتأكد إنها اللي بتحكم.
"""
import base64
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
failures = 0


def check(label, ok, detail=''):
    global failures
    print(('PASS  ' if ok else 'FAIL  ') + label + (('  ' + str(detail)) if not ok and detail else ''))
    if not ok:
        failures += 1


def record_hash(data):
    if isinstance(data, str):
        data = data.encode('utf-8')
    return base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b'=').decode('ascii')


def make_wheel(folder, name, version, files):
    """ويل حقيقي: zip فيه الملفات و RECORD بهاشاتها، وبيانات صح."""
    wheel = folder / f'{name}-{version}-py3-none-any.whl'
    dist = f'{name}-{version}.dist-info'
    rows = []
    with zipfile.ZipFile(wheel, 'w') as archive:
        for relative, data in files.items():
            archive.writestr(relative, data)
            rows.append(f'{relative},sha256={record_hash(data)},{len(data)}')
        rows.append(f'{dist}/RECORD,,')
        archive.writestr(f'{dist}/RECORD', '\n'.join(rows) + '\n')
        archive.writestr(f'{dist}/METADATA', f'Name: {name}\nVersion: {version}\n')
    return wheel, hashlib.sha256(wheel.read_bytes()).hexdigest()


def make_library(home, name, version, files, package=None):
    folder = home / name
    (folder / 'package').mkdir(parents=True, exist_ok=True)
    config = {'name': name, 'version': version, 'package': package or name}
    (folder / 'apl-library.json').write_text(json.dumps(config, ensure_ascii=False), encoding='utf-8')
    for relative, data in files.items():
        target = folder / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(data, encoding='utf-8')
    return folder


def pypi_json(folder, name, version, wheel, digest, extra=None):
    files = [{'filename': wheel.name, 'url': f'https://files.example/{wheel.name}',
              'digests': {'sha256': digest}}]
    if extra:
        files = extra + files
    path = folder / 'pypi.json'
    path.write_text(json.dumps({'info': {'name': name, 'version': version}, 'urls': files}), encoding='utf-8')
    return path


def run(home, pypi=None, wheel=None, args=('requests',)):
    env = dict(os.environ)
    env['APL_LIBRARIES'] = str(home)
    env.pop('APL_FINGERPRINT_PYPI', None)
    env.pop('APL_FINGERPRINT_WHEEL', None)
    if pypi:
        env['APL_FINGERPRINT_PYPI'] = str(pypi)
    if wheel:
        env['APL_FINGERPRINT_WHEEL'] = str(wheel)
    return subprocess.run([sys.executable, '-m', 'apl', 'مكتبة', 'بصمة', *args],
                          cwd=str(ROOT), env=env, capture_output=True, text=True)


def main():
    files = {'requests/__init__.py': 'x = 1\n', 'requests/api.py': 'def get(): pass\n'}
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        home = work / 'libraries'
        home.mkdir()
        wheel, digest = make_wheel(work, 'requests', '2.31.0', files)
        pypi = pypi_json(work, 'requests', '2.31.0', wheel, digest)

        make_library(home, 'requests', '2.31.0', files)
        result = run(home, pypi, wheel)
        check('تطابق كامل: بيرجع 0', result.returncode == 0, result.stdout + result.stderr)
        check('بيقول عدد الملفات اللي اتطابقت', '2 ملف' in result.stdout, result.stdout)
        check('بيقول ضد أنهي ويل', '2.31.0-py3-none-any.whl' in result.stdout, result.stdout)
        check('بيقول إن البصمة زي PyPI', 'زي PyPI' in result.stdout, result.stdout)
        check('مابيقولش سليم من غير تفاصيل', 'متحقق منه' in result.stdout, result.stdout)

        # ملف اتغيّر على الديسك
        (home / 'requests' / 'requests' / 'api.py').write_text('def get(): return 1\n', encoding='utf-8')
        result = run(home, pypi, wheel)
        check('اختلاف: بيرجع 1', result.returncode == 1, result.stdout)
        check('بيسمّي الملف اللي اتغيّر', 'requests/api.py' in result.stdout, result.stdout)
        check('بيقول المتوقع والموجود', 'المتوقع' in result.stdout and 'على الديسك' in result.stdout, result.stdout)
        check('بيدي أمر الإصلاح', 'عمار مكتبة صلّح requests' in result.stdout, result.stdout)
        check('مابيصلّحش بنفسه', (home / 'requests' / 'requests' / 'api.py').read_text(encoding='utf-8') == 'def get(): return 1\n')

        # ملف ناقص
        (home / 'requests' / 'requests' / 'api.py').unlink()
        result = run(home, pypi, wheel)
        check('ملف ناقص: بيرجع 1 وبيسمّيه', result.returncode == 1 and 'requests/api.py' in result.stdout, result.stdout)

        # sdist بس
        make_library(home, 'requests', '2.31.0', files)
        sdist = [{'filename': 'requests-2.31.0.tar.gz', 'url': 'https://files.example/r.tar.gz',
                  'digests': {'sha256': 'a' * 64}}]
        only_sdist = work / 'sdist.json'
        only_sdist.write_text(json.dumps({'urls': sdist}), encoding='utf-8')
        result = run(home, only_sdist, wheel)
        check('sdist بس: بيقول مش متحقق', result.returncode == 1 and 'sdist' in result.stdout, result.stdout)
        check('sdist بس: مابيدّعيش إنه سليم',
              'التسطيب متحقق منه' not in result.stdout and 'مش متأكد' in result.stdout, result.stdout)

        # PyPI مش متاحة
        result = run(home, work / 'missing.json', wheel)
        check('PyPI مش متاحة: بيرجع 1', result.returncode == 1, result.stdout)
        check('PyPI مش متاحة: بيقول مش متحقق منه', 'مش متحقق منه' in result.stdout, result.stdout)

        # بصمة الويل مختلفة عن اللي PyPI قالت
        pypi_bad = pypi_json(work, 'requests', '2.31.0', wheel, 'b' * 64)
        result = run(home, pypi_bad, wheel)
        check('بصمة الويل غلط: مابيقارنش الملفات', result.returncode == 1 and 'مفيش مقارنة' in result.stdout, result.stdout)

        # RECORD من غير هاشات
        plain = work / 'plain'
        plain.mkdir()
        wheel2, digest2 = make_wheel(plain, 'requests', '2.31.0', files)
        with zipfile.ZipFile(wheel2, 'a') as archive:
            archive.writestr('requests-2.31.0.dist-info/RECORD', 'requests/__init__.py,,\n')
        pypi2 = pypi_json(work, 'requests', '2.31.0', wheel2, hashlib.sha256(wheel2.read_bytes()).hexdigest())
        result = run(home, pypi2, wheel2)
        check('RECORD من غير هاشات: بيقول مش متحقق', result.returncode == 1 and 'هاشات' in result.stdout, result.stdout)

        # مش مسطبة
        result = run(home, pypi, wheel, args=('numpy',))
        check('مش مسطبة: بيقول سطّبها', result.returncode == 1 and 'مش مسطبة' in result.stdout, result.stdout)

    print('كله نجح' if failures == 0 else f'{failures} فشل')
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())

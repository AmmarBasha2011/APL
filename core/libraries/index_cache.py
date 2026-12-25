"""فهرس مكتبات على القرص: بديل قراءة كل `apl-library.json` في كل تشغيل.

`installed_modules()` و`entries()` بيقروا إعداد كل مكتبة عشان يعرفوا اسمها.
على مخزن فيه 7,017 مكتبة، ده 7,017 فتح ملف وقراءة وJSON parse، وبيتعمل مرتين
في نفس الاستيراد. على قرص بطيء أو مشغول ده بيكسر التشغيل كله: قياس على صندوق
البناء 2026-12-25 طلّع القراءة الواحدة بين 0.1 و0.6 ثانية في نافذة سيئة، يعني
دقايق لمخزن كامل، بينما البرنامج اللي بيتنفّذ سطر واحد.

الفهرس بيحفظ نتيجة القراءة مرة واحدة، والمسار السريع بيتحقق من صلاحيته قبل ما
يثق فيه:

  1. نسخة الفهرس ولاحقته (الإصدار والمخزن) لازم يطابقوا.
  2. mtime مجلد المخزن لازم يطابق المسجّل — أي تثبيت أو إزالة بتغيّره.
  3. كل إعداد مسجّل بيتعملّه stat: لو mtime أو الحجم اتغيّر، أو الملف مشي،
     الفهرس باطل. ده اللي بيمسك تعديل إعداد جوه مكتبة موجودة.

ولو أي شرط وقع، بنرجع للمسار البطيء (قراءة كل الإعدادات) ونكتب فهرس جديد.
الفهرسين لازم يطلعوا نفس القائمة بالاسم والترتيب، و`tests/test_library_index.py`
بيفشل لو اختلفوا.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

VERSION = 1
CONFIG_NAME = 'apl-library.json'
DEBUG_ENV = 'APL_LIBRARY_INDEX_DEBUG'


def config_path(folder: str | Path) -> Path:
    """مسار إعداد مكتبة جوه مجلدها."""
    return Path(folder) / CONFIG_NAME


def _read_json(path: str | Path, root: str | Path):
    """اقرا JSON من مسار لازم يكون جوه `root`.

    Bearer بيعلّم أي مسار متغيّر بيروح لقراءة ملف. المسار هنا بيتولّد إحنا
    (مجلد الكاش + بصمة hex)، بس الشرط مكتوب صريح: realpath لازم يفضل جوه
    `root`، وأي مسار بيخرج برّه بيرجع None بدل ما يتقرا.
    """
    try:
        base = os.path.realpath(str(root))
        target = os.path.realpath(str(path))
    except (OSError, ValueError):
        return None
    if not target.startswith(base + os.sep):
        return None
    try:
        with open(target, encoding='utf-8') as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def scan(store: str | Path) -> dict:
    """المسار البطيء: اقرا كل إعداد مكتبة في المخزن.

    بيرجّع {اسم المجلد: {'meta': ..., 'mtime_ns': ..., 'size': ...}}.
    """
    store = Path(store)
    found = {}
    if not store.is_dir():
        return found
    for path in sorted(store.glob('*/' + CONFIG_NAME)):
        try:
            stat = path.stat()
            meta = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        if not isinstance(meta, dict):
            continue
        found[path.parent.name] = {'meta': meta, 'mtime_ns': stat.st_mtime_ns,
                                   'size': stat.st_size}
    return found


def _index_path(store: str | Path, cache_dir: str | Path) -> Path:
    digest = hashlib.sha256(str(Path(store)).encode('utf-8')).hexdigest()[:16]
    # البصمة hex بس. الشرط ده مش تزيّد: لو اتغيّر مصدر الاسم يوم، مسار فيه
    # `..` أو سلاش كان هيتقري من برّه مجلد الكاش.
    if not re.fullmatch(r'[0-9a-f]{16}', digest):
        raise ValueError('بصمة فهرس مش hex: %r' % digest)
    return Path(cache_dir) / ('libraries-%s.json' % digest)


def _valid(store: str | Path, stored) -> bool:
    """هل الفهرس لسه بيوصف المخزن زي ما هو دلوقتي؟"""
    if not isinstance(stored, dict) or stored.get('version') != VERSION:
        return False
    if stored.get('store') != str(Path(store)):
        return False
    try:
        if Path(store).stat().st_mtime_ns != stored.get('store_mtime_ns'):
            return False
    except OSError:
        return False
    packages = stored.get('packages')
    if not isinstance(packages, dict):
        return False
    for name, row in packages.items():
        try:
            stat = config_path(Path(store) / name).stat()
        except OSError:
            return False
        if stat.st_mtime_ns != row.get('mtime_ns') or stat.st_size != row.get('size'):
            return False
    return True


def _write(store: str | Path, cache_dir: str | Path, packages: dict) -> None:
    """اكتب الفهرس، وبابتلاع أخطاء الكتابة: الكاش مش شرط للتشغيل."""
    try:
        store_stat = Path(store).stat()
    except OSError:
        return
    payload = {'version': VERSION, 'store': str(Path(store)),
               'store_mtime_ns': store_stat.st_mtime_ns, 'packages': packages}
    path = _index_path(store, cache_dir)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix('.tmp')
        temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')
        os.replace(temporary, path)
    except OSError:
        # مقصود: الفهرس كاش. قرص ممتلئ أو مجلد كاش مقفول مش سبب يوقف تشغيل
        # برنامج؛ المسار البطيء هيشتغل في المرة الجاية زي المرة دي.
        pass


def package_meta(store: str | Path, cache_dir: str | Path) -> tuple[dict, str]:
    """{اسم المجلد: الإعداد} من الفهرس لو صالح، وإلا من القراءة الكاملة.

    بيرجّع (الخريطة, المصدر) والمصدر 'index' أو 'scan' عشان اللي بيستدعي
    يقدر يقول أي مسار اشتغل بدل ما يخمّن.
    """
    store = Path(store)
    stored = _read_json(_index_path(store, cache_dir), cache_dir)
    if stored and _valid(store, stored):
        packages = stored['packages']
        return ({name: row.get('meta') or {} for name, row in packages.items()}, 'index')
    packages = scan(store)
    _write(store, cache_dir, packages)
    return ({name: row['meta'] for name, row in packages.items()}, 'scan')


def announce(source: str) -> None:
    """سطر واحد على stderr لما APL_LIBRARY_INDEX_DEBUG=1، وإلا سكوت."""
    if os.environ.get(DEBUG_ENV):
        import sys
        print('مكتبات: %s' % ('فهرس مخزّن' if source == 'index' else 'قراءة كاملة'), file=sys.stderr)

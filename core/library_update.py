"""مكتبة حدّث: المكتبة القديمة بتتحدّث فعلًا، والقفل والبيئة بيفضلوا متسقين.

قبل كده `عمار مكتبة تحقق` كان بيقارن ويقول «حدّثها: عمار مكتبة تحميل <اسم>
--تحديث» — يعني الأمر اللي بيعرف المشكلة مش هو اللي بيحلها. الأمر ده بيقفل
الحلقة: بيقارن، بينزّل النسخة المنشورة، وبيتأكد إن اللي اتسطّب هو النسخة اللي
قال إنه هيسطّبها.

التحديث اللي بيوقف في نصه أسوأ من مكتبة قديمة: المكتبة بتبقى بنص إصدار، والقفل
بيقول حاجة تانية، والبرنامج بيفضل يشتغل على مزيج. عشان كده كل تحديث بيتعمل على
خطوتين:

1. نسخة من المجلد القديم ومن صفّه في القفل (نسخة كاملة على الديسك، مش وعد).
2. التنزيل والتسطيب، وبعدها قراءة الإصدار اللي اتسطّب فعلًا ومقارنته بالمنشور.

لو أي خطوة فشلت، المجلد القديم وصفّ القفل بيترجعوا زي ما كانوا، والأمر بيقول
ليه. القفل هو قفل البيئة الشغالة (قفل المشروع لو انت جوه بيئة مشروع، وإلا قفل
الجهاز)، فالتحديث بيكتب في نفس المكان اللي `عمار مكتبة قفل` بيقرا منه.
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path


def installed_versions():
    """[(اسم، مجلد، إصدار، بيان)] للمكتبات المثبتة."""
    from core.libraries import registry
    from core.libraries.registry import read_config
    registry.refresh()
    rows = []
    for folder in registry.installed_folders():
        meta = read_config(folder)
        name = str(meta.get('name') or folder.name)
        rows.append((name, Path(folder), str(meta.get('version') or ''), meta))
    return rows


def outdated(names=None):
    """المكتبات اللي عندها نسخة أحدث منشورة: صفوف library_stale."""
    from core import library_stale
    wanted = {name.lower() for name in names} if names else None
    rows = []
    for name, _folder, version, meta in installed_versions():
        if wanted is not None and name.lower() not in wanted:
            continue
        row = library_stale.check(name, version, meta)
        if row['verdict'] == 'stale':
            rows.append(row)
    return rows


def folder_of(name):
    """مجلد المكتبة من قايمة المكتبات المثبتة على الديسك، مش من نص الاسم.

    الاسم جايب من بيان المكتبة، والبيان دخل خارجي: بنستخدمه للمطابقة بس،
    والمسار اللي بيتلمس جايب من `installed_folders` (قراءة مجلد المكتبات).
    """
    for entry_name, folder, _version, _meta in installed_versions():
        if entry_name == name:
            return folder
    return None


def _backup(folder, work):
    """نسخة كاملة من مجلد المكتبة، أو None لو مفيش مجلد."""
    folder = Path(folder)
    if not folder.is_dir():
        return None
    target = Path(work) / folder.name
    shutil.copytree(folder, target, symlinks=True)
    return target


def _restore(work, name):
    """يرجّع المجلد القديم مكان الجديد، أو يمسح الجديد لو مكنش فيه قديم.

    الطرفين بيتجابوا من قراءة المجلدات نفسها (`iterdir`) مش من نص: اسم المكتبة
    بيتطابق على اللي موجود، ومفيش مسار بيتركّب من الاسم. القاعدة في CLAIMS.md.
    """
    from core import cli
    home = cli._library_folder()
    target = next((item for item in home.iterdir()
                   if item.is_dir() and item.name == name), None)
    if target is None:
        return
    backup = next((item for item in Path(work).iterdir() if item.is_dir()), None)
    shutil.rmtree(target, ignore_errors=True)
    if backup is not None:
        shutil.copytree(backup, target, symlinks=True)


def update_one(row, apply=True):
    """تحديث مكتبة واحدة. بيرجّع (تم، رسالة)."""
    from core import cli
    from core.libraries.registry import read_config
    name = row['name']
    before = row['installed'] or '؟'
    after = row['published'] or '؟'
    folder = folder_of(name)
    if folder is None:
        return False, 'مجلد المكتبة مش موجود في مجلد المكتبات، مفيش حاجة أرجّعها'
    if not apply:
        return True, f'هيتحدّث من {before} لـ{after} (جاف: مالمستش حاجة)'
    previous = cli._read_lock().get(name)
    # مكتبة اتسطّبت من مجلد على الجهاز بتتحدّث من نفس المجلد: ده مصدرها الحقيقي.
    # غير كده الاسم بيدوّر على ريبوها في الكتالوج.
    source = str((previous or {}).get('source') or '')
    spec = source if source and Path(source).expanduser().is_dir() else name
    work = Path(tempfile.mkdtemp(prefix='apl-update-'))
    try:
        _backup(folder, work)
        code = cli._library_install(spec, force=True)
        version = str((read_config(folder) or {}).get('version') or '')
        if code != 0 or version != row['published']:
            _restore(work, name)
            cli._write_lock(name, previous)
            reason = ('التسطيب فشل' if code != 0
                      else f'اللي اتسطّب {version or "من غير إصدار"} مش {after}')
            return False, f'رجعت لـ{before}: {reason}. القفل والمجلد زي ما كانوا'
        return True, f'اتحدّثت من {before} لـ{version}'
    except Exception as error:  # noqa: BLE001 - أي استثناء بيرجّع النسخة القديمة
        _restore(work, name)
        cli._write_lock(name, previous)
        return False, f'رجعت لـ{before}: {error}. القفل والمجلد زي ما كانوا'
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main(args):
    names: list[str] = []
    everything, apply = False, True
    for item in args:
        if item in ('--الكل', '--all'):
            everything = True
        elif item in ('--جاف', '--dry-run'):
            apply = False
        elif not item.startswith('-'):
            names.append(item.strip())
    rows = outdated(names or None)
    if not names and not everything:
        print('حدد مكتبة: عمار مكتبة حدّث <اسم> — أو --الكل للمكتبات القديمة كلها.')
        return 2
    if not rows:
        print('مفيش حاجة تتحدّث: كل المكتبات المطلوبة عندها أحدث نسخة منشورة.')
        return 0
    failed = []
    for row in rows:
        print(f'المكتبة {row["name"]}: عندك {row["installed"] or "؟"}، والمنشور '
              f'{row["published"] or "؟"}.')
        ok, message = update_one(row, apply)
        print('  → ' + message)
        if not ok:
            failed.append(row['name'])
    if failed:
        print('ماتحدّثتش: ' + '، '.join(failed) + ' — كل واحدة سببها فوق، والقديم زي ما هو.')
        return 1
    if apply:
        print(f'اتحدّثت {len(rows)} مكتبة.')
    else:
        print(f'محتاجة تحديث: {len(rows)} مكتبة (جاف: مالمستش حاجة).')
    return 1 if not apply else 0

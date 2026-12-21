"""مكتبة ليه-مش-مقروءة: ليه المكتبة مش مقروءة، ومين المسؤول، والخطوة الجاية.

لما مكتبة مش بتتقرا، اللي بيطلع للمستخدم رسالة من جوه كود المكتبة: خطأ صياغة في
ملف هو ماعملهوش، أو ملف مش موجود، أو حزمة بايثون اتشالت من تحت المكتبة. الرسالة
بتقول إيه اللي وقع، مش ليه، ومابتقولش مين المسؤول: هو ولا المكتبة.

الأمر ده بيرد على التلاتة: إيه اللي مكسور، مين المسؤول، وإيه الخطوة الجاية.
المسؤولية بتتحدد من البصمة اللي التسطيب سجّلها في القفل:

- بصمة المحتوى اللي عندك = البصمة المسجّلة وقت التسطيب: اللي عندك هو اللي
  المكتبة نشرته بالظبط، فالمشكلة في المكتبة نفسها، والصلّح هيرجّع نفس المحتوى.
- البصمة مختلفة: الملف اتغيّر بعد التسطيب (تعديل محلي أو نسخة باظت)، فالمشكلة
  عندك، والصلّح بيرجّع اللي اتسطّب.
- مفيش بصمة (مكتبة قديمة): مفيش دليل، فالأمر بيقول كده بدل ما يخمّن.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

#: الحالات اللي بتتصلّح بالصلّح، والحالات اللي محتاجة إعادة تسطيب صريحة.
FIXABLE = ('ملف المكتبة', 'apl-library.json', 'حزم Python')


def _folder_for(name):
    """مجلد المكتبة، أو None لو مش مسطبة.

    المجلد بيتدوّر عليه بالاسم كمان مش بالبيان بس: مكتبة اتشال منها
    `apl-library.json` مش هتظهر في `installed_folders`، وهي بالظبط الحالة اللي
    المستخدم بيسأل عنها.
    """
    from core.libraries import registry
    from core.libraries.registry import library_home, read_config
    registry.refresh()
    for folder in registry.installed_folders():
        meta = read_config(folder)
        if str(meta.get('name') or folder.name) == name:
            return Path(folder)
    candidate = library_home() / name
    return candidate if candidate.is_dir() else None


def blame(folder, lock_entry):
    """مين المسؤول: 'library' أو 'you' أو 'unknown'، ومعاها السبب."""
    from core.library_repair import tree_hash
    recorded = ''
    if isinstance(lock_entry, dict):
        recorded = str(lock_entry.get('hash') or '')
    if not recorded:
        return 'unknown', 'مفيش بصمة مسجّلة للمكتبة دي في القفل، فمفيش دليل على المحتوى'
    if tree_hash(folder) == recorded:
        return 'library', 'المحتوى اللي عندك هو اللي المكتبة نشرته بالظبط (البصمة مطابقة)'
    return 'you', 'المحتوى اللي عندك اتغيّر بعد التسطيب (البصمة مختلفة)'


def repo_for(name):
    """ريبو المكتبة من الكتالوج، للبلاغ."""
    from core import library_stale
    return library_stale.repo_for(name)


def explain(name):
    """تقرير مكتبة واحدة: مشاكلها، المسؤول، والخطوة الجاية."""
    from core import cli
    from core import library_repair
    row = {'name': name, 'folder': '', 'readable': True, 'problems': [],
           'blame': '', 'why': '', 'next': [], 'repo': ''}
    folder = _folder_for(name)
    if folder is None:
        row['readable'] = False
        row['problems'] = ['المكتبة مش مسطبة أصلًا']
        row['blame'] = 'absent'
        row['why'] = 'مفيش مكتبة بالاسم ده في مجلد المكتبات'
        row['next'] = [f'عمار مكتبة تحميل {name}']
        return row
    row['folder'] = str(folder)
    found, _needs_content, _missing = library_repair.problems(folder, name)
    if not found:
        return row
    row['readable'] = False
    row['problems'] = found
    lock = cli._read_lock()
    entry = lock.get(name) if isinstance(lock, dict) else None
    row['blame'], row['why'] = blame(folder, entry)
    row['repo'] = repo_for(name)
    content = [item for item in found if not item.startswith('حزم Python')]
    if not content:
        # المشكلة في حزم بايثون بس: المحتوى سليم، والصلّح بيسطّب الحزم من غير تنزيل.
        row['blame'] = 'you'
        row['why'] = 'المحتوى اللي عندك زي ما اتسطّب، بس حزم بايثون اللي المكتبة محتاجاها مش موجودة'
        row['next'] = [f'عمار مكتبة صلّح {name}']
    elif row['blame'] == 'library':
        # الصلّح هيرجّع نفس المحتوى المكسور، فمش هو الخطوة الجاية.
        row['next'] = [f'عمار مكتبة تحقق {name}']
        if row['repo']:
            row['next'].append('بلّغ المكتبة: https://github.com/' + row['repo'])
    elif row['blame'] == 'you':
        row['next'] = [f'عمار مكتبة صلّح {name}']
    else:
        row['next'] = [f'عمار مكتبة تحميل {name} --تحديث']
    return row


def render(row):
    """سطور عربية لمكتبة واحدة."""
    if row['readable']:
        return [f'المكتبة {row["name"]} مقروءة: مفيش حاجة مكسورة فيها.']
    lines = [f'المكتبة {row["name"]} مش مقروءة:']
    for item in row['problems']:
        lines.append('  - ' + item)
    who = {'library': 'المكتبة نفسها', 'you': 'عندك انت',
           'unknown': 'مش معروف', 'absent': 'مفيش مكتبة'}[row['blame']]
    lines.append(f'  المسؤول: {who} — {row["why"]}.')
    if row['blame'] == 'library':
        lines.append('  الصلّح مش هيساعد: هيرجّع نفس المحتوى اللي المكتبة نشرته.')
    for step in row['next']:
        lines.append('  ' + step)
    return lines


def main(args):
    names: list[str] = []
    as_json = False
    for item in args:
        if item in ('--json', '--خرج-json'):
            as_json = True
        elif not item.startswith('-'):
            names.append(item.strip())
    if not names:
        print('حدد اسم المكتبة: عمار مكتبة ليه-مش-مقروءة <اسم>', file=sys.stderr)
        return 2
    rows = [explain(name) for name in names]
    if as_json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        for row in rows:
            for line in render(row):
                print(line)
    return 0 if all(row['readable'] for row in rows) else 1

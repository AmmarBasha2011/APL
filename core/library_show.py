"""مكتبة اعرض: المكتبة بتضيف إيه قبل ما تسطّبها.

`عمار مكتبة جرّب` بيدّي نداء حقيقي واحد، بس بعد التسطيب. اللي بيدوّر على مكتبة
عايز يعرف قبل ما ينزّل حاجة: الكلمات اللي هتتضاف لبرنامجه، والفئة والرخصة،
وحزم بايثون اللي هتتسطّب، وحجم الكلام اللي جاي معاها. الأمر ده بيجاوب من
الكتالوج وفهرس الكلمات المرفوعين مع APL، فمفيش تنزيل ولا تسطيب.

الكلمات نفسها بتتقرا من `data/library_words.json` (كلمة -> مكتبة)، والعدّ
والفئة والرخصة من `data/library_meta.json`. حزم بايثون مبتتقالش إلا للمكتبة
المسطّبة، لأنها مكتوبة في بيانها اللي جوه مجلدها: مش هنخمّن حزم مكتبة لسه
ماتنزّلتش.

القاعدة اللي بيمشي عليها (CLAIMS.md): مفيش مسار بيتركّب من اسم جاي من بره.
اسم المكتبة بيتطابق على الكتالوج وعلى اللي في مجلد المكتبات؛ ولو مالقاش حاجة
بيقول «مش لاقيها» بدل ما يخمّن.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

#: أقصى عدد كلمات بيتعرض كمثال؛ الباقي بيتعدّ.
SAMPLE = 8


def _data_file(name):
    """ملف بيانات مرفوع مع APL (أو مع النسخة المسطّبة)."""
    here = Path(__file__).resolve().parent.parent / "data" / name
    bundle = getattr(sys, "_MEIPASS", None)
    candidates = [here] + ([Path(bundle) / "data" / name] if bundle else [])
    for path in candidates:
        if path.is_file():
            return path
    return None


def _read_json(name, default):
    path = _data_file(name)
    if path is None:
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def catalog_rows():
    """صفوف الكتالوج المرفوع: [{'name', 'repo', 'title'}]."""
    from core import library_catalog
    try:
        rows = library_catalog.shipped()
    except Exception:  # noqa: BLE001 - كتالوج مش متاح مش عذر للسقوط
        return []
    return [row for row in rows if isinstance(row, dict) and row.get('name')]


def find(name):
    """صف المكتبة في الكتالوج بالاسم (من غير حساسية لحالة الحروف)."""
    wanted = (name or '').strip().lower()
    if not wanted:
        return None
    for row in catalog_rows():
        if str(row.get('name') or '').lower() == wanted:
            return row
    return None


def words_for(name):
    """كلمات المكتبة العربية من فهرس الكلمات المرفوع، مرتّبة."""
    table = _read_json('library_words.json', {})
    if not isinstance(table, dict):
        return []
    return sorted(word for word, library in table.items() if library == name)


def meta_for(name):
    """الفئة والرخصة والعدّ من ملف الميتاداتا، أو {} لو مش موجود."""
    from core import library_meta
    meta = library_meta.load()
    if not isinstance(meta, dict):
        return {}
    return library_meta.row(meta, name)


def installed_folder(name):
    """مجلد المكتبة لو مسطبة: بيتجاب من قراءة مجلد المكتبات نفسه."""
    from core.libraries.registry import library_home, read_config
    home = library_home()
    if not home.is_dir():
        return None
    for item in sorted(home.iterdir()):
        if not item.is_dir():
            continue
        meta = read_config(item)
        if str(meta.get('name') or item.name) == name:
            return item
    return None


def describe(name):
    """تقرير مكتبة واحدة قبل التسطيب."""
    row = find(name)
    if row is None:
        return {'name': name, 'found': False,
                'message': f'مفيش مكتبة اسمها {name} في الكتالوج. جرّب: عمار مكتبة بحث {name}'}
    title = str(row.get('title') or '')
    info = meta_for(str(row['name']))
    folder = installed_folder(str(row['name']))
    words = words_for(str(row['name']))
    requires = []
    if folder is not None:
        from core.libraries.registry import read_config
        requires = [str(item) for item in (read_config(folder).get('requires') or [])]
    return {
        'name': str(row['name']),
        'found': True,
        'title': title,
        'repo': str(row.get('repo') or ''),
        'category': str(info.get('category') or ''),
        'license': str(info.get('license') or ''),
        'words': info.get('words'),
        'sample': words[:SAMPLE],
        'more': max(0, len(words) - SAMPLE),
        'python': requires,
        'installed': folder is not None,
        'command': 'عمار مكتبة تحميل ' + str(row['name']),
    }


def render(info):
    """سطور عربية لمكتبة واحدة."""
    if not info['found']:
        return [info['message']]
    lines = [f'المكتبة {info["name"]}' + (f' — {info["title"]}' if info['title'] else '')]
    if info['category']:
        lines.append('  الفئة: ' + info['category'])
    if info['words']:
        lines.append(f'  بتضيف {info["words"]} كلمة عربية تقدر تستخدمها في برنامجك')
    elif info['sample']:
        lines.append(f'  بتضيف {len(info["sample"])} كلمة عربية على الأقل')
    if info['sample']:
        more = f'، و{info["more"]} كلمة كمان' if info['more'] else ''
        lines.append('  منها: ' + '، '.join(info['sample']) + more)
    if info['python']:
        lines.append('  بتسطّب معاها: ' + '، '.join(info['python']))
    if info['license']:
        lines.append('  الرخصة: ' + info['license'])
    if info['repo']:
        lines.append('  المصدر: https://github.com/' + info['repo'])
    if info['installed']:
        lines.append('  مسطبة عندك بالفعل. جرّبها: عمار مكتبة جرّب ' + info['name'])
    else:
        lines.append('  تسطيبها: ' + info['command'])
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
        print('حدد مكتبة: عمار مكتبة اعرض <اسم>', file=sys.stderr)
        return 2
    rows = [describe(name) for name in names]
    if as_json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        for row in rows:
            for line in render(row):
                print(line)
    return 0 if all(row['found'] for row in rows) else 1

"""مكتبة تحقق: المكتبة اللي عندك قديمة ولا لأ، وأمر التحديث.

المكتبة المثبتة ليها إصدار في `apl-library.json` جوه مجلدها، والمنشور ليها نفس
الملف في ريبوها على GitHub. الأمر ده بيقارن الاتنين ويقول الفرق وأمر التحديث،
من غير ما ينزّل حاجة.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path

RAW = 'https://raw.githubusercontent.com/{repo}/main/apl-library.json'


def _fixtures():
    """ملف إجابات جاهزة للاختبار من غير نت: {url: apl-library.json}."""
    return os.environ.get('APL_STALE_FIXTURES') or ''


def catalog():
    from core import library_catalog
    try:
        return library_catalog.load(refresh=False) or library_catalog.shipped()
    except Exception:  # noqa: BLE001 - كتالوج مش متاح مش مشكلة: بنقول مش لاقيين
        return []


def repo_for(name, meta=None):
    """ريبو المكتبة: من ملفها المثبت، وإلا من الكتالوج."""
    if isinstance(meta, dict):
        repo = meta.get('repo') or ''
        if isinstance(repo, str) and '/' in repo:
            return repo
    for item in catalog():
        if isinstance(item, dict) and item.get('name') == name and item.get('repo'):
            return item['repo']
    return ''


def published_url(name, meta=None):
    repo = repo_for(name, meta)
    return RAW.format(repo=repo) if repo else ''


def fetch(url, timeout=10):
    """apl-library.json المنشور. بيرفع LookupError لو مش موجود."""
    fixtures = _fixtures()
    if fixtures:
        try:
            data = json.loads(Path(fixtures).read_text(encoding='utf-8'))
        except (OSError, ValueError) as error:
            raise ValueError(f'ملف الإجابات مش مقروء: {fixtures}') from error
        if url not in data:
            raise LookupError('مفيش إجابة')
        return data[url]
    request = urllib.request.Request(url, headers={'User-Agent': 'APL-library-stale'})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode('utf-8'))
    except urllib.error.HTTPError as error:
        if error.code == 404:
            raise LookupError('مفيش نسخة منشورة') from error
        raise


def version_key(text):
    """(1, 2, 3) من '1.2.3' أو 'v1.2'. () لو مش رقم."""
    if not isinstance(text, str):
        return ()
    digits, parts = '', []
    for char in text.strip():
        if char.isdigit():
            digits += char
        elif char == '.' and digits:
            parts.append(int(digits))
            digits = ''
        elif parts or digits:
            break
    if digits:
        parts.append(int(digits))
    return tuple(parts)


def compare(installed, published):
    """stale / same / newer / unknown."""
    left, right = version_key(installed), version_key(published)
    if not left or not right:
        return 'unknown'
    if right > left:
        return 'stale'
    if right < left:
        return 'newer'
    return 'same'


def check(name, installed='', meta=None):
    """حالة مكتبة واحدة. مفيش نت؟ بيرجع صف فيه error، مش استثناء."""
    row = {'name': name, 'installed': installed or '', 'published': '', 'repo': '',
           'verdict': 'unknown', 'error': '', 'command': f'عمار مكتبة تحميل {name} --تحديث'}
    if not row['installed']:
        # مش مسطبة: ده اللي بيهم المستخدم، مش إن المقارنة ماتمتش.
        row['verdict'] = 'absent'
    url = published_url(name, meta)
    row['repo'] = repo_for(name, meta)
    if not url:
        row['error'] = 'مش لاقي ريبو المكتبة في الكتالوج'
        return row
    try:
        data = fetch(url)
    except LookupError:
        row['error'] = 'مفيش نسخة منشورة'
        return row
    except (OSError, ValueError) as error:
        row['error'] = f'تعذر الفحص: {error}'
        return row
    row['published'] = str((data or {}).get('version') or '')
    if not row['published']:
        row['error'] = 'النسخة المنشورة مش مكتوبة'
        return row
    row['verdict'] = compare(row['installed'], row['published']) if row['installed'] else 'absent'
    return row


def render(row):
    """سطر واحد عربي لكل مكتبة."""
    name, installed, published = row['name'], row['installed'], row['published']
    if row['verdict'] == 'absent':
        if published:
            return (f'المكتبة {name} مش مسطبة عندك. المنشور {published}. '
                    f'سطّبها: عمار مكتبة تحميل {name}')
        reason = row['error'] or 'النسخة المنشورة مش مقروءة'
        return f'المكتبة {name} مش مسطبة عندك، ومعرفتش أقرا المنشور ({reason}).' 
    if row['verdict'] == 'stale':
        return (f'المكتبة {name}: عندك {installed}، والمنشور {published} — قديمة. '
                f'حدّثها: {row["command"]}')
    if row['verdict'] == 'same':
        return f'المكتبة {name}: عندك {installed}، وهي أحدث نسخة منشورة.'
    if row['verdict'] == 'newer':
        return (f'المكتبة {name}: عندك {installed}، والمنشور {published} — '
                'نسختك أحدث من المنشور (تعديل محلي).')
    if row['error']:
        return f'المكتبة {name}: {row["error"]}.'
    return (f'المكتبة {name}: عندك {installed}، والمنشور {published} — '
            'مش عارف أقارن الإصدارين.')


def installed_entries():
    from core.libraries import registry
    registry.refresh()
    return registry.ENTRIES


def main(args):
    names, as_json = [], False
    for item in args:
        if item in ('--json', '--خرج-json'):
            as_json = True
        elif not item.startswith('-'):
            names.append(item.strip())
    entries = installed_entries()
    by_name = {entry.get('name'): entry for entry in entries}
    if names:
        chosen = []
        for name in names:
            entry = by_name.get(name) or next(
                (e for e in entries if (e.get('name') or '').lower() == name.lower()), None)
            chosen.append((name, entry))
    else:
        if not entries:
            print('مفيش مكتبات مثبتة، فمفيش حاجة أتحقق منها. سطّب واحدة: عمار مكتبة تحميل requests')
            return 0
        chosen = [(entry.get('name'), entry) for entry in entries]
    rows = []
    for name, entry in chosen:
        meta = {}
        if entry and entry.get('folder'):
            from core.libraries.registry import read_config
            meta = read_config(entry['folder'])
        rows.append(check(name, (entry or {}).get('version') or '', meta))
    if as_json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        for row in rows:
            print(render(row))
        stale = [row for row in rows if row['verdict'] == 'stale']
        if len(rows) > 1:
            print(f'خلصنا: {len(rows)} مكتبة، {len(stale)} قديمة.')
    return 1 if any(row['verdict'] == 'stale' for row in rows) else 0

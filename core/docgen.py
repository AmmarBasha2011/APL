"""توليد التوثيق من الشرح: `عمار وثّق [مسار]`.

شرح الدالة في APL هو التعليق اللي فوقها بالظبط، أو أول تعليق جوه جسمها:

    # بترجع مجموع الأرقام من غير ما تعدّل القايمة الأصلية
    دالة مجموع(أرقام):
        # ...أو هنا
        ارجع جمع(أرقام)

الأمر بيقرأ ملفات `.apl` في المسار (ملف واحد أو مجلد بالكامل)، وبيطلع ملف
Markdown فيه كل صنف ودالة وشرحها ووسائطها، مع جدول بالملفات. الدالة اللي
ملهاش شرح بتتكتب صريحة كده بدل ما تتشال، عشان الناقص يبان.

    python -m core.docgen . --خرج docs/API.md
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

#: `دالة اسم(...)` و`دالة_اسم(...)` و`دالة_غير_متزامنة اسم(...)`.
FUNC_RE = re.compile(r'^(?P<indent>[ \t]*)(?:دالة_غير_متزامنة\s+(?P<aname>[^\s(:]+)'
                     r'|دالة_(?P<glued>[^\s(:]+)'
                     r'|دالة\s+(?P<name>[^\s(:]+)'
                     r'|def\s+(?P<py>[^\s(:]+))'
                     r'\s*\((?P<params>[^)]*)\)')

#: `صنف اسم:` و`صنف اسم(أساس):`.
CLASS_RE = re.compile(r'^(?P<indent>[ \t]*)(?:صنف\s+(?P<aname>[^\s(:]+)|class\s+(?P<py>[^\s(:]+))'
                      r'\s*(?:\((?P<bases>[^)]*)\))?\s*:')

#: وسائط مش بتتكتب في التوثيق.
HIDDEN = {'ذات', 'cls', 'self', '*', '**', '/', 'نفس'}

#: الملفات اللي مش بتتقرأ.
SKIP_DIRS = {'.git', '.github', 'node_modules', '__pycache__', 'dist', 'build', '.venv', 'venv'}


def _clean(line):
    """سطر تعليق من غير علامة `#` ومسافاتها."""
    text = line.strip()
    text = re.sub(r'^#+\s?', '', text)
    text = re.sub(r'^:\s?', '', text)
    return text.rstrip()


def _doc_above(lines, index):
    """التعليق المتصل اللي فوق السطر (شرح الدالة)."""
    block = []
    j = index - 1
    while j >= 0 and lines[j].strip().startswith('#'):
        block.append(_clean(lines[j]))
        j -= 1
    return '\n'.join(reversed(block)).strip()


def _doc_inside(lines, index):
    """أول تعليق جوه جسم الدالة (لو مفيش تعليق فوقها)."""
    block = []
    j = index + 1
    while j < len(lines):
        text = lines[j].strip()
        if not text:
            if block:
                break
            j += 1
            continue
        if not text.startswith('#'):
            break
        block.append(_clean(lines[j]))
        j += 1
    return '\n'.join(block).strip()


def _module_doc(lines):
    """تعليق أول الملف (شرح الملف نفسه)."""
    block = []
    for line in lines:
        text = line.strip()
        if not text:
            if block:
                break
            continue
        if text.startswith('#!'):
            continue
        if not text.startswith('#'):
            break
        block.append(_clean(line))
    return '\n'.join(block).strip()


def _params(text):
    """أسماء الوسائط من نص الأقواس، من غير `ذات` والنجوم."""
    found = []
    for part in text.split(','):
        name = part.strip().split('=')[0].strip()
        if not name or name in HIDDEN:
            continue
        found.append(name)
    return found


def parse_source(source, path='<نص>'):
    """يقرأ نص APL ويرجّع الأصناف والدوال اللي فيه وشرح كل واحدة."""
    lines = source.splitlines()
    report = {'path': str(path), 'module': _module_doc(lines),
              'classes': [], 'functions': []}
    current = None  # الصنف اللي إحنا جواه
    for index, line in enumerate(lines):
        if not line.strip() or line.strip().startswith('#'):
            continue
        indent = len(line) - len(line.lstrip())
        cls = CLASS_RE.match(line)
        if cls:
            name = cls.group('aname') or cls.group('py')
            bases = _params(cls.group('bases') or '')
            current = {'name': name, 'bases': bases, 'line': index + 1,
                       'doc': _doc_above(lines, index) or _doc_inside(lines, index),
                       'methods': []}
            report['classes'].append(current)
            continue
        func = FUNC_RE.match(line)
        if not func:
            continue
        name = func.group('name') or func.group('aname') or func.group('py')
        glued = func.group('glued')
        if glued:
            name = glued
        kind = 'function'
        if func.group('aname') and line.lstrip().startswith('دالة_غير_متزامنة'):
            kind = 'async'
        if name in ('إنشاء', 'init', '__init__'):
            kind = 'constructor'
        entry = {'name': name, 'params': _params(func.group('params')),
                 'line': index + 1, 'kind': kind,
                 'doc': _doc_above(lines, index) or _doc_inside(lines, index)}
        if current is not None and indent > 0:
            entry['owner'] = current['name']
            if entry['doc'] and entry['doc'] == current['doc']:
                entry['doc'] = ''  # نفس شرح الصنف، مش شرح الدالة
            current['methods'].append(entry)
        else:
            current = None if indent == 0 else current
            report['functions'].append(entry)
    return report


def scan(path):
    """يقرأ ملف `.apl` واحد أو مجلد كامل ويرجّع التقرير كله."""
    target = Path(path)
    if target.is_file():
        files = [target]
        root = target.parent
    elif target.is_dir():
        files = sorted(p for p in target.rglob('*.apl')
                       if not any(part in SKIP_DIRS for part in p.parts))
        root = target
    else:
        raise FileNotFoundError(f'مفيش مسار بالاسم ده: {path}')
    reports = []
    for file in files:
        try:
            text = file.read_text(encoding='utf-8')
        except (OSError, UnicodeDecodeError):
            continue
        try:
            rel = file.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            rel = file.name
        reports.append(parse_source(text, rel))
    documented = undocumented = 0
    for report in reports:
        for entry in report['functions'] + [m for c in report['classes'] for m in c['methods']]:
            if entry['doc']:
                documented += 1
            else:
                undocumented += 1
        for cls in report['classes']:
            if cls['doc']:
                documented += 1
            else:
                undocumented += 1
    return {'root': str(root), 'files': reports,
            'counts': {'files': len(reports), 'documented': documented,
                       'undocumented': undocumented,
                       'functions': sum(len(r['functions']) for r in reports),
                       'classes': sum(len(r['classes']) for r in reports)}}


def _signature(entry, kind='function'):
    if kind == 'constructor':
        return f'دالة_إنشاء({", ".join(entry["params"])})' if entry['params'] else 'دالة_إنشاء()'
    prefix = 'دالة_غير_متزامنة ' if entry['kind'] == 'async' else 'دالة '
    return f'{prefix}{entry["name"]}({", ".join(entry["params"])})'


def _block(entry, level):
    """قسم Markdown لدالة واحدة."""
    out = []
    heading = '#' * level
    name = entry['name'] if entry['kind'] != 'constructor' else 'إنشاء'
    out.append(f'{heading} `{name}`')
    out.append('')
    out.append(f'`{_signature(entry, entry["kind"])}`')
    out.append('')
    out.append(entry['doc'] or '_(من غير شرح)_')
    out.append('')
    return out


def render_markdown(report, title=None):
    """يحوّل التقرير لملف Markdown جاهز للقراءة."""
    counts = report['counts']
    name = title or Path(report['root']).name or 'المشروع'
    out = [f'# توثيق {name}', '']
    out.append('اتولّد تلقائيًا من تعليقات الكود بـ `عمار وثّق`. '
               f'الملفات: {counts["files"]}، الدوال: {counts["functions"]}، '
               f'الأصناف: {counts["classes"]}، منهم {counts["documented"]} بشرح '
               f'و{counts["undocumented"]} من غير شرح.')
    out.append('')
    if not counts['files']:
        out.append('مفيش ملفات `.apl` في المسار ده.')
        return '\n'.join(out).rstrip() + '\n'
    out += ['## الملفات', '', '| الملف | الدوال | الأصناف |', '| --- | --- | --- |']
    for file in report['files']:
        out.append(f'| `{file["path"]}` | {len(file["functions"])} | {len(file["classes"])} |')
    out.append('')
    for file in report['files']:
        out += [f'## `{file["path"]}`', '']
        if file['module']:
            out += [file['module'], '']
        if not file['functions'] and not file['classes']:
            out += ['_(مفيش دوال أو أصناف)_', '']
        for cls in file['classes']:
            bases = f' ({", ".join(cls["bases"])})' if cls['bases'] else ''
            out += [f'### صنف `{cls["name"]}`{bases}', '']
            out += [cls['doc'] or '_(من غير شرح)_', '']
            for method in cls['methods']:
                out += _block(method, 4)
        for func in file['functions']:
            out += _block(func, 3)
    return '\n'.join(out).rstrip() + '\n'


def main(argv=None):
    """`عمار وثّق [مسار] [--خرج ملف] [--json]`."""
    argv = list(sys.argv[1:] if argv is None else argv)
    path = '.'
    out_file = None
    as_json = False
    title = None
    index = 0
    while index < len(argv):
        item = argv[index]
        if item in ('--خرج', '--إلى', '--out', '-o', '--output'):
            index += 1
            if index >= len(argv):
                print('بعد --خرج اكتب اسم الملف. مثال: عمار وثّق . --خرج docs/API.md')
                return 2
            out_file = argv[index]
        elif item in ('--عنوان', '--title'):
            index += 1
            if index >= len(argv):
                print('بعد --عنوان اكتب عنوان التوثيق.')
                return 2
            title = argv[index]
        elif item in ('--json', '--جيسون'):
            as_json = True
        elif item in ('-h', '--help', '--مساعدة'):
            print(__doc__.strip())
            return 0
        elif item.startswith('-'):
            print(f'خيار مش معروف: {item}\nالخيارات: --خرج ملف، --عنوان نص، --json')
            return 2
        else:
            path = item
        index += 1
    try:
        report = scan(path)
    except FileNotFoundError as error:
        print(str(error))
        return 2
    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    text = render_markdown(report, title)
    if out_file:
        target = Path(out_file)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding='utf-8')
        counts = report['counts']
        print(f'كتبت {out_file}: {counts["files"]} ملف، {counts["functions"]} دالة، '
              f'{counts["classes"]} صنف ({counts["undocumented"]} من غير شرح)')
    else:
        print(text, end='')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

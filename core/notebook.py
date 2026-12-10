"""دفاتر APL: خلايا كود ونص في ملف واحد، بتشتغل بالترتيب وبتشترك في المتغيرات.

الدفتر ملف `.aplnb` (JSON بسيط، ينفع تقراه وتعدّله بأي محرر):

    {"apl_notebook": 1, "العنوان": "تجربة", "الخلايا": [
        {"نوع": "نص", "المصدر": "# تجربة"},
        {"نوع": "كود", "المصدر": "المتغير س = 5\nاطبع(س * 2)"}
    ]}

    عمار دفتر جديد اسم.aplnb          دفتر فاضي جاهز
    عمار دفتر شغّل اسم.aplnb          تشغيل كل الخلايا بالترتيب (--json)
    عمار دفتر شغّل اسم.aplnb --احفظ    تشغيل، والرسوم بتتحفظ جوه الدفتر
    عمار دفتر من-ملف برنامج.apl -o اسم.aplnb   تحويل ملف APL لدفتر
    عمار دفتر حوّل اسم.aplnb --إلى md|html --خرج ملف   تصدير للقراءة

كل الخلايا بتشتغل في نفس المساحة، فاللي بتعرّفه في خلية بتلاقيه في اللي بعدها،
زي الدفاتر التفاعلية. أول خلية فيها خطأ بتوقف التشغيل وبتقول رقمها.

الرسم جوه أي خلية: `اللوحة = لوحة(400, 300)` وبعدها `اللوحة.دائرة(...)`،
و`اعرض_صورة("صورة.png")` بتحط صورة من الجهاز. الشكل بيتحفظ في الدفتر مع
`--احفظ`، وبيطلع في تصدير HTML وMarkdown كصورة مدمجة من غير ملفات جانبية.
"""
from __future__ import annotations

import html
import io
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path

from core import figures
from core.runner.source import read_source

FORMAT = 1


class NotebookError(Exception):
    """خطأ في شكل الدفتر نفسه."""


def new_notebook(title='دفتر جديد', cells=None):
    """دفتر جديد بخلايا افتراضية."""
    if cells is None:
        cells = [{'نوع': 'نص', 'المصدر': f'# {title}'},
                 {'نوع': 'كود', 'المصدر': 'المتغير س = 5\nاطبع(س * 2)'}]
    return {'apl_notebook': FORMAT, 'العنوان': title, 'الخلايا': cells}


def load(path):
    """يقرا الدفتر من ملف ويتأكد من شكله."""
    text = read_source(path)
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise NotebookError(f'الملف مش JSON صالح: {error}') from error
    if not isinstance(data, dict) or 'الخلايا' not in data:
        raise NotebookError('الملف مش دفتر APL: لازم يكون فيه "الخلايا"')
    cells = []
    for index, cell in enumerate(data.get('الخلايا') or [], 1):
        if not isinstance(cell, dict):
            raise NotebookError(f'الخلية {index} مش قاموس')
        kind = cell.get('نوع') or cell.get('type') or 'كود'
        source = cell.get('المصدر')
        if source is None:
            source = cell.get('source') or ''
        cells.append({'نوع': 'نص' if str(kind) in ('نص', 'markdown', 'text') else 'كود',
                      'المصدر': str(source)})
        stored = cell.get('الرسوم')
        if stored is None:
            stored = cell.get('figures')
        if stored:
            try:
                cells[-1]['الرسوم'] = figures.normalize_all(stored)
            except figures.FigureError as error:
                raise NotebookError(f'الخلية {index}: {error}') from error
    return {'apl_notebook': FORMAT, 'العنوان': data.get('العنوان') or Path(path).stem,
            'الخلايا': cells}


def save(notebook, path):
    """يحفظ الدفتر (JSON بترميز UTF-8، عربي زي ما هو)."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(notebook, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return target


def from_source(source, title='دفتر جديد'):
    """ملف APL عادي -> دفتر: كل بلوك بين سطور فاضية خلية."""
    cells, block = [], []
    for line in source.split('\n'):
        if line.strip():
            block.append(line)
        elif block:
            cells.append({'نوع': 'كود', 'المصدر': '\n'.join(block)})
            block = []
    if block:
        cells.append({'نوع': 'كود', 'المصدر': '\n'.join(block)})
    return {'apl_notebook': FORMAT, 'العنوان': title,
            'الخلايا': [{'نوع': 'نص', 'المصدر': f'# {title}'}] + cells}


def run(notebook):
    """يشغّل خلايا الكود بالترتيب في مساحة واحدة.

    يرجّع {'results': [{'cell', 'source', 'output', 'error'}], 'ok': bool}.
    """
    from core.runner.execution import Compilation, diagnostic
    from core.runner.runtime import _RUNTIME
    from core.runner.cache import runtime_code

    namespace = {'__name__': '__main__'}
    exec(runtime_code(_RUNTIME), namespace)
    # كلمات الرسم جاهزة في كل خلية من غير استيراد: دي أدوات الدفتر نفسه.
    namespace['لوحة'] = figures.لوحة
    namespace['رسم'] = figures.رسم
    namespace['اعرض_صورة'] = figures.اعرض_صورة
    results, ok = [], True
    for number, cell in enumerate(notebook['الخلايا'], 1):
        if cell['نوع'] != 'كود':
            continue
        buffer = io.StringIO()
        entry = {'cell': number, 'source': cell['المصدر'], 'output': '', 'error': '',
                 'figures': []}
        compilation = None
        drawn = entry['figures']
        try:
            compilation = Compilation(cell['المصدر'], f'خلية {number}')
            with figures.capturing() as drawn:
                with redirect_stdout(buffer):
                    exec(compilation.code, namespace)
        except Exception as error:  # أول خطأ بيوقف الدفتر، زي الدفاتر التفاعلية
            try:
                entry['error'] = diagnostic(error, compilation, cell['المصدر'], f'خلية {number}')
            except Exception:
                entry['error'] = f'{type(error).__name__}: {error}'
            entry['figures'] = drawn
            entry['output'] = buffer.getvalue()
            results.append(entry)
            ok = False
            break
        entry['figures'] = drawn
        entry['output'] = buffer.getvalue()
        results.append(entry)
    return {'ok': ok, 'results': results,
            'cells': len(notebook['الخلايا']),
            'code_cells': sum(1 for c in notebook['الخلايا'] if c['نوع'] == 'كود'),
            'figures': sum(len(entry['figures']) for entry in results)}


def store_figures(notebook, result):
    """يحط رسوم التشغيل في خلايا الدفتر نفسه، عشان تتحفظ معاه."""
    by_cell = {entry['cell']: entry for entry in result['results']}
    stored = 0
    for number, cell in enumerate(notebook['الخلايا'], 1):
        entry = by_cell.get(number)
        if entry is None:
            continue
        drawn = entry.get('figures') or []
        if drawn:
            cell['الرسوم'] = [dict(item) for item in drawn]
            stored += len(drawn)
        elif 'الرسوم' in cell:
            # خلية اتعاد تشغيلها ومالهاش رسم، فالرسم القديم مش ناتجها الحالي.
            del cell['الرسوم']
    return stored


def _figures_of(cell, entry):
    """رسوم التشغيل الحالي، وإلا المحفوظة في الدفتر."""
    fresh = (entry or {}).get('figures') or []
    return fresh or cell.get('الرسوم') or []


def to_markdown(notebook, result=None):
    """تصدير الدفتر لـ Markdown: النص زي ما هو، والكود في بلوك، وناتجه تحته."""
    outputs = {}
    if result:
        outputs = {entry['cell']: entry for entry in result['results']}
    lines = [f'# {notebook["العنوان"]}', '']
    for number, cell in enumerate(notebook['الخلايا'], 1):
        if cell['نوع'] == 'نص':
            lines += [cell['المصدر'], '']
            continue
        lines += ['```apl', cell['المصدر'], '```', '']
        entry = outputs.get(number)
        if entry and entry['output'].strip():
            lines += ['```', entry['output'].rstrip(), '```', '']
        if entry and entry['error']:
            lines += ['> خطأ: ' + entry['error'].strip().split('\n')[0], '']
        for figure in _figures_of(cell, entry):
            lines += [figures.to_markdown(figure), '']
    return '\n'.join(lines).rstrip() + '\n'


def to_html(notebook, result=None):
    """تصدير الدفتر لصفحة HTML واحدة، بالعربي ومن غير نت."""
    body = []
    outputs = {entry['cell']: entry for entry in (result['results'] if result else [])}
    for number, cell in enumerate(notebook['الخلايا'], 1):
        if cell['نوع'] == 'نص':
            for line in cell['المصدر'].split('\n'):
                if line.startswith('# '):
                    body.append(f'<h2>{html.escape(line[2:])}</h2>')
                elif line.strip():
                    body.append(f'<p>{html.escape(line)}</p>')
            continue
        body.append(f'<pre class="code" dir="ltr">{html.escape(cell["المصدر"])}</pre>')
        entry = outputs.get(number)
        if entry and entry['output'].strip():
            body.append(f'<pre class="out">{html.escape(entry["output"].rstrip())}</pre>')
        if entry and entry['error']:
            body.append(f'<pre class="err">{html.escape(entry["error"].rstrip())}</pre>')
        for figure in _figures_of(cell, entry):
            body.append(figures.to_html(figure))
    return ('<!DOCTYPE html>\n<html lang="ar" dir="rtl"><head><meta charset="utf-8">'
            f'<title>{html.escape(notebook["العنوان"])}</title><style>'
            'body{font-family:system-ui,sans-serif;max-width:820px;margin:2rem auto;padding:0 1rem;line-height:1.7}'
            'pre{background:#f4f4f4;padding:.8rem;border-radius:6px;overflow:auto}'
            '.out{background:#eef7ee}.err{background:#fdeaea}'
            'figure.fig{margin:1rem 0;text-align:center}'
            'figure.fig img{max-width:100%;height:auto;border:1px solid #e0e0e0;border-radius:6px}'
            'figcaption{color:#666;font-size:.9rem;margin-top:.3rem}'
            '</style></head><body>\n' + '\n'.join(body) + '\n</body></html>\n')


def main(argv=None):
    """`عمار دفتر ...`."""
    argv = list(sys.argv[1:] if argv is None else argv)
    aliases = {'جديد': 'new', 'new': 'new', 'انشئ': 'new', 'أنشئ': 'new',
               'شغل': 'run', 'شغّل': 'run', 'run': 'run', 'نفذ': 'run',
               'من-ملف': 'from-file', 'from-file': 'from-file',
               'حول': 'export', 'حوّل': 'export', 'تصدير': 'export', 'export': 'export'}
    if not argv:
        print(__doc__.strip())
        return 0
    action = aliases.get(argv[0], argv[0])
    rest = argv[1:]
    if action in ('-h', '--help', 'مساعدة'):
        print(__doc__.strip())
        return 0
    if action == 'new':
        target = next((a for a in rest if not a.startswith('-')), 'دفتر.aplnb')
        save(new_notebook(Path(target).stem), target)
        print(f'اتعمل {target}: خليتين (نص + كود). شغّله بـ: عمار دفتر شغّل {target}')
        return 0
    if action == 'from-file':
        source = next((a for a in rest if not a.startswith('-')), None)
        if not source:
            print('اكتب اسم ملف APL: عمار دفتر من-ملف برنامج.apl -o دفتر.aplnb')
            return 2
        path = Path(source)
        if not path.is_file():
            print(f'مفيش ملف بالاسم ده: {source}')
            return 2
        target = 'دفتر.aplnb'
        if '-o' in rest:
            index = rest.index('-o')
            if index + 1 < len(rest):
                target = rest[index + 1]
        notebook = from_source(path.read_text(encoding='utf-8'), path.stem)
        save(notebook, target)
        code_cells = sum(1 for c in notebook['الخلايا'] if c['نوع'] == 'كود')
        print(f'اتعمل {target} من {source}: {code_cells} خلية كود')
        return 0
    if action == 'run':
        target = next((a for a in rest if not a.startswith('-')), None)
        as_json = '--json' in rest or '--جيسون' in rest
        if not target:
            print('اكتب اسم الدفتر: عمار دفتر شغّل دفتر.aplnb')
            return 2
        try:
            notebook = load(target)
        except (OSError, NotebookError) as error:
            print(str(error))
            return 2
        result = run(notebook)
        if '--احفظ' in rest or '--save' in rest:
            drawn = store_figures(notebook, result)
            save(notebook, target)
            if not as_json:
                print(f'الرسوم اتحفظت في {target}: {drawn}')
        if as_json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0 if result['ok'] else 1
        for entry in result['results']:
            print(f'--- خلية {entry["cell"]} ---')
            if entry['output'].strip():
                print(entry['output'].rstrip())
            for figure in entry['figures']:
                name = figure.get('الاسم') or 'شكل'
                print(f'[{figure["نوع"]}: {name}]')
            if entry['error']:
                print(entry['error'].rstrip(), file=sys.stderr)
        print()
        print('تمام: كل الخلايا اشتغلت' if result['ok'] else 'وقفت عند أول خطأ')
        return 0 if result['ok'] else 1
    if action == 'export':
        target = next((a for a in rest if not a.startswith('-')), None)
        if not target:
            print('اكتب اسم الدفتر: عمار دفتر حوّل دفتر.aplnb --إلى md --خرج دفتر.md')
            return 2
        kind = 'md'
        for flag in ('--إلى', '--to'):
            if flag in rest:
                index = rest.index(flag)
                if index + 1 < len(rest):
                    kind = rest[index + 1]
        output = None
        for flag in ('--خرج', '-o', '--out'):
            if flag in rest:
                index = rest.index(flag)
                if index + 1 < len(rest):
                    output = rest[index + 1]
        try:
            notebook = load(target)
        except (OSError, NotebookError) as error:
            print(str(error))
            return 2
        result = run(notebook)
        if str(kind).lower() in ('html', 'htm'):
            text, default = to_html(notebook, result), Path(target).with_suffix('.html')
        else:
            text, default = to_markdown(notebook, result), Path(target).with_suffix('.md')
        out = Path(output) if output else default
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding='utf-8')
        print(f'اتصدّر {out}')
        return 0
    print(__doc__.strip())
    return 2


if __name__ == '__main__':
    raise SystemExit(main())

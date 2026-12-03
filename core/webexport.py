"""برنامج APL في المتصفح: صفحة واحدة تفتح على أي جهاز ولو موبايل.

    عمار ويب برنامج.apl --خرج برنامج.html

الصفحة بتتحوّل من البرنامج هنا، بنفس المترجم اللي بيشتغل في الطرفية، وبتشيل
كود بايثون الناتج جواه. لما تفتحها في المتصفح بتشغّل Python جوه الصفحة نفسها
بـPyodide (WebAssembly)، فالبرنامج بيشتغل على الموبايل والكمبيوتر من غير
تثبيت حاجة.

حاجتين لازم تعرفهم بصراحة:
  1. Pyodide بيتحمّل من CDN أول مرة، فالصفحة محتاجة نت عند الفتح. بعد كده
     المتصفح بيخزنه.
  2. الصفحة بتشغّل البرنامج زي ما هو وقت التوليد. تعديل الكود جوه الصفحة
     محتاج المترجم كله جوه المتصفح، وده مش في النسخة دي.

`--pyodide` بيغيّر مكان التحميل (نسخة مثبّتة أو نسخة على سيرفرك).
"""
from __future__ import annotations

import html
import json
from pathlib import Path
from core.runner.source import read_source

#: نسخة Pyodide المثبّتة اللي الصفحة بتحمّلها (من توثيق Pyodide الرسمي).
PYODIDE = 'https://cdn.jsdelivr.net/pyodide/v314.0.8/full/'


def compiled(program_path):
    """(المصدر العربي، كود بايثون الكامل مع الـruntime) للبرنامج."""
    from core.runner.execution import Compilation
    from core.runner.runtime import _RUNTIME
    source = read_source(program_path)
    compilation = Compilation(source, str(program_path))
    # The page needs the same text the CLI runs: the runtime prologue first,
    # then the program's generated Python.
    return source, _RUNTIME + '\n' + compilation.python


def build(program_path, pyodide=PYODIDE, title=None):
    """صفحة HTML كاملة: البرنامج، كوده المترجم، ومكان الناتج."""
    source, python = compiled(program_path)
    name = title or Path(program_path).name
    return f'''<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(name)} - APL</title>
<style>
body{{font-family:system-ui,sans-serif;margin:0;background:#faf9f7;color:#222}}
header{{background:#111;color:#fff;padding:1rem}}
header h1{{margin:0;font-size:1.15rem}}
main{{padding:1rem;max-width:900px;margin:0 auto}}
h2{{font-size:.95rem;color:#555;margin:1.2rem 0 .4rem}}
pre{{background:#fff;border:1px solid #e5e2dc;border-radius:10px;padding:.8rem;overflow:auto;
     font-size:.9rem;line-height:1.6;margin:0}}
pre.code{{direction:ltr;text-align:left}}
#out{{min-height:3rem;white-space:pre-wrap}}
#status{{font-size:.85rem;color:#666;margin:.6rem 0}}
.err{{color:#a11}}
</style></head><body>
<header><h1>{html.escape(name)}</h1></header>
<main>
<h2>الكود</h2>
<pre class="code">{html.escape(source)}</pre>
<h2>الناتج</h2>
<div id="status">بيجهّز Python في المتصفح…</div>
<pre id="out"></pre>
</main>
<script id="apl-python" type="text/plain">{html.escape(python)}</script>
<script src="{html.escape(pyodide)}pyodide.js"></script>
<script>
const status = document.getElementById('status');
const out = document.getElementById('out');
function show(text) {{ out.textContent += text; }}
(async () => {{
  try {{
    const py = await loadPyodide({{indexURL: {json.dumps(pyodide)}}});
    status.textContent = 'بيشتغل…';
    py.setStdout({{batched: (s) => show(s + "\\n")}});
    py.setStderr({{batched: (s) => {{ out.className = 'err'; show(s + "\\n"); }} }});
    await py.runPythonAsync(document.getElementById('apl-python').textContent);
    status.textContent = 'خلص.';
  }} catch (error) {{
    out.className = 'err';
    status.textContent = 'البرنامج وقع.';
    show(String(error));
  }}
}})();
</script>
</body></html>
'''


def write(program_path, out_path, pyodide=PYODIDE, title=None):
    """يحفظ الصفحة ويرجّع المسار."""
    target = Path(out_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(build(program_path, pyodide=pyodide, title=title), encoding='utf-8')
    return target


def main(argv=None):
    """`عمار ويب برنامج.apl [--خرج صفحة.html] [--pyodide URL] [--عنوان نص]`."""
    import sys
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ('-h', '--help', 'مساعدة'):
        print(__doc__.strip())
        return 0
    program = next((a for a in argv if not a.startswith('-')), None)
    if not program:
        print('اكتب اسم البرنامج: عمار ويب برنامج.apl --خرج برنامج.html')
        return 2
    if not Path(program).is_file():
        print(f'مفيش ملف بالاسم ده: {program}')
        return 2
    out = str(Path(program).with_suffix('.html'))
    pyodide = PYODIDE
    title = None
    index = 0
    while index < len(argv):
        item = argv[index]
        if item in ('--خرج', '--out', '-o') and index + 1 < len(argv):
            out = argv[index + 1]
            index += 2
            continue
        if item == '--pyodide' and index + 1 < len(argv):
            pyodide = argv[index + 1]
            index += 2
            continue
        if item in ('--عنوان', '--title') and index + 1 < len(argv):
            title = argv[index + 1]
            index += 2
            continue
        index += 1
    try:
        target = write(program, out, pyodide=pyodide, title=title)
    except Exception as error:
        from core.runner.execution import diagnostic
        print(diagnostic(error, None, read_source(program), program))
        return 1
    print(f'اتعملت {target}')
    print('افتحها في أي متصفح (كمبيوتر أو موبايل). أول فتح محتاج نت عشان Pyodide، بعدها المتصفح بيخزنه.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

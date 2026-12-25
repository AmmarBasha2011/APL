"""برنامج APL في المتصفح: صفحة واحدة تفتح على أي جهاز ولو موبايل.

    عمار ويب برنامج.apl --خرج برنامج.html

الصفحة بتتحوّل من البرنامج هنا، بنفس المترجم اللي بيشتغل في الطرفية، وبتشيل
كود بايثون الناتج جواه. لما تفتحها في المتصفح بتشغّل Python جوه الصفحة نفسها
بـPyodide (WebAssembly)، فالبرنامج بيشتغل على الموبايل والكمبيوتر من غير
تثبيت حاجة.

الكود في الصفحة بيتعدّل ويتشغّل من المتصفح: الصفحة شايلة المترجم نفسه (نفس
ملفات core/runner اللي في الطرفية) جواها، وبتكتبهم في نظام ملفات Pyodide وقت
الفتح، فأي تعديل بيعدّي على نفس المترجم اللي بيشتغل على جهازك.

حاجة واحدة لازم تعرفها بصراحة: Pyodide بيتحمّل من CDN أول مرة، فالصفحة محتاجة
نت عند الفتح. بعد كده المتصفح بيخزنه.

`--pyodide` بيغيّر مكان التحميل (نسخة مثبّتة أو نسخة على سيرفرك).
"""
from __future__ import annotations

import ast
import html
import json
from pathlib import Path
from core.runner.source import read_source

#: نسخة Pyodide المثبّتة اللي الصفحة بتحمّلها (من توثيق Pyodide الرسمي).
PYODIDE = 'https://cdn.jsdelivr.net/pyodide/v314.0.8/full/'

#: ملفات المترجم اللي الصفحة بتحملها جواها عشان تعديل الكود يشتغل في المتصفح.
#: دي كل اللي المترجم بيلمسه وهو بيترجم: قراءة المصدر، الكلمات المحجوزة،
#: التعابير النمطية، و`core/arabic.py` (بيتستورد جوّه الدالة، فبيتنسى بسهولة).
#: `tests/test_webexport.py` بيترجم كل ملفات `tests/cases` بالمضمّن لوحده، فأي
#: موديول جديد يتنسى هنا التست هيوقّع.
MODULES = (
    'core/__init__.py',
    'core/arabic.py',
    'core/homedir.py',
    'core/library_words.py',
    'core/libraries/__init__.py',
    'core/libraries/index_cache.py',
    'core/libraries/lazy.py',
    'core/libraries/registry.py',
    'core/project.py',
    'core/runner/__init__.py',
    'core/runner/compiler.py',
    'core/runner/constfold.py',
    'core/runner/fastpath.py',
    'core/runner/inline_replacer.py',
    'core/runner/patterns.py',
    'core/runner/regex_cache.py',
    'core/runner/source.py',
    'core/runner/transpiler.py',
)
ROOT = Path(__file__).resolve().parent.parent


def bundle():
    """{مسار: نص} لكل ملفات المترجم، جاهزة تتحط في الصفحة."""
    return {name: (ROOT / name).read_text(encoding='utf-8') for name in MODULES}


def script_text(text):
    """نص بيتحط جوه <script>: المتصفح مش بيفكّ HTML entities هنا.

    لو هربناه بـhtml.escape، الكود يوصل لبايثون وفيه `&#x27;` بدل `'` ويقع.
    """
    if '</script' in text.lower() or '<!--' in text:
        raise ValueError('الكود فيه </script> أو <!--، ومينفعش يتحط جوه الصفحة')
    return text


def runtime_text():
    """مقدمة الـruntime اللي كل برنامج APL بيبدأ بيها."""
    from core.runner.runtime import _RUNTIME
    return _RUNTIME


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
    """صفحة HTML كاملة: البرنامج في مربع تعديل، والناتج تحته.

    الكود المترجم مش متحسوب هنا: الصفحة بتحمل المترجم جواها وبتترجم وقت
    التشغيل، عشان تعديل الكود في المتصفح يشتغل على نفس المترجم.
    """
    source, _python = compiled(program_path)
    name = title or Path(program_path).name
    # JSON بيقبل \/ فبنقفل بيها أي </script> ممكن يكون جوه كود المترجم.
    modules = json.dumps(bundle(), ensure_ascii=False).replace('</', '<\\/')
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
#src{{width:100%;box-sizing:border-box;background:#fff;border:1px solid #e5e2dc;border-radius:10px;
      padding:.8rem;font-family:ui-monospace,monospace;font-size:.9rem;line-height:1.6;
      direction:ltr;text-align:left;min-height:14rem;resize:vertical}}
#run{{margin-top:.6rem;font:inherit;padding:.45rem 1.1rem;border:0;border-radius:8px;
      background:#111;color:#fff;cursor:pointer}}
#run:disabled{{opacity:.5;cursor:default}}
#out{{min-height:3rem;white-space:pre-wrap}}
#status{{font-size:.85rem;color:#666;margin:.6rem 0}}
.err{{color:#a11}}
</style></head><body>
<header><h1>{html.escape(name)}</h1></header>
<main>
<h2>الكود</h2>
<textarea id="src" spellcheck="false" dir="ltr">
{html.escape(source)}</textarea>
<button id="run" disabled>شغّل</button>
<h2>الناتج</h2>
<div id="status">بيجهّز Python في المتصفح…</div>
<pre id="out"></pre>
</main>
<script id="apl-modules" type="application/json">{modules}</script>
<script id="apl-runtime" type="text/plain">{script_text(runtime_text())}</script>
<script src="{html.escape(pyodide)}pyodide.js"></script>
<script>
const src = document.getElementById('src');
const status = document.getElementById('status');
const out = document.getElementById('out');
const button = document.getElementById('run');
let py = null;
function show(text) {{ out.textContent += text; }}
async function run() {{
  if (!py) return;
  out.textContent = '';
  out.className = '';
  status.textContent = 'بيشتغل…';
  button.disabled = true;
  try {{
    py.FS.writeFile('/apl/prog.apl', src.value, {{encoding: 'utf8'}});
    await py.runPythonAsync(`
import sys
sys.path.insert(0, '/apl')
from core.runner.compiler import transpile
_runtime = open('/apl/runtime.py', encoding='utf-8').read()
_source = open('/apl/prog.apl', encoding='utf-8').read()
_code = _runtime + chr(10) + transpile(_source)
exec(compile(_code, 'برنامج.apl', 'exec'),
     dict(__name__='__main__', __file__='/apl/prog.apl'))
`);
    status.textContent = 'خلص.';
  }} catch (error) {{
    out.className = 'err';
    status.textContent = 'البرنامج وقع.';
    show(String(error));
  }} finally {{
    button.disabled = false;
  }}
}}
button.addEventListener('click', run);
(async () => {{
  try {{
    py = await loadPyodide({{indexURL: {json.dumps(pyodide)}}});
    py.setStdout({{batched: (s) => show(s + "\\n")}});
    py.setStderr({{batched: (s) => {{ out.className = 'err'; show(s + "\\n"); }} }});
    const modules = JSON.parse(document.getElementById('apl-modules').textContent);
    py.FS.mkdirTree('/apl/core/runner');
    py.FS.mkdirTree('/apl/core/libraries');
    for (const [path, text] of Object.entries(modules)) {{
      py.FS.writeFile('/apl/' + path, text, {{encoding: 'utf8'}});
    }}
    py.FS.writeFile('/apl/runtime.py', document.getElementById('apl-runtime').textContent,
                    {{encoding: 'utf8'}});
    status.textContent = 'بيشتغل…';
    button.disabled = false;
    run();
  }} catch (error) {{
    out.className = 'err';
    status.textContent = 'مش قدرنا نجهّز Python في المتصفح.';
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

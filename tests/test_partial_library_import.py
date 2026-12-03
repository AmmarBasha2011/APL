"""A library whose import fails must not stay half-loaded in sys.modules."""
import os, sys, tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))

with tempfile.TemporaryDirectory() as tmp:
    libs = Path(tmp)
    (libs / 'broken_funcs.py').write_text(
        'VALUE_BEFORE = 1\nraise RuntimeError("broken library")\n', encoding='utf-8')
    os.environ['APL_LIBRARIES'] = str(libs)
    from core.libraries import registry
    entry = {'name': 'broken', 'module': 'broken_funcs'}
    name = 'apl_library.broken_funcs'
    for attempt in (1, 2):
        try:
            registry.module(dict(entry))
            print(f'FAIL  attempt {attempt}: import should have raised')
            sys.exit(1)
        except RuntimeError:
            # مقصود: الخطأ هنا مش مؤثر، فبنكمّل من غير ما نوقف البرنامج.
            pass
        if name in sys.modules:
            print(f'FAIL  attempt {attempt}: partial module left in sys.modules')
            sys.exit(1)
    print('PASS  a failed library import leaves no partial module behind')

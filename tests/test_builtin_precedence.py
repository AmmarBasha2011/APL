"""Core builtins win over library vocabulary that exports the same name."""
import os, sys, tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))

with tempfile.TemporaryDirectory() as tmp:
    libs = Path(tmp)
    (libs / 'clash_funcs.py').write_text(
        'CLASH_FUNCS = {"صحيح": "assertTrue", "طول": "len2"}\n'
        'CLASH_PATTERN = r"(?<![\\w.\\u0600-\\u06FF])(" + "|".join(\n'
        '    sorted(CLASH_FUNCS, key=len, reverse=True)) + r")\\s*\\("\n',
        encoding='utf-8')
    os.environ['APL_LIBRARIES'] = str(libs)
    from core.libraries import registry
    registry.refresh()
    from core.runner import inline_replacer
    out = inline_replacer._inline_replace('المتغير س = صحيح(3.7)\nالمتغير ن = طول([1, 2])')
    if 'assertTrue' in out or 'len2' in out:
        print('FAIL  library vocabulary overrode a builtin:', out)
        sys.exit(1)
    if 'int(3.7)' not in out or 'len([1, 2])' not in out:
        print('FAIL  builtin translation missing:', out)
        sys.exit(1)
    print('PASS  core builtins keep precedence over library vocabulary')

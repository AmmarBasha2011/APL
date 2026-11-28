"""Optional library aliases must not change user bindings or core syntax."""
import os, subprocess, sys, tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    home=Path(tmp); libs=home/'libs'; libs.mkdir()
    (libs/'x_funcs.py').write_text('''import re
X_CONSTANTS = {"ي":"3.14"}
X_CONSTANT_PATTERN = r"(?<!\\w)(ي)(?!\\w)"
X_FUNCS = {"ليس":"assertIsNot", "وسيط":"abs"}
X_PATTERN = r"(?<!\\w)(ليس|وسيط)\\s*\\("
IMPORT_CHECK = r"six\\."
IMPORT_STATEMENT = "import nonexistent_six_package"
def X_SUBSTITUTE(text):
    text = re.sub(X_CONSTANT_PATTERN, lambda m: X_CONSTANTS[m.group(1)], text)
    return re.sub(X_PATTERN, lambda m: X_FUNCS[m.group(1)]+'(', text)
''',encoding='utf-8')
    source='''# six.module should not cause an import
ي = 2
اطبع ي + 3
اطبع ليس(خطأ)
ناتج = وسيط(-2)
اطبع ناتج
اطبع "six.module"
'''
    env=dict(os.environ,APL_LIBRARIES=str(libs),APL_NO_CACHE='1',PYTHONIOENCODING='utf-8')
    p=subprocess.run([sys.executable,str(root/'apl.py'),'-c',source],env=env,capture_output=True,text=True)
    out=p.stdout.translate(str.maketrans('','','\u202b\u202c')).strip()
    assert p.returncode==0,(p.stdout,p.stderr)
    assert out.splitlines()==['5','True','2','six.module'],out
    print('PASS bindings, core not, and literal/comment import isolation')

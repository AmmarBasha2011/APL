"""A library whose tables use a short prefix (syslib: SYS_, not SYSLIB_) must translate.

Usage:  python tests/test_short_prefix.py
"""
import os
import sys
import tempfile
from pathlib import Path

home = tempfile.mkdtemp(prefix="aplibs")
(Path(home) / "syslib_funcs.py").write_text('''
import re
SYS_FUNCS = {"اسم_النظام": "platform.system"}
def SYS_SUBSTITUTE(text):
    return text.replace("اسم_النظام", "platform.system")
''', encoding="utf-8")
(Path(home) / "tinylib_funcs.py").write_text('''
TL_FUNCS = {"مرحبا": "tl.hello"}
TL_PATTERN = r"(مرحبا)\\s*\\("
''', encoding="utf-8")
os.environ["APL_LIBRARIES"] = home
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.libraries import registry  # noqa: E402

registry.refresh()
out = registry.substitute_all("س = اسم_النظام()\nص = مرحبا(1)", set())
ok = "platform.system" in out and "tl.hello(1)" in out
print(("PASS  " if ok else "FAIL  ") + "short-prefix libraries translate", out if not ok else "")
sys.exit(0 if ok else 1)

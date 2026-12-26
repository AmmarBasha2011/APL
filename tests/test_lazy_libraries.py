"""Library modules resolve lazily, and a name that does not exist still fails the same way.

The map in core/runner/inline_replacer.py used to import every installed library
at module import (7,017 libraries, 50.01s measured 2026-12-26). It now loads a
library the first time its name is asked for, through a module-level
__getattr__. That is exactly the kind of change that can swallow a wrong name
and turn a clear AttributeError into a confusing failure later, so these checks
pin the behaviour:

  1. importing the module does not import the libraries;
  2. a real library name resolves as an attribute and returns the real module;
  3. an unknown attribute raises AttributeError, like any other module;
  4. an unknown library name yields the same no-op stand-in as before.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

# مكتبتين وهميتين في مجلد مؤقت: الاختبار بيقيس التحميل الكسول نفسه، مش حالة
# الصندوق. قبل كده كان بيفترض إن فيه مكتبات مسطّبة على الجهاز، فوقع على
# الـrunners (مفيش ولا مكتبة عليها) أول ما بقى بيتشغل في CI.
FAKE_LIBRARIES = Path(tempfile.mkdtemp(prefix="apl-lazy-libs-"))
for _name in ("alpha", "beta"):
    (FAKE_LIBRARIES / f"{_name}_funcs.py").write_text(
        f'"""مكتبة وهمية للاختبار: {_name}."""\n'
        f'{_name.upper()}_FUNCS = {{}}\n'
        f'{_name.upper()}_SUBSTITUTE = {{}}\n',
        encoding="utf-8")
os.environ["APL_LIBRARIES"] = str(FAKE_LIBRARIES)

FAILURES = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "\n" + str(detail)[:600]))
    if not ok:
        FAILURES.append(name)


from core.libraries import lazy
from core.libraries import registry
from core.runner import inline_replacer

registry.refresh()
installed = [entry["name"] for entry in registry.ENTRIES]
check("فيه مكتبات مسطّبة على الصندوق", len(installed) > 0, len(installed))

loaded_at_import = set(lazy.loaded_modules())
check("الاستيراد نفسه مابيحمّلش المكتبات كلها",
      len(loaded_at_import) < max(1, len(installed) // 2),
      (len(loaded_at_import), len(installed)))

name = installed[0]
before_modules = set(sys.modules)
mod = getattr(inline_replacer, name + "_funcs")
check("اسم مكتبة حقيقي بيتحل كـattribute", mod is not None, name)
check("وبيرجّع الموديول الحقيقي", getattr(mod, "__name__", "").startswith("apl_library."),
      getattr(mod, "__name__", None))
loaded_now = [entry for entry in sys.modules if entry.startswith("apl_library.")]
if len(installed) > 100:
    # مخزن كبير: الميزانية بتغطي جزء صغير بس، والباقي بيفضل lazy.
    check("المحمّل أقل بكتير من كل المكتبات",
          len(loaded_now) < len(installed) // 2, (len(loaded_now), len(installed)))
else:
    print("SKIP  المخزن صغير (%d مكتبة) فميزانية البداية بتغطيه كله" % len(installed))

before = set(lazy.loaded_modules())
unknown = "مكتبة_مش_موجودة_خالص"
try:
    getattr(inline_replacer, unknown)
    raised = False
    detail = "no exception"
except AttributeError as exc:
    raised = True
    detail = str(exc)
check("اسم مش موجود بيرمي AttributeError", raised, detail)
check("والرسالة بتقول اسم الموديول والاسم", unknown in detail and inline_replacer.__name__ in detail, detail)
check("والاسم الغلط مابيحمّلش حاجة", set(lazy.loaded_modules()) == before,
      (sorted(set(lazy.loaded_modules()) - before)))

stub = inline_replacer._library_modules["مكتبة_مش_موجودة_خالص"]
check("اسم مكتبة مش موجود في الخريطة بيرجّع stand-in مش exception",
      type(stub).__name__ == "_MissingLibrary", type(stub).__name__)

print()
if FAILURES:
    print("%d فشل" % len(FAILURES))
    raise SystemExit(1)
print("كله نجح: التحميل كسول والاسم الغلط لسه بيرمي")

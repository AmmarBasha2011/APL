"""فهرس المكتبات: المسار السريع لازم يساوي المسار البطيء، وإلا يفشل الفحص.

الفحص بيبني مخزن مؤقت، بيقرا قائمة المكتبات مرتين — مرة بالقراءة الكاملة
ومرة بالفهرس — وبعدين بيغيّر المخزن (يعدّل إعداد، يضيف مكتبة، يشيل مكتبة،
يبوّظ الفهرس، يخلي الفهرس قديم، ويسيب الفهرس بيذكر مكتبة اتشالت) وبيتأكد
إن القائمتين متساويتين بالاسم والترتيب في كل حالة.

Usage: python tests/test_library_index.py
"""
from __future__ import annotations

import importlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

FAILURES = []
CHECKS = []


def check(name, ok, detail=""):
    CHECKS.append(name)
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "\n" + str(detail)[:800]))
    if not ok:
        FAILURES.append(name)


def make_package(store, folder, module=None, version="1.0"):
    folder_path = store / folder
    folder_path.mkdir(parents=True, exist_ok=True)
    module = module or folder
    (folder_path / (module + "_funcs.py")).write_text(
        "IMPORT_CHECK = 'x'\nIMPORT_STATEMENT = 'import x'\n", encoding="utf-8")
    config = {"name": folder, "entry": module + "_funcs.py", "version": version}
    (folder_path / "apl-library.json").write_text(
        json.dumps(config, ensure_ascii=False), encoding="utf-8")


def expected(store):
    """القائمة الصحيحة، محسوبة في الفحص نفسه من الإعدادات مباشرة."""
    found = []
    for config in sorted(store.glob("*/apl-library.json")):
        meta = json.loads(config.read_text(encoding="utf-8"))
        entry = meta.get("entry") or ""
        module = Path(entry).stem if entry.endswith(".py") else (meta.get("name") or config.parent.name) + "_funcs"
        if module not in found:
            found.append(module)
    return found


def registry_now(store, cache_home):
    """استيراد جديد لـregistry بمخزن وبيت مؤقتين، وبيرجّع (القائمة, المصدر)."""
    os.environ["APL_LIBRARIES"] = str(store)
    # Path.home() on Windows reads USERPROFILE, not HOME: without this the index
    # is written to the real user profile and the checks look in the wrong place.
    os.environ["HOME"] = str(cache_home)
    os.environ["USERPROFILE"] = str(cache_home)
    os.environ.pop("HOMEDRIVE", None)
    os.environ.pop("HOMEPATH", None)
    for name in [n for n in list(sys.modules) if n.startswith("core.libraries.registry")
                 or n == "core.libraries"]:
        del sys.modules[name]
    module = importlib.import_module("core.libraries.registry")
    return module.installed_modules(), module.packages()[1]


work = Path(tempfile.mkdtemp(prefix="apl-index-"))
store = work / "libraries"
cache_home = work / "home"
cache_home.mkdir(parents=True)
for index in range(1, 41):
    make_package(store, "lib%02d" % index)

# 1. أول قراءة: مفيش فهرس، فلازم تكون قراءة كاملة، والقائمة صح.
first, source_first = registry_now(store, cache_home)
check("أول قراءة بتعمل قراءة كاملة", source_first == "scan", source_first)
check("أول قراءة بترجّع القائمة الصح", first == expected(store), (first[:5], expected(store)[:5]))

# 2. تاني قراءة: الفهرس اتعمل، والمسار السريع لازم يرجّع نفس القائمة بالترتيب.
index_files = list((cache_home / ".apl" / "cache").glob("libraries-*.json"))
check("الفهرس اتكتب على القرص", len(index_files) == 1, index_files)
second, source_second = registry_now(store, cache_home)
check("تاني قراءة بتستخدم الفهرس", source_second == "index", source_second)
check("المسار السريع بيساوي البطيء", second == first, (second[:5], first[:5]))

# 3. تعديل إعداد جوه مكتبة موجودة: mtime بيتغيّر، الفهرس يبطل، والقائمة تتابع.
make_package(store, "lib07", module="lib07_renamed")
after_edit, source_edit = registry_now(store, cache_home)
check("تعديل إعداد بيبطّل الفهرس", source_edit == "scan", source_edit)
check("القائمة بعد التعديل زي المحسوبة", after_edit == expected(store),
      (after_edit[:8], expected(store)[:8]))

# 4. إضافة مكتبة: mtime المخزن بيتغيّر، والقائمة تكبر في الاتنين.
make_package(store, "lib99")
after_add, source_add = registry_now(store, cache_home)
check("إضافة مكتبة بتبطّل الفهرس", source_add == "scan", source_add)
check("القائمة بعد الإضافة زي المحسوبة", after_add == expected(store), (after_add[-3:], expected(store)[-3:]))

# 5. إزالة مكتبة.
shutil.rmtree(store / "lib99")
after_remove, source_remove = registry_now(store, cache_home)
check("إزالة مكتبة بتحدّث القائمة", after_remove == expected(store),
      (after_remove[-3:], expected(store)[-3:]))

# 6. فهرس تالف: مسار البطيء، ونفس القائمة.
for path in index_files:
    path.write_text("{not json", encoding="utf-8")
after_broken, source_broken = registry_now(store, cache_home)
check("فهرس تالف بيرجع للقراءة الكاملة", source_broken == "scan", source_broken)
check("القائمة مع فهرس تالف زي المحسوبة", after_broken == expected(store),
      (after_broken[:5], expected(store)[:5]))

# 7. فهرس قديم: mtime المخزن المسجّل مش مطابق.
registry_now(store, cache_home)
for path in index_files:
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["store_mtime_ns"] = payload["store_mtime_ns"] - 10_000_000_000
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
after_stale, source_stale = registry_now(store, cache_home)
check("فهرس قديم بيرجع للقراءة الكاملة", source_stale == "scan", source_stale)
check("القائمة مع فهرس قديم زي المحسوبة", after_stale == expected(store),
      (after_stale[:5], expected(store)[:5]))

# 8. فهرس بيذكر مكتبة اتشالت، وبنفس mtime المخزن: لازم يقع للقراءة الكاملة.
registry_now(store, cache_home)
for path in index_files:
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["packages"]["lib_gone"] = {"meta": {"name": "lib_gone"}, "mtime_ns": 1, "size": 1}
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
after_ghost, source_ghost = registry_now(store, cache_home)
check("فهرس بيذكر مكتبة مش موجودة بيرجع للقراءة الكاملة", source_ghost == "scan", source_ghost)
check("القائمة مع مكتبة شبح زي المحسوبة", after_ghost == expected(store),
      (after_ghost[:5], expected(store)[:5]))

# 9. قراءة الفهرس ما تقراش ملف برّه مجلد الكاش.
from core.libraries import index_cache

cache_root = cache_home / "guard"
cache_root.mkdir(parents=True, exist_ok=True)
inside = cache_root / "libraries-0123456789abcdef.json"
inside.write_text(json.dumps({"version": 1}, ensure_ascii=False), encoding="utf-8")
outside = cache_home / "outside.json"
outside.write_text(json.dumps({"version": 1}, ensure_ascii=False), encoding="utf-8")
check("الفهرس بيتقري من جوه مجلد الكاش", index_cache._read_json(inside, cache_root) == {"version": 1})
check("مسار برّه مجلد الكاش بيترفض", index_cache._read_json(outside, cache_root) is None)
check("مسار فيه .. بيترفض", index_cache._read_json(cache_root / ".." / "outside.json", cache_root) is None)

print()
if FAILURES:
    print("%d فشل" % len(FAILURES))
    raise SystemExit(1)
print("كله نجح: المسار السريع والبطيء متساويين")

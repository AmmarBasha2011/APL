"""أذونات المكتبة: المكتبة تقول محتاجة إيه، والرمل يمشي على كلامها.

المكتبة المسطّبة فيها `apl-library.json`. من النهاردة فيه حقل `أذونات`
(أو `permissions`):

    {"name": "طلبات", "entry": "طلبات_funcs.py", "أذونات": ["شبكة"]}

المعنى: المكتبة دي بتحتاج الشبكة. الرمل بيمنع الشبكة افتراضيًا، فلو البرنامج
بيستورد مكتبة معلنة شبكة، الرمل بيفتح الشبكة للتشغيل ده ويقول السبب. لو
المكتبة مش معلنة، الشبكة بتفضل مقفولة زي ما هي، والرسالة بتقول للمؤلف
إزاي يعلنها.

حدود بتتقال بصراحة:
- الإعلان بيفتح الشبكة بس. الكتابة بتفضل جوه مجلد التشغيل لكل المكتبات،
  فإعلان «ملفات» بيتسجل ويظهر في الرسالة، ومابيوسّعش الكتابة بره المجلد.
- الإعلان تصريح من مؤلف المكتبة، مش تحقّق من الكود. المكتبة اللي بتعلن
  شبكة وهي مش محتاجاها بتاخد شبكة زيادة عن اللازم.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

MANIFEST = "apl-library.json"

#: الأسماء المقبولة للتصريح الواحد، عربي وإنجليزي.
ALIASES = {
    "network": "network", "شبكة": "network", "نت": "network", "انترنت": "network",
    "إنترنت": "network",
    "files": "files", "ملفات": "files", "ملف": "files",
}

#: أسماء الحقل نفسه.
KEYS = ("أذونات", "permissions")

#: الاسم العربي اللي بيتطبع في الرسايل.
LABELS = {"network": "شبكة", "files": "ملفات"}

IMPORT_RE = re.compile(r"^\s*(?:من\s+(\S+)\s+استورد|استورد\s+([^\s\"']+))", re.M)


def parse(meta):
    """أذونات المكتبة من manifest. بيرجّع (مجموعة، أسماء مش مفهومة)."""
    if not isinstance(meta, dict):
        return set(), []
    raw = None
    for key in KEYS:
        if key in meta:
            raw = meta[key]
            break
    if raw is None:
        return set(), []
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, (list, tuple)):
        return set(), [str(raw)]
    granted, unknown = set(), []
    for item in raw:
        name = ALIASES.get(str(item).strip().lower())
        if name:
            granted.add(name)
        else:
            unknown.append(str(item))
    return granted, unknown


def library_home():
    from core.libraries.registry import library_home as home
    return home()


def module_folders():
    """اسم الموديول → مجلد المكتبة، للمكتبات المسطّبة بالشكلين."""
    home = library_home()
    folders = {}
    if not home.is_dir():
        return folders
    for config in sorted(home.glob("*/" + MANIFEST)):
        try:
            meta = json.loads(config.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            meta = {}
        entry = str(meta.get("entry") or "")
        name = Path(entry).stem if entry.endswith(".py") else f"{meta.get('name') or config.parent.name}_funcs"
        folders[name] = config.parent
    for module in home.glob("*_funcs.py"):
        folders.setdefault(module.stem, home)
    # البرنامج بيكتب اسم المكتبة زي ما بيتسطّب (`هادية`)، والموديول اسمه
    # `هادية_funcs`، فبنسجّل الاسمين على نفس المجلد.
    for module, folder in list(folders.items()):
        if module.endswith("_funcs"):
            folders.setdefault(module[:-6], folder)
    return folders


def imports_of(source):
    """أسماء المكتبات اللي البرنامج بيستوردها (ملفات .apl مش مكتبات)."""
    names = []
    for first, second in IMPORT_RE.findall(source or ""):
        name = (first or second).strip().rstrip(",")
        if not name or name.endswith(".apl"):
            continue
        if name not in names:
            names.append(name)
    return names


def used_libraries(source, entries=None):
    """أسماء المكتبات اللي البرنامج بيستعمل كلماتها.

    المكتبات في APL مش بتتستورد بأمر: كلماتها بتتحوّل في مكانها، فالمكتبة
    «مستعملة» لما واحدة من كلماتها تظهر في الكود.
    """
    try:
        from core.libraries import registry
    except Exception:  # noqa: BLE001 - مفيش مكتبات: مفيش أذونات
        return []
    used = []
    for entry in (registry.ENTRIES if entries is None else entries):
        try:
            mod = registry.module(entry)
        except Exception:  # noqa: BLE001 - مكتبة مكسورة مش هتمنع التشغيل
            continue  # nosec B112 - مكتبة مكسورة مش هتمنع التشغيل
        for attr in dir(mod):
            if not attr.endswith("_PATTERN"):
                continue
            pattern = getattr(mod, attr, None)
            if isinstance(pattern, str) and re.search(pattern, source or ""):
                used.append(entry.get("name") or entry.get("module"))
                break
    return used


def declared_for(modules, folders=None):
    """لكل موديول: (المجلد، الأذونات، الأسماء المش مفهومة)."""
    folders = module_folders() if folders is None else folders
    out = {}
    for module in modules:
        folder = folders.get(module)
        if folder is None:
            out[module] = (None, set(), [])
            continue
        try:
            meta = json.loads((Path(folder) / MANIFEST).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            meta = {}
        granted, unknown = parse(meta)
        out[module] = (Path(folder), granted, unknown)
    return out


def for_source(source, folders=None):
    """أذونات التشغيل: (المجموع، تفصيل لكل مكتبة، أسماء مش مفهومة)."""
    modules = used_libraries(source)
    for name in imports_of(source):
        if name not in modules:
            modules.append(name)
    detail = declared_for(modules, folders)
    total, unknown = set(), []
    for module, (_folder, granted, bad) in detail.items():
        total |= granted
        unknown += [f"{module}: {item}" for item in bad]
    return total, detail, unknown


def note(source, folders=None):
    """سطور تتطبع قبل التشغيل في الرمل عن أذونات المكتبات المستوردة."""
    total, detail, unknown = for_source(source, folders)
    lines = []
    for module, (folder, granted, _bad) in detail.items():
        if folder is None:
            continue
        if granted:
            names = "، ".join(LABELS.get(item, item) for item in sorted(granted))
            lines.append(f"الرمل: المكتبة {module} معلنة {names}.")
        else:
            lines.append(f"الرمل: المكتبة {module} مش معلنة أي أذونات، "
                         f'فلو محتاجة شبكة لازم تعلنها في {MANIFEST}: '
                         f'"أذونات": ["شبكة"]')
    for item in unknown:
        lines.append(f"الرمل: إذن مش مفهوم اتخطى ({item}). "
                     "المفهوم: شبكة، ملفات.")
    return total, lines


def allows_network(source, folders=None):
    """هل في مكتبة مستوردة معلنة شبكة؟"""
    total, _detail, _unknown = for_source(source, folders)
    return "network" in total

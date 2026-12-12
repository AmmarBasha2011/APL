"""Project files: apl.toml (the default) and apl-project.json (legacy).

A project is a folder holding one of these files. `مشروع تشغيل` runs its
entry, and a project can own its own library environment: when
`<root>/.apl/libraries` exists, library installs and loads inside the project
use it instead of the machine-wide folder, so two projects can pin different
versions.

TOML reading uses the standard tomllib when it exists (Python 3.11+) and a
small fallback otherwise - APL runs on Python 3.9. The fallback covers the
flat subset APL writes and users edit: `key = "text"`, `key = ["a", "b"]`
and full-line comments. Anything fancier is an error with the line, not a
silent misread.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

#: Project file names, in the order they are looked for.
PROJECT_FILES = ("apl.toml", "apl-project.json")


def find_root(start: Path | None = None) -> Path | None:
    """The nearest folder above `start` (default: here) holding a project file."""
    here = (Path(start) if start else Path.cwd()).resolve()
    for folder in (here, *here.parents):
        for name in PROJECT_FILES:
            if (folder / name).is_file():
                return folder
    return None


def env_dir(root: Path) -> Path:
    """The project environment's library folder (may not exist yet)."""
    return Path(root) / ".apl" / "libraries"


def project_env(start: Path | None = None) -> Path | None:
    """The active project environment, or None.

    Only a folder made on purpose (`عمار مشروع بيئة`) counts: a project file
    alone keeps the machine-wide library folder.
    """
    root = find_root(start)
    if root is None:
        return None
    path = env_dir(root)
    return path if path.is_dir() else None


def _toml_value(value: str, line: str) -> object:
    """One value from the flat TOML subset: "text" or ["a", "b"]."""
    if value.startswith('"'):
        try:
            parsed = json.loads(value)
        except ValueError:
            raise ValueError(f"نص مش مقفول بعلامة تنصيص: {line}")
        if not isinstance(parsed, str):
            raise ValueError(f"قيمة مش مفهومة: {line}")
        return parsed
    if value.startswith("["):
        try:
            parsed = json.loads(value)
        except ValueError:
            raise ValueError(f"قائمة مش سليمة: {line}")
        if not isinstance(parsed, list) or not all(isinstance(v, str) for v in parsed):
            raise ValueError(f"القائمة لازم تكون نصوص بس: {line}")
        return parsed
    # true/false وأرقام: قيم عادية في TOML، وبيكتبها ملف المشروع (strict = false).
    lowered = value.lower()
    if lowered in ("true", "false"):
        return lowered == "true"
    if re.fullmatch(r"[+-]?\d+", value):
        return int(value)
    raise ValueError(f"قيمة مش مفهومة: {line}")


#: مفتاح TOML لازم يكون حروف إنجليزي/أرقام/-/_ إلا لو محاط بعلامات تنصيص.
#: المفاتيح العربية زي [مفضّلة] و«وإلا = ...» مش مسموحة بالشكل ده في TOML
#: القياسي، وtomllib بيرفضها. عشان الملف يفضل يتكتب عربي طبيعي، بنحوّلها
#: للشكل المقفول قبل القراءة، فالملف يتقري بنفس الشكل على كل نسخ بايثون.
_مفتاح_عادي = re.compile(r'[A-Za-z0-9_-]+$')


def _quote_non_ascii_keys(text: str) -> str:
    """يحوّل [مفضّلة] و«وإلا = ...» لصيغة TOML المقفولة اللي tomllib بيقبلها."""
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith('[') and line.endswith(']') and not line.startswith('[['):
            name = line[1:-1].strip()
            if name and not (name.startswith('"') or name.startswith("'")):
                out.append('["%s"]' % name)
                continue
        if '=' in line and not line.startswith('#'):
            key, _, value = line.partition('=')
            key = key.strip()
            if key and not (key.startswith('"') or key.startswith("'")) \
                    and not _مفتاح_عادي.match(key):
                out.append('"%s" = %s' % (key, value.strip()))
                continue
        out.append(raw)
    return '\n'.join(out)


def _parse_toml(text: str) -> dict:
    """Parse apl.toml: tomllib when available, the flat subset otherwise."""
    try:
        import tomllib
    except ModuleNotFoundError:
        tomllib = None
    if tomllib is not None:
        return tomllib.loads(_quote_non_ascii_keys(text))
    data: dict = {}
    section = data
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            # جدول زي [مفضّلة]: المفاتيح اللي بعده بتتحط جواه.
            name = line[1:-1].strip()
            if len(name) >= 2 and name[0] == name[-1] and name[0] in ('"', "'"):
                name = name[1:-1]
            if not name:
                raise ValueError(f"اسم جدول فاضي: {line}")
            current = data.get(name)
            if current is None:
                current = data[name] = {}
            if not isinstance(current, dict):
                raise ValueError(f"«{name}» متعرّف قبل كده كقيمة مش جدول: {line}")
            section = current
            continue
        key, sep, value = line.partition("=")
        if not sep:
            raise ValueError(f"سطر من غير = : {line}")
        key = key.strip()
        if len(key) >= 2 and key[0] == key[-1] and key[0] in ('"', "'"):
            key = key[1:-1]
        section[key] = _toml_value(value.strip(), line)
    return data


def load_config(folder: Path) -> tuple[str, dict]:
    """Read the project's config file. Returns (file name, config)."""
    for name in PROJECT_FILES:
        path = Path(folder) / name
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        if name.endswith(".toml"):
            return name, _parse_toml(text)
        return name, json.loads(text)
    raise FileNotFoundError("مفيش apl.toml ولا apl-project.json هنا")


def write_toml(path: Path, name: str, entry: str = "main.apl") -> None:
    """The apl.toml a new project starts with."""
    safe = name.replace("\\", "\\\\").replace('"', '\\"')
    path.write_text(
        "# مشروع APL\n"
        f'name = "{safe}"\n'
        f'entry = "{entry}"\n'
        "# المكتبات اللي المشروع محتاجها، مثال: [\"hijri\", \"httpkit\"]\n"
        "libraries = []\n"
        "# وضع الأمان الصارم لكل تشغيل في المشروع (وبيتقفل بـ --بدون-أمان-صارم)\n"
        "strict = false\n"
        "# اختيار بين كلمات موجودة في اللغة أصلاً، مثال:\n"
        "# [مفضّلة]\n"
        "# وإلا = \"والا\"\n",
        encoding="utf-8",
    )


def settings(start: Path | None = None) -> dict:
    """إعدادات المشروع اللي حوالينا، أو {} لو مفيش مشروع.

    ملف مش سليم بيرمي ValueError من `load_config`، وده مقصود: إعدادات غلط
    لازم تتقال، مش تتجاهل.
    """
    root = find_root(start)
    if root is None:
        return {}
    _, config = load_config(root)
    return config


def preferred_words(start: Path | None = None) -> dict:
    """جدول الكلمات المفضّلة اللي في apl.toml (من غير تحقق)."""
    config = settings(start)
    table = config.get('مفضّلة') or config.get('preferred') or {}
    return table if isinstance(table, dict) else {}


def strict_mode(start: Path | None = None) -> bool:
    """وضع الأمان الصارم الافتراضي للمشروع: strict = true في apl.toml."""
    config = settings(start)
    value = config.get('strict', config.get('صارم'))
    if isinstance(value, str):
        return value.strip().lower() in ('1', 'true', 'yes', 'نعم', 'صح')
    return bool(value)

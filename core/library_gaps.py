"""اقتراح الكلمات الناقصة: أسماء من الحزمة اللي المكتبة بتلفها ومش مغطاة بكلمة.

بيشتغل على مكتبة **مسطّبة عندك انت**، مش على كل الكتالوج: بيقرا جدول كلماتها
من مجلد المكتبات، وبيستورد الحزمة البايثون اللي هي بتلفها، وبيطلّع الأسماء
العامة اللي مفيش كلمة عربية بتوصلها.

مابيخترعش عربي ومابيكتبش أي حاجة: القايمة أسماء الحزمة نفسها (زي
`basicConfig` و`getLogger`)، والتسمية بالعربي شغل المؤلف. مفيش تعديل على
`data/library_words.json` ولا على أي جدول مكتبة من هنا.

الحدود بصراحة: لو الحزمة مش مسطّبة في بايثون مفيش قايمة أصلًا، لأن أسماء
الحزمة مش موجودة على الجهاز. ولو المكتبة نفسها مش مسطّبة، الأمر بيقول كده
وبيدي أمر التسطيب بدل ما يخمّن.
"""
from __future__ import annotations

import importlib
import importlib.util
import json
import re
import sys
from pathlib import Path

#: لواحق جداول الكلمات في ملف المكتبة: `<NAME>_FUNCS`، `<NAME>_CONSTANTS`، إلخ.
SUFFIXES = ("FUNCS", "CONSTANTS", "CONSTS", "METHODS", "PROPS")

HELP = """عمار مكتبة ناقص <اسم> — الأسماء في الحزمة اللي مفيش كلمة عربية بتوصلها

  عمار مكتبة ناقص logging            المكتبة لازم تكون مسطّبة عندك
  --الكل                             اطبع كل الأسماء، مش أول 40
  --حزمة اسم                         اسم الحزمة لو مش مكتوب في المكتبة
  --مجلد مسار                        مجلد المكتبات (افتراضي: مجلد APL)

بيقرا جدول كلمات المكتبة، وبيستورد الحزمة اللي بتلفها، وبيطلّع الأسماء العامة
اللي مالهاش كلمة. مابيسمّيش حاجة بالعربي ومابيكتبش في أي ملف: القايمة للمؤلف.
"""


def table_path(library, home=None):
    """ملف جدول كلمات مكتبة مسطّبة، أو None لو مش موجود.

    بيقبل الشكلين اللي مدير الحزم بيسطّب بيهم: `<home>/<اسم>_funcs.py`، و
    `<home>/<اسم>/apl-library.json` مع ملف الكود اللي جواه.
    """
    from core.libraries.registry import library_home
    home = Path(home or library_home())
    folder = home / library
    if folder.is_dir():
        entry = ""
        try:
            entry = json.loads((folder / "apl-library.json").read_text(encoding="utf-8")).get("entry") or ""
        except (OSError, ValueError):
            entry = ""
        if entry and (folder / entry).is_file():
            return folder / entry
        found = sorted(folder.glob("*_funcs.py"))
        if found:
            return found[0]
    loose = home / f"{library}_funcs.py"
    return loose if loose.is_file() else None


def load(path):
    """يستورد ملف جدول المكتبة من غير ما يسجّله في مساحة أسماء المكتبات."""
    name = "apl_gaps_" + re.sub(r"\W", "_", Path(path).stem)
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"مش قادر أقرا ملف المكتبة: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def tables(module):
    """جداول الكلمات في ملف المكتبة: {اسم الجدول: {كلمة: هدف}}."""
    found = {}
    for attribute in dir(module):
        if attribute.startswith("_") or not attribute.isupper() or not attribute.endswith(SUFFIXES):
            continue
        value = getattr(module, attribute)
        if isinstance(value, dict):
            found[attribute] = value
    return found


def covered(tables_):
    """أسماء بايثون اللي الجدول بيوصلها فعلاً."""
    seen = set()
    for table in tables_.values():
        for target in table.values():
            if isinstance(target, str) and target.strip():
                seen.add(target.strip())
    return seen


def package_of(module):
    """اسم الحزمة اللي المكتبة بتلفها، من بيانات المكتبة نفسها."""
    modules = list(getattr(module, "IMPORT_MODULES", []) or [])
    if modules:
        return str(modules[0]).split(".")[0]
    statement = str(getattr(module, "IMPORT_STATEMENT", "") or "").strip()
    match = (re.match(r"import\s+([A-Za-z_][\w.]*)", statement)
             or re.match(r"from\s+([A-Za-z_][\w.]*)", statement))
    return match.group(1).split(".")[0] if match else ""


def public_names(package):
    """الأسماء العامة في الحزمة، أو None لو الحزمة مش مسطّبة."""
    try:
        module = importlib.import_module(package)
    except Exception:  # noqa: BLE001 - حزمة ناقصة مش سبب يفشّل الأمر بصدمة
        return None
    return sorted(name for name in dir(module) if not name.startswith("_"))


def missing(package, names, covered_names):
    """الأسماء العامة اللي مفيش كلمة بتوصلها، بالترتيب."""
    return [name for name in names
            if name not in covered_names and f"{package}.{name}" not in covered_names]


def main(argv):
    args = list(argv)
    if any(a in ("-h", "--help", "مساعدة") for a in args):
        print(HELP)
        return 0
    show_all = any(a in ("--الكل", "--all") for a in args)
    home = None
    package = ""
    wanted = []
    index = 0
    while index < len(args):
        arg = args[index]
        if arg in ("--الكل", "--all"):
            index += 1
            continue
        if arg in ("--مجلد", "--dir") and index + 1 < len(args):
            home = args[index + 1]
            index += 2
            continue
        if arg in ("--حزمة", "--package") and index + 1 < len(args):
            package = args[index + 1]
            index += 2
            continue
        if not arg.startswith("-"):
            wanted.append(arg)
        index += 1
    if not wanted:
        print(HELP)
        return 2
    library = " ".join(wanted)
    # كلمة عربية بدل اسم المكتبة: نلاقي المكتبة اللي الكلمة بتوصلها.
    if table_path(library, home) is None:
        from core import library_words
        mapped = library_words.library_for(library)
        if mapped:
            library = mapped
    path = table_path(library, home)
    if path is None:
        print(f"المكتبة {library} مش مسطّبة عندك، فمفيش جدول كلمات أقراه.", file=sys.stderr)
        print(f"  سطّبها الأول: عمار مكتبة تحميل {library}", file=sys.stderr)
        return 1
    try:
        module = load(path)
    except Exception as error:  # noqa: BLE001 - ملف مكتبة مكسور: قوله زي ما هو
        print(f"مش قادر أقرا ملف المكتبة {path}: {error}", file=sys.stderr)
        return 1
    table = tables(module)
    words = sum(len(item) for item in table.values())
    if not words:
        print(f"مكتبة {library} فيها ملف كلمات بس مفيش ولا جدول مفهوم فيه.", file=sys.stderr)
        return 1
    package = package or package_of(module)
    if not package:
        print(f"مش عارف مكتبة {library} بتلف أي حزمة بايثون (مفيش IMPORT_MODULES ولا IMPORT_STATEMENT).",
              file=sys.stderr)
        print("  حدّدها بنفسك: عمار مكتبة ناقص " + library + " --حزمة اسم-الحزمة", file=sys.stderr)
        return 1
    names = public_names(package)
    if names is None:
        print(f"الحزمة {package} مش مسطّبة في بايثون، فأسماءها مش على الجهاز.", file=sys.stderr)
        print(f"  سطّبها: pip install {package}", file=sys.stderr)
        return 1
    gaps = missing(package, names, covered(table))
    if not gaps:
        print(f"مكتبة {library}: {words} كلمة، وكل الأسماء العامة في {package} ({len(names)}) مغطاة. "
              "مفيش اقتراح.")
        return 0
    shown = gaps if show_all else gaps[:40]
    print(f"مكتبة {library}: {words} كلمة في {len(table)} جدول، والحزمة {package} فيها {len(names)} اسم عام، "
          f"{len(gaps)} منهم مفيش كلمة بتوصلهم:")
    print()
    for name in shown:
        print(f"  {name}")
    if len(shown) < len(gaps):
        print(f"  ... و{len(gaps) - len(shown)} كمان (--الكل)")
    print()
    print("دي أسماء الحزمة نفسها مش كلمات: التسمية بالعربي ليك، والجدول مااتغيّرش.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

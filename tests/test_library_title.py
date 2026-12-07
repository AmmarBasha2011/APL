"""عنوان المكتبة زي ما بيتعرض: العنوان المكرر بيتلمّ وقت القراءة.

A batch of manifests shipped a doubled title ("مكتبة aenum — مكتبة aenum للغة APL
للغة APL"). Collapsing it where the manifest is read fixes the installed list, the
search results and the line after an install in one place, for every library that
already has it and for any that arrives later.

Usage:  python tests/test_library_title.py
"""
import io, json, os, sys, tempfile
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

from core.libraries import registry  # noqa: E402

FAILS = []
DOUBLED = 'مكتبة aenum — مكتبة aenum للغة APL للغة APL'
CLEAN = 'مكتبة aenum للغة APL'
DESCRIPTIVE = 'مكتبة prettytable — جداول نصية جميلة للغة APL'
DESC_STARTING_WITH_MAKTABA = 'مكتبة رسم — مكتبة ألوان جاهزة'


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "\n" + str(detail)[:700]))
    if not ok:
        FAILS.append(name)


def write_library(folder, name, title):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "apl-library.json").write_text(json.dumps({
        "name": name, "version": "1.0.0", "title": title,
        "entry": "%s_funcs.py" % name, "license": "MIT", "requires": [],
    }, ensure_ascii=False), encoding="utf-8")
    (folder / ("%s_funcs.py" % name)).write_text(
        '%s_FUNCS = {"كلمة": "json.dumps"}\n' % name.upper(), encoding="utf-8")


def main():
    # the collapse itself, one case per shape that must and must not change
    check("العنوان المكرر بيتلمّ", registry.tidy_title('aenum', DOUBLED) == CLEAN,
          registry.tidy_title('aenum', DOUBLED))
    check("العنوان النضيف مايتغيرش", registry.tidy_title('aenum', CLEAN) == CLEAN,
          registry.tidy_title('aenum', CLEAN))
    check("عنوان وصفي بيتسيب زي ما هو",
          registry.tidy_title('prettytable', DESCRIPTIVE) == DESCRIPTIVE,
          registry.tidy_title('prettytable', DESCRIPTIVE))
    check("وصف بيبدأ بكلمة مكتبة وماينتهيش باللاحقة بيتسيب",
          registry.tidy_title('draw', DESC_STARTING_WITH_MAKTABA) == DESC_STARTING_WITH_MAKTABA,
          registry.tidy_title('draw', DESC_STARTING_WITH_MAKTABA))
    check("عنوان فاضي بيفضل فاضي", registry.tidy_title('x', '') == '' and registry.tidy_title('x', None) is None)

    # read from a real folder: the entry carries the collapsed title
    home = Path(tempfile.mkdtemp(prefix='apl-title-'))
    write_library(home / 'aenum', 'aenum', DOUBLED)
    write_library(home / 'prettytable', 'prettytable', DESCRIPTIVE)
    old = os.environ.get('APL_LIBRARIES')
    os.environ['APL_LIBRARIES'] = str(home)
    try:
        entries = {e['name']: e for e in registry.refresh()}
        check("سجل المكتبات بياخد العنوان الملموم",
              entries['aenum'].get('title') == CLEAN, entries['aenum'].get('title'))
        check("العنوان الوصفي بيفضل في السجل",
              entries['prettytable'].get('title') == DESCRIPTIVE,
              entries['prettytable'].get('title'))

        # and the command the user actually reads
        from core import cli
        out = io.StringIO()
        with redirect_stdout(out):
            cli._library_list(False)
        text = out.getvalue()
        check("قائمة المكتبات مافيهاش عنوان مكرر", 'للغة APL للغة APL' not in text, text)
        check("قائمة المكتبات بتعرض العنوان الصح", CLEAN in text, text)
        check("قائمة المكتبات بتسيب العنوان الوصفي", DESCRIPTIVE in text, text)
    finally:
        if old is None:
            os.environ.pop('APL_LIBRARIES', None)
        else:
            os.environ['APL_LIBRARIES'] = old
        registry.refresh()

    print()
    if FAILS:
        print("%d فشلوا: %s" % (len(FAILS), '، '.join(FAILS)))
        return 1
    print("كله نجح")
    return 0


if __name__ == '__main__':
    sys.exit(main())

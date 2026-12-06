"""حزمة البداية: `عمار حزمة-بداية [مجلد]` و`عمار حزمة-بداية --مكتبة <اسم> [مجلد]`.

من غير `--مكتبة`: مجلد فيه عشرة أمثلة شغالة (من الدروس العشرة اللي في اللغة
نفسها، فهي متجرّبة) وREADME بأمر التشغيل لكل مثال. مفيش حاجة بتتنزّل.

مع `--مكتبة <اسم>`: مجلد حوالين مكتبة واحدة — المكتبة تتسطّب لو مش مسطبة،
برنامج فيه **نداء حقيقي شغّال** من كلماتها، واختبار بيشغّل البرنامج، وREADME.
النداء بيتولّد من جداول المكتبة نفسها (نفس منطق `عمار مكتبة جرّب`)، ومابيتخمّنش:
لو مفيش كلمة تتنادى من غير وسايط، بيقول كده ومابيكتبش برنامج مش شغّال.
"""
from __future__ import annotations

import sys
from pathlib import Path


def examples():
    """[(رقم، عنوان، كود)] من الدروس."""
    from core.runner import lessons
    return [(i, lesson["title"], lesson["code"]) for i, lesson in enumerate(lessons.LESSONS, 1)]


def write(target):
    target = Path(target)
    target.mkdir(parents=True, exist_ok=True)
    rows = []
    for number, title, code in examples():
        name = f"{number:02d}.apl"
        (target / name).write_text(code if code.endswith("\n") else code + "\n", encoding="utf-8")
        rows.append((name, title))
    lines = ["# حزمة البداية", "",
             "عشرة أمثلة شغالة، من الأبسط للأصعب. شغّل أي واحد بـ `عمار شغل <الملف>`.", "",
             "| الملف | الموضوع |", "|---|---|"]
    lines += [f"| `{n}` | {t} |" for n, t in rows]
    lines += ["", "بعدها: `عمار درس` للشرح، `عمار تمارين` للتدريب، `عمار مثال قائمة` لـ2000 مثال تانيين.", ""]
    (target / "README.md").write_text("\n".join(lines), encoding="utf-8")
    return [n for n, _t in rows]


def _find(spec):
    """المكتبة المسطبة اللي اسمها أو مسارها هو spec، أو None."""
    from core.libraries import registry
    entry = next((e for e in registry.ENTRIES
                  if e.get("name") == spec or e.get("module") == spec), None)
    if entry is not None:
        return entry
    try:
        wanted = Path(spec).expanduser().resolve()
    except (OSError, RuntimeError):
        wanted = None
    if wanted is not None:
        for entry in registry.ENTRIES:
            folder = entry.get("folder")
            if not folder:
                continue
            try:
                if Path(folder).resolve() == wanted:
                    return entry
            except (OSError, RuntimeError):
                continue
        tail = wanted.name
        if tail.startswith("apl-"):
            tail = tail[4:]
        entry = next((e for e in registry.ENTRIES
                      if e.get("name") == tail or e.get("module") == tail), None)
    return entry


def ensure_installed(spec):
    """يسطّب المكتبة لو مش مسطبة. بيرجع (اسم المكتبة، كود الخروج)."""
    from core.libraries import registry
    registry.refresh()
    entry = _find(spec)
    if entry is not None:
        return entry.get("name") or spec, 0
    from core.cli import _library_install
    print(f"بنسطّب المكتبة {spec} الأول...")
    code = _library_install(spec)
    registry.refresh()
    if code not in (0, None):
        return spec, 1
    entry = _find(spec)
    if entry is None:
        return spec, 1
    return entry.get("name") or spec, 0


TEST_TEMPLATE = """\"\"\"اختبار حزمة البداية: بيشغّل {program} ويتأكد إنه شغال.

Usage:  python {test_name}
\"\"\"
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROGRAM = HERE / "{program}"


def test_starter_program_runs():
    exe = shutil.which("عمار") or shutil.which("apl")
    if not exe:
        print("مفيش أمر عمار في PATH، فالتجربة اتخطّت.")
        return
    done = subprocess.run([exe, "شغل", str(PROGRAM)], capture_output=True,
                          text=True, encoding="utf-8", errors="replace")
    text = (done.stdout or "") + (done.stderr or "")
    assert done.returncode == 0, text
    assert "خطأ" not in text, text


if __name__ == "__main__":
    test_starter_program_runs()
    print("تمام: البرنامج شغال.")
"""


def library_pack(spec, folder):
    """مجلد بداية حوالين مكتبة: تسطيب، برنامج شغال، اختبار، README."""
    from core import library_try
    name, code = ensure_installed(spec)
    if code != 0:
        print(f"مقدرتش أسطّب المكتبة {spec}. سطّبها بنفسك: عمار مكتبة تحميل {spec}")
        return 1
    entry, pick = library_try.working_call(name)
    if entry is None:
        print(f"المكتبة {name} مش مسطبة، فمش هينفع أكتب برنامج شغال.")
        print(f"  سطّبها بـ: عمار مكتبة تحميل {name}")
        return 1
    if pick is None:
        print(f"مفيش كلمة في مكتبة {name} تنفع تتجرّب لوحدها: كل الدوال محتاجة وسايط.")
        print(f"  شوف كلمة بعينها: عمار كلمة <كلمة>، أو جرّب: عمار مكتبة جرّب {name}")
        return 1
    target = Path(folder)
    target.mkdir(parents=True, exist_ok=True)
    program_name = f"{name}.apl"
    test_name = f"test_{name}.py"
    body = library_try.program(pick).rstrip("\n")
    program = (f"# برنامج بداية لمكتبة {name} — نداء حقيقي شغّال من كلماتها.\n"
               f"# الكلمة «{pick['word']}» بتنادي {pick['target']}.\n"
               f"{body}\n")
    (target / program_name).write_text(program, encoding="utf-8")
    (target / test_name).write_text(
        TEST_TEMPLATE.format(program=program_name, test_name=test_name), encoding="utf-8")
    readme = [
        f"# بداية مع مكتبة {name}", "",
        f"المكتبة دي مسطبة، والبرنامج `{program_name}` فيه نداء شغّال واحد:",
        "", "```", body, "```", "",
        f"الكلمة «{pick['word']}» من مكتبة {name} وبتنادي `{pick['target']}`.", "",
        "## التشغيل", "", f"    عمار شغل {program_name}", "",
        "## الاختبار", "", f"    python {test_name}", "",
        f"كود المكتبة: https://github.com/AmmarBasha2011/apl-{name}", "",
    ]
    (target / "README.md").write_text("\n".join(readme), encoding="utf-8")
    print(f"اتعمل مجلد بداية لمكتبة {name} في {target}")
    print(f"  البرنامج: {target / program_name} — {body}")
    print(f"  الاختبار: {target / test_name}")
    print(f"جرّب: عمار شغل {target / program_name}")
    return 0


def main(argv):
    args = list(argv)
    library = ""
    for flag in ("--مكتبة", "--library"):
        if flag in args:
            index = args.index(flag)
            library = args[index + 1] if index + 1 < len(args) else ""
            del args[index:index + 2]
            break
    folder = next((a for a in args if not a.startswith("-")), None)
    if library:
        return library_pack(library, folder or f"بداية-{library}")
    folder = folder or "حزمة-بداية"
    names = write(folder)
    print(f"اتعمل {len(names)} مثال في {folder}")
    print(f"جرّب: عمار شغل {folder}/01.apl")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

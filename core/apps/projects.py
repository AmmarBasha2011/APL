"""APL Projects: make a ready project from a template and run it.

Run it with `apl projects` (or `عمار مشاريع-نافذة`). Pick a template, a name
and a folder; it creates the same project `عمار مشروع جديد` makes (main.apl,
README, tests, CI file) and puts the template's code in main.apl. Every
template runs as it is, with no input and no network.
"""
import os
import re
from pathlib import Path

from core.apps import common, studio

TEMPLATES = {
    "blank": ("برنامج فاضي", "أول برنامج: بيطبع ترحيب. ابدأ منه.",
              'اطبع("أهلاً بالعالم!")\n'),
    "calculator": ("حاسبة", "دوال جمع وطرح وضرب وقسمة، مع حماية من القسمة على صفر.",
                   '''# حاسبة بسيطة
دالة احسب(أ, ب, عملية):
    لو عملية == "+":
        ارجع أ + ب
    لو عملية == "-":
        ارجع أ - ب
    لو عملية == "*":
        ارجع أ * ب
    لو عملية == "/":
        لو ب == 0:
            ارجع "مش ممكن القسمة على صفر"
        ارجع أ / ب
    ارجع "عملية غير معروفة"

اطبع(احسب(6, 3, "+"))
اطبع(احسب(6, 3, "*"))
اطبع(احسب(6, 0, "/"))
'''),
    "game": ("لعبة تخمين الرقم", "لعبة تخمين فيها لاعب آلي يوضّح الفكرة. بدّل التخمينات بـ ادخل() للعب بإيدك.",
             '''# لعبة تخمين الرقم: اللاعب بيقرّب لحد ما يوصل
المتغير السر = 37
المتغير تخمينات = [50, 25, 37]
المتغير محاولة = 0
لكل ت في تخمينات:
    محاولة += 1
    لو ت == السر:
        اطبع("صح! الرقم", ت, "في المحاولة", محاولة)
    وإلا لو ت < السر:
        اطبع(ت, "صغير")
    وإلا:
        اطبع(ت, "كبير")
'''),
    "tool": ("أداة نصوص", "أداة بتحسب عدد الكلمات والحروف في نص، وتعرض أكتر كلمة تكررت.",
             '''# أداة تحليل نص
المتغير نص_التجربة = "APL لغة عربية سهلة واللغة دي مفيدة"
المتغير كلمات = نص_التجربة.split()
اطبع("عدد الكلمات:", طول(كلمات))
اطبع("عدد الحروف:", طول(نص_التجربة))
المتغير عدّاد = {}
لكل ك في كلمات:
    عدّاد[ك] = عدّاد.get(ك, 0) + 1
المتغير الأكتر = max(عدّاد, key=عدّاد.get)
اطبع("أكتر كلمة تكررت:", الأكتر)
'''),
    "todo": ("قايمة مهام", "قايمة مهام في الذاكرة: إضافة وإتمام وعرض.",
             '''# قايمة مهام
المتغير مهام = []
دالة أضف(عنوان):
    مهام.append({"عنوان": عنوان, "تم": خطأ})
دالة أتمم(رقم):
    مهام[رقم]["تم"] = صواب
دالة اعرض():
    لكل ر في range(طول(مهام)):
        المتغير علامة = "[ ]"
        لو مهام[ر]["تم"]:
            علامة = "[x]"
        اطبع(علامة, مهام[ر]["عنوان"])

أضف("اتعلم APL")
أضف("اعمل مشروع")
أتمم(0)
اعرض()
'''),
}


def create(template, name, parent):
    """Make the project folder. Returns (ok, message, project folder)."""
    name = (name or "").strip()
    if not re.match(r"^[\w\- ]+$", name, re.UNICODE):
        return False, "اسم المشروع لازم حروف وأرقام وشرطة بس", None
    if template not in TEMPLATES:
        return False, "قالب غير معروف", None
    parent = Path(parent)
    folder = parent / name
    if folder.exists():
        return False, "فيه مجلد بنفس الاسم: %s" % folder, None
    code, output = common.run_apl(["مشروع", "جديد", name], timeout=60, cwd=str(parent))
    if code != 0 or not (folder / "main.apl").is_file():
        return False, studio.clean(output).strip() or "ماقدرتش أعمل المشروع", None
    (folder / "main.apl").write_text("# %s\n%s" % (TEMPLATES[template][0], TEMPLATES[template][2]),
                                      encoding="utf-8")
    return True, "اتعمل المشروع في %s" % folder, folder


def run_project(folder, timeout=30):
    """Run the project in `folder`. Returns (exit code or None, output)."""
    code, output = common.run_apl(["مشروع", "تشغيل"], timeout=timeout, cwd=str(folder))
    return code, studio.clean(output)


def run(argv):
    from core.apps import gui
    if "--web" in argv or not gui.available():
        print("APL Projects محتاج نافذة. في الطرفية: عمار مشروع جديد <اسم>")
        return 1
    return run_gui(argv)


def run_gui(argv):
    from core.apps import gui
    root = gui.open_root("APL Projects", size=(1060, 740))
    if root is None:
        print("APL Projects محتاج شاشة.")
        return 1
    import tkinter as tk
    from tkinter import filedialog
    P = gui.PAL
    shell = gui.Shell(root, "مشاريع APL", "اعمل مشروع جاهز من قالب وشغّله", "APL")
    keys = list(TEMPLATES)
    state = {"key": keys[0], "parent": str(Path.home()), "folder": None}

    side = tk.Frame(shell.body, bg=P["bg"], width=300)
    side.pack(side="right", fill="y")
    side.pack_propagate(False)
    tk.Frame(shell.body, bg=P["line"], width=1).pack(side="right", fill="y")
    main = tk.Frame(shell.body, bg=P["bg"])
    main.pack(side="left", fill="both", expand=True)

    def draw_row(c, key, y, w, h, selected):
        fill = P["card2"] if selected else P["card"]
        c.create_rectangle(10, y + 4, w - 10, y + h - 4, fill=fill, outline=P["accent"] if selected else P["line"])
        c.create_text(w - 22, y + h / 2, text=gui.ar(TEMPLATES[key][0]), fill=P["ink"], anchor="e",
                      font=gui.font(12, "bold"))

    title = gui.Label(main, "", 17, "bold", anchor="e")
    desc = gui.Label(main, "", 12, color=P["muted"], anchor="e", wraplength=640)
    code_view = gui.CodeView(main, height=12)
    where = gui.Label(main, "", 10, color=P["muted"], anchor="e")
    out = gui.Output(main, height=6)

    def select(key):
        state["key"] = key
        title.set(TEMPLATES[key][0])
        desc.set(TEMPLATES[key][1])
        code_view.set_code(TEMPLATES[key][2])

    vlist = gui.VirtualList(side, select, draw_row)
    vlist.pack(fill="both", expand=True, pady=(14, 8))
    vlist.set_items(keys)

    row = tk.Frame(main, bg=P["bg"])
    name_label = gui.Label(row, "اسم المشروع", 11, color=P["muted"])
    entry = tk.Entry(row, bg=P["code"], fg=P["ink"], insertbackground=P["accent"], bd=0, highlightthickness=1,
                     highlightbackground=P["line"], highlightcolor=P["accent"], width=22,
                     font=gui.font(12, kind="mono"), justify="right")
    entry.insert(0, "مشروعي")

    def pick_folder():
        chosen = filedialog.askdirectory(initialdir=state["parent"])
        if chosen:
            state["parent"] = chosen
            where.set("هيتعمل في: " + chosen)

    def make():
        ok, message, folder = create(state["key"], entry.get(), state["parent"])
        shell.say(message)
        out.set(message, "ok" if ok else "err")
        if ok:
            state["folder"] = folder
            run_btn.set_enabled(True)

    def run_it():
        folder = state["folder"]
        if not folder:
            return
        run_btn.set_enabled(False)
        out.set("بيشتغل...", "dim")

        def finished(result, error):
            run_btn.set_enabled(True)
            if error:
                out.set("خطأ: %s" % error, "err")
                return
            code, output = result
            out.set(output.strip() or "(مفيش ناتج)", "ok" if code == 0 else "err")
        shell.background(lambda: run_project(folder), finished)

    make_btn = gui.Btn(row, "اعمل المشروع", make, "accent", 12, padx=22)
    folder_btn = gui.Btn(row, "اختار المجلد", pick_folder)
    run_btn = gui.Btn(row, "شغّل المشروع", run_it)
    run_btn.set_enabled(False)
    name_label.pack(side="right")
    entry.pack(side="right", padx=10)
    make_btn.pack(side="right", padx=(8, 0))
    folder_btn.pack(side="right", padx=(8, 0))
    run_btn.pack(side="right", padx=(8, 0))
    title.pack(fill="x", padx=24, pady=(18, 4))
    desc.pack(fill="x", padx=24, pady=(0, 10))
    code_view.pack(fill="both", expand=True, padx=24)
    row.pack(fill="x", padx=24, pady=12)
    where.pack(fill="x", padx=24)
    out.pack(fill="x", padx=24, pady=(4, 16))
    shell.register(title, desc, name_label, make_btn, folder_btn, run_btn, where)
    where.set("هيتعمل في: " + state["parent"])
    vlist.select(0)
    if "--selftest" in argv or os.environ.get("APL_DEMO"):
        import tempfile
        state["parent"] = tempfile.mkdtemp()
        entry.delete(0, "end")
        entry.insert(0, "demo")
        root.after(300, lambda: (make(), root.after(800, run_it)))
    shell.say("جاهز")
    return shell.run("--selftest" in argv)

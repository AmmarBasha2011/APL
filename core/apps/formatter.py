"""APL Formatter: tidy a program's layout in a window, then save it.

Run it with `apl formatter برنامج.apl` (or `عمار منسّق`). It does what
`عمار تنسيق` does (indent by structure, trim trailing spaces, squeeze blank
lines) and shows the result before you save, so nothing changes until you press
حفظ.
"""
import os
from pathlib import Path


def format_source(source):
    """The formatted text (same rules as `عمار تنسيق`)."""
    from core.cli import _format_text
    return _format_text(source)


def changed_lines(before, after):
    """How many lines differ (a rough count, for the status line)."""
    a, b = before.split("\n"), after.split("\n")
    return sum(1 for i in range(max(len(a), len(b))) if (a[i] if i < len(a) else None) != (b[i] if i < len(b) else None))


def run(argv):
    from core.apps import gui
    paths = [a for a in argv if not a.startswith("--")]
    if "--web" in argv or not gui.available():
        print("APL Formatter محتاج نافذة. في الطرفية: عمار تنسيق برنامج.apl --كتابة")
        return 1
    return run_gui(argv, paths[0] if paths else None)


def run_gui(argv, path):
    from core.apps import gui, studio
    root = gui.open_root("APL Formatter")
    if root is None:
        print("APL Formatter محتاج شاشة.")
        return 1
    import tkinter as tk
    from tkinter import filedialog
    P = gui.PAL
    shell = gui.Shell(root, "منسّق APL", "رتّب كودك وشوف الفرق قبل ما تحفظ", "APL")
    state = {"path": path}

    bar = tk.Frame(shell.body, bg=P["bg"])
    bar.pack(fill="x", padx=24, pady=(16, 8))
    name = gui.Label(bar, "اختار ملف .apl", 12, "bold", anchor="e")
    frame, text = studio.make_editor(shell.body, height=22)

    def load(chosen):
        try:
            body = Path(chosen).read_text(encoding="utf-8")
        except OSError as error:
            shell.say("مش قادر أفتح الملف: %s" % error)
            return
        state["path"] = chosen
        name.set(Path(chosen).name)
        text.delete("1.0", "end")
        text.insert("1.0", body)
        text.paint()
        shell.say("اتفتح. اضغط نسّق")

    def open_file():
        chosen = filedialog.askopenfilename(filetypes=[("APL", "*.apl"), ("كل الملفات", "*.*")])
        if chosen:
            load(chosen)

    def tidy():
        before = text.get("1.0", "end-1c")
        after = format_source(before).rstrip("\n")
        n = changed_lines(before, after)
        text.delete("1.0", "end")
        text.insert("1.0", after)
        text.paint()
        shell.say("اتنسّق (%d سطر اتغيّر). اضغط حفظ لو عجبك" % n if n else "الكود منسّق أصلاً")

    def save():
        if not state["path"]:
            chosen = filedialog.asksaveasfilename(defaultextension=".apl", filetypes=[("APL", "*.apl")])
            if not chosen:
                return
            state["path"] = chosen
            name.set(Path(chosen).name)
        Path(state["path"]).write_text(text.get("1.0", "end-1c").rstrip("\n") + "\n", encoding="utf-8")
        shell.say("اتحفظ " + state["path"])

    tidy_btn = gui.Btn(bar, "نسّق", tidy, "accent", 12, padx=22)
    tidy_btn.pack(side="right")
    for label, command in (("حفظ", save), ("فتح ملف", open_file)):
        b = gui.Btn(bar, label, command)
        b.pack(side="right", padx=(8, 0))
        shell.register(b)
    name.pack(side="left")
    frame.pack(fill="both", expand=True, padx=24, pady=(0, 18))
    shell.register(name, tidy_btn)
    if path and Path(path).is_file():
        load(path)
    if "--selftest" in argv or os.environ.get("APL_DEMO"):
        if not path:
            text.insert("1.0", "لو 1 == 1:\n        اطبع 1   \n\n\n\nاطبع 2")
        root.after(300, tidy)
    shell.say("جاهز")
    return shell.run("--selftest" in argv)

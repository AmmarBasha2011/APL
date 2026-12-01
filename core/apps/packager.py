"""APL Packager: turn a program into a standalone executable with one click.

Run it with `apl packager` (or `عمار حزّم-نافذة`). Pick a .apl file (or a
project folder with a main program), choose a name, press بناء. The result is a
single file that runs on a machine with no APL and no Python. It needs
PyInstaller; if it is missing the window says so and shows the command.

It builds for the system it runs on: an .exe on Windows, a plain executable on
Linux and macOS. A Windows .exe has to be built on Windows.
"""
import os
import re
import sys
from pathlib import Path

from core.apps import common, studio

DONE = re.compile(r"^تم:\s*(.+?)\s*\(")
MAIN_NAMES = ("main.apl", "رئيسي.apl", "برنامج.apl")


def find_program(target):
    """The .apl file to build for a file or a project folder, or None."""
    path = Path(target)
    if path.is_file():
        return path
    if path.is_dir():
        for name in MAIN_NAMES:
            if (path / name).is_file():
                return path / name
        found = sorted(path.glob("*.apl"))
        if len(found) == 1:
            return found[0]
    return None


def output_path(text):
    """The executable path in the build output, or None."""
    for line in studio.clean(text).splitlines():
        found = DONE.match(line.strip())
        if found:
            return found.group(1)
    return None


def build(program, name=None, timeout=900):
    """Run the build. Returns (ok, output text, executable path or None)."""
    args = ["بناء", str(program)]
    if name:
        args += ["--اسم", name]
    code, output = common.run_apl(args, timeout=timeout, cwd=str(Path(program).parent))
    text = studio.clean(output)
    path = output_path(text)
    return code == 0 and bool(path), text, path


def run(argv):
    from core.apps import gui
    if "--web" in argv or not gui.available():
        print("APL Packager محتاج نافذة. في الطرفية: عمار بناء برنامج.apl")
        return 1
    return run_gui(argv)


def run_gui(argv):
    from core.apps import gui
    root = gui.open_root("APL Packager", size=(1000, 720))
    if root is None:
        print("APL Packager محتاج شاشة.")
        return 1
    import tkinter as tk
    from tkinter import filedialog
    P = gui.PAL
    shell = gui.Shell(root, "حزّام APL", "حوّل برنامجك لملف تنفيذي يشتغل من غير APL ومن غير بايثون", "APL")
    state = {"program": None, "result": None, "busy": False}
    paths = [a for a in argv if not a.startswith("--")]

    card = gui.card(shell.body)
    card.pack(fill="x", padx=24, pady=(20, 10))
    file_label = gui.Label(card, "لسه ماختارتش برنامج", 12, "bold", bg=P["card"], anchor="e")
    file_label.pack(fill="x", padx=18, pady=(16, 4))
    row = tk.Frame(card, bg=P["card"])
    row.pack(fill="x", padx=18, pady=(4, 16))
    name_label = gui.Label(row, "اسم الملف", 11, color=P["muted"], bg=P["card"])
    name_label.pack(side="right")
    name_entry = tk.Entry(row, bg=P["code"], fg=P["ink"], insertbackground=P["accent"], bd=0, highlightthickness=1,
                          highlightbackground=P["line"], highlightcolor=P["accent"], width=26,
                          font=gui.font(12, kind="mono"), justify="right")
    name_entry.pack(side="right", padx=10)
    log = gui.Output(shell.body, height=14)

    def choose(target=None):
        target = target or filedialog.askopenfilename(filetypes=[("APL", "*.apl"), ("كل الملفات", "*.*")])
        program = find_program(target) if target else None
        if not program:
            if target:
                shell.say("مش لاقي برنامج .apl هناك")
            return
        state["program"] = program
        file_label.set(str(program))
        name_entry.delete(0, "end")
        name_entry.insert(0, program.stem)
        build_btn.set_enabled(True)
        shell.say("اتختار " + program.name)

    def start():
        if state["busy"] or not state["program"]:
            return
        state["busy"] = True
        build_btn.set_enabled(False)
        build_btn.set_text("بيبني...")
        open_btn.set_enabled(False)
        log.set("بيبني... (بياخد دقيقة أو اتنين)", "dim")
        program, name = state["program"], name_entry.get().strip() or None

        def work():
            return build(program, name)

        def done(result, error):
            state["busy"] = False
            build_btn.set_enabled(True)
            build_btn.set_text("بناء")
            if error:
                log.set("خطأ: %s" % error, "err")
                return
            ok, text, path = result
            if ok:
                state["result"] = path
                log.set(text.strip() + "\n\n✓ الملف جاهز", "ok")
                open_btn.set_enabled(True)
                shell.say("تم: " + path)
            else:
                log.set(text.strip() or "البناء فشل", "err")
                if "PyInstaller" in text:
                    log.append("\nعشان تسطّبه:  python -m pip install pyinstaller", "dim")
                shell.say("البناء فشل")
        shell.background(work, done)

    def show_folder():
        path = state["result"]
        if not path:
            return
        folder = str(Path(path).parent)
        try:
            if sys.platform.startswith("win"):
                os.startfile(folder)  # noqa: S606 - the folder the build just wrote to
            else:
                gui.open_url("file://" + folder)
        except OSError:
            shell.say(folder)

    build_btn = gui.Btn(row, "بناء", start, "accent", 12, padx=22)
    build_btn.pack(side="left")
    build_btn.set_enabled(False)
    pick_btn = gui.Btn(row, "اختار برنامج", choose)
    pick_btn.pack(side="left", padx=8)
    open_btn = gui.Btn(row, "افتح المجلد", show_folder)
    open_btn.pack(side="left")
    open_btn.set_enabled(False)
    shell.register(file_label, name_label, build_btn, pick_btn, open_btn)
    log.pack(fill="both", expand=True, padx=24, pady=(0, 18))
    log.set("الحزّام بيحوّل برنامجك لملف واحد يشتغل على أي جهاز من غير APL ومن غير بايثون.\n\n1. اضغط «اختار برنامج» وحدد ملف .apl (أو مجلد مشروع فيه main.apl).\n2. اكتب اسم الملف اللي عايزه.\n3. اضغط «بناء». الملف بيظهر جنب البرنامج، واضغط «افتح المجلد» تلاقيه.\n\nالملف بيتبني على النظام اللي شغال عليه: ويندوز يطلع .exe.\nبيحمل ملف البرنامج ده بس، مش الملفات التانية اللي بيستدعيها.", "dim")
    if paths:
        choose(paths[0])
    shell.say("جاهز")
    return shell.run("--selftest" in argv)

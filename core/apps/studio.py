"""APL Studio: a small code editor with colours, one-click run and Arabic errors beside it.

Run it with `apl studio` (or `عمار استوديو`), optionally with a file:
`apl studio برنامج.apl`. F5 or Ctrl+Enter runs the code, Ctrl+S saves, Ctrl+O
opens. A run that fails shows the Arabic error under the code and marks the
line it points at.

The editor text is the real text, not a shaped copy, so what you type is what
is saved. On Windows and macOS Tk draws Arabic itself. On Linux Tk does not
join Arabic letters in an editable box, so the editor shows them unjoined there
(the output box and everything else is shaped).
"""
import os
import re
import tempfile
import time
from pathlib import Path

from core.apps import common

ERROR_AT = re.compile(r"APL-\w+Error:\s*(.+?):(\d+):(\d+)")
WORDS = None


def error_line(output):
    """The APL line an error points at, or None."""
    found = ERROR_AT.search(output or "")
    return int(found.group(2)) if found else None


def clean(output):
    """Output without the invisible direction marks the console path adds."""
    return re.sub("[\u202a-\u202e\u2066-\u2069]", "", output or "")


def run_source(source, path=None, timeout=30):
    """Run APL code. Returns (exit code or None, output, seconds).

    A saved file runs in its own folder, so its imports work; code that was
    never saved runs from a temporary folder.
    """
    started = time.time()
    if path:
        Path(path).write_text(source, encoding="utf-8")
        code, output = common.run_apl(["شغل", str(path)], timeout=timeout, cwd=str(Path(path).parent))
    else:
        with tempfile.TemporaryDirectory() as folder:
            program = Path(folder) / "program.apl"
            program.write_text(source, encoding="utf-8")
            code, output = common.run_apl(["شغل", str(program)], timeout=timeout, cwd=folder)
    return code, clean(output), time.time() - started


def highlight_spans(line):
    """(start, end, tag) for the colours in one line of code."""
    from core.apps import gui
    spans = []
    for m in re.finditer(r"#.*$|\"[^\"\n]*\"|'[^'\n]*'|\d+(?:\.\d+)?|[\w\u0600-\u06ff]+", line):
        word = m.group(0)
        if word.startswith("#"):
            tag = "com"
        elif word[0] in "\"'":
            tag = "str"
        elif word[0].isdigit():
            tag = "num"
        elif word in gui.APL_WORDS:
            tag = "kw"
        else:
            continue
        spans.append((m.start(), m.end(), tag))
    return spans


#: U+200F RIGHT-TO-LEFT MARK. It is shown in front of a line that holds Arabic so the
#: operating system lays the line out right to left. It is only a display aid: it
#: never leaves the editor (see strip_marks and EditorText.get). APL_EDITOR_RTL=0
#: turns it off.
RLM = "\u200f"
LRM = "\u200e"


def editor_mark():
    """The mark in use: RLM (default), LRM with APL_EDITOR_RTL=ltr."""
    return LRM if os.environ.get("APL_EDITOR_RTL") == "ltr" else RLM


def rtl_enabled():
    return os.environ.get("APL_EDITOR_RTL", "1") != "0"


def strip_marks(text):
    """The text without the display marks. Run, save and copy all go through this."""
    return text.replace(RLM, "").replace(LRM, "")


def mark_lines(source):
    """The source with the mark in front of each line that has Arabic (display text)."""
    from core.apps.gui import has_arabic
    lines = []
    for line in strip_marks(source).split("\n"):
        lines.append(editor_mark() + line if has_arabic(line) else line)
    return "\n".join(lines)


def _editor_text_class():
    import tkinter as tk

    class EditorText(tk.Text):
        """tk.Text whose get() never returns the display marks."""

        def get(self, *args):
            return strip_marks(super().get(*args))

    return EditorText


def make_editor(parent, height=16):
    """An editable code box with APL colours. Returns (frame, text widget)."""
    import tkinter as tk
    from core.apps import gui
    P = gui.PAL
    frame = tk.Frame(parent, bg=P["code"], highlightthickness=1, highlightbackground=P["line"])
    text = _editor_text_class()(frame, bg=P["code"], fg="#cde9dc", bd=0, highlightthickness=0, wrap="none", undo=True,
                   font=gui.font(13, kind="mono"), height=height, padx=16, pady=12,
                   insertbackground=P["accent"], selectbackground=P["accent_dark"], spacing1=2, spacing3=2)
    bar = gui.ThinScroll(frame, text.yview)
    text.configure(yscrollcommand=bar.set)
    bar.pack(side="left", fill="y")
    text.pack(side="right", fill="both", expand=True)
    gui.bind_wheel(text, text)
    text.tag_configure("kw", foreground=P["accent"])
    text.tag_configure("str", foreground=P["warn"])
    text.tag_configure("num", foreground=P["blue"])
    text.tag_configure("com", foreground=P["muted"])
    text.tag_configure("bad", background="#4a1f24")
    text.tag_configure("rtl", justify="right")
    text.tag_raise("sel")
    pending = {"id": None}
    undoing = {"now": False}

    def direction():
        """Put the mark in front of every line with Arabic, and right-align it."""
        if not rtl_enabled() or undoing["now"]:
            return
        from core.apps.gui import has_arabic
        text.tag_remove("rtl", "1.0", "end")
        modified = text.edit_modified()
        for number in range(1, int(text.index("end-1c").split(".")[0]) + 1):
            raw = tk.Text.get(text, "%d.0" % number, "%d.0 lineend" % number)
            body = raw.lstrip(RLM + LRM)
            if has_arabic(body):
                if raw[:1] != editor_mark():
                    if raw[:1] in (RLM, LRM):
                        text.delete("%d.0" % number, "%d.1" % number)
                    text.insert("%d.0" % number, editor_mark())
                text.tag_add("rtl", "%d.0" % number, "%d.0 lineend+1c" % number)
            elif raw[:1] in (RLM, LRM):
                text.delete("%d.0" % number, "%d.1" % number)
        text.edit_modified(modified)

    def copy_clean(event=None):
        try:
            chosen = tk.Text.get(text, "sel.first", "sel.last")
        except tk.TclError:
            return "break"
        text.clipboard_clear()
        text.clipboard_append(strip_marks(chosen))
        return "break"

    text.bind("<<Copy>>", copy_clean)

    def paint():
        pending["id"] = None
        direction()
        for tag in ("kw", "str", "num", "com"):
            text.tag_remove(tag, "1.0", "end")
        # Raw text, mark included, so the positions match what is on screen.
        for number, line in enumerate(tk.Text.get(text, "1.0", "end-1c").split("\n"), 1):
            for start, end, tag in highlight_spans(line):
                text.tag_add(tag, "%d.%d" % (number, start), "%d.%d" % (number, end))

    def later(_event=None):
        if pending["id"] is None:
            pending["id"] = text.after(120, paint)

    def key_up(event):
        # Undo/redo must not be fought by the mark: skip one repaint of the marks.
        undoing["now"] = bool(event.state & 0x4 and event.keysym.lower() in ("z", "y"))
        later()

    text.bind("<KeyRelease>", key_up)
    text.paint = paint

    def indent(event):
        line = text.get("insert linestart", "insert")
        pad = re.match(r"\s*", line).group(0)
        if line.rstrip().endswith(":"):
            pad += "  "
        text.insert("insert", "\n" + pad)
        text.see("insert")
        return "break"

    text.bind("<Return>", indent)
    text.bind("<Tab>", lambda e: (text.insert("insert", "  "), "break")[1])
    return frame, text


def run(argv):
    from core.apps import gui
    if "--web" in argv or not gui.available():
        print("APL Studio محتاج نافذة (tkinter). استخدم: عمار شغل برنامج.apl")
        return 1
    return run_gui(argv)


def run_gui(argv):
    from core.apps import gui
    root = gui.open_root("APL Studio")
    if root is None:
        print("APL Studio محتاج شاشة.")
        return 1
    import tkinter as tk
    from tkinter import filedialog
    P = gui.PAL
    shell = gui.Shell(root, "استوديو APL", "اكتب كود عمار وشغّله بضغطة والأخطاء بالعربي جنبه", "APL")
    state = {"path": None, "dirty": False, "busy": False}
    paths = [a for a in argv if not a.startswith("--")]

    bar = tk.Frame(shell.body, bg=P["bg"])
    bar.pack(fill="x", padx=24, pady=(16, 8))
    name = gui.Label(bar, "ملف جديد", 12, "bold", anchor="e")
    frame, text = make_editor(shell.body, height=16)
    out_label = gui.Label(shell.body, "الناتج", 11, "bold", color=P["muted"], anchor="e")
    out = gui.Output(shell.body, height=9)

    def title():
        shown = (Path(state["path"]).name if state["path"] else "ملف جديد") + (" *" if state["dirty"] else "")
        name.set(shown)

    def changed(_event=None):
        if not state["dirty"]:
            state["dirty"] = True
            title()

    text.bind("<<Modified>>", lambda e: (changed(), text.edit_modified(False)))

    def load(path):
        try:
            body = Path(path).read_text(encoding="utf-8")
        except OSError as error:
            shell.say("مش قادر أفتح الملف: %s" % error)
            return
        text.delete("1.0", "end")
        text.insert("1.0", body)
        text.edit_reset()
        text.paint()
        state["path"], state["dirty"] = str(path), False
        text.edit_modified(False)
        title()
        shell.say("اتفتح " + str(path))

    def open_file():
        path = filedialog.askopenfilename(filetypes=[("APL", "*.apl"), ("كل الملفات", "*.*")])
        if path:
            load(path)

    def save_as():
        path = filedialog.asksaveasfilename(defaultextension=".apl", filetypes=[("APL", "*.apl")])
        if not path:
            return False
        state["path"] = path
        return save()

    def save():
        if not state["path"]:
            return save_as()
        Path(state["path"]).write_text(text.get("1.0", "end-1c"), encoding="utf-8")
        state["dirty"] = False
        title()
        shell.say("اتحفظ " + state["path"])
        return True

    def new():
        text.delete("1.0", "end")
        state["path"], state["dirty"] = None, False
        out.set("")
        title()

    def run_code():
        if state["busy"]:
            return
        source = text.get("1.0", "end-1c")
        if not source.strip():
            shell.say("اكتب كود الأول")
            return
        state["busy"] = True
        run_btn.set_enabled(False)
        run_btn.set_text("بيشتغل...")
        text.tag_remove("bad", "1.0", "end")
        out.set("بيشتغل...", "dim")
        path = state["path"]

        def work():
            return run_source(source, path)

        def done(result, error):
            state["busy"] = False
            run_btn.set_enabled(True)
            run_btn.set_text("شغّل  (F5)")
            if error:
                out.set("خطأ: %s" % error, "err")
                return
            code, output, took = result
            if code is None:
                out.set(output + "\n[اتوقف بعد 30 ثانية]", "err")
            elif code == 0:
                out.set((output.strip() or "(خلص من غير ناتج)") + "\n\n✓ خلص في %.2f ثانية" % took, "ok")
                shell.say("خلص التشغيل في %.2f ثانية" % took)
            else:
                out.set(output, "err")
                line = error_line(output)
                if line:
                    text.tag_add("bad", "%d.0" % line, "%d.0 lineend" % line)
                    text.see("%d.0" % line)
                shell.say("فيه خطأ" + (" في السطر %d" % line if line else ""))
        shell.background(work, done)

    # Right to left: the first button added is the rightmost.
    run_btn = gui.Btn(bar, "شغّل  (F5)", run_code, "accent", 12, padx=22)
    run_btn.pack(side="right")
    for label, command in (("فتح", open_file), ("حفظ", save), ("حفظ باسم", save_as), ("جديد", new)):
        b = gui.Btn(bar, label, command)
        b.pack(side="right", padx=(8, 0))
        shell.register(b)
    name.pack(side="left")
    frame.pack(fill="both", expand=True, padx=24)
    out_label.pack(fill="x", padx=26, pady=(12, 4))
    out.pack(fill="x", padx=24, pady=(0, 18))
    shell.register(name, run_btn, out_label)
    root.bind("<F5>", lambda e: run_code())
    root.bind("<Control-Return>", lambda e: (run_code(), "break")[1])
    root.bind("<Control-s>", lambda e: save())
    root.bind("<Control-o>", lambda e: open_file())
    text.insert("1.0", "# اكتب كودك هنا واضغط F5\nاطبع \"أهلاً بالعالم\"\n")
    text.paint()
    text.edit_modified(False)
    state["dirty"] = False
    title()
    root.after(250, lambda: (state.update(dirty=False), text.edit_modified(False), title()))
    if paths and Path(paths[0]).is_file():
        load(paths[0])
    if "--selftest" in argv or os.environ.get("APL_DEMO"):
        root.after(300, run_code)
    shell.say("جاهز. F5 للتشغيل، Ctrl+S للحفظ")
    return shell.run("--selftest" in argv)

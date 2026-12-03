"""APL Debugger: step through a program line by line in a window, with its variables.

Run it with `apl debugger برنامج.apl` (or `عمار مصحح-نافذة`). It drives the
same stepper as `عمار مصحح`: the program runs in its own process, stops before
each APL line, and this window shows the line it is on, what it printed, and
the variables. Buttons: خطوة (F10), كمّل (F5), متغيرات, إيقاف. Breakpoints are
APL line numbers typed in the box (for example 4,9).
"""
import queue
import re
import subprocess
import threading
from pathlib import Path

from core.apps import common

# The stepper prompt, whatever commands it lists: the window must keep
# working when the terminal gains a command.
PROMPT = "(خطوة/كمّل/متغيرات/خروج) "
PROMPT_RE = re.compile(r"\(خطوة/[^)]*\) ")
LINE = re.compile(r"^\s*(\d+): ?(.*)$")
MARKS = re.compile("[\u202a-\u202e\u2066-\u2069]")


def parse_chunk(chunk):
    """Split what the stepper printed before a prompt.

    Returns (line number or None, the rest). The stepper prints `  N: text`
    for the line it stopped on; anything else is program output or variables.
    """
    text = PROMPT_RE.sub("", MARKS.sub("", chunk))
    line, rest = None, []
    for row in text.split("\n"):
        found = LINE.match(row)
        if found and line is None and not rest:
            line = int(found.group(1))
        elif found and line is None:
            line = int(found.group(1))
        else:
            rest.append(row)
    return line, "\n".join(rest).strip("\n")


class Session:
    """One debugging run: a child process and a thread that reads its output."""

    def __init__(self, path, breakpoints=()):
        args = common.apl_command() + ["مصحح", str(path)]
        if breakpoints:
            args += ["--توقف", ",".join(str(b) for b in breakpoints)]
        self.proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, cwd=str(Path(path).parent),
                                     env=common.child_env())
        self.events = queue.Queue()
        self.alive = True
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        buffer = ""
        decoder = __import__("codecs").getincrementaldecoder("utf-8")("replace")
        while True:
            data = self.proc.stdout.read1(4096) if hasattr(self.proc.stdout, "read1") else self.proc.stdout.read(1)
            if not data:
                break
            buffer += decoder.decode(data)
            while True:
                found = PROMPT_RE.search(buffer)
                if not found:
                    break
                self.events.put(("stop", buffer[:found.start()]))
                buffer = buffer[found.end():]
        buffer += decoder.decode(b"", True)
        self.alive = False
        self.events.put(("end", buffer))

    def send(self, word):
        if self.proc.poll() is None:
            try:
                self.proc.stdin.write((word + "\n").encode("utf-8"))
                self.proc.stdin.flush()
            except OSError:
                # مقصود: الخطأ هنا مش مؤثر، فبنكمّل من غير ما نوقف البرنامج.
                pass

    def stop(self):
        if self.proc.poll() is None:
            self.proc.kill()
        self.alive = False


def run(argv):
    from core.apps import gui
    paths = [a for a in argv if not a.startswith("--")]
    if "--web" in argv or not gui.available():
        print("APL Debugger محتاج نافذة. في الطرفية: عمار مصحح برنامج.apl")
        return 1
    return run_gui(argv, paths[0] if paths else None)


def run_gui(argv, path):
    from core.apps import gui
    root = gui.open_root("APL Debugger")
    if root is None:
        print("APL Debugger محتاج شاشة.")
        return 1
    import tkinter as tk
    from tkinter import filedialog
    P = gui.PAL
    shell = gui.Shell(root, "مصحّح APL", "نفّذ البرنامج سطر سطر وشوف المتغيرات وانت ماشي", "APL")
    state = {"path": path, "session": None, "lines": [], "current": None, "vars_wait": False}

    bar = tk.Frame(shell.body, bg=P["bg"])
    bar.pack(fill="x", padx=24, pady=(16, 8))
    name = gui.Label(bar, "اختار ملف .apl", 12, "bold", anchor="e")

    mid = tk.Frame(shell.body, bg=P["bg"])
    right = tk.Frame(mid, bg=P["bg"], width=360)
    left = tk.Frame(mid, bg=P["bg"])
    source = tk.Text(left, bg=P["code"], fg="#cde9dc", bd=0, highlightthickness=1,
                     highlightbackground=P["line"], wrap="none", font=gui.font(13, kind="mono"),
                     padx=12, pady=10, spacing1=2, spacing3=2, cursor="arrow", height=18)
    source.tag_configure("now", background=P["accent_dark"], foreground="#ffffff")
    source.tag_configure("stop", foreground=P["bad"])
    source.tag_configure("num", foreground=P["muted"])
    variables = gui.Output(right, height=12)
    out_label = gui.Label(shell.body, "ناتج البرنامج", 11, "bold", color=P["muted"], anchor="e")
    out = gui.Output(shell.body, height=6)
    var_label = gui.Label(right, "المتغيرات", 11, "bold", color=P["muted"], anchor="e")
    bp_row = tk.Frame(shell.body, bg=P["bg"])
    bp_label = gui.Label(bp_row, "نقاط توقف (أرقام أسطر)", 10, color=P["muted"])
    bp = tk.Entry(bp_row, bg=P["code"], fg=P["ink"], insertbackground=P["accent"], bd=0, highlightthickness=1,
                  highlightbackground=P["line"], highlightcolor=P["accent"], width=18, font=gui.font(12, kind="mono"))

    def breakpoints():
        return [int(x) for x in re.findall(r"\d+", bp.get())]

    def show_source():
        source.configure(state="normal")
        source.delete("1.0", "end")
        stops = set(breakpoints())
        for i, line in enumerate(state["lines"], 1):
            source.insert("end", "%3d  %s\n" % (i, gui.ar_code(line)), ("stop",) if i in stops else ())
        source.configure(state="disabled")

    def mark(line):
        source.tag_remove("now", "1.0", "end")
        if line:
            source.tag_add("now", "%d.0" % line, "%d.0 lineend" % line)
            source.see("%d.0" % line)

    def set_buttons(on):
        for b in (step_btn, cont_btn, vars_btn, stop_btn):
            b.set_enabled(on)

    def handle(kind, chunk):
        if kind == "end":
            if chunk.strip():
                out.append(MARKS.sub("", chunk).strip("\n"))
            state["current"] = None
            mark(None)
            set_buttons(False)
            start_btn.set_enabled(True)
            shell.say("البرنامج خلص")
            return
        line, rest = parse_chunk(chunk)
        if state["vars_wait"]:
            state["vars_wait"] = False
            variables.set(rest or "(مفيش متغيرات)")
            if line is None:
                return
        elif rest:
            out.append(rest)
        if line:
            state["current"] = line
            mark(line)
            shell.say("واقف قبل السطر %d" % line)
            session = state["session"]
            if session:
                state["vars_wait"] = True
                session.send("م")

    def pump():
        session = state["session"]
        try:
            while session is not None:
                kind, chunk = session.events.get_nowait()
                handle(kind, chunk)
        except queue.Empty:
            # مقصود: الخطأ هنا مش مؤثر، فبنكمّل من غير ما نوقف البرنامج.
            pass
        root.after(60, pump)

    def start():
        if not state["path"]:
            open_file()
            if not state["path"]:
                return
        if state["session"]:
            state["session"].stop()
        text = Path(state["path"]).read_text(encoding="utf-8")
        state["lines"] = text.split("\n")
        show_source()
        out.set("")
        variables.set("")
        state["vars_wait"] = False
        name.set(Path(state["path"]).name)
        state["session"] = Session(state["path"], breakpoints())
        set_buttons(True)
        start_btn.set_enabled(False)
        shell.say("بدأ. ")

    def step():
        if state["session"]:
            state["session"].send("")

    def go():
        if state["session"]:
            state["session"].send("ك")

    def vars_now():
        if state["session"]:
            state["vars_wait"] = True
            state["session"].send("م")

    def stop():
        if state["session"]:
            state["session"].stop()
            state["session"] = None
        set_buttons(False)
        start_btn.set_enabled(True)
        mark(None)
        shell.say("اتوقف")

    def open_file():
        chosen = filedialog.askopenfilename(filetypes=[("APL", "*.apl"), ("كل الملفات", "*.*")])
        if chosen:
            state["path"] = chosen
            name.set(Path(chosen).name)
            state["lines"] = Path(chosen).read_text(encoding="utf-8").split("\n")
            show_source()

    start_btn = gui.Btn(bar, "ابدأ", start, "accent", 12, padx=22)
    start_btn.pack(side="right")
    step_btn = gui.Btn(bar, "خطوة  (F10)", step)
    cont_btn = gui.Btn(bar, "كمّل  (F5)", go)
    vars_btn = gui.Btn(bar, "متغيرات", vars_now)
    stop_btn = gui.Btn(bar, "إيقاف", stop)
    open_btn = gui.Btn(bar, "فتح ملف", open_file)
    for b in (step_btn, cont_btn, vars_btn, stop_btn, open_btn):
        b.pack(side="right", padx=(8, 0))
    name.pack(side="left")
    set_buttons(False)
    shell.register(name, start_btn, step_btn, cont_btn, vars_btn, stop_btn, open_btn, out_label, var_label, bp_label)
    bp_row.pack(fill="x", padx=24)
    bp.pack(side="right", padx=8)
    bp_label.pack(side="right")
    mid.pack(fill="both", expand=True, padx=24, pady=(6, 0))
    right.pack(side="right", fill="y", padx=(12, 0))
    right.pack_propagate(False)
    var_label.pack(fill="x")
    variables.pack(fill="both", expand=True, pady=(4, 0))
    left.pack(side="left", fill="both", expand=True)
    source.pack(fill="both", expand=True)
    out_label.pack(fill="x", padx=26, pady=(10, 4))
    out.pack(fill="x", padx=24, pady=(0, 16))
    root.bind("<F10>", lambda e: step())
    root.bind("<F5>", lambda e: go())
    if state["path"] and Path(state["path"]).is_file():
        state["lines"] = Path(state["path"]).read_text(encoding="utf-8").split("\n")
        name.set(Path(state["path"]).name)
        show_source()
    pump()
    if "--selftest" in argv or __import__("os").environ.get("APL_DEMO"):
        if not state["path"]:
            import tempfile
            demo = Path(tempfile.mkdtemp()) / "demo.apl"
            demo.write_text("المتغير س = 1\nالمتغير ص = س + 2\nاطبع ص\nاطبع \"خلصنا\"\n", encoding="utf-8")
            state["path"] = str(demo)
        root.after(300, start)
        root.after(1500, step)
        root.after(2500, step)
    shell.say("جاهز. اضغط ابدأ")
    return shell.run("--selftest" in argv)

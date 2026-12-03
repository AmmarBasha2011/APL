"""APL Profiler: shows which line of your program is slow.

Run it with `apl profiler برنامج.apl` (or `عمار مقياس-سطور`). It runs the
program once, times every APL line, and lists the lines by the time they took,
with how many times each ran. The program runs inside this window's process
with its output captured; programs that wait for input are not supported.
Timing adds overhead, so use the order and the shares, not the exact seconds.
"""
import contextlib
import io
import sys
import time
from pathlib import Path


def profile(path, limit=None):
    """Run a program and time its lines. Returns a dict:
    ok, error, output, total, rows [(line number, text, seconds, hits)].
    """
    from core.runner.cache import runtime_code
    from core.runner.debugger import line_map
    from core.runner.execution import Compilation
    from core.runner.runtime import _RUNTIME
    source = Path(path).read_text(encoding="utf-8")
    try:
        compilation = Compilation(source, str(path))
    except Exception as error:  # reported to the caller
        return {"ok": False, "error": str(error), "output": "", "total": 0.0, "rows": []}
    namespace = {"__name__": "__main__"}
    exec(runtime_code(_RUNTIME), namespace)
    mapping = line_map(compilation.python)
    texts = source.split("\n")
    seconds, hits = {}, {}
    state = {"line": None, "t": 0.0}
    filename = compilation.filename

    def tracer(frame, event, arg):
        if frame.f_code.co_filename != filename:
            return None
        now = time.perf_counter()
        if state["line"] is not None:
            seconds[state["line"]] = seconds.get(state["line"], 0.0) + (now - state["t"])
        if event == "line":
            line = mapping.get(frame.f_lineno, mapping.get(frame.f_lineno - 1, 1))
            state["line"] = line
            hits[line] = hits.get(line, 0) + 1
        elif event == "return":
            state["line"] = None
        state["t"] = time.perf_counter()
        return tracer

    buffer = io.StringIO()
    error = None
    started = time.perf_counter()
    previous = sys.gettrace()
    sys.settrace(tracer)
    try:
        with contextlib.redirect_stdout(buffer):
            exec(compilation.code, namespace)
    except SystemExit:
        # مقصود: الخطأ هنا مش مؤثر، فبنكمّل من غير ما نوقف البرنامج.
        pass
    except Exception as exc:  # the program's own error
        error = "%s: %s" % (type(exc).__name__, exc)
    finally:
        sys.settrace(previous)
    total = time.perf_counter() - started
    rows = sorted(((n, texts[n - 1].strip() if 0 < n <= len(texts) else "", seconds.get(n, 0.0), hits.get(n, 0))
                   for n in hits), key=lambda r: -r[2])
    if limit:
        rows = rows[:limit]
    return {"ok": error is None, "error": error, "output": buffer.getvalue(), "total": total, "rows": rows}


def run(argv):
    from core.apps import gui
    paths = [a for a in argv if not a.startswith("--")]
    if "--web" in argv or not gui.available():
        print("APL Profiler محتاج نافذة.")
        return 1
    return run_gui(argv, paths[0] if paths else None)


def run_gui(argv, path):
    from core.apps import gui
    root = gui.open_root("APL Profiler")
    if root is None:
        print("APL Profiler محتاج شاشة.")
        return 1
    import tkinter as tk
    from tkinter import filedialog
    P = gui.PAL
    shell = gui.Shell(root, "مقياس سطور APL", "اعرف أنهي سطر بياخد وقت في برنامجك", "APL")
    state = {"path": path, "rows": [], "total": 0.0}

    bar = tk.Frame(shell.body, bg=P["bg"])
    bar.pack(fill="x", padx=24, pady=(16, 8))
    name = gui.Label(bar, "اختار ملف .apl", 12, "bold", anchor="e")
    summary = gui.Label(shell.body, "", 11, color=P["muted"], anchor="e")

    def draw_row(c, row, y, w, h, selected):
        number, text, took, hits = row
        share = took / state["total"] if state["total"] else 0
        c.create_rectangle(10, y + 4, w - 10, y + h - 4, fill=P["card"], outline=P["line"])
        c.create_rectangle(w - 10 - max(2, (w - 20) * share), y + h - 9, w - 10, y + h - 5, fill=P["accent"], outline="")
        c.create_text(w - 22, y + h / 2 - 6, text=str(number), fill=P["accent"], anchor="e", font=gui.font(12, "bold", "mono"))
        c.create_text(w - 70, y + h / 2 - 6, text=gui.ar_code(gui.clip(text, gui.font(12), w - 360)), fill=P["ink"],
                      anchor="e", font=gui.font(12))
        # Three short pieces, each one script only, so the OS cannot mix their order.
        for x, piece in ((24, "%.1f ms" % (took * 1000)), (118, gui.ar("%d مرة" % hits)), (190, "%d%%" % (share * 100))):
            c.create_text(x, y + h / 2 - 6, text=piece, fill=P["muted"], anchor="w", font=gui.font(10, kind="mono"))

    vlist = gui.VirtualList(shell.body, lambda r: None, draw_row)
    out = gui.Output(shell.body, height=5)

    def open_file():
        chosen = filedialog.askopenfilename(filetypes=[("APL", "*.apl"), ("كل الملفات", "*.*")])
        if chosen:
            state["path"] = chosen
            start()

    def start():
        if not state["path"]:
            open_file()
            return
        name.set(Path(state["path"]).name)
        run_btn.set_enabled(False)
        summary.set("بيشتغل ويقيس...")
        shell.background(lambda: profile(state["path"]), finished)

    def finished(result, error):
        run_btn.set_enabled(True)
        if error:
            summary.set("خطأ: %s" % error)
            return
        state["rows"], state["total"] = result["rows"], result["total"]
        vlist.set_items(result["rows"])
        text = result["output"].strip()
        if result["error"]:
            text = (text + "\n" if text else "") + "خطأ: " + result["error"]
        out.set(text or "(مفيش ناتج)", "err" if result["error"] else None)
        summary.set("الوقت الكلي %.1f ms، %d سطر اتقاس" % (result["total"] * 1000, len(result["rows"])))
        shell.say("خلص القياس")

    run_btn = gui.Btn(bar, "قيّس", start, "accent", 12, padx=22)
    run_btn.pack(side="right")
    open_btn = gui.Btn(bar, "فتح ملف", open_file)
    open_btn.pack(side="right", padx=8)
    name.pack(side="left")
    summary.pack(fill="x", padx=26)
    vlist.pack(fill="both", expand=True, padx=14, pady=6)
    out.pack(fill="x", padx=24, pady=(0, 16))
    shell.register(name, summary, run_btn, open_btn)
    if "--selftest" in argv or __import__("os").environ.get("APL_DEMO"):
        import tempfile
        if not state["path"]:
            demo = Path(tempfile.mkdtemp()) / "demo.apl"
            demo.write_text("المتغير مجموع = 0\nلكل ن في range(200000):\n    مجموع += ن * 2\nاطبع مجموع\n", encoding="utf-8")
            state["path"] = str(demo)
        root.after(300, start)
    elif state["path"]:
        root.after(200, start)
    shell.say("جاهز")
    return shell.run("--selftest" in argv)

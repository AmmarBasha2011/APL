"""APL Playground: type a line, see the result right away, share it as a link.

Run it with `apl playground` (or `عمار ملعب`). Each line (or block) you enter
joins the session, and only its new output is shown. A line that fails is not
added, so the session stays good. "مشاركة" copies a link that opens the same
code in the web playground (https://ammarbasha2011.github.io/APL/playground/),
where it runs in the browser with nothing installed.
"""
import base64

from core.apps import common, studio

WEB = "https://ammarbasha2011.github.io/APL/playground/"


def share_link(source):
    """The web playground link that opens (and runs) this code, or None if too long."""
    raw = base64.urlsafe_b64encode(source.encode("utf-8")).decode().rstrip("=")
    if len(raw) > 20000:
        return None
    return WEB + "#code=" + raw + "&run=1"


class Session:
    """The code entered so far and what it printed."""

    def __init__(self):
        self.lines = []
        self.printed = ""

    def source(self, extra=""):
        return "\n".join(self.lines + ([extra] if extra else [])) + "\n"

    def enter(self, chunk, runner=None):
        """Run the session plus `chunk`. Returns (ok, new output, error output).

        On success the chunk joins the session. `runner(source)` is
        studio.run_source by default (code, output, seconds).
        """
        runner = runner or (lambda source: studio.run_source(source, None, 20))
        chunk = chunk.rstrip("\n")
        if not chunk.strip():
            return True, "", ""
        code, output, _ = runner(self.source(chunk))
        if code != 0:
            return False, "", output
        if output.startswith(self.printed):
            new = output[len(self.printed):]
        else:
            new = output
        self.lines.append(chunk)
        self.printed = output
        return True, new, ""

    def reset(self):
        self.lines = []
        self.printed = ""


def run(argv):
    from core.apps import gui
    if "--web" in argv or not gui.available():
        print("APL Playground محتاج نافذة. للتجربة في المتصفح: " + WEB)
        return 1
    return run_gui(argv)


def run_gui(argv):
    from core.apps import gui
    root = gui.open_root("APL Playground", size=(1000, 760))
    if root is None:
        print("APL Playground محتاج شاشة.")
        return 1
    import tkinter as tk
    P = gui.PAL
    shell = gui.Shell(root, "ملعب APL", "اكتب سطر وشوف النتيجة فورًا، وشاركه كرابط", "APL")
    session = Session()

    log = gui.Output(shell.body, height=18)
    bar = tk.Frame(shell.body, bg=P["bg"])
    box = tk.Text(shell.body, height=3, bg=P["code"], fg="#cde9dc", bd=0, highlightthickness=1,
                  highlightbackground=P["line"], highlightcolor=P["accent"], insertbackground=P["accent"],
                  font=gui.font(13, kind="mono"), padx=14, pady=10, wrap="word", undo=True)
    state = {"busy": False}

    def submit(_event=None):
        if state["busy"]:
            return "break"
        chunk = box.get("1.0", "end-1c")
        if not chunk.strip():
            return "break"
        state["busy"] = True
        shell.say("بيشتغل...")

        def work():
            return session.enter(chunk)

        def done(result, error):
            state["busy"] = False
            if error:
                log.append("خطأ: %s" % error, "err")
                return
            ok, new, bad = result
            log.append(">>> " + chunk.replace("\n", "\n... "), "dim")
            if ok:
                if new.strip():
                    log.append(new.rstrip("\n"))
                box.delete("1.0", "end")
                shell.say("تمام. فيه %d سطر في الجلسة" % len(session.lines))
            else:
                log.append(bad.strip(), "err")
                shell.say("فيه خطأ: السطر ده ماتضافش للجلسة")
        shell.background(work, done)
        return "break"

    def newline(_event=None):
        box.insert("insert", "\n")
        return "break"

    def share():
        link = share_link(session.source())
        if not session.lines:
            shell.say("مفيش حاجة تتشارك لسه")
        elif link is None:
            shell.say("الكود طويل على رابط")
        else:
            gui.copy_text(root, link)
            shell.say("اتنسخ الرابط. أي حد يفتحه يشوف الكود ويشغّله في المتصفح")

    def clear():
        session.reset()
        log.set("")
        shell.say("الجلسة اتمسحت")

    log.pack(fill="both", expand=True, padx=24, pady=(18, 10))
    bar.pack(fill="x", padx=24)
    box.pack(fill="x", padx=24, pady=(8, 18))
    run_btn = gui.Btn(bar, "شغّل  (Enter)", submit, "accent", 12, padx=22)
    run_btn.pack(side="right")
    for label, command in (("مشاركة كرابط", share), ("مسح الجلسة", clear)):
        b = gui.Btn(bar, label, command)
        b.pack(side="right", padx=(8, 0))
        shell.register(b)
    hint = gui.Label(bar, "Enter يشغّل، Shift+Enter سطر جديد", 10, color=P["muted"], anchor="w")
    hint.pack(side="left")
    shell.register(run_btn, hint)
    box.bind("<Return>", submit)
    box.bind("<Shift-Return>", newline)
    box.focus_set()
    log.set("اكتب سطر APL تحت واضغط Enter. مثال:  اطبع 1 + 2", "dim")
    if "--selftest" in argv or __import__("os").environ.get("APL_DEMO"):
        box.insert("1.0", "المتغير س = 5")
        root.after(300, submit)
        root.after(1500, lambda: (box.insert("1.0", "اطبع س * 2"), submit()))
    shell.say("جاهز")
    return shell.run("--selftest" in argv)

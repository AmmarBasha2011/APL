"""APL Repair: a window that checks the install and fixes what it can."""
import sys


def run(argv):
    from core import repair
    from core.apps import gui
    if "--cli" in argv or not gui.available():
        return repair.main([a for a in argv if a != "--cli"])
    root = gui.open_root("APL Repair", (820, 640))
    if root is None:
        return repair.main(argv)
    import tkinter as tk
    P = gui.PAL
    shell = gui.Shell(root, "إصلاح APL", "بيفحص التثبيت ويصلّح اللي ينفع يتصلح", "APL")
    colour = {"ok": P["accent"], "warn": P["warn"], "bad": P["bad"]}
    word = {"ok": "تمام", "warn": "تحذير", "bad": "مشكلة"}
    state = {"checks": [], "busy": False}

    bar = tk.Frame(shell.body, bg=P["bg"])
    bar.pack(fill="x", padx=22, pady=(18, 6))
    fix_all = gui.Btn(bar, "أصلح كل المشاكل", kind="accent")
    fix_all.pack(side="right")
    recheck = gui.Btn(bar, "افحص تاني")
    recheck.pack(side="right", padx=8)
    summary = gui.Label(bar, "", 12, "bold", bg=P["bg"])
    summary.pack(side="left")
    shell.register(fix_all, recheck, summary)
    rows = tk.Frame(shell.body, bg=P["bg"])
    rows.pack(fill="both", expand=True, padx=22, pady=8)
    log = gui.Label(shell.body, "", 10, color=P["muted"], bg=P["bg"], justify="right", wraplength=760)
    log.pack(fill="x", padx=22, pady=(0, 14))
    shell.register(log)

    def draw():
        for child in rows.winfo_children():
            child.destroy()
        for check in state["checks"]:
            box = gui.card(rows)
            box.pack(fill="x", pady=5)
            dot = tk.Label(box, text=gui.ar(word[check.status]), bg=colour[check.status], fg="#04150e",
                           font=gui.font(10, "bold"), padx=10, pady=2)
            dot.pack(side="right", padx=14, pady=12)
            text = tk.Frame(box, bg=P["card"])
            text.pack(side="right", fill="x", expand=True, pady=8)
            gui.Label(text, check.title, 12, "bold", bg=P["card"]).pack(fill="x")
            gui.Label(text, check.message, 10, color=P["muted"], bg=P["card"], wraplength=520,
                      justify="right").pack(fill="x")
            if check.fix and check.status != "ok":
                gui.Btn(box, "أصلح", lambda c=check: fix_one(c), size=10, pady=4).pack(side="left", padx=14)
        bad = sum(1 for c in state["checks"] if c.status == "bad")
        warn = sum(1 for c in state["checks"] if c.status == "warn")
        summary.set("كله تمام" if not (bad or warn) else "%d مشكلة و%d تحذير" % (bad, warn))
        fix_all.set_enabled(bool(bad or warn) and not state["busy"])

    def scan():
        if state["busy"]:
            return
        state["busy"] = True
        shell.say("بيفحص...")
        shell.background(repair.run_checks, done)

    def done(result, error):
        state["busy"] = False
        if error:
            shell.say("الفحص فشل: %s" % error)
            return
        state["checks"] = result
        shell.say("الفحص خلص")
        draw()

    def after_fix(result, error):
        state["busy"] = False
        if error:
            log.set("فشل: %s" % error)
        else:
            log.set("\n".join("%s %s: %s" % ("تم" if ok else "فشل", c.title, t) for c, ok, t in result))
        scan()

    def fix_one(check):
        if state["busy"]:
            return
        state["busy"] = True
        shell.say("بيصلّح...")
        shell.background(lambda: repair.apply_fixes(state["checks"], only={check.key}), after_fix)

    def fix_everything():
        if state["busy"]:
            return
        state["busy"] = True
        shell.say("بيصلّح...")
        shell.background(lambda: repair.apply_fixes(state["checks"]), after_fix)

    fix_all.command = fix_everything
    recheck.command = scan
    root.after(100, scan)
    return shell.run(selftest="--selftest" in argv)

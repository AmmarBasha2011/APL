"""APL Tests: run a project's tests in a window.

Run it with `apl tests [مجلد]` (or `عمار اختبارات-نافذة`). It runs the same
thing as `عمار اختبار` in the folder you pick and shows which test files passed.
"""
import os
import re
from pathlib import Path

from core.apps import common, studio

RESULT = re.compile(r"النتيجة:\s*(\d+)\s*نجح،\s*(\d+)\s*فشل")


def run_tests(folder, timeout=300):
    """Run the tests in a folder. Returns dict: code, output, passed, failed (or None when not found)."""
    code, output = common.run_apl(["اختبار"], timeout=timeout, cwd=str(folder))
    text = studio.clean(output)
    found = RESULT.search(text)
    return {"code": code, "output": text,
            "passed": int(found.group(1)) if found else None,
            "failed": int(found.group(2)) if found else None}


def run(argv):
    from core.apps import gui
    paths = [a for a in argv if not a.startswith("--")]
    if "--web" in argv or not gui.available():
        print("APL Tests محتاج نافذة. في الطرفية: عمار اختبار")
        return 1
    return run_gui(argv, paths[0] if paths else os.getcwd())


def run_gui(argv, folder):
    from core.apps import gui
    root = gui.open_root("APL Tests", size=(1000, 720))
    if root is None:
        print("APL Tests محتاج شاشة.")
        return 1
    import tkinter as tk
    from tkinter import filedialog
    P = gui.PAL
    shell = gui.Shell(root, "اختبارات APL", "شغّل اختبارات مشروعك وشوف النتيجة", "APL")
    state = {"folder": folder}

    bar = tk.Frame(shell.body, bg=P["bg"])
    bar.pack(fill="x", padx=24, pady=(16, 8))
    where = gui.Label(bar, folder, 11, "bold", anchor="e", kind="mono")
    verdict = gui.Label(shell.body, "", 16, "bold", anchor="e")
    out = gui.Output(shell.body, height=20)

    def start():
        run_btn.set_enabled(False)
        verdict.set("بيشغّل الاختبارات...")
        verdict.configure(fg=P["muted"])
        shell.background(lambda: run_tests(state["folder"]), finished)

    def finished(result, error):
        run_btn.set_enabled(True)
        if error:
            verdict.set("خطأ: %s" % error)
            return
        out.set(result["output"].strip() or "(مفيش ناتج)", "ok" if result["code"] == 0 else "err")
        if result["passed"] is None:
            verdict.set("مفيش ملفات اختبار هنا (اختبار_*.apl أو test_*.apl)")
        elif result["code"] == 0:
            verdict.set("✓ نجح %d، فشل %d" % (result["passed"], result["failed"]))
            verdict.configure(fg=P["accent"])
        else:
            verdict.set("✗ نجح %d، فشل %d" % (result["passed"], result["failed"]))
            verdict.configure(fg=P["bad"])
        shell.say("خلص")

    def pick():
        chosen = filedialog.askdirectory(initialdir=state["folder"])
        if chosen:
            state["folder"] = chosen
            where.set(chosen)
            start()

    run_btn = gui.Btn(bar, "شغّل الاختبارات  (F5)", start, "accent", 12, padx=22)
    run_btn.pack(side="right")
    pick_btn = gui.Btn(bar, "اختار مجلد", pick)
    pick_btn.pack(side="right", padx=8)
    where.pack(side="left")
    verdict.pack(fill="x", padx=26, pady=(0, 6))
    out.pack(fill="both", expand=True, padx=24, pady=(0, 18))
    shell.register(where, verdict, run_btn, pick_btn)
    root.bind("<F5>", lambda e: start())
    if "--selftest" in argv or os.environ.get("APL_DEMO"):
        root.after(300, start)
    shell.say("جاهز")
    return shell.run("--selftest" in argv)

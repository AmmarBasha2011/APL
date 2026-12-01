"""APL Store: browse and install libraries, or start from a ready project.

Run it with `apl store` (or `عمار متجر`). Two lists: libraries (the published
catalogue, with install and remove) and ready projects (the templates from the
Projects app). Installing runs the same thing as `عمار مكتبة تحميل`.
"""
import os
from pathlib import Path

from core.apps import common, studio


def installed():
    """Names of the installed libraries."""
    from core.libraries import registry
    registry.refresh()
    return {entry["name"] for entry in registry.ENTRIES}


def catalogue(refresh=True):
    from core import library_catalog
    return sorted(library_catalog.load(refresh=refresh), key=lambda i: i["name"])


def match(items, word):
    word = (word or "").strip().lower()
    if not word:
        return list(items)
    return [i for i in items if word in i["name"].lower() or word in (i.get("title") or "").lower()]


def library_action(action, name, timeout=180):
    """action: 'تحميل' or 'حذف'. Returns (ok, output)."""
    code, output = common.run_apl(["مكتبة", action, name], timeout=timeout)
    return code == 0, studio.clean(output)


def run(argv):
    from core.apps import gui
    if "--web" in argv or not gui.available():
        print("APL Store محتاج نافذة. في الطرفية: عمار مكتبة بحث <كلمة>")
        return 1
    return run_gui(argv)


def run_gui(argv):
    from core.apps import gui, projects
    root = gui.open_root("APL Store", size=(1060, 740))
    if root is None:
        print("APL Store محتاج شاشة.")
        return 1
    import tkinter as tk
    from tkinter import filedialog
    P = gui.PAL
    shell = gui.Shell(root, "متجر APL", "مكتبات ومشاريع جاهزة بدل التحميل اليدوي", "APL")
    state = {"mode": "libs", "all": [], "shown": [], "have": set(), "item": None, "parent": str(Path.home())}

    top = tk.Frame(shell.body, bg=P["bg"])
    top.pack(fill="x", padx=24, pady=(16, 6))
    side = tk.Frame(shell.body, bg=P["bg"], width=330)
    side.pack(side="right", fill="y")
    side.pack_propagate(False)
    tk.Frame(shell.body, bg=P["line"], width=1).pack(side="right", fill="y")
    main = tk.Frame(shell.body, bg=P["bg"])
    main.pack(side="left", fill="both", expand=True)
    title = gui.Label(main, "اختار حاجة من القايمة", 17, "bold", anchor="e")
    desc = gui.Label(main, "", 12, color=P["muted"], anchor="e", wraplength=560)
    out = gui.Output(main, height=12)

    def label(item):
        return item["name"] if state["mode"] == "libs" else item["title"]

    def draw_row(c, item, y, w, h, selected):
        c.create_rectangle(10, y + 4, w - 10, y + h - 4, fill=P["card2"] if selected else P["card"],
                           outline=P["accent"] if selected else P["line"])
        c.create_text(w - 22, y + h / 2, text=gui.ar(gui.clip(label(item), gui.font(12, "bold"), w - 120)),
                      fill=P["ink"], anchor="e", font=gui.font(12, "bold"))
        if state["mode"] == "libs" and item["name"] in state["have"]:
            c.create_text(22, y + h / 2, text=gui.ar("مثبتة"), fill=P["accent"], anchor="w", font=gui.font(10, "bold"))

    def select(item):
        state["item"] = item
        title.set(label(item))
        if state["mode"] == "libs":
            desc.set((item.get("title") or "") + "\n" + (item.get("repo") or ""))
            action_btn.set("شيلها" if item["name"] in state["have"] else "ثبّتها")
        else:
            desc.set(item["desc"])
            out.set(item["code"], None)
            action_btn.set("اعمل المشروع")
        action_btn.set_enabled(True)

    vlist = gui.VirtualList(side, select, draw_row)
    search = tk.Entry(side, bg=P["code"], fg=P["ink"], insertbackground=P["accent"], bd=0, highlightthickness=1,
                      highlightbackground=P["line"], highlightcolor=P["accent"], font=gui.font(12), justify="right")
    search.pack(fill="x", padx=12, pady=(12, 0), ipady=6)
    vlist.pack(fill="both", expand=True, pady=(8, 8))

    def refresh_list(*_):
        state["shown"] = match(state["all"], search.get())
        vlist.set_items(state["shown"])

    search.bind("<KeyRelease>", refresh_list)

    def load_libs():
        state["mode"] = "libs"
        action_btn.set_enabled(False)
        title.set("بيحمّل القايمة...")
        out.set("", None)

        def work():
            return catalogue(), installed()

        def finished(result, error):
            if error:
                title.set("تعذر تحميل القايمة")
                return
            state["all"], state["have"] = result
            title.set("%d مكتبة (%d مثبتة)" % (len(state["all"]), len(state["have"])))
            desc.set("")
            refresh_list()
        shell.background(work, finished)

    def load_projects():
        state["mode"] = "projects"
        state["all"] = [{"name": k, "title": v[0], "desc": v[1], "code": v[2]} for k, v in projects.TEMPLATES.items()]
        state["have"] = set()
        title.set("%d مشروع جاهز" % len(state["all"]))
        desc.set("")
        out.set("", None)
        action_btn.set_enabled(False)
        refresh_list()

    def act():
        item = state["item"]
        if not item:
            return
        if state["mode"] == "projects":
            chosen = filedialog.askdirectory(initialdir=state["parent"])
            if not chosen:
                return
            state["parent"] = chosen
            ok, message, _folder = projects.create(item["name"], item["name"] + "_app", chosen)
            out.set(message, "ok" if ok else "err")
            return
        name = item["name"]
        removing = name in state["have"]
        action_btn.set_enabled(False)
        out.set("بيشتغل...", "dim")

        def finished(result, error):
            action_btn.set_enabled(True)
            if error:
                out.set("خطأ: %s" % error, "err")
                return
            ok, text = result
            out.set(text.strip() or "تم", "ok" if ok else "err")
            state["have"] = installed()
            vlist.set_items(state["shown"], keep=True)
            select(item)
        shell.background(lambda: library_action("حذف" if removing else "تحميل", name), finished)

    libs_btn = gui.Btn(top, "مكتبات", load_libs, "accent")
    proj_btn = gui.Btn(top, "مشاريع جاهزة", load_projects)
    libs_btn.pack(side="right")
    proj_btn.pack(side="right", padx=8)
    action_btn = gui.Btn(main, "ثبّتها", act, "accent", 12, padx=26)
    action_btn.set_enabled(False)
    title.pack(fill="x", padx=24, pady=(18, 4))
    desc.pack(fill="x", padx=24, pady=(0, 10))
    action_btn.pack(anchor="e", padx=24, pady=(0, 10))
    out.pack(fill="both", expand=True, padx=24, pady=(0, 16))
    shell.register(title, desc, libs_btn, proj_btn, action_btn)
    load_libs()
    shell.say("جاهز")
    return shell.run("--selftest" in argv)

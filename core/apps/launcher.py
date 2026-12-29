"""APL Launcher: the one window every APL program starts from.

The installers used to put a shortcut for every app in the menu (nineteen of
them on Windows). This is the single entry point instead: one icon, four
groups, and a card per program. Everything it shows also still runs as its own
command — the launcher only decides what is worth showing first.
"""
import re
import subprocess

#: (group, [(glyph, name, what it does, command)]). The command is what the CLI
#: takes: the same words a user would type after `عمار`.
CATALOGUE = [
    ("تطوير", [
        ("⌨", "استوديو", "محرر بكود ملوّن وزرار تشغيل", "studio"),
        ("▶", "ملعب", "اكتب سطر وشوف الناتج على طول", "playground"),
        ("◎", "مصحح", "نفّذ خطوة خطوة وشوف المتغيرات", "debugger"),
        ("⤓", "حزّام", "حوّل برنامجك لملف تنفيذي", "packager"),
    ]),
    ("تعلّم", [
        ("✎", "تعلّم", "دروس قصيرة بتصحح إجابتك", "learn-app"),
        ("◈", "ألعاب", "ألعاب جاهزة تتقرا وتتعدّل", "games"),
        ("▦", "أمثلة", "أمثلة جاهزة تشوفها وتشغّلها", "examples"),
        ("≡", "توثيق", "التوثيق كامل، وبيتزامن مع النت", "docs"),
    ]),
    ("مشاريع", [
        ("▤", "مشاريع", "مشروع جديد من قالب وتشغيله", "projects"),
        ("✓", "اختبارات", "شغّل اختبارات المشروع", "tests"),
        ("⇥", "منسّق", "رتّب شكل الكود", "formatter"),
        ("◷", "مقياس-سطور", "أبطأ سطر في برنامجك", "profiler"),
    ]),
    ("أدوات", [
        ("⌂", "متجر", "مكتبات ومشاريع جاهزة", "store"),
        ("✚", "إصلاح", "افحص التثبيت وصلّح اللي بايظ", "repair"),
        ("⟳", "تحديثات", "جديد الإصدارات والمكتبات", "update-app"),
    ]),
]

#: Programs that stay as commands only, and why they are not on the launcher.
NOT_SHOWN = {
    "قياس": "أداة قياس للـCI وللمطوّرين، مش حاجة المستخدم بيفتحها",
    "طرفية-تفاعلية": "REPL بيتغطى بالطرفية والملعب",
    "معرض-المكتبات": "صفحة مكتبات في المتصفح، والمتجر بيعمل نفس الحاجة بنافذة",
    "طرفية": "طرفية النظام مش نافذة رسومية؛ بتفضل أمر: عمار محطة",
}


def programs():
    """The flat list of (group, glyph, name, description, command)."""
    return [(group, glyph, name, what, command)
            for group, items in CATALOGUE for glyph, name, what, command in items]


#: A program name, and nothing else: it becomes one argument in an argv list.
SAFE_COMMAND = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,40}$")


def allowed_commands():
    """The commands this launcher may start: the ones it lists, and nothing else.

    A launcher is a place where a name can arrive from somewhere we do not control. Building a
    command out of whatever arrives is how a launcher becomes a way to run anything, so the list
    below is the whole surface and a name that is not on it is refused rather than passed through.
    """
    commands = {command for _group, _glyph, _name, _what, command in programs()}
    try:
        import json
        from pathlib import Path
        apps = json.loads((Path(__file__).resolve().parents[2] / "packaging" / "apps.json")
                          .read_text(encoding="utf-8"))
        for app in apps:
            if isinstance(app, dict) and isinstance(app.get("sub"), str):
                commands.add(app["sub"])
    except (OSError, ValueError):
        # packaging/apps.json is optional: without it the list from programs() is the whole surface.
        pass
    return commands


def launch(command):
    """Run one program in its own process. Returns the Popen, or None on failure.

    `command` is checked against the launcher's own list before it reaches Popen: a list of
    arguments with no shell, and a name that has to be one we already show.
    """
    from core.apps import common
    # Two gates, in this order: the shape of the name, then membership of the list we show.
    # Only the value that passed both reaches Popen.
    if not isinstance(command, str):
        return None
    match = SAFE_COMMAND.fullmatch(command)
    if match is None:
        return None
    command = match.group(0)
    if command not in allowed_commands():
        return None
    try:
        return subprocess.Popen(common.apl_command() + [command], env=common.child_env())
    except OSError:
        return None


def text_menu(out=print):
    """The same list as text, for a terminal with no display."""
    out("برامج APL — كل واحدة بتتفتح بأمرها كمان")
    for group, items in CATALOGUE:
        out("")
        out("  " + group)
        for _glyph, name, what, command in items:
            out("    %-14s %-38s عمار %s" % (name, what, command))


def run(argv):
    from core.apps import gui
    if "--cli" in argv or not gui.available():
        text_menu()
        return 0
    root = gui.open_root("APL", (1080, 720))
    if root is None:
        text_menu()
        return 0
    import tkinter as tk
    P = gui.PAL
    shell = gui.Shell(root, "برامج APL", "كل حاجة في مكان واحد — اضغط على أي برنامج يفتح", "APL")
    # منطقة قابلة للتسكرول: على شاشة ١٣٦٦×٧٦٨ الأربع مجموعات مش بيسعوا من
    # غير سكرول، والماوس/التتش بيلفّوا عادي.
    holder = tk.Frame(shell.body, bg=P["bg"])
    holder.pack(fill="both", expand=True, padx=20, pady=(10, 6))
    canvas = tk.Canvas(holder, bg=P["bg"], highlightthickness=0, bd=0)
    bar = gui.ThinScroll(holder, canvas.yview)
    canvas.configure(yscrollcommand=bar.set)
    bar.pack(side="left", fill="y")
    canvas.pack(side="right", fill="both", expand=True)
    area = tk.Frame(canvas, bg=P["bg"])
    window = canvas.create_window((0, 0), window=area, anchor="nw")

    def fit(event):
        canvas.itemconfigure(window, width=event.width)

    def grown(_event=None):
        canvas.configure(scrollregion=canvas.bbox("all"))

    canvas.bind("<Configure>", fit)
    area.bind("<Configure>", grown)
    root.after(0, lambda: (canvas.itemconfigure(window, width=max(canvas.winfo_width(), 1)), grown()))
    gui.bind_wheel(canvas, canvas)
    status = gui.Label(shell.body, "", 10, color=P["muted"], bg=P["bg"], anchor="e", padx=22)
    status.pack(fill="x", pady=(0, 10))
    shell.register(status)

    def open_program(name, command):
        proc = launch(command)
        status.set("بيفتح %s…" % name if proc else "مش قادر أفتح %s" % name)

    for group, items in CATALOGUE:
        head = gui.Label(area, group, 12, "bold", color=P["accent"], bg=P["bg"], anchor="e")
        head.pack(fill="x", pady=(10, 4))
        shell.register(head)
        row = tk.Frame(area, bg=P["bg"])
        row.pack(fill="x")
        for column, (glyph, name, what, command) in enumerate(items):
            card = gui.card(row)
            card.grid(row=0, column=column, sticky="nsew", padx=6, pady=4)
            row.grid_columnconfigure(column, weight=1, uniform="card")
            top = tk.Frame(card, bg=P["card"])
            top.pack(fill="x", padx=14, pady=(12, 2))
            badge = tk.Label(top, text=glyph, bg=P["accent"], fg="#04150e",
                             font=gui.font(13, "bold"), width=2, pady=2)
            badge.pack(side="right")
            gui.Label(top, name, 13, "bold", bg=P["card"], anchor="e").pack(side="right", padx=8)
            gui.Label(card, what, 10, color=P["muted"], bg=P["card"], anchor="e",
                      wraplength=200, justify="right").pack(fill="x", padx=14, pady=(0, 12))
            for widget in (card, top, badge):
                widget.bind("<Button-1>", lambda _e, n=name, c=command: open_program(n, c))
            for widget in card.winfo_children() + top.winfo_children():
                widget.bind("<Button-1>", lambda _e, n=name, c=command: open_program(n, c))
    status.set("%d برنامج في %d مجموعات" % (len(programs()), len(CATALOGUE)))
    return shell.run(selftest="--selftest" in argv)

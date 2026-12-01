"""APL Games: ready games to read, edit and run.

Run it with `apl games` (or `عمار ألعاب`). Pick a game, change its code in the
editor, press شغّل. The games play themselves (no input), so they run in the
window; swap the moves for ادخل() to play by hand in the terminal.
"""
import os
import tempfile
from pathlib import Path

from core.apps import common, studio

GAMES = {
    "guess": ("تخمين الرقم", "لاعب آلي بيقسم المدى نصين لحد ما يلاقي الرقم. غيّر السر وشوف عدد المحاولات.",
              '''# تخمين الرقم بالتنصيف
المتغير السر = 731
المتغير أدنى = 1
المتغير أعلى = 1000
المتغير محاولات = 0
لكل ر في range(20):
    المتغير تخمين = (أدنى + أعلى) // 2
    محاولات += 1
    لو تخمين == السر:
        اطبع("لقيته:", تخمين, "في", محاولات, "محاولة")
        اطبع("خلص")
        break
    وإلا لو تخمين < السر:
        اطبع(تخمين, "صغير")
        أدنى = تخمين + 1
    وإلا:
        اطبع(تخمين, "كبير")
        أعلى = تخمين - 1
'''),
    "race": ("سباق النرد", "لاعبين بيرموا نرد (بنمط ثابت) والأول اللي يوصل 30 يكسب.",
             '''# سباق النرد: أول واحد يوصل 30
المتغير رميات_أ = [4, 6, 2, 5, 6, 3, 1, 4]
المتغير رميات_ب = [3, 5, 6, 2, 6, 4, 5, 6]
المتغير نقاط_أ = 0
المتغير نقاط_ب = 0
المتغير فايز = "تعادل"
لكل ر في range(8):
    نقاط_أ += رميات_أ[ر]
    نقاط_ب += رميات_ب[ر]
    اطبع("جولة", ر + 1, ":", نقاط_أ, "-", نقاط_ب)
    لو نقاط_أ >= 30 أو نقاط_ب >= 30:
        لو نقاط_أ >= نقاط_ب:
            فايز = "أ"
        وإلا:
            فايز = "ب"
        break
اطبع("الفايز:", فايز)
'''),
    "ttt": ("إكس أو", "لاعبين آليين بيلعبوا على لوحة 3x3، واللعبة بتكشف الفايز.",
            '''# إكس أو: لاعبين آليين
المتغير لوحة = ["."] * 9
المتغير خطوط = [(0,1,2),(3,4,5),(6,7,8),(0,3,6),(1,4,7),(2,5,8),(0,4,8),(2,4,6)]
المتغير حركات = [4, 0, 8, 2, 6, 1, 7, 3, 5]
المتغير دور = "X"
المتغير فايز = ""
دالة اطبع_اللوحة():
    لكل ص في range(3):
        اطبع(" ".join(لوحة[ص * 3:ص * 3 + 3]))
    اطبع("")
لكل ح في حركات:
    لو لوحة[ح] == ".":
        لوحة[ح] = دور
        لكل خ في خطوط:
            لو لوحة[خ[0]] == دور and لوحة[خ[1]] == دور and لوحة[خ[2]] == دور:
                فايز = دور
        لو فايز != "":
            break
        لو دور == "X":
            دور = "O"
        وإلا:
            دور = "X"
اطبع_اللوحة()
لو فايز == "":
    فايز = "تعادل"
اطبع("الفايز:", فايز)
'''),
}


def run_game(code, timeout=15):
    """Run game code in a temp file. Returns (exit code or None, output)."""
    folder = tempfile.mkdtemp(prefix="apl-game-")
    path = Path(folder) / "game.apl"
    path.write_text(code, encoding="utf-8")
    code_, output = common.run_apl(["شغل", str(path)], timeout=timeout)
    return code_, studio.clean(output)


def run(argv):
    from core.apps import gui
    if "--web" in argv or not gui.available():
        print("APL Games محتاج نافذة. الكود في core/apps/games.py")
        return 1
    return run_gui(argv)


def run_gui(argv):
    from core.apps import gui
    root = gui.open_root("APL Games", size=(1060, 740))
    if root is None:
        print("APL Games محتاج شاشة.")
        return 1
    import tkinter as tk
    P = gui.PAL
    shell = gui.Shell(root, "ألعاب APL", "ألعاب جاهزة اتعلم منها وعدّل عليها", "APL")
    keys = list(GAMES)
    state = {"key": keys[0]}
    side = tk.Frame(shell.body, bg=P["bg"], width=280)
    side.pack(side="right", fill="y")
    side.pack_propagate(False)
    tk.Frame(shell.body, bg=P["line"], width=1).pack(side="right", fill="y")
    main = tk.Frame(shell.body, bg=P["bg"])
    main.pack(side="left", fill="both", expand=True)

    def draw_row(c, key, y, w, h, selected):
        c.create_rectangle(10, y + 4, w - 10, y + h - 4, fill=P["card2"] if selected else P["card"],
                           outline=P["accent"] if selected else P["line"])
        c.create_text(w - 22, y + h / 2, text=gui.ar(GAMES[key][0]), fill=P["ink"], anchor="e", font=gui.font(12, "bold"))

    title = gui.Label(main, "", 17, "bold", anchor="e")
    desc = gui.Label(main, "", 12, color=P["muted"], anchor="e", wraplength=640)
    frame, text = studio.make_editor(main, height=14)
    out = gui.Output(main, height=7)

    def select(key):
        state["key"] = key
        title.set(GAMES[key][0])
        desc.set(GAMES[key][1])
        text.delete("1.0", "end")
        text.insert("1.0", GAMES[key][2])
        text.paint()
        out.set("", None)

    def play():
        run_btn.set_enabled(False)
        out.set("بيشتغل...", "dim")
        source = text.get("1.0", "end-1c")

        def finished(result, error):
            run_btn.set_enabled(True)
            if error:
                out.set("خطأ: %s" % error, "err")
                return
            code, output = result
            out.set(output.strip() or "(مفيش ناتج)", "ok" if code == 0 else "err")
        shell.background(lambda: run_game(source), finished)

    vlist = gui.VirtualList(side, select, draw_row)
    vlist.pack(fill="both", expand=True, pady=(14, 8))
    vlist.set_items(keys)
    bar = tk.Frame(main, bg=P["bg"])
    run_btn = gui.Btn(bar, "شغّل", play, "accent", 12, padx=26)
    reset_btn = gui.Btn(bar, "رجّع الأصلي", lambda: select(state["key"]))
    run_btn.pack(side="right")
    reset_btn.pack(side="right", padx=8)
    title.pack(fill="x", padx=24, pady=(18, 4))
    desc.pack(fill="x", padx=24, pady=(0, 10))
    frame.pack(fill="both", expand=True, padx=24)
    bar.pack(fill="x", padx=24, pady=12)
    out.pack(fill="x", padx=24, pady=(0, 16))
    shell.register(title, desc, run_btn, reset_btn)
    vlist.select(0)
    if "--selftest" in argv or os.environ.get("APL_DEMO"):
        root.after(300, play)
    shell.say("جاهز")
    return shell.run("--selftest" in argv)

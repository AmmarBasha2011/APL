"""APL Learn: step-by-step Arabic lessons that check your answer.

Run it with `apl learn-app` (or `عمار تعلم`). Each lesson explains one idea,
gives you starter code to change, and a check that runs your code and compares
what it prints with what the lesson expects. Finished lessons are remembered in
~/.apl/learn-progress.json.
"""
import json
import os
from pathlib import Path

from core.apps import studio

HOME = Path(os.environ.get("APL_HOME", str(Path.home() / ".apl")))
PROGRESS = HOME / "learn-progress.json"

# id, title, explanation, starter code, expected output (lines), solution (used by the tests)
LESSONS = [
    ("hello", "أول برنامج",
     "الأمر اطبع بيكتب على الشاشة. النص بيتحط بين علامتي تنصيص.\nالمطلوب: اطبع الكلمة  أهلاً",
     'اطبع "..."\n', ["أهلاً"], 'اطبع "أهلاً"\n'),
    ("math", "الحساب",
     "تقدر تحسب مباشرة: + جمع، - طرح، * ضرب، / قسمة.\nالمطلوب: اطبع ناتج 6 * 7",
     "اطبع 0\n", ["42"], "اطبع 6 * 7\n"),
    ("vars", "المتغيرات",
     "المتغير بيحفظ قيمة باسم. بتكتب: المتغير س = 5\nالمطلوب: خلّي س = 10 واطبع س * 3",
     "المتغير س = 0\nاطبع س * 3\n", ["30"], "المتغير س = 10\nاطبع س * 3\n"),
    ("text", "النصوص",
     "تقدر تدمج نصوص بـ +، وتعرف الطول بـ طول(...).\nالمطلوب: اطبع طول الكلمة  برمجة",
     'اطبع طول("")\n', ["5"], 'اطبع طول("برمجة")\n'),
    ("if", "الشرط: لو",
     "لو بتنفّذ كود لما الشرط يكون صح، ووإلا للحالة التانية.\nالمطلوب: اطبع كبير لو س أكبر من 5، غير كده اطبع صغير. (س = 8)",
     'المتغير س = 8\nلو س > 5:\n    اطبع "..."\nوإلا:\n    اطبع "..."\n', ["كبير"],
     'المتغير س = 8\nلو س > 5:\n    اطبع "كبير"\nوإلا:\n    اطبع "صغير"\n'),
    ("for", "التكرار: لكل",
     "لكل بتمشي على عناصر قائمة أو نطاق.\nالمطلوب: اطبع الأرقام من 1 لـ 3، كل رقم في سطر",
     "لكل ن في []:\n    اطبع ن\n", ["1", "2", "3"], "لكل ن في [1, 2, 3]:\n    اطبع ن\n"),
    ("while", "التكرار: طالما",
     "طالما بتكرر طول ما الشرط صح.\nالمطلوب: اطبع 3 ثم 2 ثم 1 (عدّ تنازلي)",
     "المتغير ن = 3\nطالما ن > 0:\n    اطبع ن\n    ن -= 0\n", ["3", "2", "1"],
     "المتغير ن = 3\nطالما ن > 0:\n    اطبع ن\n    ن -= 1\n"),
    ("func", "الدوال",
     "الدالة بتجمّع كود وتديك نتيجة بـ ارجع.\nالمطلوب: اكتب دالة ضعف تضاعف الرقم، واطبع ضعف(21)",
     "دالة ضعف(س):\n    ارجع س\n\nاطبع ضعف(21)\n", ["42"],
     "دالة ضعف(س):\n    ارجع س * 2\n\nاطبع ضعف(21)\n"),
    ("list", "القوائم",
     "القائمة بتشيل عناصر كتير: [1, 2, 3]. أضف عنصر بـ .أضف(...) وعدّ بـ طول.\nالمطلوب: ضيف 4 للقائمة واطبع طولها",
     "المتغير ق = [1, 2, 3]\nاطبع طول(ق)\n", ["4"],
     "المتغير ق = [1, 2, 3]\nق.أضف(4)\nاطبع طول(ق)\n"),
    ("try", "الأخطاء: حاول",
     "حاول بتجرّب الكود، وامسك بتمسك الخطأ بدل ما البرنامج يقف.\nالمطلوب: اطبع كلمة  خطأ  لما القسمة على صفر تفشل",
     'حاول:\n    اطبع 1 / 0\nامسك مثل خطأ:\n    اطبع "..."\n', ["خطأ"],
     'حاول:\n    اطبع 1 / 0\nامسك مثل خطأ:\n    اطبع "خطأ"\n'),
]


def lessons():
    return [dict(id=i, title=t, text=x, start=s, expected=e, solution=sol)
            for i, t, x, s, e, sol in LESSONS]


def load_progress():
    try:
        done = json.loads(PROGRESS.read_text(encoding="utf-8"))
        return set(done) if isinstance(done, list) else set()
    except (OSError, ValueError):
        return set()


def save_progress(done):
    try:
        HOME.mkdir(parents=True, exist_ok=True)
        PROGRESS.write_text(json.dumps(sorted(done)), encoding="utf-8")
    except OSError:
        # مقصود: الخطأ هنا مش مؤثر، فبنكمّل من غير ما نوقف البرنامج.
        pass


def check(lesson, source, runner=None):
    """Run the learner's code. Returns (passed, message, output)."""
    runner = runner or (lambda code: studio.run_source(code, None, 15))
    code, output, _ = runner(source)
    if code != 0:
        return False, "فيه خطأ في الكود. اقرا الرسالة وجرّب تاني.", output
    got = [line.strip() for line in output.strip().splitlines()]
    if got == lesson["expected"]:
        return True, "صح! ✓", output
    return False, "الناتج مختلف. المطلوب: %s" % " | ".join(lesson["expected"]), output


def run(argv):
    from core.apps import gui
    if "--web" in argv or not gui.available():
        print("APL Learn محتاج نافذة. للتجربة في المتصفح: https://ammarbasha2011.github.io/APL/playground/")
        return 1
    return run_gui(argv)


def run_gui(argv):
    from core.apps import gui
    root = gui.open_root("APL Learn")
    if root is None:
        print("APL Learn محتاج شاشة.")
        return 1
    import tkinter as tk
    P = gui.PAL
    shell = gui.Shell(root, "تعلّم APL", "دروس عربي خطوة خطوة، والبرنامج بيصحّح إجابتك", "APL")
    items = lessons()
    done = load_progress()
    state = {"i": 0, "busy": False}

    side = tk.Frame(shell.body, bg=P["bg"], width=300)
    side.pack(side="right", fill="y")
    side.pack_propagate(False)
    tk.Frame(shell.body, bg=P["line"], width=1).pack(side="right", fill="y")
    main = tk.Frame(shell.body, bg=P["bg"])
    main.pack(side="left", fill="both", expand=True)

    progress = gui.Label(side, "", 11, "bold", color=P["accent"], anchor="e")
    progress.pack(fill="x", padx=18, pady=(18, 8))

    def draw_row(c, item, y, w, h, selected):
        mark = "✓" if item["id"] in done else "○"
        fill = P["card2"] if selected else P["card"]
        c.create_rectangle(10, y + 4, w - 10, y + h - 4, fill=fill, outline=P["accent"] if selected else P["line"])
        c.create_text(w - 22, y + h / 2, text=gui.ar("%d. %s" % (items.index(item) + 1, item["title"])),
                      fill=P["ink"], anchor="e", font=gui.font(12, "bold"))
        c.create_text(22, y + h / 2, text=mark, fill=P["accent"] if item["id"] in done else P["muted"],
                      anchor="w", font=gui.font(13, "bold"))

    title = gui.Label(main, "", 17, "bold", anchor="e")
    body = gui.Label(main, "", 12, color=P["muted"], anchor="e", wraplength=760)
    frame, text = studio.make_editor(main, height=10)
    out = gui.Output(main, height=6)
    verdict = gui.Label(main, "", 13, "bold", anchor="e")
    bar = tk.Frame(main, bg=P["bg"])

    def refresh_progress():
        progress.set("خلّصت %d من %d" % (len(done), len(items)))

    def select(item):
        state["i"] = items.index(item)
        title.set("%d. %s" % (state["i"] + 1, item["title"]))
        body.set(item["text"])
        text.delete("1.0", "end")
        text.insert("1.0", item["start"])
        text.paint()
        out.set("")
        verdict.set("")
        shell.say("اكتب الإجابة واضغط تحقّق (F5)")

    vlist = gui.VirtualList(side, select, draw_row)
    vlist.pack(fill="both", expand=True, pady=(0, 8))
    vlist.set_items(items)

    def verify():
        if state["busy"]:
            return
        state["busy"] = True
        item = items[state["i"]]
        source = text.get("1.0", "end-1c")
        verdict.set("بيتحقق...")

        def work():
            return check(item, source)

        def finished(result, error):
            state["busy"] = False
            if error:
                verdict.set("خطأ: %s" % error)
                return
            ok, message, output = result
            out.set(output.strip() or "(مفيش ناتج)", "ok" if ok else "err")
            verdict.set(message)
            verdict.configure(fg=P["accent"] if ok else P["bad"])
            if ok:
                done.add(item["id"])
                save_progress(done)
                refresh_progress()
                vlist.set_items(items)
        shell.background(work, finished)

    def show_solution():
        text.delete("1.0", "end")
        text.insert("1.0", items[state["i"]]["solution"])
        text.paint()

    def next_lesson():
        if state["i"] + 1 < len(items):
            vlist.select(state["i"] + 1)

    check_btn = gui.Btn(bar, "تحقّق  (F5)", verify, "accent", 12, padx=22)
    check_btn.pack(side="right")
    for label, command in (("الدرس اللي بعده", next_lesson), ("شوف الحل", show_solution)):
        b = gui.Btn(bar, label, command)
        b.pack(side="right", padx=(8, 0))
        shell.register(b)
    title.pack(fill="x", padx=24, pady=(18, 4))
    body.pack(fill="x", padx=24, pady=(0, 10))
    frame.pack(fill="both", expand=True, padx=24)
    bar.pack(fill="x", padx=24, pady=10)
    verdict.pack(fill="x", padx=24)
    out.pack(fill="x", padx=24, pady=(4, 16))
    shell.register(progress, title, body, verdict, check_btn)
    root.bind("<F5>", lambda e: verify())
    refresh_progress()
    vlist.select(0)
    if "--selftest" in argv or os.environ.get("APL_DEMO"):
        root.after(300, lambda: (text.delete("1.0", "end"), text.insert("1.0", items[0]["solution"]), verify()))
    shell.say("جاهز")
    return shell.run("--selftest" in argv)

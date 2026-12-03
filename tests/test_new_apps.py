"""Studio, Playground, Debugger and Packager: the parts that need no window, plus a window run."""
import base64
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["APL_HOME"] = tempfile.mkdtemp(prefix="aplhome")

from core.apps import learn, packager, projects, playground, stepper, studio  # noqa: E402

failures = []


def check(name, ok, detail=""):
    if not ok:
        failures.append(name)
        print("FAIL", name, detail)


# Studio: run code, find the error line.
code, out, _ = studio.run_source('اطبع "مرحبا"\n')
check("studio runs", code == 0 and "مرحبا" in out, (code, out))
code, out, _ = studio.run_source("المتغير س = 1\nاطبع ص\n")
check("studio error", code != 0 and studio.error_line(out) == 2, (code, out))
check("studio clean marks", studio.clean("\u202bأ\u202c") == "أ")
check("studio colours", [t for _, _, t in studio.highlight_spans('اطبع "x" # c')] == ["kw", "str", "com"],
      [t for _, _, t in studio.highlight_spans('اطبع "x" # c')])

# Playground: a session keeps good lines, drops bad ones, shows only new output.
session = playground.Session()
ok, new, bad = session.enter("المتغير س = 5")
check("pg assign", ok and new == "", (ok, new, bad))
ok, new, bad = session.enter("اطبع س * 2")
check("pg print", ok and new.strip() == "10", (ok, new, bad))
ok, new, bad = session.enter("اطبع س + 1")
check("pg only new output", ok and new.strip() == "6", (ok, new, bad))
ok, new, bad = session.enter("اطبع غير_موجود")
check("pg bad line", not ok and bad.strip() != "" and len(session.lines) == 3, (ok, bad, session.lines))
link = playground.share_link(session.source())
frag = link.split("#code=")[1].split("&")[0]
back = base64.urlsafe_b64decode(frag + "=" * (-len(frag) % 4)).decode("utf-8")
check("pg share roundtrip", back == session.source() and link.endswith("&run=1"))
check("pg share too long", playground.share_link("ا" * 20000) is None)

# Debugger: the output of the stepper is split into line, variables and output.
line, rest = stepper.parse_chunk("\u202b    3: اطبع ص \u202c\n(خطوة/كمّل/متغيرات/خروج) ")
check("debugger parse line", line == 3 and rest == "", (line, rest))
line, rest = stepper.parse_chunk("  س = 1\n  ص = 3\n")
check("debugger parse vars", line is None and "ص = 3" in rest, (line, rest))
with tempfile.TemporaryDirectory() as folder:
    program = Path(folder) / "d.apl"
    program.write_text("المتغير س = 1\nالمتغير ص = س + 2\nاطبع ص\n", encoding="utf-8")
    run = stepper.Session(program)
    seen = []
    try:
        for _ in range(3):
            kind, chunk = run.events.get(timeout=30)
            seen.append((kind, stepper.parse_chunk(chunk)[0]))
            if kind == "stop":
                run.send("")
        run.send("م")
    finally:
        run.stop()
    check("debugger stops on lines", [line for _, line in seen] == [1, 2, 3], seen)

# Packager: finding the program and reading the result.
with tempfile.TemporaryDirectory() as folder:
    (Path(folder) / "main.apl").write_text("اطبع 1\n", encoding="utf-8")
    check("packager finds main", packager.find_program(folder) == Path(folder) / "main.apl")
    check("packager file", packager.find_program(Path(folder) / "main.apl") is not None)
    check("packager none", packager.find_program(Path(folder) / "nope.apl") is None)
check("packager reads path", packager.output_path("x\nتم: /a/b/prog (12 كيلوبايت)\n") == "/a/b/prog")
check("packager no path", packager.output_path("فشل") is None)

# Learn: every lesson passes with its solution and fails with its starter code.
for lesson in learn.lessons():
    passed, _, output = learn.check(lesson, lesson["solution"])
    check("learn solution: " + lesson["id"], passed, output)
    check("learn starter fails: " + lesson["id"], not learn.check(lesson, lesson["start"])[0])
learn.save_progress({"hello"})
check("learn progress", learn.load_progress() == {"hello"})

# Projects: every template makes a project that runs.
with tempfile.TemporaryDirectory() as parent:
    for key in projects.TEMPLATES:
        made, message, folder = projects.create(key, "p_" + key, parent)
        check("projects create: " + key, made, message)
        if made:
            code, output = projects.run_project(folder)
            check("projects run: " + key, code == 0 and output.strip() != "", (code, output))
    check("projects bad name", not projects.create("blank", "../x", parent)[0])
    check("projects duplicate", not projects.create("blank", "p_blank", parent)[0])


# Profiler, Formatter, Tests.
from core.apps import profiler, formatter, tests_app  # noqa: E402
import tempfile as _tf  # noqa: E402
_d = Path(_tf.mkdtemp())
(_d / "p.apl").write_text("المتغير مجموع = 0\nلكل ن في range(2000):\n    مجموع += ن\nاطبع مجموع\n", encoding="utf-8")
_r = profiler.profile(_d / "p.apl")
check("profiler runs", _r["ok"] and _r["output"].strip() == "1999000", _r)
check("profiler counts hits", any(row[3] >= 2000 for row in _r["rows"]))
check("formatter trims", formatter.format_source("اطبع 1   \n\n\n\nاطبع 2") == "اطبع 1\n\nاطبع 2\n")
check("formatter counts", formatter.changed_lines("a \nb", "a\nb") == 1)
(_d / "اختبار_أ.apl").write_text("اطبع 1\n", encoding="utf-8")
_t = tests_app.run_tests(_d)
check("tests app parses", _t["passed"] is not None and _t["failed"] == 0, _t)

# Games, Store, Update.
from core.apps import games, store, updater  # noqa: E402
for _key, _game in games.GAMES.items():
    _code, _out = games.run_game(_game[2])
    check("game runs: " + _key, _code == 0 and _out.strip(), _out[-200:])
_items = store.catalogue(refresh=False)
check("store catalogue", len(_items) > 50)
check("store search", all("num" in i["name"].lower() or "num" in (i.get("title") or "").lower() for i in store.match(_items, "num")))
check("store empty search", len(store.match(_items, "")) == len(_items))
check("update parses", updater.parse_releases([{"tag_name": "v1", "body": "x"}, {"draft": True, "tag_name": "d"}, "x"]) == [("v1", "v1", "x", False)])
check("update version", bool(updater.current_version()))

# A real window, when this machine has a display.
from core.apps import gui  # noqa: E402
if gui.tk is not None and (os.environ.get("DISPLAY") or sys.platform in ("win32", "darwin")):
    env = dict(os.environ, APL_GUI="1", PYTHONUTF8="1")
    for app in ("studio", "playground", "debugger", "packager", "learn-app", "projects", "profiler", "formatter", "tests", "games", "store", "update-app", "doctor"):
        done = subprocess.run([sys.executable, str(ROOT / "apl.py"), app, "--selftest"], env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
        check("window opens: " + app, done.returncode == 0, done.stdout.decode("utf-8", "replace")[-300:])

sys.exit(1 if failures else 0)

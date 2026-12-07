"""Window apps: the shared toolkit helpers, the benchmark scoring and its test list."""
import os
import subprocess
import sys
import tempfile
import threading
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["APL_HOME"] = tempfile.mkdtemp(prefix="aplhome")

from core.apps import bench, bench_tests, common, gui  # noqa: E402

failures = []


def check(name, ok, detail=""):
    if not ok:
        failures.append(name)
        print("FAIL", name, detail)


# Arabic goes through shaping and reordering; plain text is untouched.
gui.STATE["visual"] = True
check("latin untouched", gui.ar("hello") == "hello")
check("arabic changed", gui.ar("مرحبا") != "مرحبا")
gui.STATE["visual"] = False
check("native mode untouched", gui.ar("مرحبا") == "مرحبا")
check("native: Arabic-first line untouched", gui.ar("(1) مرحبا Python") == "(1) مرحبا Python")
check("native: Latin-first line gets an RLM", gui.ar("Python لغة") == "\u200fPython لغة")
check("native: pure Latin untouched", gui.ar("Python") == "Python")

# The docs page keeps its library count and table equal to the catalogue.
from core.apps import docs as _docs  # noqa: E402
_page = "## المكتبات الرسمية (3)\n\nشرح\n\n| المكتبة | الريبو |\n|---|---|\n| a | [apl-a](https://github.com/AmmarBasha2011/apl-a) |\n\nباقي"
_live = _docs.with_live_libraries(_page, [{"name": "b", "repo": "AmmarBasha2011/apl-b"}, {"name": "a"}])
check("docs library count is live", "(2)" in _live and "| b | [apl-b](https://github.com/AmmarBasha2011/apl-b) |" in _live and "باقي" in _live and "(3)" not in _live, _live)
check("docs page without the section is untouched", _docs.with_live_libraries("نص عادي", [{"name": "a"}]) == "نص عادي")

# Platform default: Windows and macOS draw Arabic themselves, Linux needs pre-shaping.
import importlib, sys as _sys
_real, _env = _sys.platform, os.environ.pop("APL_BIDI", None)
try:
    for plat, want in (("win32", False), ("darwin", False), ("linux", True)):
        _sys.platform = plat
        importlib.reload(gui)
        check("bidi default on " + plat, gui.STATE["visual"] is want, str(gui.STATE))
finally:
    _sys.platform = _real
    if _env is not None:
        os.environ["APL_BIDI"] = _env
    importlib.reload(gui)

# Markdown blocks.
blocks = gui.parse_markdown("# عنوان\n\nنص **غامق** و`كود`\n\n```\nاطبع 1\n```\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n- بند\n")
kinds = [k for k, _ in blocks]
check("md kinds", kinds == ["h1", "p", "code", "table", "gap", "li"], kinds)
check("md inline stripped", ("p", "نص غامق وكود") in blocks or ("p", "نص غامق و كود") in blocks or any("غامق" in b and "**" not in b for k, b in blocks if k == "p"))

# Scoring.
check("points reference", bench.points(2.0, 2.0) == 1000.0)
check("points faster", bench.points(2.0, 1.0) == 2000.0)
check("geomean", abs(bench.geomean([1000, 4000]) - 2000) < 1e-6)
check("tier", bench.tier(100)[0] == "ضعيف" and bench.tier(5000)[0] == "خارق")
rows = [{"ok": True, "category": "loops", "py_points": 1000, "apl_points": 500, "ratio": 2.0, "py": 1, "apl": 2}]
summary = bench.summarize(rows, 0.1)
check("summary", round(summary["overall"]) == 707 and summary["passed"] == 1, summary)

# The test list: ids unique, categories known, reference covers everything,
# and the APL program prints what the Python program prints.
ids = [t[0] for t in bench_tests.TESTS]
check("unique ids", len(ids) == len(set(ids)))
check("many tests", len(ids) >= 30, len(ids))
cats = {k for k, _ in bench_tests.CATEGORIES}
check("known categories", all(t[1] in cats for t in bench_tests.TESTS))
check("reference complete", all(i in bench_tests.REFERENCE for i in ids))
os.environ["APL_NO_CACHE"] = "1"
with tempfile.TemporaryDirectory() as folder:
    for key, _, name, apl_source, py_source in bench_tests.TESTS:
        expected = bench.python_run(py_source)
        path = Path(folder) / ("t_" + key + ".apl")
        path.write_text(apl_source, encoding="utf-8")
        code, out = common.run_apl(["شغل", str(path)], timeout=120, cwd=folder)
        check("same answer: " + key, code == 0 and out.strip() == expected, (code, out[-200:], expected))

# wheel handling and cached layout
class _E:
    def __init__(self, delta=0, num=0):
        self.delta, self.num = delta, num
import sys as _sys
_real_platform = _sys.platform
try:
    _sys.platform = "win32"   # the maths depends on the OS: pin it so the test means the same everywhere
    check("wheel down on windows", gui.wheel_notches(_E(delta=-120)) == 1.0)
    check("wheel up on windows", gui.wheel_notches(_E(delta=120)) == -1.0)
    check("touchpad small delta is fractional", abs(gui.wheel_notches(_E(delta=-30))) < 1.0)
    _sys.platform = "darwin"
    check("wheel down on macOS", gui.wheel_notches(_E(delta=-3)) == 1.0)
finally:
    _sys.platform = _real_platform
check("x11 buttons", gui.wheel_notches(_E(num=4)) == -1.0 and gui.wheel_notches(_E(num=5)) == 1.0)
check("ar is cached", gui.ar("مرحبا hello") is gui.ar("مرحبا hello"))
# the benchmark runs in its own process and reports JSON lines
_events = []
_h = bench.start_worker(1, lambda k, p: _events.append(k))
import time as _t
_t0 = _t.time()
while "start" not in _events and _t.time() - _t0 < 30:
    _t.sleep(0.2)
_h.cancel()
check("benchmark worker process reports progress", "start" in _events, _events)

# High DPI: pixel sizes are multiplied, canvases keep answering in 96 dpi units.
if gui.tk is not None and (os.environ.get("DISPLAY") or sys.platform in ("win32", "darwin")):
    os.environ["APL_SCALE"] = "2"
    _root = gui.open_root("dpi")
    if _root is not None:
        check("dpi scale read", gui.SCALE["s"] == 2.0, gui.SCALE)
        _cv = gui.tk.Canvas(_root, width=100, height=50)
        _cv.pack()
        _root.update()
        check("canvas width scaled", int(_cv.cget("width")) == 200, _cv.cget("width"))
        check("canvas reports 96 dpi units", abs(_cv.winfo_width() - 100) <= 3, _cv.winfo_width())
        check("clip uses 96 dpi widths", len(gui.clip("x" * 200, gui.font(12), 100)) < 200)
        _root.destroy()
    del os.environ["APL_SCALE"]
    gui.SCALE["s"] = 1.0

# A background task still running when the window closes used to kill the process
# silently on macOS. The shell now waits a moment and says so, and the wait is
# short enough that closing the window never sits on the network.
check("no background work to wait for", gui.Shell.wait_workers(types.SimpleNamespace(_workers=[]), 0.05) == 0)
_busy = threading.Thread(target=lambda: time.sleep(0.6), daemon=True)
_busy.start()
_started = time.monotonic()
_left = gui.Shell.wait_workers(types.SimpleNamespace(_workers=[_busy]), 0.1)
_took = time.monotonic() - _started
check("a background task still running is reported", _left == 1, _left)
check("the wait for it is short", _took < 0.5, _took)
_quick = threading.Thread(target=lambda: time.sleep(0.02), daemon=True)
_quick.start()
check("a background task that finishes inside the wait is not reported",
      gui.Shell.wait_workers(types.SimpleNamespace(_workers=[_quick]), 1.0) == 0)

# A real window, when this machine has a display.
if gui.tk is not None and (os.environ.get("DISPLAY") or sys.platform in ("win32", "darwin")):
    env = dict(os.environ, APL_GUI="1", PYTHONUTF8="1")
    for app in ("docs", "libraries", "examples"):
        done = subprocess.run([sys.executable, str(ROOT / "apl.py"), app, "--selftest"], env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
        check("window opens: " + app, done.returncode == 0, done.stdout.decode("utf-8", "replace")[-300:])

sys.exit(1 if failures else 0)

"""APL Benchmark: how fast APL runs, and how fast this machine is.

Thirty small programs in seven groups. Each one is an APL program and the
Python program that does the same work and prints the same answer. Every
program runs a few times and the best time counts. The APL time includes
starting APL and translating the program (the cache is off), which is what a
first run costs.

The score: 1000 points is the reference machine. Every test turns its time
into points against the reference, and the score is the geometric mean of all
the tests, so one lucky or unlucky test can't move it much. There are three
scores: the machine (Python side), APL, and the overall number.

`عمار قياس` opens the window. `--cli` (or a terminal with no display) prints a
table instead. A number after it sets how many runs each test gets (1 to 10).
"""
import json
import math
import os
import platform
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from core.apps import bench_tests, common

HOME = Path(os.environ.get("APL_HOME", str(Path.home() / ".apl")))
HISTORY = HOME / "benchmark-history.json"

TIERS = [(250, "ضعيف", "#ff6b6b"), (500, "مقبول", "#f5b942"), (800, "جيد", "#c8e06b"),
         (1200, "قوي", "#3ddc97"), (1800, "ممتاز", "#6cb6ff"), (10 ** 9, "خارق", "#c792ea")]


def tier(score):
    for limit, name, colour in TIERS:
        if score < limit:
            return name, colour
    return TIERS[-1][1], TIERS[-1][2]


# ------------------------------------------------------------- machine info

def _cpu_name():
    try:
        if sys.platform == "win32":
            import winreg
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
            return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
        if sys.platform == "darwin":
            return subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True).strip()
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="replace").splitlines():
            if line.lower().startswith("model name"):
                return line.split(":", 1)[1].strip()
    except Exception:
        # No /proc on macOS or Windows, or unreadable: let the platform answer instead.
        pass
    return platform.processor() or platform.machine()


def _ram_gb():
    try:
        if sys.platform == "win32":
            import ctypes

            class Status(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                            ("avail", ctypes.c_ulonglong), ("pt", ctypes.c_ulonglong), ("pa", ctypes.c_ulonglong),
                            ("vt", ctypes.c_ulonglong), ("va", ctypes.c_ulonglong), ("ve", ctypes.c_ulonglong)]
            status = Status()
            status.length = ctypes.sizeof(Status)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
            return status.total / 2 ** 30
        if sys.platform == "darwin":
            return int(subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True)) / 2 ** 30
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal"):
                return int(line.split()[1]) / 2 ** 20
    except Exception:
        # No /proc/meminfo outside Linux: the caller reports memory as unknown.
        pass
    return None


def machine_info():
    ram = _ram_gb()
    return {
        "cpu": _cpu_name(),
        "cores": os.cpu_count() or 1,
        "ram": round(ram, 1) if ram else None,
        "os": "%s %s" % (platform.system(), platform.release()),
        "python": platform.python_version(),
        "arch": platform.machine(),
    }


# ------------------------------------------------------------------- timing

def best_of(fn, runs):
    best = None
    for _ in range(runs):
        start = time.perf_counter()
        fn()
        took = time.perf_counter() - start
        best = took if best is None or took < best else best
    return best


def python_run(source):
    import contextlib
    import io
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        exec(compile(source, "<py>", "exec"), {"__name__": "__bench__"})
    return buffer.getvalue().strip()


def python_time(source, runs):
    return best_of(lambda: python_run(source), runs)


def apl_time(source, runs, folder, name="bench.apl"):
    path = Path(folder) / name
    path.write_text(source, encoding="utf-8")
    result = {}

    def go():
        code, output = common.run_apl(["شغل", str(path)], timeout=180, cwd=folder)
        result["code"], result["out"] = code, output
    best = best_of(go, runs)
    return best, result.get("code"), (result.get("out") or "").strip()


def points(reference, took):
    if not reference or not took or took <= 0:
        return 0.0
    return 1000.0 * reference / took


def geomean(values):
    values = [v for v in values if v > 0]
    if not values:
        return 0.0
    return math.exp(sum(math.log(v) for v in values) / len(values))


def summarize(results, startup):
    """Totals and scores from the per-test results."""
    done = [r for r in results if r.get("ok")]
    machine = geomean([r["py_points"] for r in done])
    apl = geomean([r["apl_points"] for r in done])
    overall = geomean([r["py_points"] for r in done] + [r["apl_points"] for r in done])
    groups = {}
    for key, label in bench_tests.CATEGORIES:
        rows = [r for r in done if r["category"] == key]
        groups[key] = {
            "label": label,
            "machine": geomean([r["py_points"] for r in rows]),
            "apl": geomean([r["apl_points"] for r in rows]),
            "ratio": geomean([r["ratio"] for r in rows]),
            "count": len(rows),
        }
    ratios = [r["ratio"] for r in done]
    return {
        "overall": overall, "machine": machine, "apl": apl,
        "ratio": geomean(ratios),
        "best_ratio": min(ratios) if ratios else 0, "worst_ratio": max(ratios) if ratios else 0,
        "py_total": sum(r["py"] for r in done), "apl_total": sum(r["apl"] for r in done),
        "passed": len(done), "failed": len(results) - len(done), "startup": startup, "groups": groups,
    }


def run_all(runs, emit, cancel=None, only=None):
    """Run every test. emit(kind, payload) reports progress; returns (results, summary)."""
    os.environ["APL_NO_CACHE"] = "1"
    results = []
    tests = [t for t in bench_tests.TESTS if not only or t[0] in only]
    with tempfile.TemporaryDirectory() as folder:
        emit("phase", "جاري قياس زمن تشغيل APL الفاضي")
        startup, _, _ = apl_time("pass\n", max(2, runs), folder, "empty.apl")
        emit("startup", startup)
        for index, (key, category, name, apl_source, py_source) in enumerate(tests):
            if cancel and cancel.is_set():
                emit("cancelled", None)
                break
            emit("start", {"index": index, "name": name, "total": len(tests)})
            row = {"id": key, "category": category, "name": name, "index": index}
            try:
                py_out = python_run(py_source)
                py = python_time(py_source, runs)
                apl, code, output = apl_time(apl_source, runs, folder)
                ok = code == 0 and output == py_out
                row.update(py=py, apl=apl, net=max(apl - startup, 0.0), ratio=apl / py if py else 0.0, ok=ok,
                           error=None if ok else (output.splitlines()[-1] if output else "كود الخروج %s" % code),
                           py_points=points(bench_tests.REFERENCE.get(key, {}).get("py"), py),
                           apl_points=points(bench_tests.REFERENCE.get(key, {}).get("apl"), apl))
            except Exception as error:  # one broken test must not stop the run
                row.update(py=0.0, apl=0.0, net=0.0, ratio=0.0, ok=False, error=str(error),
                           py_points=0.0, apl_points=0.0)
            results.append(row)
            emit("result", row)
        summary = summarize(results, startup)
    emit("done", summary)
    return results, summary


def load_history():
    try:
        return json.loads(HISTORY.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def save_run(info, results, summary, runs):
    entry = {"when": time.strftime("%Y-%m-%d %H:%M"), "runs": runs, "machine": info,
             "overall": summary["overall"], "machine_score": summary["machine"], "apl_score": summary["apl"],
             "ratio": summary["ratio"], "tests": [{k: r.get(k) for k in ("id", "py", "apl", "ok")} for r in results]}
    history = load_history()
    history.append(entry)
    try:
        HOME.mkdir(parents=True, exist_ok=True)
        HISTORY.write_text(json.dumps(history[-30:], ensure_ascii=False), encoding="utf-8")
    except OSError:
        # A read-only home must not fail the benchmark run; history is a convenience.
        pass
    return entry


def report_text(info, results, summary, runs):
    """The whole result as plain text, for copying."""
    name, _ = tier(summary["overall"])
    lines = ["APL Benchmark", "=" * 60,
             "المعالج: %s (%d نواة)" % (info["cpu"], info["cores"]),
             "الذاكرة: %s جيجا | النظام: %s | Python %s" % (info["ram"], info["os"], info["python"]),
             "محاولات لكل اختبار: %d" % runs, "",
             "%-34s %9s %9s %7s %7s" % ("الاختبار", "APL (ث)", "Python (ث)", "النسبة", "نقاط"), "-" * 72]
    for r in results:
        if r.get("ok"):
            lines.append("%-34s %9.3f %9.3f %6.1fx %7.0f" % (r["name"], r["apl"], r["py"], r["ratio"],
                                                            math.sqrt(r["py_points"] * r["apl_points"])))
        else:
            lines.append("%-34s فشل: %s" % (r["name"], r.get("error")))
    lines += ["", "نقاط الجهاز (Python): %.0f" % summary["machine"], "نقاط APL: %.0f" % summary["apl"],
              "النقاط النهائية: %.0f  (%s)" % (summary["overall"], name),
              "متوسط نسبة APL ÷ Python: %.2fx" % summary["ratio"], "1000 نقطة = جهاز المقارنة."]
    return "\n".join(lines)


# -------------------------------------------------------------------- CLI

#: الأساس اللي بوابة الأداء بتقارن بيه. النسبة (APL ÷ Python) هي اللي بتتحفظ،
#: مش الوقت الخام: النسبة بتتقاس على نفس الجهاز في نفس اللحظة، فمقارنتها عبر
#: أجهزة مختلفة (رنر الـCI وجهاز المطوّر) معناها لسه موجود.
BASELINE_VERSION = 1


def baseline_from_results(results):
    """ملف أساس من نتايج قياس: اختبار -> نسبته."""
    rows = []
    for row in results:
        if not row.get("ok") or not row.get("ratio"):
            continue
        rows.append({"id": row["id"], "name": row["name"], "ratio": row["ratio"]})
    return {"version": BASELINE_VERSION, "tests": rows}


def load_baseline(path):
    """يقرا ملف الأساس، وبيرجّع {id: ratio}. ملف مش موجود = {}."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    rows = data.get("tests") if isinstance(data, dict) else data
    baseline = {}
    for row in rows or []:
        if isinstance(row, dict) and row.get("id") and row.get("ratio"):
            baseline[row["id"]] = float(row["ratio"])
    return baseline


def gate(results, baseline, limit=0.20):
    """بوابة الأداء: (بطيء، جديد). البطيء = نسبة اتسوأت أكتر من `limit`."""
    slow, fresh = [], []
    for row in results:
        if not row.get("ok") or not row.get("ratio"):
            continue
        before = baseline.get(row.get("id"))
        if not before:
            fresh.append(row["name"])
            continue
        change = (row["ratio"] - before) / before
        if change > limit:
            slow.append({"id": row["id"], "name": row["name"], "before": before,
                         "now": row["ratio"], "change": change})
    slow.sort(key=lambda item: item["change"], reverse=True)
    return slow, fresh


def compare_with_previous(results, previous):
    """Per test: how much slower or faster than the last saved run, on the same machine."""
    if not previous:
        return []
    before = {row.get("id"): row for row in previous.get("tests") or []}
    changes = []
    for row in results:
        old = before.get(row.get("id"))
        if not old or not row.get("ok") or not old.get("apl"):
            continue
        change = (row["apl"] - old["apl"]) / old["apl"]
        changes.append({"id": row["id"], "name": row["name"], "before": old["apl"],
                        "now": row["apl"], "change": change})
    changes.sort(key=lambda item: item["change"], reverse=True)
    return changes


def run_cli(runs, as_json=False, compare=False, baseline_path=None,
            limit=0.20, write_baseline=None, only=None):
    info = machine_info()
    quiet = as_json
    say = (lambda *args, **kwargs: None) if quiet else print
    say("APL Benchmark: أحسن وقت من %d محاولات لكل اختبار" % runs)
    say("المعالج: %s (%d نواة) | الذاكرة: %s جيجا | %s | Python %s\n"
          % (info["cpu"], info["cores"], info["ram"], info["os"], info["python"]))
    say("%-38s %10s %10s %8s %7s" % ("الاختبار", "APL (ث)", "Python (ث)", "النسبة", "نقاط"))

    def emit(kind, payload):
        if kind == "result" and not quiet:
            if payload["ok"]:
                print("%-38s %10.3f %10.3f %7.1fx %7.0f" % (payload["name"], payload["apl"], payload["py"],
                                                            payload["ratio"], math.sqrt(payload["py_points"] * payload["apl_points"])),
                      flush=True)
            else:
                print("%-38s فشل: %s" % (payload["name"], payload.get("error")), flush=True)
    results, summary = run_all(runs, emit, only=only)
    name, _ = tier(summary["overall"])
    history = load_history()
    previous = history[-1] if history else None
    changes = compare_with_previous(results, previous) if compare else []
    if as_json:
        payload = {
            "machine": info, "runs": runs, "summary": summary,
            "tests": [{k: row.get(k) for k in ("id", "category", "name", "py", "apl", "net", "ratio", "ok", "error")}
                      for row in results],
        }
        if compare:
            payload["previous_when"] = (previous or {}).get("when")
            payload["changes"] = changes
        # JSON for a program to read: skip the Arabic console wrapper, which adds
        # direction marks and would break every parser.
        stream = getattr(sys.stdout, "_inner", sys.stdout)
        stream.write(json.dumps(payload, ensure_ascii=False) + "\n")
        stream.flush()
        save_run(info, results, summary, runs)
        return 1 if summary["failed"] else 0
    say("\nنقاط الجهاز (Python): %.0f" % summary["machine"])
    say("نقاط APL: %.0f" % summary["apl"])
    say("النقاط النهائية: %.0f  (%s)" % (summary["overall"], name))
    say("متوسط النسبة: APL ÷ Python = %.2fx. وقت APL فيه بدء البرنامج وترجمته." % summary["ratio"])
    say("1000 نقطة = جهاز المقارنة. الأرقام بتتغير من جهاز لجهاز، وهي للمقارنة مش معيار رسمي.")
    if compare:
        if not previous:
            print("مفيش قياس قديم محفوظ للمقارنة. ده أول قياس.")
        else:
            print("\nالمقارنة بآخر قياس (%s):" % previous.get("when"))
            slower = [c for c in changes if c["change"] > 0.20]
            faster = [c for c in changes if c["change"] < -0.20]
            for item in slower:
                print("  أبطأ: %-30s %.3f ← %.3f (%+.0f%%)" % (item["name"], item["now"], item["before"],
                                                              item["change"] * 100))
            for item in faster:
                print("  أسرع: %-30s %.3f ← %.3f (%+.0f%%)" % (item["name"], item["now"], item["before"],
                                                              item["change"] * 100))
            if not slower and not faster:
                print("  مفيش فرق أكتر من 20% في أي اختبار.")
    if write_baseline:
        payload = baseline_from_results(results)
        payload["when"] = time.strftime("%Y-%m-%d %H:%M")
        payload["machine"] = {"cpu": info["cpu"], "cores": info["cores"], "os": info["os"]}
        try:
            Path(write_baseline).parent.mkdir(parents=True, exist_ok=True)
            Path(write_baseline).write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n",
                                            encoding="utf-8")
            print("الأساس اتكتب في %s (%d اختبار)" % (write_baseline, len(payload["tests"])))
        except OSError as error:
            print("مش قادر أكتب الأساس: %s" % error)
            return 2
    save_run(info, results, summary, runs)
    if baseline_path:
        baseline = load_baseline(baseline_path)
        if not baseline:
            print("مفيش أساس في %s، فالبوابة مش هتقارن." % baseline_path)
        else:
            slow, fresh = gate(results, baseline, limit)
            print("\nبوابة الأداء (أساس: %s، الحد %d%%):" % (baseline_path, round(limit * 100)))
            for item in slow:
                print("  أبطأ: %-30s %.2fx ← %.2fx (%+.0f%%)"
                      % (item["name"], item["now"], item["before"], item["change"] * 100))
            for name in fresh:
                print("  جديد مش في الأساس: %s" % name)
            if slow:
                print("  فشلت: %d اختبار بطّأ أكتر من %d%%." % (len(slow), round(limit * 100)))
                return 1
            print("  عدّت: مفيش اختبار بطّأ أكتر من %d%%." % round(limit * 100))
    return 1 if summary["failed"] else 0


def clock_text(seconds):
    seconds = int(max(0, seconds))
    return "%d:%02d" % (seconds // 60, seconds % 60)


def run_worker(runs):
    """Headless: run every test and print one JSON event per line (the window reads them)."""
    def emit(kind, payload):
        sys.stdout.write(json.dumps([kind, payload], ensure_ascii=False) + "\n")
        sys.stdout.flush()
    run_all(runs, emit)
    return 0


def start_worker(runs, on_event):
    """Run the benchmark in its own process so the window never shares a lock with it.
    Returns an object with cancel(). on_event(kind, payload) is called from a reader thread."""
    command = common.apl_command() + ["benchmark", "--worker", str(runs)]
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    proc = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            env=common.child_env(), creationflags=flags)
    state = {"cancelled": False, "done": False}

    def read():
        for raw in proc.stdout:
            try:
                kind, payload = json.loads(raw.decode("utf-8"))
            except ValueError:
                continue
            if kind == "done":
                state["done"] = True
            on_event(kind, payload)
        proc.wait()
        if not state["done"]:
            on_event("cancelled" if state["cancelled"] else "failed", None)

    threading.Thread(target=read, daemon=True).start()

    class Handle:
        def cancel(self):
            state["cancelled"] = True
            try:
                proc.kill()
            except OSError:
                # The process already exited between the check and the kill.
                pass
    return Handle()


def run(argv):
    from core.apps import gui
    runs = 3
    for item in argv:
        if item.isdigit():
            runs = max(1, min(int(item), 10))
    if "--worker" in argv:
        return run_worker(runs)
    as_json = "--json" in argv
    compare = "--قارن" in argv or "--compare" in argv
    baseline_path = None
    write_baseline = None
    limit = 0.20
    for flag in ("--أساس", "--baseline"):
        if flag in argv and argv.index(flag) + 1 < len(argv):
            baseline_path = argv[argv.index(flag) + 1]
    for flag in ("--اكتب-الأساس", "--write-baseline"):
        if flag in argv and argv.index(flag) + 1 < len(argv):
            write_baseline = argv[argv.index(flag) + 1]
    only = None
    for flag in ("--فقط", "--only"):
        if flag in argv and argv.index(flag) + 1 < len(argv):
            only = {piece.strip() for piece in argv[argv.index(flag) + 1].replace("،", ",").split(",")
                    if piece.strip()}
    for flag in ("--حد", "--limit"):
        if flag in argv and argv.index(flag) + 1 < len(argv):
            try:
                limit = max(0.0, float(argv[argv.index(flag) + 1]) / 100.0)
            except ValueError:
                print("الحد لازم يكون رقم بالنسبة المئوية. مثال: --حد 20")
                return 2
    if not as_json and "--cli" not in argv and gui.available():
        code = run_gui(argv, runs)
        if code is not None:
            return code
    return run_cli(runs, as_json=as_json, compare=compare, baseline_path=baseline_path,
                   limit=limit, write_baseline=write_baseline, only=only)


# -------------------------------------------------------------------- GUI

def run_gui(argv, runs):
    from core.apps import gui
    root = gui.open_root("APL Benchmark", (1280, 820))
    if root is None:
        return None
    import tkinter as tk
    from tkinter import filedialog
    P = gui.PAL
    shell = gui.Shell(root, "قياس أداء APL", "اختبار الجهاز وسرعة اللغة، وفي الآخر نقاط", "APL")
    info = machine_info()
    state = {"runs": runs, "rows": [], "running": False, "summary": None, "cancel": None, "results": [],
             "shown": 0.0, "target": 0.0, "colour": P["accent"], "label": "", "progress": 0.0, "current": ""}

    right = tk.Frame(shell.body, bg=P["panel"], width=360)
    right.pack(side="right", fill="y")
    right.pack_propagate(False)
    tk.Frame(shell.body, bg=P["line"], width=1).pack(side="right", fill="y")
    main = tk.Frame(shell.body, bg=P["bg"])
    main.pack(side="left", fill="both", expand=True)

    # ---- top: gauge and score cards
    top = tk.Frame(main, bg=P["bg"])
    top.pack(fill="x", padx=22, pady=(18, 8))
    gauge = tk.Canvas(top, width=300, height=210, bg=P["bg"], highlightthickness=0)
    gauge.pack(side="right")
    cards = tk.Frame(top, bg=P["bg"])
    cards.pack(side="left", fill="both", expand=True, padx=(0, 18))
    stat_vars = {}

    def stat(parent, key, title, row, col):
        box = gui.card(parent)
        box.grid(row=row, column=col, sticky="nsew", padx=5, pady=5)
        value = gui.Label(box, "—", 20, "bold", color=P["ink"], bg=P["card"], anchor="e", kind="mono", padx=14, pady=0)
        value.pack(fill="x", pady=(10, 0))
        caption = gui.Label(box, title, 10, color=P["muted"], bg=P["card"], anchor="e", padx=14)
        caption.pack(fill="x", pady=(0, 10))
        stat_vars[key] = value
        shell.register(caption)

    for c in range(3):
        cards.grid_columnconfigure(c, weight=1, uniform="s")
    stat(cards, "machine", "نقاط الجهاز (Python)", 0, 2)
    stat(cards, "apl", "نقاط APL", 0, 1)
    stat(cards, "ratio", "متوسط APL ÷ Python", 0, 0)
    stat(cards, "tests", "اختبارات ناجحة", 1, 2)
    stat(cards, "time", "وقت التشغيل", 1, 1)
    stat(cards, "startup", "زمن بدء APL (ث)", 1, 0)

    def draw_gauge():
        g = gauge
        g.delete("all")
        cx, cy, r = 150, 118, 92
        g.create_arc(cx - r, cy - r, cx + r, cy + r, start=-30, extent=240, style="arc", width=14, outline=P["line"])
        frac = max(0.0, min(1.0, state["shown"] / 2000.0))
        if frac > 0:
            g.create_arc(cx - r, cy - r, cx + r, cy + r, start=210, extent=-240 * frac, style="arc", width=14,
                         outline=state["colour"])
        g.create_text(cx, cy - 6, text="%d" % round(state["shown"]) if state["summary"] or state["shown"] else "0",
                      fill=P["ink"], font=gui.font(38, "bold", "mono"))
        g.create_text(cx, cy + 36, text=gui.ar(state["label"] or "جاهز للقياس"), fill=state["colour"],
                      font=gui.font(14, "bold"))
        g.create_text(cx, 198, text=gui.ar("النقاط النهائية  ·  1000 = جهاز المقارنة"), fill=P["muted"], font=gui.font(9))

    def animate():
        diff = state["target"] - state["shown"]
        if abs(diff) > 0.5:
            state["shown"] += diff * 0.12 + (1 if diff > 0 else -1) * 0.5
            draw_gauge()
            root.after(30, animate)
        else:
            state["shown"] = state["target"]
            draw_gauge()

    # ---- control bar
    bar = tk.Frame(main, bg=P["bg"])
    bar.pack(fill="x", padx=22, pady=(4, 6))
    start_btn = gui.Btn(bar, "ابدأ القياس", lambda: toggle(), "accent", 13, padx=28, pady=9)
    start_btn.pack(side="right")
    chips = {}

    def set_runs(n):
        if state["running"]:
            return
        state["runs"] = n
        for k, b in chips.items():
            b.configure(fg=P["accent"] if k == n else P["ink"])
    for n, text in ((5, "دقيق"), (3, "عادي"), (1, "سريع")):
        b = gui.Btn(bar, "%s (%d)" % (text, n), lambda k=n: set_runs(k), "chip", 10, padx=12, pady=6)
        b.pack(side="right", padx=(8, 0))
        chips[n] = b
    shell.register(start_btn, *chips.values())
    progress = tk.Canvas(bar, height=10, bg=P["bg"], highlightthickness=0)
    progress.pack(side="left", fill="x", expand=True, padx=(0, 16), pady=14)
    current = gui.Label(main, "", 11, color=P["muted"], anchor="e")
    current.pack(fill="x", padx=24)
    shell.register(current)

    def draw_progress():
        progress.delete("all")
        w = max(progress.winfo_width(), 10)
        progress.create_rectangle(0, 2, w, 8, fill=P["line"], outline="")
        progress.create_rectangle(w - w * state["progress"], 2, w, 8, fill=P["accent"], outline="")
    progress.bind("<Configure>", lambda e: draw_progress())

    # ---- results list
    head = tk.Frame(main, bg=P["bg"])
    head.pack(fill="x", padx=24, pady=(10, 0))
    for text, anchor_side in (("الاختبار", "right"),):
        gui.Label(head, text, 10, "bold", color=P["muted"], anchor="e").pack(side=anchor_side)
    gui.Label(head, "النسبة      نقاط", 10, "bold", color=P["muted"], anchor="w").pack(side="left")

    def draw_result(c, row, y, w, h, selected):
        c.create_rectangle(8, y + 3, w - 8, y + h - 3, fill=P["card"], outline=P["line"])
        label = dict(bench_tests.CATEGORIES).get(row["category"], "")
        c.create_text(w - 20, y + 12, text=gui.ar(label), fill=P["muted"], anchor="e", font=gui.font(8))
        if row.get("pending"):
            c.create_text(w - 20, y + 30, text=gui.ar(gui.clip(row["name"], gui.font(11), w - 200)),
                          fill=P["muted"], anchor="e", font=gui.font(11))
            if row.get("running"):
                c.create_text(24, y + h / 2, text=gui.ar("بيشتغل..."), fill=P["accent"], anchor="w", font=gui.font(10, "bold"))
            return
        c.create_text(w - 20, y + 30, text=gui.ar(gui.clip(row["name"], gui.font(11, "bold"), w - 500)),
                      fill=P["ink"], anchor="e", font=gui.font(11, "bold"))
        if not row["ok"]:
            c.create_text(24, y + h / 2, text=gui.ar("فشل: " + gui.clip(str(row.get("error")), gui.font(9), 200)),
                          fill=P["bad"], anchor="w", font=gui.font(9))
            return
        score = math.sqrt(row["py_points"] * row["apl_points"])
        c.create_text(24, y + h / 2, text="%.1fx" % row["ratio"], fill=P["warn"] if row["ratio"] > 2.5 else P["accent"],
                      anchor="w", font=gui.font(12, "bold", "mono"))
        c.create_text(86, y + h / 2, text="%d" % score, fill=P["blue"], anchor="w", font=gui.font(12, "bold", "mono"))
        c.create_text(150, y + 14, text="APL %.3f ث" % row["apl"], fill=P["accent"], anchor="w", font=gui.font(9, kind="mono"))
        c.create_text(150, y + 32, text="Python %.3f ث" % row["py"], fill=P["muted"], anchor="w", font=gui.font(9, kind="mono"))
        full = 150
        longest = max(row["apl"], row["py"], 1e-9)
        c.create_rectangle(290, y + 12, 290 + full * row["apl"] / longest, y + 20, fill=P["accent"], outline="")
        c.create_rectangle(290, y + 28, 290 + full * row["py"] / longest, y + 36, fill=P["line"], outline="")

    vlist = gui.VirtualList(main, lambda item: None, draw_result)
    vlist.ROW = 46
    vlist.pack(fill="both", expand=True, padx=(10, 0), pady=(4, 8))

    # ---- right panel: machine, groups, history
    def section(title):
        gui.Label(right, title, 12, "bold", color=P["accent"], bg=P["panel"], anchor="e", padx=18).pack(fill="x", pady=(16, 4))

    section("جهازك")
    ram = ("%s جيجا" % info["ram"]) if info["ram"] else "غير معروف"
    machine_lines = [("المعالج", info["cpu"]), ("الأنوية", str(info["cores"])), ("الذاكرة", ram),
                     ("النظام", info["os"]), ("Python", info["python"])]
    for key, val in machine_lines:
        line = tk.Frame(right, bg=P["panel"])
        line.pack(fill="x", padx=18, pady=1)
        gui.Label(line, key, 10, color=P["muted"], bg=P["panel"], anchor="e").pack(side="right")
        tk.Label(line, text=gui.ar(gui.clip(val, gui.font(10), 210)) if gui.has_arabic(val) else gui.clip(val, gui.font(10), 210),
                 bg=P["panel"], fg=P["ink"], font=gui.font(10), anchor="w").pack(side="left")
    section("نتيجة كل مجموعة")
    groups_canvas = tk.Canvas(right, bg=P["panel"], highlightthickness=0, height=250)
    groups_canvas.pack(fill="x", padx=14)
    section("القياسات السابقة")
    history_canvas = tk.Canvas(right, bg=P["panel"], highlightthickness=0)
    history_canvas.pack(fill="both", expand=True, padx=14, pady=(0, 10))

    def draw_groups():
        c = groups_canvas
        c.delete("all")
        w = max(c.winfo_width(), 200)
        summary = state["summary"]
        for i, (key, label) in enumerate(bench_tests.CATEGORIES):
            y = 8 + i * 34
            c.create_text(w - 4, y + 6, text=gui.ar(label), fill=P["ink"], anchor="e", font=gui.font(10))
            value = summary["groups"][key]["apl"] if summary else 0
            frac = max(0.0, min(1.0, value / 2000.0))
            c.create_rectangle(4, y + 20, w - 4, y + 26, fill=P["line"], outline="")
            if frac:
                c.create_rectangle(w - 4 - (w - 8) * frac, y + 20, w - 4, y + 26, fill=P["accent"], outline="")
            c.create_text(4, y + 6, text="%d" % value if summary else "—", fill=P["blue"], anchor="w",
                          font=gui.font(10, "bold", "mono"))
    groups_canvas.bind("<Configure>", lambda e: draw_groups())

    def draw_history():
        c = history_canvas
        c.delete("all")
        w = max(c.winfo_width(), 200)
        hist = load_history()[-8:][::-1]
        if not hist:
            c.create_text(w - 4, 14, text=gui.ar("لسه مفيش قياسات"), fill=P["muted"], anchor="e", font=gui.font(10))
        for i, entry in enumerate(hist):
            y = 6 + i * 30
            name, colour = tier(entry["overall"])
            c.create_text(w - 4, y + 8, text=entry["when"], fill=P["muted"], anchor="e", font=gui.font(9, kind="mono"))
            c.create_text(4, y + 8, text="%d  %s" % (entry["overall"], gui.ar(name)), fill=colour, anchor="w",
                          font=gui.font(10, "bold"))
    history_canvas.bind("<Configure>", lambda e: draw_history())

    # ---- running
    def emit(kind, payload):
        shell.post(lambda: on_event(kind, payload))

    clock = {"start": 0.0}

    def on_event(kind, payload):
        if kind == "phase":
            current.set(payload)
        elif kind == "startup":
            stat_vars["startup"].set("%.3f" % payload)
        elif kind == "start":
            i = payload["index"]
            for r in state["rows"]:
                r["running"] = False
            state["rows"][i]["running"] = True
            spent = time.time() - clock["start"]
            eta = (" · باقي حوالي %s" % clock_text(spent / i * (payload["total"] - i))) if i >= 2 else ""
            current.set("بيقيس: %s   (%d من %d)%s" % (payload["name"], i + 1, payload["total"], eta))
            state["progress"] = i / payload["total"]
            draw_progress()
            vlist.redraw()
        elif kind == "result":
            state["rows"][payload["index"]] = dict(payload)
            done = [r for r in state["rows"] if not r.get("pending") and r.get("ok")]
            partial = summarize([r for r in state["rows"] if not r.get("pending")], 0)
            state["target"] = partial["overall"]
            name, colour = tier(partial["overall"])
            state["colour"], state["label"] = colour, name
            stat_vars["machine"].set("%d" % partial["machine"])
            stat_vars["apl"].set("%d" % partial["apl"])
            stat_vars["ratio"].set("%.2fx" % partial["ratio"])
            stat_vars["tests"].set("%d / %d" % (len(done), len(state["rows"])))
            stat_vars["time"].set("%d ث" % (time.time() - clock["start"]))
            animate()
            vlist.redraw()
        elif kind == "cancelled":
            current.set("اتوقف القياس")
            finish_cancelled()
        elif kind == "failed":
            current.set("القياس وقف فجأة. جرّب تاني")
            finish_cancelled()
        elif kind == "done":
            finish(payload)

    def finish_cancelled():
        state["running"] = False
        state["worker"] = None
        start_btn.set_text("قيس تاني")
        for b in chips.values():
            b.set_enabled(True)

    def finish(summary):
        state["running"] = False
        state["summary"] = summary
        state["progress"] = 1.0
        draw_progress()
        name, colour = tier(summary["overall"])
        state["target"], state["colour"], state["label"] = summary["overall"], colour, name
        animate()
        start_btn.set_text("قيس تاني")
        for b in chips.values():
            b.set_enabled(True)
        stat_vars["time"].set("%d ث" % (time.time() - clock["start"]))
        results = [r for r in state["rows"] if not r.get("pending")]
        state["results"] = results
        if results and not (state["cancel"] and state["cancel"].is_set()):
            save_run(info, results, summary, state["runs"])
            current.set("خلص. جهازك جاب %d نقطة (%s)" % (summary["overall"], name))
            shell.say("اتحفظت النتيجة في سجل القياسات")
        draw_groups()
        draw_history()
        save_btn.pack(side="left", padx=4, before=progress)
        copy_btn.pack(side="left", padx=4, before=progress)
        if "--selftest" in argv:
            root.after(500, root.destroy)

    def toggle():
        if state["running"]:
            state["cancel"].set()
            if state.get("worker"):
                state["worker"].cancel()
            start_btn.set_text("بيوقف...")
            return
        state["running"] = True
        state["summary"] = None
        state["cancel"] = threading.Event()
        state["rows"] = [{"id": t[0], "category": t[1], "name": t[2], "pending": True, "index": i}
                         for i, t in enumerate(bench_tests.TESTS)]
        state["target"], state["shown"], state["label"], state["colour"] = 0.0, 0.0, "بيقيس...", P["accent"]
        draw_gauge()
        draw_groups()
        vlist.set_items(state["rows"])
        for key in stat_vars:
            stat_vars[key].set("—")
        clock["start"] = time.time()
        start_btn.set_text("إيقاف")
        for b in chips.values():
            b.set_enabled(False)
        save_btn.pack_forget()
        copy_btn.pack_forget()
        cancel, runs_now = state["cancel"], state["runs"]
        state["worker"] = start_worker(runs_now, emit)
        tick()

    def tick():
        if state["running"]:
            stat_vars["time"].set("%d ث" % (time.time() - clock["start"]))
            root.after(1000, tick)

    def copy_report():
        if state["summary"]:
            gui.copy_text(root, report_text(info, state["results"], state["summary"], state["runs"]))
            shell.say("اتنسخ التقرير")

    def save_report():
        if not state["summary"]:
            return
        path = filedialog.asksaveasfilename(defaultextension=".txt", initialfile="apl-benchmark.txt",
                                            filetypes=[("نص", "*.txt"), ("JSON", "*.json")])
        if not path:
            return
        if path.endswith(".json"):
            Path(path).write_text(json.dumps({"machine": info, "summary": state["summary"], "tests": state["results"]},
                                             ensure_ascii=False, indent=2), encoding="utf-8")
        else:
            Path(path).write_text(report_text(info, state["results"], state["summary"], state["runs"]), encoding="utf-8")
        shell.say("اتحفظ في " + path)

    copy_btn = gui.Btn(bar, "نسخ التقرير", copy_report)
    save_btn = gui.Btn(bar, "حفظ التقرير", save_report)
    shell.register(copy_btn, save_btn)
    set_runs(state["runs"])
    state["rows"] = [{"id": t[0], "category": t[1], "name": t[2], "pending": True, "index": i}
                     for i, t in enumerate(bench_tests.TESTS)]
    vlist.set_items(state["rows"])
    draw_gauge()
    draw_groups()
    draw_history()
    shell.say("اضغط «ابدأ القياس». بيشتغل %d اختبار، وبياخد بضع دقايق" % len(bench_tests.TESTS))
    if "--selftest" in argv or os.environ.get("APL_DEMO"):
        root.after(600, toggle)
    return shell.run(False)

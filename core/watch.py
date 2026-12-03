"""`عمار شغل ملف.apl --راقب`: run the program again every time it (or a .apl file
next to it) changes. Each run is a fresh process, so no state leaks between runs."""
import subprocess
import sys
import time
from pathlib import Path


def watched_files(program):
    """The program and every .apl file in its folder (what it may import)."""
    program = Path(program).resolve()
    files = {program}
    try:
        files.update(p for p in program.parent.glob("*.apl"))
        for extra in ("apl.toml",):
            if (program.parent / extra).is_file():
                files.add(program.parent / extra)
    except OSError:
        # مقصود: الخطأ هنا مش مؤثر، فبنكمّل من غير ما نوقف البرنامج.
        pass
    return files


def snapshot(program):
    """{path: mtime_ns} for the watched files."""
    state = {}
    for path in watched_files(program):
        try:
            state[str(path)] = path.stat().st_mtime_ns
        except OSError:
            state[str(path)] = None
    return state


def child_command(program, args):
    if getattr(sys, "frozen", False):
        return [sys.executable, "شغل", str(program), *args]
    root = Path(__file__).resolve().parent.parent
    return [sys.executable, str(root / "apl.py"), "شغل", str(program), *args]


def run_once(program, args):
    return subprocess.run(child_command(program, args)).returncode


def watch(program, args=(), run=run_once, poll=0.4, max_runs=None, sleep=time.sleep, say=print):
    """Run, then wait for a change, again and again. Returns the number of runs.

    `max_runs` ends the loop (used by tests); Ctrl+C ends it for a person.
    """
    runs = 0
    try:
        while True:
            say("─── بيشغّل %s ───" % Path(program).name)
            before = snapshot(program)
            code = run(program, list(args))
            runs += 1
            say("─── خلص (رمز %s). براقب التغييرات، Ctrl+C للإيقاف ───" % code)
            if max_runs is not None and runs >= max_runs:
                return runs
            while snapshot(program) == before:
                sleep(poll)
    except KeyboardInterrupt:
        say("اتوقفت المراقبة.")
        return runs

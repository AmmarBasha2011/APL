#!/usr/bin/env python3
"""Start every companion app from a built executable and check that it answers.

    python tools/smoke_apps.py path/to/apl[.exe] [docs-snapshot-folder]

Exit code 0 only when the REPL, Benchmark, Terminal, Docs, Libraries and
Examples all behave. Used by the build workflow on Windows and Linux.
"""
import json
import os
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

# The console on a Windows runner is cp1252, and every failure detail here is
# Arabic: printing one used to die with UnicodeEncodeError and hide the name of
# the app that actually failed. Force UTF-8 once, for the whole run.
for stream in (sys.stdout, sys.stderr):
    try:
        stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        # Some streams cannot be reconfigured (a plain file, an old console);
        # printing still works there, so this is not a failure worth raising.
        pass

EXE = os.path.abspath(sys.argv[1])
ENV = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8", BROWSER="true",
           APL_HOME=tempfile.mkdtemp(prefix="aplhome"))
failures = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:300]), flush=True)
    if not ok:
        failures.append(name)


def fetch(url, data=None, cookie=None):
    request = urllib.request.Request(url, data=data, headers={"Cookie": cookie} if cookie else {})
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read().decode("utf-8"), response.headers.get("Set-Cookie")


def start(name, timeout=120):
    """Start an app and wait for the URL it prints.

    The lines are read on a thread: a bare readline() blocks past the deadline,
    so an app that says nothing used to hang this step for a quarter of an hour
    instead of failing in two minutes with the reason.
    """
    proc = subprocess.Popen([EXE, name], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            env=ENV, cwd=ENV["APL_HOME"])
    lines = queue.Queue()

    def pump():
        for raw in iter(proc.stdout.readline, b""):
            lines.put(raw)
        lines.put(None)

    threading.Thread(target=pump, daemon=True).start()
    url = None
    deadline = time.time() + timeout
    seen = ""
    while url is None:
        remaining = deadline - time.time()
        if remaining <= 0:
            break
        try:
            raw = lines.get(timeout=remaining)
        except queue.Empty:
            break
        if raw is None:
            break
        line = raw.decode("utf-8", "replace")
        seen += line
        match = re.search(r"http://127\.0\.0\.1:\d+/\S*", line)
        if match:
            url = match.group(0)
    return proc, url, seen


def stop(proc):
    proc.kill()
    proc.wait()


# REPL: pipe two lines in, expect the answer.
done = subprocess.run([EXE, "repl"], input="اطبع 20 + 22\nخروج\n".encode("utf-8"),
                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=ENV, timeout=60)
check("repl", b"42" in done.stdout, done.stdout.decode("utf-8", "replace"))

# Benchmark.
done = subprocess.run([EXE, "benchmark", "1"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                      env=ENV, timeout=600)
text = done.stdout.decode("utf-8", "replace")
check("benchmark", done.returncode == 0 and "Python" in text, text[-300:])

# Terminal: a command-line program; feed it lines on stdin.
done = subprocess.run([EXE, "terminal"], input="echo مرحبا\napl نسخة\n= اطبع 20 + 22\nexit\n".encode("utf-8"),
                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=ENV, timeout=120)
text = done.stdout.decode("utf-8", "replace")
check("terminal runs Arabic", "مرحبا" in text, text)
check("terminal finds apl", "APL" in text, text)
check("terminal runs APL code", "42" in text, text)

# Docs and Libraries.
for name in ("docs", "libraries"):
    proc, url, seen = start(name)
    try:
        check(name + " starts", url is not None, seen)
        if url:
            body, _ = fetch(url)
            check(name + " page", "<h1>" in body, body[:200])
            check(name + " offline or synced", "اتصال" in seen or "متصل" in seen, seen)
    finally:
        stop(proc)

# Examples.
proc, url, seen = start("examples")
try:
    check("examples starts", url is not None, seen)
    if url:
        base = url.split("?")[0]
        _, cookie = fetch(url)
        cookie = cookie.split(";")[0]
        data = json.loads(fetch(base + "api/list?q=", cookie=cookie)[0])
        check("examples list", data["total"] > 0, data)
        if data["items"]:
            name = urllib.request.quote(data["items"][0]["file"])
            code, _ = fetch(base + "api/code?f=" + name, cookie=cookie)
            check("examples code", len(code) > 5, code)
finally:
    stop(proc)

print("\n%d failures" % len(failures))
sys.exit(1 if failures else 0)

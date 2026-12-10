"""A small Debug Adapter Protocol client, for the tests only.

It speaks the same wire format VS Code does: Content-Length framed JSON over
the adapter's stdin/stdout. `wait_event` keeps every event it reads, so an
event that arrives while the test is waiting for another one is not lost.
"""
from __future__ import annotations

import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.runner.dap import read_message, write_message  # noqa: E402


class DapClient:
    """One adapter process, spoken to like an editor would."""

    def __init__(self, argv=None, cwd=None, env=None):
        argv = argv or [sys.executable, str(ROOT / "apl.py"), "dap"]
        self.proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, cwd=cwd, env=env)
        self.seq = 0
        self.responses = {}
        self.events = queue.Queue()
        self.seen = []
        self.lock = threading.Lock()
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()

    def _read(self):
        while True:
            message = read_message(self.proc.stdout)
            if message is None:
                return
            if message.get("type") == "response":
                with self.lock:
                    self.responses[message.get("request_seq")] = message
            else:
                self.seen.append(message)
                self.events.put(message)

    def request(self, command, arguments=None):
        self.seq += 1
        write_message(self.proc.stdin, {"seq": self.seq, "type": "request",
                                        "command": command, "arguments": arguments or {}})
        return self.seq

    def response(self, seq, timeout=20):
        deadline = time.time() + timeout
        while time.time() < deadline:
            with self.lock:
                if seq in self.responses:
                    return self.responses[seq]
            time.sleep(0.005)
        raise TimeoutError("no response to %s" % seq)

    def call(self, command, arguments=None, timeout=20):
        return self.response(self.request(command, arguments), timeout)

    def wait_event(self, name, timeout=20):
        for message in self.seen:
            if message.get("event") == name:
                return message
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                message = self.events.get(timeout=0.05)
            except queue.Empty:
                continue
            if message.get("event") == name:
                return message
        raise TimeoutError("no %s event" % name)

    def events_named(self, name):
        return [message for message in self.seen if message.get("event") == name]

    def close(self):
        try:
            self.call("disconnect", timeout=5)
        except (TimeoutError, OSError):
            pass
        try:
            self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        return self.proc.returncode

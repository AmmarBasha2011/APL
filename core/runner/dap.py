"""Debug Adapter Protocol: VS Code can stop, step and read variables.

    python apl.py dap          (VS Code starts this; nobody runs it by hand)

DAP speaks JSON over stdin/stdout, each message framed by a Content-Length
header. The program runs on a worker thread with its own tracer, and the main
thread answers requests, so the program can sit stopped on an APL line while
the editor asks what its variables hold.

The lines the editor sees are APL lines, never the generated Python: the same
line map the terminal debugger uses turns a generated line back into the APL
line the user wrote.
"""
from __future__ import annotations

import json
import os
import sys
import threading
import traceback
import types

from core.runner.debugger import _apl_line, line_map

MAX_VALUE = 200
MAX_VARS = 200
MAX_FRAMES = 40


# --------------------------------------------------------------- the wire

def read_message(stream):
    """One DAP message from a binary stream, or None at end of input."""
    length = None
    while True:
        line = stream.readline()
        if not line:
            return None
        line = line.strip()
        if not line:
            break
        if line.lower().startswith(b"content-length:"):
            try:
                length = int(line.split(b":", 1)[1])
            except ValueError:
                return None
    if length is None:
        return None
    body = stream.read(length)
    if not body:
        return None
    return json.loads(body.decode("utf-8"))


def write_message(stream, payload):
    """One DAP message, framed the way the protocol asks."""
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    stream.write(b"Content-Length: " + str(len(body)).encode("ascii") + b"\r\n\r\n")
    stream.write(body)
    stream.flush()


class OutputStream:
    """The program's prints go to the editor as `output` events, not into the socket."""

    def __init__(self, adapter):
        self.adapter = adapter

    def write(self, text):
        text = str(text or "")
        if text:
            self.adapter.event("output", {"category": "stdout", "output": text})
        return len(text)

    def flush(self):
        return None

    def isatty(self):
        return False


# ------------------------------------------------------------ the program

class Program(threading.Thread):
    """One APL program, run on its own thread so the adapter stays responsive."""

    def __init__(self, adapter, compilation, namespace):
        super().__init__(daemon=True)
        self.adapter = adapter
        self.compilation = compilation
        self.namespace = namespace
        self.mapping = line_map(compilation.python)
        self.filename = compilation.filename
        self.stops = set()
        self.frame = None
        self.last = None
        self.mode = None            # None, 'next', 'in', 'out'
        self.entered = False
        self.base_depth = 0
        self.resume = threading.Event()
        self.configured = threading.Event()
        self.done = False

    def depth_of(self, frame):
        depth = 0
        while frame is not None:
            if frame.f_code.co_filename == self.filename:
                depth += 1
            frame = frame.f_back
        return depth

    def line_of(self, frame):
        return _apl_line(self.mapping, frame.f_lineno)

    def should_stop(self, frame, line):
        if self.adapter.stop_on_entry and not self.entered:
            self.entered = True
            return "entry"
        if line in self.stops:
            return "breakpoint"
        depth = self.depth_of(frame)
        if self.mode == "in":
            return "step"
        if self.mode == "next" and depth <= self.base_depth:
            return "step"
        if self.mode == "out" and depth < self.base_depth:
            return "step"
        return None

    def run(self):
        self.configured.wait()
        sys.settrace(self.tracer)
        real_stdout = sys.stdout
        sys.stdout = OutputStream(self.adapter)
        try:
            exec(self.compilation.code, self.namespace)
        except SystemExit:
            pass
        except BaseException as error:  # noqa: BLE001 - a crash is shown, not raised
            text = "".join(traceback.format_exception_only(type(error), error))
            self.adapter.event("output", {"category": "stderr", "output": text})
        finally:
            sys.stdout = real_stdout
            sys.settrace(None)
            self.done = True
            self.adapter.program_finished()

    def tracer(self, frame, event, arg):
        if frame.f_code.co_filename != self.filename:
            return None
        if event == "line":
            line = self.line_of(frame)
            if line == self.last:
                return self.tracer
            self.last = line
            reason = self.should_stop(frame, line)
            if reason:
                self.frame = frame
                self.adapter.stopped(reason, line)
                self.resume.wait()
                self.resume.clear()
                self.last = None
                if self.adapter.quitting:
                    raise SystemExit(0)
        return self.tracer


# ------------------------------------------------------------ the adapter

class Adapter:
    """Answers DAP requests and keeps the editor's view of one program."""

    def __init__(self, stdin, stdout):
        self.stdin = stdin
        self.stdout = stdout
        self.program = None
        self.seq = 0
        self.quitting = False
        self.frames = {}
        self.source_path = ""
        self.breakpoints = set()
        self.baseline_names = set()
        self.stop_on_entry = False

    # -- outbound

    def send(self, payload):
        write_message(self.stdout, payload)

    def event(self, name, body=None):
        self.seq += 1
        self.send({"seq": self.seq, "type": "event", "event": name, "body": body or {}})

    def respond(self, request, body=None, success=True, message=None):
        self.seq += 1
        payload = {"seq": self.seq, "type": "response", "request_seq": request.get("seq", 0),
                   "command": request.get("command", ""), "success": success}
        if body is not None:
            payload["body"] = body
        if message:
            payload["message"] = message
        self.send(payload)

    # -- the program talking back

    def stopped(self, reason, line):
        self.event("stopped", {"reason": reason, "threadId": 1, "allThreadsStopped": True,
                               "description": "سطر %d" % line})

    def program_finished(self):
        self.event("exited", {"exitCode": 0})
        self.event("terminated", {})

    # -- the loop

    def loop(self):
        while True:
            message = read_message(self.stdin)
            if message is None:
                return 0
            if message.get("type") != "request":
                continue
            command = message.get("command")
            handler = getattr(self, "on_" + str(command), None)
            if handler is None:
                self.respond(message, success=False, message="أمر مش مدعوم: %s" % command)
                continue
            try:
                handler(message)
            except Exception as error:  # noqa: BLE001 - a bad request must not kill the session
                self.respond(message, success=False, message="%s: %s" % (type(error).__name__, error))
            if self.quitting:
                return 0

    # -- requests

    def on_initialize(self, request):
        self.respond(request, {
            "supportsConfigurationDoneRequest": True,
            "supportsTerminateRequest": True,
            "supportsEvaluateForHovers": False,
            "supportsSetVariable": False,
            "supportsRestartRequest": False,
            "supportsConditionalBreakpoints": False,
            "exceptionBreakpointFilters": [],
        })
        self.event("initialized", {})

    def on_launch(self, request):
        from core.runner.cache import runtime_code
        from core.runner.execution import Compilation, project_imports
        from core.runner.runtime import _RUNTIME
        from core.runner.source import read_source

        args = request.get("arguments") or {}
        path = args.get("program") or args.get("file")
        if not path:
            self.respond(request, success=False, message="مفيش ملف في إعداد التشغيل (program).")
            return
        path = os.path.abspath(str(path))
        try:
            source = read_source(path)
            compilation = Compilation(source, path)
        except Exception as error:  # noqa: BLE001 - reported to the editor, not raised
            self.respond(request, success=False, message=str(error))
            return
        self.source_path = path
        namespace = {"__name__": "__main__", "__file__": path}
        exec(runtime_code(_RUNTIME), namespace)
        # The runtime's own names are not the program's variables, and the
        # editor's variable list should hold what the user wrote.
        self.baseline_names = set(namespace)
        sys.argv = [path, *(args.get("args") or [])]
        sys.path.insert(0, os.path.dirname(path))
        self.stop_on_entry = bool(args.get("stopOnEntry"))
        self.program = Program(self, compilation, namespace)
        self.program.stops = set(self.breakpoints)
        self.respond(request)
        self.program.start()

    def on_configurationDone(self, request):
        self.respond(request)
        if self.program is not None:
            self.program.configured.set()

    def on_setBreakpoints(self, request):
        args = request.get("arguments") or {}
        lines = []
        for item in args.get("breakpoints") or []:
            try:
                lines.append(int(item.get("line")))
            except (TypeError, ValueError):
                continue
        self.breakpoints = set(lines)
        if self.program is not None:
            self.program.stops = set(lines)
        self.respond(request, {"breakpoints": [{"verified": True, "line": line} for line in lines]})

    def on_setExceptionBreakpoints(self, request):
        self.respond(request, {"breakpoints": []})

    def on_threads(self, request):
        self.respond(request, {"threads": [{"id": 1, "name": "البرنامج"}]})

    def _collect_frames(self):
        frames, seen = [], {}
        frame = self.program.frame if self.program is not None else None
        index = 1
        while frame is not None and index <= MAX_FRAMES:
            if frame.f_code.co_filename == self.program.filename:
                frames.append({"id": index, "name": frame.f_code.co_name or "البرنامج",
                               "source": {"name": os.path.basename(self.source_path),
                                          "path": self.source_path},
                               "line": self.program.line_of(frame), "column": 1})
                seen[index] = frame
                index += 1
            frame = frame.f_back
        self.frames = seen
        return frames

    def on_stackTrace(self, request):
        if self.program is None or self.program.frame is None:
            self.respond(request, {"stackFrames": [], "totalFrames": 0})
            return
        frames = self._collect_frames()
        self.respond(request, {"stackFrames": frames, "totalFrames": len(frames)})

    def on_scopes(self, request):
        frame_id = (request.get("arguments") or {}).get("frameId")
        if frame_id not in self.frames:
            self.respond(request, {"scopes": []})
            return
        self.respond(request, {"scopes": [{"name": "المتغيرات", "variablesReference": int(frame_id),
                                           "expensive": False}]})

    def _visible(self, frame):
        rows = []
        for name, value in list(frame.f_locals.items()):
            if name.startswith("_") or name in self.baseline_names:
                continue
            if isinstance(value, (types.ModuleType, types.FunctionType, types.BuiltinFunctionType,
                                  types.MethodType, types.CodeType, type)):
                continue
            if type(value).__name__.endswith("LazyMod"):
                continue
            try:
                text = repr(value)
            except Exception:  # noqa: BLE001
                text = "<القيمة مش بتتطبع>"
            if len(text) > MAX_VALUE:
                text = text[:MAX_VALUE - 3] + "..."
            rows.append({"name": name, "value": text, "type": type(value).__name__,
                         "variablesReference": 0})
            if len(rows) >= MAX_VARS:
                break
        return rows

    def on_variables(self, request):
        reference = (request.get("arguments") or {}).get("variablesReference")
        frame = self.frames.get(reference)
        if frame is None:
            self.respond(request, {"variables": []})
            return
        self.respond(request, {"variables": self._visible(frame)})

    def on_evaluate(self, request):
        args = request.get("arguments") or {}
        expression = args.get("expression") or ""
        frame_id = args.get("frameId")
        frame = self.frames.get(frame_id)
        try:
            if frame is not None:
                value = eval(expression, frame.f_globals, frame.f_locals)  # noqa: S307 - the debugger's job
            else:
                value = eval(expression, self.program.namespace)  # noqa: S307
        except Exception as error:  # noqa: BLE001
            self.respond(request, success=False, message="%s: %s" % (type(error).__name__, error))
            return
        self.respond(request, {"result": repr(value), "variablesReference": 0})

    def _resume(self, request, mode=None):
        if self.program is None or self.program.frame is None:
            self.respond(request, success=False, message="البرنامج مش واقف على سطر.")
            return
        self.program.mode = mode
        self.program.base_depth = self.program.depth_of(self.program.frame)
        self.respond(request, {"allThreadsContinued": True})
        self.program.resume.set()

    def on_continue(self, request):
        self._resume(request)

    def on_next(self, request):
        self._resume(request, "next")

    def on_stepIn(self, request):
        self._resume(request, "in")

    def on_stepOut(self, request):
        self._resume(request, "out")

    def on_pause(self, request):
        self.respond(request)

    def on_disconnect(self, request):
        self.quitting = True
        if self.program is not None:
            self.program.resume.set()
        self.respond(request)

    def on_terminate(self, request):
        self.on_disconnect(request)


def serve(stdin=None, stdout=None):
    """Run the adapter until the client disconnects. Returns an exit code."""
    stdin = stdin if stdin is not None else sys.stdin.buffer
    stdout = stdout if stdout is not None else sys.stdout.buffer
    return Adapter(stdin, stdout).loop()

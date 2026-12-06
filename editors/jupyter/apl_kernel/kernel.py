"""Jupyter kernel that runs APL cells. All cells share one namespace, like `عمار دفتر`.

The kernel finds the APL checkout from APL_HOME, or from its own location
(editors/jupyter/apl_kernel/kernel.py -> three folders up).
"""
import io
import os
import re
import sys
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path

HOME = Path(os.environ.get("APL_HOME") or Path(__file__).resolve().parents[3])
if str(HOME) not in sys.path:
    sys.path.insert(0, str(HOME))

from ipykernel.kernelbase import Kernel  # noqa: E402

MARKS = re.compile("[\u202a-\u202e]")


class AplKernel(Kernel):
    implementation = "apl"
    implementation_version = "0.1"
    language = "apl"
    language_version = "1"
    language_info = {"name": "apl", "mimetype": "text/x-apl", "file_extension": ".apl",
                     "codemirror_mode": "python"}
    banner = "APL - لغة عمار"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        from core.runner.runtime import _RUNTIME
        from core.runner.cache import runtime_code
        self.namespace = {"__name__": "__main__"}
        exec(runtime_code(_RUNTIME), self.namespace)

    def do_execute(self, code, silent, store_history=True, user_expressions=None, allow_stdin=False):
        from core.runner.execution import Compilation, diagnostic
        out, err = io.StringIO(), io.StringIO()
        compilation, error_text = None, ""
        try:
            compilation = Compilation(code, f"خلية {self.execution_count}")
            with redirect_stdout(out), redirect_stderr(err):
                exec(compilation.code, self.namespace)
        except BaseException as error:  # noqa: BLE001 - a cell must never kill the kernel
            try:
                error_text = diagnostic(error, compilation, code, f"خلية {self.execution_count}")
            except Exception:  # noqa: BLE001
                error_text = f"{type(error).__name__}: {error}"
            error_text = MARKS.sub("", error_text).strip()
            name = type(error).__name__
        text, errs = MARKS.sub("", out.getvalue()), MARKS.sub("", err.getvalue())
        if not silent:
            if text:
                self.send_response(self.iopub_socket, "stream", {"name": "stdout", "text": text})
            if errs:
                self.send_response(self.iopub_socket, "stream", {"name": "stderr", "text": errs})
            if error_text:
                self.send_response(self.iopub_socket, "error",
                                   {"ename": name, "evalue": str(error_text).splitlines()[0] if error_text else "",
                                    "traceback": error_text.splitlines()})
        if error_text:
            return {"status": "error", "execution_count": self.execution_count, "ename": name,
                    "evalue": error_text.splitlines()[0], "traceback": error_text.splitlines()}
        return {"status": "ok", "execution_count": self.execution_count,
                "payload": [], "user_expressions": {}}

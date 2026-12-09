"""Jupyter kernel (feature 11): installs the kernelspec into a temp prefix, starts the real
kernel through jupyter_client, and runs cells: print, shared variables, Arabic error, recovery.
Not run in JupyterLab/Notebook itself; PyPI packaging is not done.

Usage:  python tests/test_jupyter_kernel.py        (needs ipykernel + jupyter_client)
"""
import importlib.util, os, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"): _s.reconfigure(encoding="utf-8", errors="replace")
if any(importlib.util.find_spec(name) is None for name in ("ipykernel", "jupyter_client")):
    print("SKIP  ipykernel / jupyter_client not installed"); sys.exit(0)
F = []
def check(n, ok, d=""):
    print(("PASS  " if ok else "FAIL  ") + n + ("" if ok else "  " + str(d)[:400]))
    if not ok: F.append(n)
sys.path.insert(0, str(ROOT / "editors" / "jupyter"))
import install
prefix = tempfile.mkdtemp(prefix="aplk-")
check("installer writes a kernelspec", install.main(["--prefix", prefix]) == 0 and (Path(prefix) / "share" / "jupyter" / "kernels" / "apl" / "kernel.json").is_file())
os.environ["JUPYTER_PATH"] = str(Path(prefix) / "share" / "jupyter")
from jupyter_client.manager import start_new_kernel
km, kc = start_new_kernel(kernel_name="apl", startup_timeout=60)
def cell(code):
    msg_id = kc.execute(code); out, err, status = "", None, None
    while True:
        m = kc.get_iopub_msg(timeout=30)
        if m["parent_header"].get("msg_id") != msg_id: continue
        t = m["msg_type"]
        if t == "stream": out += m["content"]["text"]
        elif t == "error": err = m["content"]
        elif t == "status" and m["content"]["execution_state"] == "idle": break
    reply = kc.get_shell_msg(timeout=30)["content"]
    return out, err, reply["status"]
try:
    out, err, st = cell('اطبع "أهلا"')
    check("a cell prints", st == "ok" and out.strip() == "أهلا", (out, err))
    cell("المتغير س = 21")
    out, err, st = cell("اطبع س * 2")
    check("variables are shared between cells", out.strip() == "42", (out, err))
    out, err, st = cell("اطبع 1 / 0")
    check("an error comes back in Arabic with the line", st == "error" and err and "ZeroDivisionError" in err["ename"] and any("خلية" in l for l in err["traceback"]), err)
    out, err, st = cell("اطبع س")
    check("the kernel survives an error and keeps its variables", st == "ok" and out.strip() == "21", (out, err))
    out, err, st = cell("لو صح")
    check("a syntax error is reported, not fatal", st == "error", (out, err))
    out, err, st = cell('اطبع "حي"')
    check("still alive after the syntax error", st == "ok" and out.strip() == "حي", (out, err))
finally:
    kc.stop_channels(); km.shutdown_kernel(now=True)
print()
if F: print(f"{len(F)} فشل"); sys.exit(1)
print("كل فحوص النواة نجحت")

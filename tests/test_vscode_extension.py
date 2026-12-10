"""VS Code extension (feature 3): manifest wiring, server lookup, a real LSP exchange with the
command the extension would start, and the packaged .vsix contents.

NOT covered: running inside a real VS Code window (no VS Code on this machine).

Usage:  python tests/test_vscode_extension.py
"""
import json, shutil, subprocess, sys, zipfile, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"): _s.reconfigure(encoding="utf-8", errors="replace")
F = []
def check(n, ok, d=""):
    print(("PASS  " if ok else "FAIL  ") + n + ("" if ok else "  " + str(d)[:300]))
    if not ok: F.append(n)
ext = ROOT / "editors" / "vscode"
pk = json.loads((ext / "package.json").read_text(encoding="utf-8"))
check("manifest: main, activation and the client dependency", pk.get("main") == "./extension.js" and "onLanguage:apl" in pk.get("activationEvents", []) and "vscode-languageclient" in pk.get("dependencies", {}), pk)
props = pk["contributes"].get("configuration", {}).get("properties", {})
check("manifest: three settings", {"apl.server.enabled", "apl.home", "apl.pythonPath"} <= set(props), props)
commands = {c.get("command") for c in pk["contributes"].get("commands", [])}
check("manifest: the two commands", {"apl.runFile", "apl.wordSearch"} <= commands, commands)
check("manifest: both commands activate the extension",
      {"onCommand:apl.runFile", "onCommand:apl.wordSearch"} <= set(pk.get("activationEvents", [])),
      pk.get("activationEvents"))
dbg = (pk["contributes"].get("debuggers") or [{}])[0]
check("manifest: a debugger of type apl for .apl files", dbg.get("type") == "apl" and dbg.get("languages") == ["apl"], dbg)
check("manifest: the debugger launch requires a program and activates on debug",
      dbg.get("configurationAttributes", {}).get("launch", {}).get("required") == ["program"]
      and "onDebugResolve:apl" in pk.get("activationEvents", []), pk.get("activationEvents"))
wf = (ROOT / ".github" / "workflows" / "publish-vscode.yml").read_text(encoding="utf-8")
check("publish workflow installs dependencies in both jobs", wf.count("npm ci --omit=dev") == 2, wf)
if not shutil.which("node"):
    print("SKIP  node not installed"); sys.exit(0)
r = subprocess.run(["node", str(ROOT / "tests" / "vscode_ext_node.js"), str(ext), str(ROOT)], capture_output=True, text=True, encoding="utf-8", timeout=60)
for line in r.stdout.splitlines():
    if line.startswith("{"):
        o = json.loads(line); check(o["n"], o["ok"], o["d"])
check("node check ran", r.returncode == 0, r.stdout + r.stderr)
if (ext / "node_modules").is_dir() and shutil.which("npx"):
    vsix = Path(tempfile.mkdtemp()) / "t.vsix"
    p = subprocess.run(["npx", "--yes", "@vscode/vsce", "package", "-o", str(vsix)], cwd=ext, capture_output=True, text=True, timeout=110)
    names = zipfile.ZipFile(vsix).namelist() if vsix.is_file() else []
    check("vsix packs extension.js and the client library", "extension/extension.js" in names and "extension/node_modules/vscode-languageclient/package.json" in names, p.stdout + p.stderr)
else:
    print("SKIP  vsix check (run `npm ci --omit=dev` in editors/vscode first)")
print()
if F: print(f"{len(F)} فشل"); sys.exit(1)
print("كل فحوص الإضافة نجحت")

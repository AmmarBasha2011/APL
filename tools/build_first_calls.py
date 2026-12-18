#!/usr/bin/env python3
"""Find a "first working call" for libraries that wrap the Python standard library.

    python tools/build_first_calls.py [--out tools/library_first_calls.json]

For each catalog library whose name is a standard-library module, it reads the
library's word table (word -> python path), keeps words whose Python callable takes
no required arguments, installs the library into a temporary APL home and runs
`word()` in APL twice in an empty temp folder. A call is kept only if it exits 0, prints
something, and prints the same both times. At most two calls per library.

Scope, on purpose: only standard-library modules, because running the unknown
third-party packages behind the other ~4,000 libraries means executing arbitrary
PyPI code. Modules that touch the system (os, subprocess, shutil, threading, asyncio,
getpass, unittest, idlelib) and calls with dangerous names are skipped.
Needs the network (one raw GitHub fetch per library).
"""
import ast, importlib, inspect, json, os, re, subprocess, sys, tempfile, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_MODULES = {"os", "subprocess", "shutil", "threading", "asyncio", "getpass", "unittest", "idlelib", "logging", "argparse"}
SKIP_NAMES = re.compile(r"(exit|abort|fork|kill|pause|sleep|input|remove|unlink|rmdir|system|wait|spawn|exec|"
                        r"chdir|chmod|chown|rename|mkdir|makedirs|setup|basicConfig|open|write|dump|input|"
                        r"getpass|breakpoint|main|install|connect|urlopen|urlretrieve|run|start|serve)", re.I)
MARKS = re.compile("[\u202a-\u202e]")
SUFFIXES = ("FUNCS", "CONSTANTS", "CONSTS", "METHODS", "PROPS")


FIXTURES = os.environ.get("APL_FIRST_CALLS_FIXTURES")
_FIXTURES = None


def fixture(url):
    """الملف المسجّل لـurl من APL_FIRST_CALLS_FIXTURES، أو None لو مفيش.

    الأداة بتجيب جدول كلمات كل مكتبة من GitHub، والاختبار لازم يشغّلها من غير
    شبكة. الملف JSON من url لنص الملف، والمفتاح "*" بيرد على أي url مش مسجّل.
    في التشغيل العادي المتغير مش موجود، والسلوك زي ما هو.
    """
    global _FIXTURES
    if not FIXTURES:
        return None
    if _FIXTURES is None:
        _FIXTURES = json.loads(Path(FIXTURES).read_text(encoding="utf-8"))
    if url in _FIXTURES:
        return _FIXTURES[url]
    return _FIXTURES.get("*")


def word_table(name):
    url = f"https://raw.githubusercontent.com/AmmarBasha2011/apl-{name}/main/{name}_funcs.py"
    recorded = fixture(url)
    try:
        if isinstance(recorded, str):
            tree = ast.parse(recorded)
        else:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "apl-first-calls"}), timeout=30) as r:
                tree = ast.parse(r.read().decode("utf-8", "replace"))
    except Exception:  # noqa: BLE001
        return {}
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id.endswith(SUFFIXES) and not t.id.endswith(("CONSTANTS", "CONSTS", "PROPS")):
                    for k, v in zip(node.value.keys, node.value.values):
                        if isinstance(k, ast.Constant) and isinstance(v, ast.Constant) and isinstance(k.value, str) and isinstance(v.value, str):
                            out[k.value] = v.value
    return out


def no_arg_callable(path, module):
    parts = path.split(".")
    if parts[0] != module or any(p.startswith("_") for p in parts):
        return False
    if SKIP_NAMES.search(path):
        return False
    try:
        obj = importlib.import_module(module)
        for p in parts[1:]:
            obj = getattr(obj, p)
        if not callable(obj):
            return False
        sig = inspect.signature(obj)
    except Exception:  # noqa: BLE001
        return False
    return all(p.default is not p.empty or p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD) for p in sig.parameters.values())


def run_apl(code, env, cwd):
    f = Path(cwd) / "call.apl"; f.write_text(code, encoding="utf-8")
    try:
        r = subprocess.run([sys.executable, str(ROOT / "apl.py"), str(f)], capture_output=True, text=True, encoding="utf-8",
                           env=env, cwd=cwd, timeout=15)
    except subprocess.TimeoutExpired:
        return 1, ""
    return r.returncode, "\n".join(l.strip() for l in MARKS.sub("", r.stdout).strip().splitlines())


def build(libs=None, per_lib=2, say=print):
    catalog = [l["name"] for l in json.loads((ROOT / "data" / "libraries.json").read_text(encoding="utf-8"))]
    names = [n for n in catalog if n in sys.stdlib_module_names and n not in SKIP_MODULES and (libs is None or n in libs)]
    result, stats = {}, {}
    for name in names:
        table = word_table(name)
        cands = [(w, p) for w, p in table.items() if re.fullmatch(r"[\w\u0600-\u06FF]+", w) and no_arg_callable(p, name)]
        home = tempfile.mkdtemp(prefix="aplfc-"); cwd = tempfile.mkdtemp(prefix="aplfc-run-")
        env = dict(os.environ, APL_HOME=home, PYTHONIOENCODING="utf-8")
        subprocess.run([sys.executable, str(ROOT / "apl.py"), "ثبت", name], capture_output=True, text=True, env=env, timeout=120)
        kept = []
        for w, p in cands:
            code = f"استورد {name}\nاطبع({w}())\n"
            rc1, o1 = run_apl(code, env, cwd); rc2, o2 = run_apl(code, env, cwd)
            if rc1 == 0 and rc2 == 0 and o1 and o1 == o2 and "0x" not in o1 and tempfile.gettempdir() not in o1 and o1 != "None" and len(o1) <= 200:
                kept.append({"code": code, "expect": o1, "python": p})
            if len(kept) >= per_lib:
                break
        stats[name] = (len(table), len(cands), len(kept))
        if kept:
            result[name] = kept
        say(f"{name}: {len(table)} كلمة، {len(cands)} بلا معاملات، {len(kept)} اتحفظت")
    return result, stats


def main(argv):
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"): s.reconfigure(encoding="utf-8", errors="replace")
    out = Path(argv[argv.index("--out") + 1]) if "--out" in argv else ROOT / "tools" / "library_first_calls.json"
    result, stats = build()
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(result)} مكتبة من {len(stats)} (مكتبات المكتبة القياسية) ليها نداء شغّال -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

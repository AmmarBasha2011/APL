"""فحص المكتبات من التسطيب لحد التشغيل: كام مكتبة من الـ1036 شغالة فعلًا؟

لكل مكتبة في الكتالوج:
  1. `عمار مكتبة تحميل <اسم>` — بينزّل الريبو، يتأكد إن ملف الكود بيترجم،
     وبيسطّب حزم Python بتاعتها.
  2. استيراد ملف المكتبة نفسه بـPython بتاع APL مع site-packages بتاعه،
     لأن ده اللي بيحصل وقت التشغيل: لو حزمة ناقصة أو الملف بيكسر، بيبان هنا.

النتيجة بتتخزن في ملف حالة، فالتشغيل بيتكمل من مكانه: عايز تكمل؟ شغّله تاني.
كل مكتبة ليها مهلة، والمكتبة اللي بتفشل بتتسجّل بخطأها مش بتوقف الفحص.

Usage:
  python tools/library_smoke.py --limit 25          # أول 25 مكتبة لسه
  python tools/library_smoke.py --only numpy        # مكتبة واحدة
  python tools/library_smoke.py --report            # الأرقام من غير تشغيل
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APL = ROOT / "apl.py"
# الحالة في مجلد البيت مش /tmp: /tmp بيتشال بين التشغيلات، والشغل مايضيعش.
STATE = Path(os.environ.get("APL_SMOKE_STATE") or (Path.home() / ".apl-smoke-state.json"))
INSTALL_TIMEOUT = int(os.environ.get("APL_SMOKE_INSTALL_TIMEOUT") or 240)
IMPORT_TIMEOUT = 60

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")


def catalogue():
    data = json.loads((ROOT / "data" / "libraries.json").read_text(encoding="utf-8"))
    return [item for item in data if isinstance(item, dict) and item.get("name")]


def load_state():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_state(state):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def apl_python(home: Path):
    for candidate in (home / "python" / "bin" / "python3", home / "python" / "bin" / "python3.11",
                      home / "python" / "python.exe", home / "python" / "bin" / "python"):
        if candidate.exists():
            return candidate
    return None


def smoke_one(name: str, home: Path):
    """(الحالة, تفصيلة, ثواني). الحالة: ok أو fail أو timeout.

    timeout مش عيب في المكتبة: مكتبة كبيرة زي torch بتاخد دقايق في pip. بنفصلها
    عن الفشل الحقيقي عشان الرقم مايبقاش مضلّل، وبنعيد فحصها بمهلة أطول بعدين.
    """
    env = {**os.environ, "APL_HOME": str(home), "HOME": str(home),
           "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    started = time.time()
    try:
        install = subprocess.run([sys.executable, str(APL), "مكتبة", "تحميل", name],
                                 capture_output=True, text=True, encoding="utf-8",
                                 errors="replace", env=env, cwd=str(ROOT),
                                 timeout=INSTALL_TIMEOUT)
    except subprocess.TimeoutExpired:
        return "timeout", f"install timeout {INSTALL_TIMEOUT}s", round(time.time() - started, 1)
    if install.returncode != 0:
        tail = (install.stderr or install.stdout or "").strip().splitlines()
        return "fail", "install: " + (tail[-1][:200] if tail else f"exit {install.returncode}"), round(time.time() - started, 1)

    library_dir = home / ".apl" / "libraries" / name
    module = library_dir / f"{name}_funcs.py"
    if not module.exists():
        found = sorted(p.name for p in library_dir.glob("*_funcs.py")) if library_dir.is_dir() else []
        if not found:
            return "fail", "install: مفيش ملف مكتبة بعد التسطيب", round(time.time() - started, 1)
        module = library_dir / found[0]
    python = apl_python(home)
    if python is None:
        return "fail", "مفيش Python بتاع APL بعد التسطيب", round(time.time() - started, 1)
    site = home / "site-packages"
    env["PYTHONPATH"] = os.pathsep.join([str(site), str(library_dir)])
    try:
        imported = subprocess.run(
            [str(python), "-c", f"import {module.stem}"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            env=env, cwd=str(library_dir), timeout=IMPORT_TIMEOUT)
    except subprocess.TimeoutExpired:
        return "timeout", f"import timeout {IMPORT_TIMEOUT}s", round(time.time() - started, 1)
    if imported.returncode != 0:
        tail = (imported.stderr or "").strip().splitlines()
        return "fail", "import: " + (tail[-1][:200] if tail else f"exit {imported.returncode}"), round(time.time() - started, 1)
    return "ok", "", round(time.time() - started, 1)


def tally(state, items):
    def status(row):
        return row.get("status") or ("ok" if row.get("ok") else "fail")
    ok = [n for n, row in state.items() if status(row) == "ok"]
    slow = [n for n, row in state.items() if status(row) == "timeout"]
    bad = [n for n, row in state.items() if status(row) == "fail"]
    print(f"اتفحص: {len(state)} من {len(items)} مكتبة")
    print(f"  شغالة من التسطيب للتشغيل: {len(ok)}")
    print(f"  فاشلة: {len(bad)}")
    print(f"  عدّت المهلة (مكتبة كبيرة، مش عيب): {len(slow)}")
    if bad:
        reasons = {}
        for name in bad:
            reason = state[name].get("detail", "").split(":")[0] or "؟"
            reasons[reason] = reasons.get(reason, 0) + 1
        for reason, count in sorted(reasons.items(), key=lambda row: -row[1]):
            print(f"    {reason}: {count}")
    left = len(items) - len(state)
    print(f"  فاضل: {left}")


def main(argv=None):
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("--limit", type=int, default=0, help="كام مكتبة في التشغيل ده")
    parser.add_argument("--only", action="append", default=[], help="مكتبة معيّنة (متكرر)")
    parser.add_argument("--report", action="store_true", help="الأرقام بس")
    parser.add_argument("--retry-failed", action="store_true", help="جرّب الفاشلة تاني")
    args = parser.parse_args(argv)

    items = catalogue()
    state = load_state()
    if args.report:
        tally(state, items)
        return 0

    if args.retry_failed:
        for name, row in list(state.items()):
            if (row.get("status") or ("ok" if row.get("ok") else "fail")) != "ok":
                state.pop(name, None)

    wanted = args.only or [item["name"] for item in items if item["name"] not in state]
    if args.limit:
        wanted = wanted[: args.limit]
    if not wanted:
        print("مفيش حاجة تفحصها.")
        tally(state, items)
        return 0

    home = Path(tempfile.mkdtemp(prefix="apl-smoke-home-"))
    try:
        for number, name in enumerate(wanted, 1):
            status, detail, seconds = smoke_one(name, home)
            state[name] = {"ok": status == "ok", "status": status, "detail": detail, "seconds": seconds}
            save_state(state)
            mark = {"ok": "✓", "timeout": "…"}.get(status, "✗")
            print(f"[{number}/{len(wanted)}] {mark} {name} ({seconds}s)" + ("" if status == "ok" else f" — {detail}"))
    finally:
        shutil.rmtree(home, ignore_errors=True)
    tally(state, items)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

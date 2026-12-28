"""Run every APL example and report what is actually broken.

Two runs per example, because they fail differently:

  interpreter   `عمار فحص` then `عمار شغل`, with a timeout. This is what a user
                gets on their machine, with whatever libraries are installed.
  playground    the same program through the playground's own Python bootstrap
                (the code inside playground/index.html), in a browser-like
                setting: no libraries installed, no stdin, no files.

A problem is reported with the example's name and the first line that explains
it, so the list can be worked through instead of guessed at.

    python tools/verify_examples.py --dir /path/to/examples
    python tools/verify_examples.py --dir . --json > report.json
    python tools/verify_examples.py --dir . --only 12-  # examples 12 and up
    python tools/verify_examples.py --dir . --fast     # thousands of examples, seconds
    python tools/verify_examples.py --dir . --sample 30  # عيّنة موزّعة على المجلد
    python tools/verify_examples.py --dir . --baseline tools/example_baseline.json

An example that needs an uninstalled library, a keyboard or the network cannot
pass here whatever the language does: it is reported as محتاج مكتبة / إدخال /
شبكة and does not count as broken (--strict counts it anyway). Examples listed
in a baseline file are known-broken and tracked; anything not listed is new.

--fast runs the whole folder inside one interpreter with a per-program alarm,
which is the same compile-and-execute path without a process per example, so a
whole examples repository finishes in seconds instead of minutes. It checks the
interpreter only; the playground run still needs the normal mode.

--fast runs many programs in ONE process. If a program kills that process (an
exit that bypasses the exception handler, or running out of memory), the programs
after it never run. Those are re-run one by one, so the report never shows a
program as broken just because the batch died under it.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APL = ROOT / "apl.py"
PAGE = ROOT / "playground" / "index.html"

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

# Programs that cannot work in the browser playground: they wait for input, read
# or write files, or reach the network.
NEEDS_STDIN = re.compile(r"(?<![\w\u0600-\u06FF])(?:ادخل|input)\s*\(")
NEEDS_FILES = re.compile(r"(?<![\w\u0600-\u06FF])(?:اقرأ|اكتب|open|فتح)\s*\(")
NEEDS_NET = re.compile(r"(?<![\w\u0600-\u06FF])(?:requests|urllib|fetch|جلب)\b")


def bootstrap() -> str:
    """The playground's Python bootstrap, read out of the page itself."""
    page = PAGE.read_text(encoding="utf-8")
    match = re.search(r"const BOOTSTRAP = `(.*?)`;", page, re.S)
    if not match:
        raise SystemExit("could not find the playground bootstrap in playground/index.html")
    code = match.group(1)
    return code.replace("\\\\n", "\\n").replace('\\\\"', '\\"').replace("\\\\", "\\")


PLAYGROUND_RUNNER = """
import io, json, sys, traceback
sys.path.insert(0, {root!r})
{bootstrap}
source = open({source!r}, encoding="utf-8").read()
try:
    print(json.dumps({{"output": apl_run(source)}}))
except BaseException:
    print(json.dumps({{"output": "", "error": traceback.format_exc()[-600:]}}))
"""


VOCABULARY = {}


def vocabulary():
    """Word → library name, for every word the published libraries define.

    The example folder is not the place to notice that a program needs a
    library: this map turns a failure into "this example needs apl-<name>",
    which is a decision (rewrite the example, or install the library).
    """
    if VOCABULARY:
        return VOCABULARY
    import ast
    # Point this at a folder of <name>_funcs.py files (a checkout of the
    # library repos) to get "this example needs apl-<name>" instead of a bare
    # error. Without it, every failure is still reported, just not classified.
    sources = os.environ.get("APL_LIBRARY_SOURCES", "")
    # Path("") is ".", so an unset variable has to be checked before is_dir().
    home = Path(sources) if sources else None
    if home is None or not home.is_dir():
        # No library checkout to read: fall back to the word map the language
        # ships (data/library_words.json, built from the published libraries),
        # so classification works in CI and on a plain clone too.
        try:
            sys.path.insert(0, str(ROOT))
            from core.library_words import table
            for word, library in table().items():
                if isinstance(word, str) and isinstance(library, str):
                    VOCABULARY.setdefault(word, library)
        except Exception:
            # No library table available: keep the vocabulary found so far.
            pass
        return VOCABULARY
    for path in sorted(home.glob("*_funcs.py")):
        library = path.stem[:-len("_funcs")]
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        for node in tree.body:
            if not (isinstance(node, ast.Assign) and len(node.targets) == 1
                    and isinstance(node.targets[0], ast.Name)):
                continue
            name = node.targets[0].id
            if not isinstance(node.value, ast.Dict) or not any(
                    name.endswith(suffix) for suffix in
                    ("FUNCS", "CONSTANTS", "CONSTS", "METHODS", "PROPS")):
                continue
            try:
                table = ast.literal_eval(node.value)
            except (ValueError, SyntaxError):
                continue
            if isinstance(table, dict):
                for word in table:
                    if isinstance(word, str):
                        VOCABULARY.setdefault(word, library)
    return VOCABULARY


WORD_IN_ERROR = re.compile(r"['\"]([^'\"]*[\u0600-\u06FF][^'\"]*)['\"]")
# The language names the library in its own error: الكلمة "x" من مكتبة apl-y.
LIBRARY_HINT = re.compile(r"مكتبة apl-([A-Za-z0-9_.\-]+)")
INPUT_ERROR = re.compile(r"EOFError|EOF when reading")
NETWORK_ERROR = re.compile(r"ConnectionError|URLError|socket\.|Name or service not known")


def needs_library(detail: str):
    """The library an example is missing, when the error names one of its words."""
    named = LIBRARY_HINT.search(detail)
    if named:
        return named.group(1).rstrip(".")
    words = vocabulary()
    for candidate in WORD_IN_ERROR.findall(detail):
        if candidate in words:
            return words[candidate]
    return None


def classify(detail: str):
    """Why a failure is not the example's own bug, when that is the case."""
    library = needs_library(detail)
    if library:
        return "library", library
    if INPUT_ERROR.search(detail):
        return "input", ""
    if NETWORK_ERROR.search(detail):
        return "network", ""
    return None, ""


APL_ERROR_LINE = re.compile(r"^\[?APL-")


def looks_like_error(text: str) -> str:
    """The first line that is a real APL error, or "".

    Only a leading APL- or [APL- marker counts. Searching for words anywhere in
    the text flags programs that print Arabic data: «خطأ» is an ordinary word,
    and the runtime wraps Arabic lines in RTL marks, so a substring search both
    misses real errors and invents fake ones.
    """
    for line in text.splitlines():
        clean = line.strip().replace("\u202b", "").replace("\u202c", "")
        if APL_ERROR_LINE.match(clean):
            return clean[:160]
    return ""


def first_problem_line(text: str) -> str:
    for line in text.splitlines():
        line = line.strip().replace("\u202b", "").replace("\u202c", "")
        if line.startswith("APL-") or line.startswith("خطأ") or "Error" in line:
            return line[:160]
    return (text.strip().splitlines() or [""])[0][:160]


def run_interpreter(path: Path, timeout: float):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", APL_NO_CACHE="1")
    check = subprocess.run([sys.executable, str(APL), "فحص", str(path)],
                           capture_output=True, text=True, encoding="utf-8",
                           env=env, timeout=timeout + 30)
    if check.returncode != 0:
        text = check.stderr or check.stdout
        return {"ok": False, "stage": "check",
                "detail": first_problem_line(text), "raw": text}
    try:
        run = subprocess.run([sys.executable, str(APL), "شغل", str(path)],
                             capture_output=True, text=True, encoding="utf-8",
                             env=env, timeout=timeout, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return {"ok": False, "stage": "run", "detail": f"عدّى {timeout:.0f} ثانية من غير ما يخلص"}
    if run.returncode != 0:
        text = run.stderr or run.stdout
        return {"ok": False, "stage": "run",
                "detail": first_problem_line(text), "raw": text}
    return {"ok": True, "output": run.stdout}


def run_playground(path: Path, work: Path, timeout: float):
    """Run one example through the playground's own bootstrap."""
    if NEEDS_STDIN.search(path.read_text(encoding="utf-8")):
        return {"ok": False, "stage": "playground", "detail": "بيستنى إدخال (ادخل) — بيتعلّق في المتصفح"}
    runner = work / "runner.py"
    runner.write_text(PLAYGROUND_RUNNER.format(
        root=str(work / "apl"), bootstrap=bootstrap(), source=str(path)), encoding="utf-8")
    try:
        result = subprocess.run([sys.executable, str(runner)], capture_output=True,
                                text=True, encoding="utf-8", timeout=timeout,
                                stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return {"ok": False, "stage": "playground", "detail": f"عدّى {timeout:.0f} ثانية في بيئة المتصفح"}
    if result.returncode != 0:
        return {"ok": False, "stage": "playground", "detail": first_problem_line(result.stderr)}
    try:
        payload = json.loads((result.stdout.strip().splitlines() or ["{}"])[-1])
    except ValueError:
        return {"ok": False, "stage": "playground", "detail": "المخرجات مش JSON: " + result.stdout[:120]}
    if payload.get("error"):
        return {"ok": False, "stage": "playground",
                "detail": first_problem_line(payload["error"])}
    text = payload.get("output") or ""
    problem = looks_like_error(text)
    if problem:
        return {"ok": False, "stage": "playground", "detail": problem}
    return {"ok": True, "output": text}


FAST_DRIVER = '''
import contextlib, io, json, os, signal, sys
sys.path.insert(0, {root!r})
from core.runner.execution import Compilation, execute

# Results go to a file, not stdout: the runtime wraps printed lines in RTL marks
# and a program may print anything, so stdout cannot be parsed back.
results = open({results!r}, "w", encoding="utf-8")

class _Timeout(Exception):
    pass

def _alarm(signum, frame):
    raise _Timeout()

signal.signal(signal.SIGALRM, _alarm)

def _no_hard_exit(code=0):
    # os._exit بيقتل العملية كلها من غير ما يعدي على except، وبعديها كل مثال
    # بيتسجّل "فشل" وهو سليم. بنحوّله لاستثناء عادي بيتسجّل على المثال لوحده.
    raise SystemExit(code)

os._exit = _no_hard_exit
sys.stdin = open("/dev/null", encoding="utf-8")
for path in {paths!r}:
    try:
        source = open(path, encoding="utf-8").read()
    except OSError as error:
        # ملف مش مقروء مبيوقفش الدفعة: بيتسجّل على المثال نفسه.
        results.write(json.dumps({{"file": path, "kind": "read",
                                   "detail": "الملف مش مقروء: " + str(error)}},
                                 ensure_ascii=False) + chr(10))
        results.flush()
        continue
    buffer = io.StringIO()
    kind, detail = "ok", ""
    signal.setitimer(signal.ITIMER_REAL, {timeout})
    try:
        with contextlib.redirect_stdout(buffer):
            execute(Compilation(source, path), {{"__name__": "__main__"}})
    except _Timeout:
        kind, detail = "timeout", "عدّى {timeout} ثانية"
    except BaseException as error:
        kind, detail = "error", type(error).__name__ + ": " + str(error).splitlines()[0][:200]
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    results.write(json.dumps({{"file": path, "kind": kind, "detail": detail}}, ensure_ascii=False) + chr(10))
    results.flush()
'''


def run_fast(programs, timeout: float):
    """Run every program in one interpreter, in-process, with a per-program alarm.

    A whole examples repository is thousands of programs, and starting a fresh
    `عمار` process for each one costs far more than running them: this is the
    same compile-and-execute path the command uses, without the startup.
    """
    work = Path(tempfile.mkdtemp(prefix="apl-fast-"))
    outcomes = {}
    # دفعة صغيرة في كل عملية: عملية واحدة على آلاف البرامج بتتقل وبتقف في
    # النص، واللي بعدها كان بيتسجّل فاشل وهو سليم.
    chunk = 400
    for start in range(0, len(programs), chunk):
        _fast_chunk(programs[start:start + chunk], work, timeout, outcomes)
    return outcomes


def _fast_chunk(programs, work: Path, timeout: float, outcomes: dict):
    """يشغّل دفعة واحدة في عملية، ويضيف نتايجها لـ`outcomes`."""
    before = len(outcomes)
    driver = work / "driver.py"
    results_file = work / "results.jsonl"
    driver.write_text(FAST_DRIVER.format(root=str(ROOT), paths=[str(p) for p in programs],
                                         timeout=timeout, results=str(results_file)),
                      encoding="utf-8")
    result = subprocess.run([sys.executable, str(driver)], capture_output=True, text=True,
                            encoding="utf-8", stdin=subprocess.DEVNULL)
    try:
        text = results_file.read_text(encoding="utf-8")
    except OSError:
        text = ""
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if item.get("kind") == "ok":
            outcomes[item["file"]] = {"ok": True, "output": ""}
        else:
            outcomes[item["file"]] = {"ok": False, "stage": item.get("kind") or "run",
                                      "detail": item.get("detail") or ""}
    if len(outcomes) <= before:
        # الدفعة كلها مالهاش نتيجة: العملية ماتت قبل أول مثال. قولها بصوت عالي.
        print("تحذير: الدفعة (%d مثال) مالهاش أي نتيجة. آخر اللي قاله المشغّل:\n%s"
              % (len(programs), (result.stderr or "")[-400:]), file=sys.stderr)
    return outcomes


def spread(programs, count):
    """A spread-out sample: every k-th program, so a run covers the whole folder
    instead of only its first entries."""
    if count is None:
        return list(programs)
    if count <= 0:
        return []
    if count >= len(programs):
        return list(programs)
    step = len(programs) / count
    return [programs[min(int(i * step), len(programs) - 1)] for i in range(count)]


def example_order(path: Path):
    """مفتاح الترتيب: الأمثلة المرقّمة بالرقم، واللي من غير رقم قبلهم بالاسم."""
    number = re.match(r"(\d+)", path.name)
    return (int(number.group(1)) if number else -1, path.name)


def wanted(name: str, only) -> bool:
    if not only:
        return True
    number = re.match(r"(\d+)", name)
    start = int(number.group(1)) if number else -1
    return start >= only


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", default=str(ROOT / "examples"))
    parser.add_argument("--timeout", type=float, default=20.0)
    parser.add_argument("--only", type=int, default=None, help="start at this example number")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--shard", default=None, help="I/N: only the I-th of N equal parts of the folder (0-based, numeric order)")
    parser.add_argument("--sample", type=int, default=None,
                        help="عدد الأمثلة في عيّنة موزّعة على المجلد كله")
    parser.add_argument("--strict", action="store_true",
                        help="عدّ الأمثلة اللي محتاجة مكتبة أو إدخال أو شبكة فاشلة كمان")
    parser.add_argument("--baseline", default=None,
                        help="ملف فيه أسماء أمثلة معروفة إنها مكسورة، مش بتفشّل التشغيل")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--no-playground", action="store_true")
    parser.add_argument("--fast", action="store_true",
                        help="run the whole folder in one interpreter (no per-example process)")
    args = parser.parse_args(argv)

    baseline = []
    if args.baseline:
        try:
            data = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            print(f"مش قادر أقرأ الأساس {args.baseline}: {error}", file=sys.stderr)
            return 1
        if isinstance(data, dict):
            data = list(data)
        baseline = [name for name in data if isinstance(name, str)]

    folder = Path(args.dir)
    programs = sorted(folder.glob("*.apl"), key=example_order)
    if args.shard:
        index, _, count = args.shard.partition("/")
        index, count = int(index), int(count)
        size = -(-len(programs) // count)  # every example lands in exactly one shard
        programs = programs[index * size:(index + 1) * size]
        print(f"شريحة {index + 1} من {count}: {len(programs)} مثال")
    if not programs:
        print(f"مفيش أمثلة في {folder}")
        return 1
    if args.sample is not None:
        programs = spread(programs, args.sample)

    if args.fast:
        if not hasattr(signal, "SIGALRM"):
            print("--fast محتاج لينكس أو ماك؛ هنشتغل بالطريقة العادية.", file=sys.stderr)
        else:
            chosen = [p for p in programs if wanted(p.name, args.only)]
            if args.limit is not None:
                chosen = chosen[: args.limit]
            outcomes = run_fast(chosen, args.timeout)
            missing = [p for p in chosen if str(p) not in outcomes]
            if missing:
                print("تحذير: المشغّل السريع وقف بعد %d مثال من %d. الـ%d الباقيين "
                      "بيتشغّلوا واحد واحد، عشان مفيش مثال يتسجّل فاشل بسبب موت الدفعة."
                      % (len(chosen) - len(missing), len(chosen), len(missing)),
                      file=sys.stderr)
                for program in missing:
                    outcomes[str(program)] = run_interpreter(program, args.timeout)
            results = []
            for program in chosen:
                interpreter = outcomes.get(str(program)) or {
                    "ok": False, "stage": "run", "detail": "مفيش نتيجة من المشغّل"}
                record = {"example": program.name, "interpreter": interpreter}
                if not interpreter["ok"]:
                    kind, extra = classify(interpreter.get("detail") or "")
                    if kind == "library":
                        interpreter["needs_library"] = extra
                    elif kind:
                        interpreter["needs"] = kind
                results.append(record)
                if not args.json:
                    print(("ok  " if interpreter["ok"] else "FAIL") + " " + program.name)
                    if not interpreter["ok"]:
                        print(f"     {interpreter['stage']}: {interpreter['detail']}")
                        if interpreter.get("needs_library"):
                            print(f"     محتاج مكتبة: apl-{interpreter['needs_library']}")
                        elif interpreter.get("needs"):
                            print(f"     محتاج: {interpreter['needs']}")
            return report(results, args.json, args.strict, baseline)

    work = Path(tempfile.mkdtemp(prefix="apl-verify-"))
    try:
        if not args.no_playground:
            shutil.copytree(ROOT / "core", work / "apl" / "core",
                            ignore=shutil.ignore_patterns("__pycache__"))
        results = []
        for program in programs:
            if not wanted(program.name, args.only):
                continue
            if args.limit is not None and len(results) >= args.limit:
                break
            record = {"example": program.name}
            interpreter = run_interpreter(program, args.timeout)
            record["interpreter"] = interpreter
            if not interpreter["ok"]:
                kind, extra = classify(interpreter.get("raw") or interpreter["detail"])
                if kind == "library":
                    interpreter["needs_library"] = extra
                elif kind:
                    interpreter["needs"] = kind
            if not args.no_playground:
                record["playground"] = run_playground(program, work, args.timeout)
            results.append(record)
            if not args.json:
                marks = "ok " if interpreter["ok"] else "FAIL"
                print(f"{marks} {program.name}")
                for stage in ("interpreter", "playground"):
                    outcome = record.get(stage)
                    if outcome and not outcome["ok"]:
                        print(f"     {stage}/{outcome['stage']}: {outcome['detail']}")
                        if outcome.get("needs_library"):
                            print(f"     محتاج مكتبة: apl-{outcome['needs_library']}")
                        elif outcome.get("needs"):
                            print(f"     محتاج: {outcome['needs']}")
    finally:
        shutil.rmtree(work, ignore_errors=True)

    return report(results, args.json, args.strict, baseline)


def report(results, as_json: bool, strict: bool = False, baseline=None) -> int:
    known = set(baseline or ())
    broken, waiting, tracked, fixed = [], [], [], []
    for record in results:
        stages = [record[name] for name in ("interpreter", "playground")
                  if record.get(name) and not record[name]["ok"]]
        if not stages:
            if record["example"] in known:
                fixed.append(record["example"])
            continue
        why = next((s.get("needs") or ("library" if s.get("needs_library") else None)
                    for s in stages if s.get("needs") or s.get("needs_library")), None)
        if why and not strict:
            waiting.append((record["example"], why))
        elif record["example"] in known:
            tracked.append(record["example"])
        else:
            broken.append(record)
    if as_json:
        print(json.dumps({"total": len(results), "broken": broken,
                          "needs": [{"example": name, "needs": why} for name, why in waiting],
                          "known_broken": tracked, "now_working": fixed},
                         ensure_ascii=False, indent=2))
    else:
        print()
        print(f"{len(results) - len(broken) - len(waiting) - len(tracked)}/{len(results)} سليم")
        if waiting:
            kinds = {}
            for name, why in waiting:
                kinds.setdefault(why, []).append(name)
            for why, names in sorted(kinds.items()):
                label = {"library": "محتاج مكتبة", "input": "محتاج إدخال",
                         "network": "محتاج شبكة"}.get(why, why)
                print(f"{label}: {len(names)} — " + "، ".join(names[:10])
                      + (" …" if len(names) > 10 else ""))
        if tracked:
            print(f"معروف إنه مكسور (في الأساس): {len(tracked)}")
        if fixed:
            print("بقى شغال، شيله من الأساس: " + "، ".join(fixed[:10]))
        if broken:
            print("محتاج إصلاح: " + "، ".join(r["example"] for r in broken[:40])
                  + (" …" if len(broken) > 40 else ""))
    return 1 if broken else 0


if __name__ == "__main__":
    raise SystemExit(main())

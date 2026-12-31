"""عمار تغطية: أي سطور من كود APL اتشغلت فعلاً وقت الاختبارات.

بيشتغل من غير أي مكتبة خارجية: بيحط ملف sitecustomize.py في مجلد مؤقت،
وبايته بيبدأ tracer من مكتبة بايثون القياسية (trace) في كل عملية بايثون
بتتشغّل تحت الأمر المطلوب — يعني العمليات الفرعية كمان، مش العملية الأم بس.
كل عملية بتكتب عدّادها في ملف، وفي الآخر بنجمعهم ونطلع تقرير.

وبيعد الفروع كمان: لو شرط اتجرب ناحية واحدة بس، السطر بيتقال عليه ناقص
ومكتوب الفرع اللي مااتجربش بيروح فين. وملفات APL بتتعد بأرقام سطور APL
بتاعتك مش بأرقام الكود المولّد.

الحدود اللي فاضلة بصراحة: شرط ناحيتينه على نفس السطر بيتحسب سطر واحد مش
فرعين، والسطور اللي بتتنفذ في C (جوّه بايثون نفسها) مش داخلة.
"""
from __future__ import annotations

import bisect
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SCOPE = "core"
DEFAULT_MIN = 0

SITECUSTOMIZE = '''\
"""بيتولد تلقائيًا من `عمار تغطية`: بيعد السطور اللي بتتنفذ في كل عملية."""
import atexit
import json
import os
import sys

_counts = {}
_arcs = {}
_last = {}


def _local(frame, event, arg):
    if event == "line":
        filename, lineno = frame.f_code.co_filename, frame.f_lineno
        _counts[(filename, lineno)] = _counts.get((filename, lineno), 0) + 1
        # الفرع بيتعرف من السطر اللي جاي منين: (سطر، سطر) اتعدّى ولا لأ.
        previous = _last.get(id(frame))
        if previous is not None and previous != lineno:
            key = (filename, previous, lineno)
            _arcs[key] = _arcs.get(key, 0) + 1
        _last[id(frame)] = lineno
    elif event == "return":
        _last.pop(id(frame), None)
    return _local


# ملفات بايثون نفسها ومكتباتها مش هدفنا، وتتبّعها بيبطّأ كل حاجة.
_SKIP = tuple({sys.prefix, sys.base_prefix, os.path.dirname(os.__file__)})


def _global(frame, event, arg):
    if event != "call":
        return None
    filename = frame.f_code.co_filename
    if not (filename.endswith(".py") or filename.endswith(".apl")):
        return None
    if filename.startswith(_SKIP):
        return None
    if filename.endswith("sitecustomize.py"):
        return None
    return _local


def _save():
    # لازم نوقف التتبع الأول: العدّاد بيتغير وإحنا بنلف عليه.
    sys.settrace(None)
    folder = os.environ.get("APL_COVER_DIR")
    if not folder:
        return
    try:
        packed = {}
        for (filename, lineno), hits in list(_counts.items()):
            packed.setdefault(os.path.abspath(filename), {})[str(lineno)] = hits
        crossed = {}
        for (filename, source, target), hits in list(_arcs.items()):
            crossed.setdefault(os.path.abspath(filename), {})["%d>%d" % (source, target)] = hits
        path = os.path.join(folder, "cover-%d.json" % os.getpid())
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"lines": packed, "arcs": crossed}, handle)
    except Exception:
        pass


if os.environ.get("APL_COVER_DIR"):
    atexit.register(_save)
    sys.settrace(_global)
    try:
        import threading
        threading.settrace(_global)
    except Exception:
        pass
'''


def _executable(code):
    """أرقام السطور القابلة للتنفيذ في كود مترجم."""
    import dis
    found = set()

    def walk(block):
        for _offset, lineno in dis.findlinestarts(block):
            if lineno:
                found.add(lineno)
        for const in block.co_consts:
            if hasattr(const, "co_code"):
                walk(const)

    walk(code)
    return found


def executable_lines(path):
    """أرقام السطور القابلة للتنفيذ في ملف بايثون (من الكود المترجم نفسه)."""
    source = Path(path).read_text(encoding="utf-8", errors="replace")
    try:
        code = compile(source, str(path), "exec")
    except SyntaxError:
        return set()
    return _executable(code)


#: قفزات مش شروط: مالهاش ناحيتين، فمش فروع.
_UNCONDITIONAL = ("JUMP_FORWARD", "JUMP_BACKWARD", "JUMP_ABSOLUTE", "JUMP",
                  "JUMP_BACKWARD_NO_INTERRUPT", "JUMP_NO_INTERRUPT")


def _line_at(starts, offsets, offset):
    """رقم السطر اللي الأمر اللي عند offset بيتبع له."""
    index = bisect.bisect_right(offsets, offset) - 1
    return starts[offsets[index]] if index >= 0 else None


def _jump_edges(code, found=None):
    """{سطر الشرط: أسطر الناحيتين} لكل شرط، من تعليمات القفز نفسها."""
    import dis
    found = {} if found is None else found
    starts = {offset: line for offset, line in dis.findlinestarts(code) if line}
    offsets = sorted(starts)
    instructions = list(dis.get_instructions(code))
    for position, instruction in enumerate(instructions):
        if instruction.opcode not in dis.hasjrel and instruction.opcode not in dis.hasjabs:
            continue
        name = instruction.opname
        if name in _UNCONDITIONAL or name.startswith("SETUP_") or name.startswith("END_ASYNC"):
            continue
        if not isinstance(instruction.argval, int):
            continue
        here = _line_at(starts, offsets, instruction.offset)
        target = _line_at(starts, offsets, instruction.argval)
        # السطر اللي بيتنفّذ لو الشرط ماطلعش: أول سطر مختلف عن سطر الشرط.
        # من 3.14 فيه تعليمة NOT_TAKEN من غير سطر بعد القفزة، فلو خدنا اللي
        # بعدها على طول بنرجع نفس سطر الشرط ونفقد الفرع التاني.
        after = None
        for following in instructions[position + 1:position + 12]:
            line = _line_at(starts, offsets, following.offset)
            if line is not None and line != here:
                after = line
                break
        if here is None:
            continue
        sides = {line for line in (target, after) if line is not None}
        # شرط ناحيتينه على نفس السطر سطر واحد، مش فرعين.
        if len(sides) < 2:
            continue
        found.setdefault(here, set()).update(sides)
    for const in code.co_consts:
        if hasattr(const, "co_code"):
            _jump_edges(const, found)
    return found


def branch_edges(path):
    """{سطر الشرط: أسطر الناحيتين} في ملف بايثون."""
    try:
        source = Path(path).read_text(encoding="utf-8", errors="replace")
        code = compile(source, str(path), "exec")
    except (OSError, SyntaxError):
        return {}
    return _jump_edges(code)


_APL_CACHE = {}


def apl_facts(path):
    """(الكود المولّد, {سطر مولّد: سطر APL}) لملف APL، أو None لو مااتترجمش."""
    key = str(Path(path).resolve())
    if key in _APL_CACHE:
        return _APL_CACHE[key]
    facts = None
    try:
        from core.runner.compiler import transpile
        from core.runner.debugger import line_map
        source = Path(path).read_text(encoding="utf-8", errors="replace")
        python = transpile(source)
        facts = (python, line_map(python))
    except Exception:
        facts = None
    _APL_CACHE[key] = facts
    return facts


def _apl_cover(path, python, mapping, gen_hits, arcs):
    """(السطور القابلة للتنفيذ, المغطاة, {سطر: ناحيتين}, الأقواس) بأرقام سطور APL."""
    try:
        code = compile(python, str(path), "exec")
    except SyntaxError:
        return set(), set(), {}, set()
    executable = {mapping[line] for line in _executable(code) if line in mapping}
    hit = {mapping[line] for line in gen_hits if line in mapping} & executable
    edges = {}
    for line, sides in _jump_edges(code).items():
        here = mapping.get(line)
        if here is None:
            continue
        mapped = {mapping[side] for side in sides if side in mapping} - {here}
        if len(mapped) >= 2:
            edges.setdefault(here, set()).update(mapped)
    crossed = set()
    for (source, destination) in (arcs or {}).get(str(path), {}):
        start, end = mapping.get(source), mapping.get(destination)
        if start is not None and end is not None and start != end:
            crossed.add((start, end))
    return executable, hit, edges, crossed


def _branch_stats(edges, crossed):
    """(عدد الفروع, اللي اتجرب, [(سطر, [فروع ما اتجربتش])])."""
    total = covered = 0
    missing = []
    for line in sorted(edges):
        sides = edges[line]
        gone = {side for side in sides if (line, side) in crossed}
        total += len(sides)
        covered += len(gone)
        if len(gone) < len(sides):
            missing.append((line, sorted(sides - gone)))
    return total, covered, missing


def run(command, cover_dir, cwd=None, env=None):
    """يشغّل الأمر والعدّادات شغالة. بيرجع (رمز الخروج, مجلد الملفات المؤقتة)."""
    shim = Path(tempfile.mkdtemp(prefix="apl-cover-shim-"))
    (shim / "sitecustomize.py").write_text(SITECUSTOMIZE, encoding="utf-8")
    cover_dir = Path(cover_dir)
    cover_dir.mkdir(parents=True, exist_ok=True)
    child_env = dict(env or os.environ)
    existing = child_env.get("PYTHONPATH", "")
    child_env["PYTHONPATH"] = os.pathsep.join([str(shim), str(ROOT)] + ([existing] if existing else []))
    child_env["APL_COVER_DIR"] = str(cover_dir)
    try:
        done = subprocess.run([str(part) for part in command], cwd=str(cwd or ROOT), env=child_env)
    finally:
        shutil.rmtree(shim, ignore_errors=True)
    return done.returncode, cover_dir


def _read(cover_dir):
    """(السطور, الأقواس) من ملفات العدّادات. بيقبل الشكل القديم والجديد."""
    lines, arcs = {}, {}
    for path in sorted(Path(cover_dir).glob("cover-*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        if "lines" in data or "arcs" in data:
            packed, crossed = data.get("lines") or {}, data.get("arcs") or {}
        else:
            packed, crossed = data, {}
        for filename, counted in packed.items():
            # realpath مش abspath: على ماك /var بيبقى /private/var، فمسار
            # واحد بيطلع بشكلين والقارئ بيدوّر بمفتاح تاني ومش بيجيبه.
            target = lines.setdefault(os.path.realpath(filename), {})
            for lineno, hits in (counted or {}).items():
                try:
                    target[int(lineno)] = target.get(int(lineno), 0) + int(hits)
                except (TypeError, ValueError):
                    continue
        for filename, counted in crossed.items():
            target = arcs.setdefault(os.path.realpath(filename), {})
            for key, hits in (counted or {}).items():
                try:
                    source, destination = (int(part) for part in str(key).split(">", 1))
                    target[(source, destination)] = target.get((source, destination), 0) + int(hits)
                except (TypeError, ValueError):
                    continue
    return lines, arcs


def merge(cover_dir):
    """{مسار الملف: {رقم السطر: عدد المرات}} من كل ملفات العدّادات."""
    return _read(cover_dir)[0]


def merge_arcs(cover_dir):
    """{مسار الملف: {(من سطر, لسطر): عدد المرات}} — الفروع اللي اتعدّت فعلاً."""
    return _read(cover_dir)[1]


def report(counts, scope=DEFAULT_SCOPE, root=ROOT, arcs=None):
    """صفوف التغطية لملفات النطاق: [{path, covered, total, percent}].

    لو اتدّت arcs، كل صف بياخد كمان عدد الفروع واللي اتجرب منها، وقائمة
    (سطر, [فروع ما اتجربتش]). وملفات .apl بتتحسب بأرقام سطور APL.
    """
    root = Path(root).resolve()
    base = (root / scope).resolve() if scope else root
    rows = []
    for filename in sorted(counts):
        path = Path(filename).resolve()
        if base != path and base not in path.parents:
            continue
        if path.suffix == ".py":
            total = executable_lines(path)
            if not total:
                continue
            hit = {line for line in counts[filename] if line in total}
            edges = branch_edges(path) if arcs else {}
            crossed = set(arcs.get(filename, {})) if arcs else set()
        elif path.suffix == ".apl":
            facts = apl_facts(path)
            if not facts:
                continue
            python, mapping = facts
            total, hit, edges, crossed = _apl_cover(path, python, mapping, counts[filename], arcs)
            if not total:
                continue
        else:
            continue
        row = {"path": path, "covered": len(hit), "total": len(total),
               "percent": 100.0 * len(hit) / len(total)}
        if arcs:
            branches, taken, missing = _branch_stats(edges, crossed)
            row.update({"branches": branches, "branches_covered": taken,
                        "branch_percent": (100.0 * taken / branches) if branches else 100.0,
                        "partial": missing})
        rows.append(row)
    rows.sort(key=lambda row: (row["percent"], row.get("branch_percent", 100.0)))
    return rows


def totals(rows):
    covered = sum(row["covered"] for row in rows)
    total = sum(row["total"] for row in rows)
    return covered, total, (100.0 * covered / total if total else 0.0)


def relative(path, root=ROOT):
    try:
        return str(Path(path).resolve().relative_to(Path(root).resolve()))
    except ValueError:
        return str(path)


def render_text(rows, root=ROOT, limit=40):
    """جدول في الطرفية: أضعف الملفات الأول، وبعده الفروع اللي ما اتجربتش."""
    lines = []
    for row in rows[:limit]:
        branches = ""
        if row.get("branches"):
            branches = "فروع %3d/%-3d  " % (row["branches_covered"], row["branches"])
        lines.append("  %5.1f%%  %4d/%-4d  %s%s" % (row["percent"], row["covered"], row["total"],
                                                    branches, relative(row["path"], root)))
    if len(rows) > limit:
        lines.append("  ... و%d ملف كمان (شوف التقرير الكامل بـ --خرج)" % (len(rows) - limit))
    gaps = [(row, line, sides) for row in rows for line, sides in row.get("partial", [])]
    if gaps:
        lines.append("")
        lines.append("  فروع ما اتجربتش (%d):" % len(gaps))
        for row, line, sides in gaps[:limit]:
            where = "%s:%d" % (relative(row["path"], root), line)
            targets = " ولا ".join("سطر %d" % side for side in sides)
            lines.append("    %-40s الفرع التاني ما اتجربش، بيروح %s" % (where, targets))
        if len(gaps) > limit:
            lines.append("    ... و%d فرع كمان" % (len(gaps) - limit))
    covered, total, percent = totals(rows)
    lines.append("")
    lines.append("  الإجمالي: %.1f%% (%d من %d سطر)" % (percent, covered, total))
    branch_total = sum(row.get("branches", 0) for row in rows)
    if branch_total:
        branch_hit = sum(row.get("branches_covered", 0) for row in rows)
        lines.append("  الفروع: %.1f%% (%d من %d فرع)"
                     % (100.0 * branch_hit / branch_total, branch_hit, branch_total))
    return "\n".join(lines)


def render_html(rows, counts, root=ROOT, title="تغطية APL"):
    """صفحة واحدة: جدول ملخص + الكود بسطور متلوّنة."""
    from html import escape
    covered, total, percent = totals(rows)
    style = ("body{font-family:system-ui,sans-serif;background:#111;color:#eee;padding:24px}"
             "table{border-collapse:collapse;width:100%;margin-bottom:24px}"
             "td,th{padding:6px 10px;border-bottom:1px solid #333;text-align:right}"
             ".low{color:#ff7b72}.mid{color:#e3b341}.high{color:#7ee787}"
             "pre{background:#0b0b0b;padding:12px;overflow:auto;line-height:1.45}"
             ".hit{background:#12351f}.miss{background:#3a1416}.partial{background:#3a3214}"
             "code{font-family:ui-monospace,monospace}")
    parts = ["<!doctype html>", '<html lang="ar" dir="rtl"><head><meta charset="utf-8">',
             f"<title>{escape(title)}</title>",
             "<style>" + style + "</style></head><body>",
             f"<h1>{escape(title)}</h1>",
             f"<p>الإجمالي: <b>{percent:.1f}%</b> ({covered} من {total} سطر)</p>",
             "<table><tr><th>الملف</th><th>التغطية</th><th>السطور</th><th>الفروع</th></tr>"]
    for row in rows:
        cls = "low" if row["percent"] < 50 else ("mid" if row["percent"] < 80 else "high")
        if row.get("branches"):
            branches = "%d/%d" % (row["branches_covered"], row["branches"])
        else:
            branches = "-"
        parts.append(f'<tr><td><code>{escape(relative(row["path"], root))}</code></td>'
                     f'<td class="{cls}">{row["percent"]:.1f}%</td>'
                     f'<td>{row["covered"]}/{row["total"]}</td>'
                     f'<td>{branches}</td></tr>')
    parts.append("</table>")
    for row in rows:
        path = row["path"]
        hits = counts.get(str(Path(path).resolve()), {})
        parts.append(f'<h2><code>{escape(relative(path, root))}</code> — {row["percent"]:.1f}%</h2>')
        parts.append("<pre>")
        try:
            source = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            source = []
        exec_lines = executable_lines(path)
        partial = {line for line, _sides in row.get("partial", [])}
        for number, line in enumerate(source, start=1):
            hit = hits.get(number)
            if number in partial:
                css = "partial"
            else:
                css = "hit" if hit else ("miss" if number in exec_lines else "")
            mark = f"{number:>4} " + (f"{hit:>5} " if hit else "      ")
            parts.append(f'<span class="{css}">{escape(mark + line)}</span>')
        parts.append("</pre>")
    parts.append("</body></html>")
    return "\n".join(parts)


HELP = """عمار تغطية — أي سطور وأي فروع من كودك اتشغلت فعلاً

  عمار تغطية                        يشغّل الاختبارات ويعد السطور والفروع
  عمار تغطية --أمر "python apl.py نسخة"   يقيس أمر معيّن بدل الاختبارات
  عمار تغطية --مسار core            النطاق (افتراضي core، و--مسار . للكل)
  عمار تغطية --خرج تغطية.html       تقرير HTML بسطور متلوّنة
  عمار تغطية --حد 60                يفشل (خروج 1) لو الإجمالي أقل من 60%

بيعد السطور في العمليات الفرعية كمان، مش العملية الأم بس. وبيعد الفروع: لو
شرط اتجرب ناحية واحدة بس، السطر بيتقال عليه ناقص ومكتوب الفرع اللي مااتجربش
بيروح فين. وملفات APL بتتعد بأرقام سطور APL بتاعتك مش بأرقام الكود المولّد.
الحدود اللي فاضلة: شرط ناحيتينه على نفس السطر بيتحسب سطر واحد مش فرعين،
والسطور اللي بتتنفذ في C جوه بايثون مش داخلة.
"""


def main(argv):
    args = list(argv)
    if any(a in ("-h", "--help", "مساعدة") for a in args):
        print(HELP)
        return 0
    command = [sys.executable, str(ROOT / "tests" / "run_tests.py")]
    out = None
    scope = DEFAULT_SCOPE
    minimum = DEFAULT_MIN
    quiet = any(a in ("--ملخص", "--summary", "-q") for a in args)
    index = 0
    while index < len(args):
        arg = args[index]
        if arg in ("--أمر", "--command", "--cmd") and index + 1 < len(args):
            import shlex
            command = shlex.split(args[index + 1])
            index += 2
            continue
        if arg in ("--خرج", "--out", "-o") and index + 1 < len(args):
            out = args[index + 1]
            index += 2
            continue
        if arg in ("--مسار", "--path", "--scope") and index + 1 < len(args):
            scope = args[index + 1]
            index += 2
            continue
        if arg in ("--حد", "--min") and index + 1 < len(args):
            try:
                minimum = float(args[index + 1])
            except ValueError:
                print(f"حد مش رقم: {args[index + 1]}", file=sys.stderr)
                return 2
            index += 2
            continue
        if arg in ("--ملخص", "--summary", "-q"):
            index += 1
            continue
        print(f"خيار مش معروف: {arg}\n{HELP}", file=sys.stderr)
        return 2
    cover_dir = Path(tempfile.mkdtemp(prefix="apl-cover-"))
    print("بشغّل الأمر والعدّاد شغال: " + " ".join(command))
    code, _ = run(command, cover_dir)
    counts = merge(cover_dir)
    arcs = merge_arcs(cover_dir)
    shutil.rmtree(cover_dir, ignore_errors=True)
    if not counts:
        print("مفيش عدّادات: الأمر ماشغّلش أي كود بايثون.", file=sys.stderr)
        return 2
    rows = report(counts, scope=scope, arcs=arcs)
    if not rows:
        print(f"مفيش ملفات في النطاق: {scope}", file=sys.stderr)
        return 2
    if not quiet:
        print(render_text(rows))
    covered, total, percent = totals(rows)
    if out:
        target = Path(out)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render_html(rows, counts), encoding="utf-8")
        print(f"التقرير اتكتب: {target}")
    if minimum and percent < minimum:
        print(f"التغطية {percent:.1f}% أقل من الحد {minimum:.0f}%", file=sys.stderr)
        return 1
    return code


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

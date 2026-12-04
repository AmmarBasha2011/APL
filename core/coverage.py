"""عمار تغطية: أي سطور من كود APL اتشغلت فعلاً وقت الاختبارات.

بيشتغل من غير أي مكتبة خارجية: بيحط ملف sitecustomize.py في مجلد مؤقت،
وبايته بيبدأ tracer من مكتبة بايثون القياسية (trace) في كل عملية بايثون
بتتشغّل تحت الأمر المطلوب — يعني العمليات الفرعية كمان، مش العملية الأم بس.
كل عملية بتكتب عدّادها في ملف، وفي الآخر بنجمعهم ونطلع تقرير.

الحدود بصراحة: ده عدّاد سطور، مش عدّاد فروع. السطر اللي بيتنفذ مرة واحدة
بيتحسب زيه زي اللي بيتنفذ ألف مرة، والتغطية على مستوى السطر مش على مستوى
الشرط. وكمان السطور اللي بتتنفذ في C (جوّه بايثون نفسها) مش داخلة.
"""
from __future__ import annotations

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


def _local(frame, event, arg):
    if event == "line":
        key = (frame.f_code.co_filename, frame.f_lineno)
        _counts[key] = _counts.get(key, 0) + 1
    return _local


# ملفات بايثون نفسها ومكتباتها مش هدفنا، وتتبّعها بيبطّأ كل حاجة.
_SKIP = tuple({sys.prefix, sys.base_prefix, os.path.dirname(os.__file__)})


def _global(frame, event, arg):
    if event != "call":
        return None
    filename = frame.f_code.co_filename
    if not filename.endswith(".py") or filename.startswith(_SKIP):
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
        path = os.path.join(folder, "cover-%d.json" % os.getpid())
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(packed, handle)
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


def executable_lines(path):
    """أرقام السطور القابلة للتنفيذ في ملف بايثون (من الكود المترجم نفسه)."""
    import dis
    source = Path(path).read_text(encoding="utf-8", errors="replace")
    try:
        code = compile(source, str(path), "exec")
    except SyntaxError:
        return set()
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


def merge(cover_dir):
    """{مسار الملف: {رقم السطر: عدد المرات}} من كل ملفات العدّادات."""
    merged = {}
    for path in sorted(Path(cover_dir).glob("cover-*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for filename, lines in data.items():
            # realpath مش abspath: على ماك /var بيبقى /private/var، فمسار
            # واحد بيطلع بشكلين والقارئ بيدوّر بمفتاح تاني ومش بيجيبه.
            target = merged.setdefault(os.path.realpath(filename), {})
            for lineno, hits in lines.items():
                try:
                    target[int(lineno)] = target.get(int(lineno), 0) + int(hits)
                except (TypeError, ValueError):
                    continue
    return merged


def report(counts, scope=DEFAULT_SCOPE, root=ROOT):
    """صفوف التغطية لملفات النطاق: [{path, covered, total, percent}]."""
    root = Path(root).resolve()
    base = (root / scope).resolve() if scope else root
    rows = []
    for filename in sorted(counts):
        path = Path(filename).resolve()
        if base != path and base not in path.parents:
            continue
        if path.suffix != ".py":
            continue
        total = executable_lines(path)
        if not total:
            continue
        hit = {line for line in counts[filename] if line in total}
        rows.append({"path": path, "covered": len(hit), "total": len(total),
                     "percent": 100.0 * len(hit) / len(total)})
    rows.sort(key=lambda row: row["percent"])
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
    """جدول في الطرفية: أضعف الملفات الأول."""
    lines = []
    for row in rows[:limit]:
        lines.append("  %5.1f%%  %4d/%-4d  %s" % (row["percent"], row["covered"], row["total"],
                                                  relative(row["path"], root)))
    if len(rows) > limit:
        lines.append("  ... و%d ملف كمان (شوف التقرير الكامل بـ --خرج)" % (len(rows) - limit))
    covered, total, percent = totals(rows)
    lines.append("")
    lines.append("  الإجمالي: %.1f%% (%d من %d سطر)" % (percent, covered, total))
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
             ".hit{background:#12351f}.miss{background:#3a1416}code{font-family:ui-monospace,monospace}")
    parts = ["<!doctype html>", '<html lang="ar" dir="rtl"><head><meta charset="utf-8">',
             f"<title>{escape(title)}</title>",
             "<style>" + style + "</style></head><body>",
             f"<h1>{escape(title)}</h1>",
             f"<p>الإجمالي: <b>{percent:.1f}%</b> ({covered} من {total} سطر)</p>",
             "<table><tr><th>الملف</th><th>التغطية</th><th>السطور</th></tr>"]
    for row in rows:
        cls = "low" if row["percent"] < 50 else ("mid" if row["percent"] < 80 else "high")
        parts.append(f'<tr><td><code>{escape(relative(row["path"], root))}</code></td>'
                     f'<td class="{cls}">{row["percent"]:.1f}%</td>'
                     f'<td>{row["covered"]}/{row["total"]}</td></tr>')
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
        for number, line in enumerate(source, start=1):
            hit = hits.get(number)
            css = "hit" if hit else ("miss" if number in exec_lines else "")
            mark = f"{number:>4} " + (f"{hit:>5} " if hit else "      ")
            parts.append(f'<span class="{css}">{escape(mark + line)}</span>')
        parts.append("</pre>")
    parts.append("</body></html>")
    return "\n".join(parts)


HELP = """عمار تغطية — أي سطور من كود APL اتشغلت فعلاً

  عمار تغطية                        يشغّل الاختبارات ويعد السطور اللي اتنفذت
  عمار تغطية --أمر "python apl.py نسخة"   يقيس أمر معيّن بدل الاختبارات
  عمار تغطية --مسار core            النطاق (افتراضي core، و--مسار . للكل)
  عمار تغطية --خرج تغطية.html       تقرير HTML بسطور متلوّنة
  عمار تغطية --حد 60                يفشل (خروج 1) لو الإجمالي أقل من 60%

بيعد السطور في العمليات الفرعية كمان، مش العملية الأم بس. عدّاد سطور مش
فروع: السطر بيتحسب مرة واحدة زي ألف مرة.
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
    shutil.rmtree(cover_dir, ignore_errors=True)
    if not counts:
        print("مفيش عدّادات: الأمر ماشغّلش أي كود بايثون.", file=sys.stderr)
        return 2
    rows = report(counts, scope=scope)
    if not rows:
        print(f"مفيش ملفات بايثون في النطاق: {scope}", file=sys.stderr)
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

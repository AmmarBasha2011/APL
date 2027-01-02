"""Find the slowest line of an APL program, in APL lines.

    عمار بروفايل ملف.apl [--أعلى 10]     (apl profile file.apl)
    عمار بروفايل ملف.apl --ذاكرة         (apl profile file.apl --memory)

Time is charged to the line that was running (self time: a line that calls a
function is not charged for that function's own lines). The report names APL
lines and shows the code, never the generated Python.

With --ذاكرة it runs the program again with tracemalloc on and reports the
biggest objects still alive at the end and the APL lines holding the most
bytes, so a program that eats memory has a line to blame, not just a number.
"""
from __future__ import annotations

import sys
import time
import types

from core.runner.debugger import _apl_line, line_map


def measure(compilation, namespace: dict):
    """Run the program and return ({apl_line: seconds}, {apl_line: hits}, total)."""
    filename = compilation.filename
    mapping = line_map(compilation.python)
    seconds, hits = {}, {}
    stack = []            # per live frame: [current apl line or None]
    clock = time.perf_counter
    state = {'last': 0.0}

    def charge(now):
        if stack and stack[-1][0] is not None:
            line = stack[-1][0]
            seconds[line] = seconds.get(line, 0.0) + (now - state['last'])

    def tracer(frame, event, arg):
        if frame.f_code.co_filename != filename:
            return None
        now = clock()
        if event == 'call':
            charge(now)
            stack.append([None])
        elif event == 'line':
            charge(now)
            if not stack:
                stack.append([None])
            line = _apl_line(mapping, frame.f_lineno)
            stack[-1][0] = line
            hits[line] = hits.get(line, 0) + 1
        elif event == 'return':
            charge(now)
            if stack:
                stack.pop()
        state['last'] = clock()
        return tracer

    previous = sys.gettrace()
    start = clock()
    state['last'] = start
    sys.settrace(tracer)
    try:
        exec(compilation.code, namespace)
    finally:
        sys.settrace(previous)
    return seconds, hits, clock() - start


def report(seconds: dict, hits: dict, total: float, lines, top: int = 10) -> str:
    """The table: the `top` slowest lines, most expensive first."""
    spent = sum(seconds.values()) or 1e-9
    rows = sorted(seconds.items(), key=lambda item: item[1], reverse=True)[:top]
    out = [f'أبطأ الأسطر (الوقت الكلي {total:.3f} ث، مع التتبع)', '',
           f'{"#":>2}  {"السطر":>5}  {"الوقت (ث)":>10}  {"النسبة":>6}  {"المرات":>8}  الكود']
    for rank, (line, secs) in enumerate(rows, 1):
        text = lines[line - 1].strip() if 0 < line <= len(lines) else ''
        if len(text) > 60:
            text = text[:57] + '...'
        out.append(f'{rank:>2}  {line:>5}  {secs:>10.4f}  {secs / spent * 100:>5.1f}%  {hits.get(line, 0):>8}  {text}')
    out.append('')
    out.append('الأرقام بتشمل تكلفة التتبع، فاستخدمها للمقارنة بين الأسطر مش كوقت حقيقي.')
    return '\n'.join(out)


def describe(obj) -> str:
    """Short note about one object: how many items a container holds."""
    if isinstance(obj, dict):
        return f'{len(obj)} مفتاح'
    if isinstance(obj, (list, tuple, set, frozenset)):
        return f'{len(obj)} عنصر'
    if isinstance(obj, (str, bytes, bytearray)):
        return f'{len(obj)} حرف'
    return ''


def size_text(size) -> str:
    """Bytes as something a person reads: 12 بايت، 3 كيلو، 10.2 ميجا."""
    if size >= 1024 * 1024:
        return f'{size / 1024 / 1024:.1f} ميجا'
    if size >= 1024:
        return f'{size / 1024:.0f} كيلو'
    return f'{size} بايت'


def measure_memory(compilation, namespace: dict, top: int = 10):
    """Run the program with tracemalloc on: (biggest objects, bytes per line, peak)."""
    import tracemalloc
    filename = compilation.filename
    mapping = line_map(compilation.python)
    before = set(namespace)
    tracemalloc.start()
    try:
        exec(compilation.code, namespace)
        peak = tracemalloc.get_traced_memory()[1]
        snapshot = tracemalloc.take_snapshot()
    finally:
        tracemalloc.stop()

    # The program's own variables, still alive when it finished, biggest first.
    # Only what the program made: the runtime's modules and helpers are not the
    # program's memory. Shallow size: a list of lists counts the list itself,
    # not what is inside it.
    skip = (types.ModuleType, types.FrameType, types.TracebackType, types.FunctionType,
            types.CodeType, types.BuiltinFunctionType, types.MethodType, type)
    objects = []
    for name in sorted(set(namespace) - before):
        obj = namespace[name]
        if name.startswith('__') or isinstance(obj, skip):
            continue
        try:
            size = sys.getsizeof(obj)
        except Exception:
            continue  # nosec B112 - نوع مش بيتقاس حجمه بيتخطى
        objects.append((size, type(obj).__name__, describe(obj), name))
    objects.sort(key=lambda row: row[0], reverse=True)

    # Bytes still held, charged to the APL line that allocated them.
    sites = {}
    for stat in snapshot.statistics('lineno'):
        frame = stat.traceback[0]
        if frame.filename != filename:
            continue
        line = _apl_line(mapping, frame.lineno)
        if line:
            sites[line] = sites.get(line, 0) + stat.size
    return objects[:top], sites, peak


def memory_report(objects, sites, peak: int, lines, top: int = 10) -> str:
    """The two tables: biggest live objects, then the lines holding the most bytes."""
    out = [f'أكبر الكائنات الحية (أعلى {len(objects)})', '',
           f'{"#":>2}  {"الحجم":>9}  {"النوع":>10}  {"المتغير":>8}  ملاحظة']
    for rank, (size, kind, note, name) in enumerate(objects, 1):
        out.append(f'{rank:>2}  {size_text(size):>9}  {kind:>10}  {name:>8}  {note}')

    out.append('')
    spent = sum(sites.values()) or 1
    rows = sorted(sites.items(), key=lambda item: item[1], reverse=True)[:top]
    out.append(f'أكتر الأماكن اللي بتاكل ذاكرة (أعلى {len(rows)})')
    out.append('')
    out.append(f'{"#":>2}  {"السطر":>5}  {"الذاكرة":>9}  {"النسبة":>6}  الكود')
    for rank, (line, size) in enumerate(rows, 1):
        text = lines[line - 1].strip() if 0 < line <= len(lines) else ''
        if len(text) > 60:
            text = text[:57] + '...'
        out.append(f'{rank:>2}  {line:>5}  {size_text(size):>9}  {size / spent * 100:>5.1f}%  {text}')
    out.append('')
    out.append(f'أعلى ذاكرة وقت التشغيل: {size_text(peak)}. '
               'الحجم حجم الكائن نفسه مش اللي جوّاه، والذاكرة لكل سطر هي اللي لسه محجوزة آخر البرنامج.')
    return '\n'.join(out)

"""Find the slowest line of an APL program, in APL lines.

    عمار بروفايل ملف.apl [--أعلى 10]     (apl profile file.apl)

Time is charged to the line that was running (self time: a line that calls a
function is not charged for that function's own lines). The report names APL
lines and shows the code, never the generated Python.
"""
from __future__ import annotations

import sys
import time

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

"""Trace and step through an APL program, in APL terms.

The interpreter runs Python, but a user thinks in APL lines, so both tools here
work on the APL source: the trace prints the APL line that is about to run, and
the stepper stops on it, never on the generated Python.

    عمار تتبع ملف.apl        print every APL line as it runs (no input needed)
    عمار مصحح ملف.apl        stop before each line and wait for a command

Commands in the stepper:

    (Enter) or س   خطوة — run this line, stop before the next
    ك or c         كمّل — run to the end, or to the next breakpoint
    م or v         متغيرات — print the program's variables
    اطبع تعبير     p تعبير — evaluate a name or expression in the program
    توقف 12        b 12 — add a breakpoint while the program is running
    توقف 12 لو س > 5  b 12 if س > 5 — stop on line 12 only when the condition holds
    امسح 12        d 12 — remove a breakpoint
    راقب تعبير     w تعبير — print this expression before every step
    امسح_راقب تعبير — stop watching it
    خ or q         خروج — stop here

Breakpoints are APL line numbers, or a function name to stop inside it every
time it is called: `عمار مصحح ملف.apl --توقف 12,20` and
`عمار مصحح ملف.apl --توقف حساب`. A condition on a breakpoint is evaluated in
the program's own namespace, so it sees the program's variables. Watched
expressions are printed with every line the stepper shows, and can also be set
up front: `عمار مصحح ملف.apl --راقب "س, ص"`.
"""
from __future__ import annotations

import sys

from core.runner.source import MARKER  # noqa: F401  (MARKER re-exported)


def line_map(python_code: str) -> dict:
    """Generated Python line → APL line, built once per program.

    `source_line` scans from the top on every call, which is fine for an error
    and far too slow for a traceback on every executed line.
    """
    mapping = {}
    current = 1
    for number, line in enumerate(python_code.splitlines(), 1):
        match = MARKER.match(line)
        if match:
            current = int(match.group(1))
        mapping[number] = current
    return mapping


def _apl_line(mapping: dict, generated: int) -> int:
    return mapping.get(generated, mapping.get(generated - 1, 1))


def _variables(namespace: dict, hidden=frozenset()) -> str:
    visible = {name: value for name, value in namespace.items()
               if not name.startswith('_') and name not in hidden}
    if not visible:
        return '  (مفيش متغيرات لسه)'
    lines = []
    for name in sorted(visible):
        text = repr(visible[name])
        if len(text) > 70:
            text = text[:67] + '…'
        lines.append(f'  {name} = {text}')
    return '\n'.join(lines)


def _first_line_of(source_lines, name):
    """APL line of a function definition, so a name can be a breakpoint."""
    import re
    patterns = (
        rf'^\s*دالة\s+{re.escape(name)}\s*\(',
        rf'^\s*دالة_{re.escape(name)}\s*\(',
        rf'^\s*دالة_غير_متزامنة\s+{re.escape(name)}\s*\(',
        rf'^\s*def\s+{re.escape(name)}\s*\(',
    )
    for number, line in enumerate(source_lines, 1):
        if any(re.match(pattern, line) for pattern in patterns):
            return number
    return None


def run(compilation, namespace: dict, interactive: bool = False,
        breakpoints=(), out=None, source: str | None = None,
        hidden=frozenset(), name_stops=(), watch=()) -> int:
    """Run one compiled program, tracing or stepping through its APL lines."""
    out = out or sys.stdout
    filename = compilation.filename
    mapping = line_map(compilation.python)
    lines = (source if source is not None else compilation.source).split('\n')
    stops = {line: None for line in breakpoints}   # سطر -> شرط أو None
    watches = [text for text in watch if text]
    names = {name for name in name_stops if name}
    forced = set()          # frames entered through a named breakpoint
    state = {'last': None, 'continue': not interactive, 'quit': False}

    def show(apl_line: int) -> None:
        text = lines[apl_line - 1].strip() if 0 < apl_line <= len(lines) else ''
        print(f'{apl_line:>4}: {text}', file=out, flush=True)
        for expression in watches:
            try:
                value = eval(expression, namespace)  # the program's own namespace
            except NameError:
                # عادي: المراقبة بتتحسب قبل السطر، والمتغير ممكن ميتعرّفش لسه
                print(f'  راقب {expression}: لسه مش متعرّف', file=out, flush=True)
            except Exception as error:
                print(f'  راقب {expression}: مش عارف أحسبه ({error})', file=out, flush=True)
            else:
                print(f'  راقب {expression} = {value!r}', file=out, flush=True)

    def condition_holds(apl_line: int) -> bool:
        """الشرط بيتحسب في مساحة البرنامج نفسه، ولو وقع بنوقف ونقول السبب."""
        condition = stops.get(apl_line)
        if not condition:
            return True
        try:
            return bool(eval(condition, namespace))
        except Exception as error:
            print(f'  شرط السطر {apl_line} مش عارف يتحسب ({error})، هنوقف',
                  file=out, flush=True)
            return True

    def evaluate(expression):
        try:
            value = eval(expression, namespace)  # the program's own namespace
        except Exception as error:  # a bad expression must not stop the debugger
            print(f'  مش عارف أحسب {expression}: {error}', file=out, flush=True)
            return
        print(f'  {expression} = {value!r}', file=out, flush=True)

    def ask(apl_line: int) -> None:
        show(apl_line)
        while True:
            try:
                answer = input('(خطوة/كمّل/متغيرات/اطبع/توقف/امسح/خروج) ').strip()
            except EOFError:
                state['continue'] = True
                return
            word, _, rest = answer.partition(' ')
            rest = rest.strip()
            if answer in ('', 'س', 's'):
                return
            if answer in ('ك', 'c'):
                state['continue'] = True
                return
            if answer in ('م', 'v'):
                print(_variables(namespace, hidden), file=out, flush=True)
                continue
            if answer in ('خ', 'q'):
                state['quit'] = True
                return
            if word in ('اطبع', 'p', 'ع') and rest:
                evaluate(rest)
                continue
            if word in ('توقف', 'b') and rest:
                number, _, condition = rest.partition(' لو ')
                number, condition = number.strip(), condition.strip()
                if number.isdigit():
                    stops[int(number)] = condition or None
                    note = f' لو {condition}' if condition else ''
                    print(f'  نقطة توقف على السطر {int(number)}{note}', file=out, flush=True)
                    continue
            if word in ('امسح', 'd') and rest.isdigit():
                stops.pop(int(rest), None)
                print(f'  اتمسحت نقطة التوقف على السطر {int(rest)}', file=out, flush=True)
                continue
            if word in ('راقب', 'w') and rest:
                if rest not in watches:
                    watches.append(rest)
                print(f'  بتراقب {rest}', file=out, flush=True)
                continue
            if word in ('امسح_راقب', 'unwatch') and rest:
                if rest in watches:
                    watches.remove(rest)
                print(f'  مبقاش بيراقب {rest}', file=out, flush=True)
                continue
            print('  أوامر: خطوة (Enter)، كمّل (ك)، متغيرات (م)، اطبع تعبير، '
                  'توقف سطر [لو شرط]، امسح سطر، راقب تعبير، خروج (خ)', file=out)

    def tracer(frame, event, arg):
        if frame.f_code.co_filename != filename:
            return None
        if event == 'call':
            if frame.f_code.co_name in names:
                forced.add(id(frame))
                if interactive:
                    print(f'  → دالة {frame.f_code.co_name}', file=out, flush=True)
            return tracer
        if event == 'return':
            forced.discard(id(frame))
            return tracer
        if event == 'line':
            apl_line = _apl_line(mapping, frame.f_lineno)
            entered = id(frame) in forced
            if entered:
                forced.discard(id(frame))
            if entered or apl_line != state['last']:
                state['last'] = apl_line
                if interactive:
                    if entered or not state['continue'] or (
                            apl_line in stops and condition_holds(apl_line)):
                        state['continue'] = False
                        ask(apl_line)
                else:
                    show(apl_line)
            if state['quit']:
                raise SystemExit(130)
        return tracer

    previous = sys.gettrace()
    sys.settrace(tracer)
    try:
        exec(compilation.code, namespace)
    finally:
        sys.settrace(previous)
    return 0

"""A dotted requirement is tried whole first, and only then under its head - loudly.

Why (main, 26 Dec): `pip_requirements` used to shorten every dotted name to its first segment,
so oslo.context became oslo, Mastodon.py became Mastodon and 33 catalog rows could never install.
The string cannot tell a package with a dot in its name from a submodule path (numpy.char), so the
decision belongs to pip: full name first, head only after it fails, never the other way round.

Usage:  python tests/test_pip_fallback.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.cli import _install_with_head_fallback, _pip_spec_head

FAILURES = []


def check(name, got, want):
    ok = got == want
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  got %r want %r" % (got, want)))
    if not ok:
        FAILURES.append(name)


class Result:
    def __init__(self, returncode):
        self.returncode = returncode
        self.stdout = ''
        self.stderr = 'failed: %s' % returncode


def runner(failing):
    """A pip stand-in: every spec in `failing` fails, everything else installs."""
    calls = []

    def run(spec):
        calls.append(spec)
        return Result(1 if spec in failing else 0)

    return calls, run


# The head of a spec, with extras and pins kept.
check('head of oslo.context', _pip_spec_head('oslo.context'), 'oslo')
check('head keeps the pin', _pip_spec_head('numpy.char>=1.20'), 'numpy>=1.20')
check('a plain name has no head', _pip_spec_head('numpy'), None)
check('a plain name with a pin has no head', _pip_spec_head('numpy>=1.20'), None)

# Direction 1: the full name works, so the head is never tried.
calls, run = runner(set())
ok, _ = _install_with_head_fallback('oslo.context', run, say=lambda *a: None)
check('full name first, and it is the only call', calls, ['oslo.context'])
check('full name that works is installed', ok, True)

# Direction 2: the full name fails, the head works, and the fallback says so out loud.
lines = []
calls, run = runner({'numpy.char'})
ok, _ = _install_with_head_fallback('numpy.char', run, owner='numpy_char', say=lines.append)
check('order is full name then head', calls, ['numpy.char', 'numpy'])
check('the fallback still installs the library', ok, True)
check('the fallback is announced',
      len(lines) == 1 and 'numpy.char' in lines[0] and 'numpy' in lines[0], True)
check('the fallback names the library', bool(lines) and 'numpy_char' in lines[0], True)

# A plain name that fails is not retried at all: there is nothing to retry to.
calls, run = runner({'numpy'})
ok, _ = _install_with_head_fallback('numpy', run, say=lambda *a: None)
check('a plain name is tried once', calls, ['numpy'])
check('a plain name that fails stays failed', ok, False)

# Both failing is a failure, not a fallback.
calls, run = runner({'numpy.char', 'numpy'})
ok, _ = _install_with_head_fallback('numpy.char', run, say=lambda *a: None)
check('both failing is a failure', ok, False)
check('both were tried, in order', calls, ['numpy.char', 'numpy'])

if FAILURES:
    print('%d check(s) failed' % len(FAILURES))
    sys.exit(1)
sys.exit(0)

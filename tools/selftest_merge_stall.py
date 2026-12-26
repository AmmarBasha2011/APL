#!/usr/bin/env python3
"""Prove the catalog merge-stall alarm still fires, without faking a defect on main.

The watch itself must only ever go red for a real defect, so the proof lives here: this
runs tools/check_merge_stall.py against a clock and a pending count it chooses, and
asserts the verdict it is supposed to reach. Green here means the alarm's logic is intact;
red here means the alarm is broken, and the watch would miss a real stall.

  rows waiting + past the due line (10 h)   -> defect (late fire)
  rows waiting + past the stall line (16 h) -> defect (stall)
  nothing waiting + old catalog     -> healthy
  pending set unreadable            -> cannot tell

Exit 0 when every case matches, 1 when one does not.
"""
import datetime as dt
import subprocess
import sys


def merged_at():
    out = subprocess.run(['git', 'log', '-1', '--format=%cI', 'origin/main', '--', 'data/libraries.json'],
                         capture_output=True, text=True)
    if out.returncode:
        raise SystemExit('cannot read the catalog clock: ' + (out.stderr or out.stdout).strip()[:200])
    return dt.datetime.fromisoformat(out.stdout.strip())


def run(now, pending=None, pending_file=None):
    stamp = now.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    args = [sys.executable, 'tools/check_merge_stall.py', '--now', stamp]
    if pending is not None:
        args += ['--pending-count', str(pending)]
    if pending_file is not None:
        args += ['--pending-file', pending_file]
    p = subprocess.run(args, capture_output=True, text=True)
    return p.returncode, (p.stdout or '') + (p.stderr or '')


def main():
    merged = merged_at()
    cases = [
        ('late fire', merged + dt.timedelta(hours=10.5), 5, None, 1, 'late fire'),
        ('stall', merged + dt.timedelta(hours=16.5), 5, None, 1, 'stall'),
        ('nothing waiting', merged + dt.timedelta(hours=20), 0, None, 0, 'nothing waiting'),
        ('cannot tell', merged + dt.timedelta(hours=20), None, 'data/no_such_pending.json', 2, 'CANNOT TELL'),
    ]
    bad = 0
    for name, now, pending, pending_file, want_code, want_text in cases:
        code, out = run(now, pending, pending_file)
        ok = code == want_code and want_text in out
        bad += 0 if ok else 1
        print('%s %s: exit %d (want %d), %s' % ('ok  ' if ok else 'FAIL', name, code, want_code,
                                                out.strip().splitlines()[-1] if out.strip() else '(no output)'))
    print('selftest: %s' % ('the alarm still fires' if not bad else '%d case(s) broken' % bad))
    return 0 if not bad else 1


if __name__ == '__main__':
    sys.exit(main())

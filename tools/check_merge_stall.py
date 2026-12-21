#!/usr/bin/env python3
"""A merge that should have fired and did not is a defect.

The catalog lane's own rule: a merge is due 3 h after the last commit touching
data/libraries.json, and a catalog that has not moved for 4 h is a stall. This runs on
APL's scheduler, which demonstrably fires, and reads the catalog state instead of living
in the repository it watches.

  late fire   due 3 h ago and nothing was opened (no merge-* branch ahead of main)
  sat         a merge-* branch has been ahead of main for more than 1 h
  stall       the catalog has not moved for 4 h

A merge branch counts as open only while its data/libraries.json holds more rows than
main's: the branch that produced a squash merge stays behind for ever, and counting it
would read as an open merge.

Exit 0 healthy, 1 defect, 2 cannot tell. 2 is loud too: silence must never mean "fine".
"""
import argparse
import datetime as dt
import json
import subprocess
import sys


def sh(*args):
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(' '.join(args) + ': ' + (r.stderr or r.stdout).strip()[:200])
    return r.stdout


def parse_iso(s):
    s = s.strip()
    if s.endswith('Z'):
        s = s[:-1] + '+00:00'
    d = dt.datetime.fromisoformat(s)
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def rows_at(ref):
    try:
        return len(json.loads(sh('git', 'show', ref + ':data/libraries.json')))
    except Exception:
        return None


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--due-hours', type=float, default=3.0)
    p.add_argument('--stall-hours', type=float, default=4.0)
    p.add_argument('--sit-hours', type=float, default=1.0)
    p.add_argument('--now', default=None)
    a = p.parse_args()

    try:
        merged = parse_iso(sh('git', 'log', '-1', '--format=%cI', 'origin/main', '--', 'data/libraries.json'))
        now = parse_iso(a.now) if a.now else dt.datetime.now(dt.timezone.utc)
        main_rows = rows_at('origin/main')
        if not main_rows:
            raise RuntimeError('could not read data/libraries.json at origin/main')
        try:
            sh('git', 'fetch', '--quiet', 'origin', '+refs/heads/merge-*:refs/remotes/origin/merge-*')
        except RuntimeError:
            # No merge-* branches on the remote, or offline: the branch list below is
            # then empty and the run reports the catalog age on its own.
            pass
        refs = [r for r in sh('git', 'for-each-ref', '--format=%(refname)', 'refs/remotes/origin/merge-*').split() if r]
        open_branches = []
        for ref in refs:
            n = rows_at(ref)
            if n and n > main_rows:
                open_branches.append((parse_iso(sh('git', 'log', '-1', '--format=%cI', ref)), ref))
        open_branches.sort()
    except Exception as e:
        print('CANNOT TELL: %s' % e)
        return 2

    age = (now - merged).total_seconds() / 3600.0
    sat = (now - open_branches[0][0]).total_seconds() / 3600.0 if open_branches else None
    print('catalog %d rows | merge age %.1f h (last %s) | open merge branches %d%s'
          % (main_rows, age, merged.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
             len(open_branches), '' if sat is None else ' (oldest %.1f h: %s)' % (sat, open_branches[0][1])))

    if sat is not None and sat >= a.sit_hours:
        print('DEFECT opened and sat: %s has been ahead of main for %.1f h, past the %.0f h line. '
              'The merge opened; nobody landed it.' % (open_branches[0][1], sat, a.sit_hours))
        return 1
    if age >= a.stall_hours:
        print('DEFECT stall: the catalog has not moved for %.1f h, past the %.0f h line, and %d merge branch(es) are open.'
              % (age, a.stall_hours, len(open_branches)))
        return 1
    if age >= a.due_hours and not open_branches:
        print('DEFECT late fire: the merge was due %.1f h ago and nothing was opened (no merge-* branch ahead of main).'
              % age)
        return 1
    print('OK: below the lines, or a merge is in flight (due at %.0f h, sit at %.0f h, stall at %.0f h)'
          % (a.due_hours, a.sit_hours, a.stall_hours))
    return 0


if __name__ == '__main__':
    sys.exit(main())

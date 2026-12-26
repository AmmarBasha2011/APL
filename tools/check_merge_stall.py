#!/usr/bin/env python3
"""A merge that should have fired and did not is a defect.

This runs on APL's scheduler and reads the catalog state instead of living in the
repository it watches.

  late fire   rows are waiting and the merge came due 10 h ago with nothing opened
  sat         a merge-* branch has been ahead of main for more than 1 h
  stall       rows are waiting and the catalog has not moved for 16 h

The lines are 10 h and 16 h because GitHub throttles the cron: this workflow asks for every
30 minutes and actually runs about four times a day, so the real detection window is 10-16 h
(main, 27 Dec). The merge itself is due at 3 h and is driven by the pool lane; this is the
safety net that catches it when the lane is stuck, not the mechanism that lands it.

Rows waiting come from data/pending_merge.json (the flip's own pending set). With nothing
waiting there is nothing to merge, so an old catalog is healthy, not late: the age lines
only fire when at least one row is waiting. A pending set that cannot be read is a
cannot-tell, never a quiet pass.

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


def pending_rows(ref, path):
    """Rows waiting for a catalog merge, from the flip's pending set at ref."""
    doc = json.loads(sh('git', 'show', '%s:%s' % (ref, path)))
    rows = doc.get('rows') if isinstance(doc, dict) else doc
    if rows is None:
        raise RuntimeError('%s at %s has no rows' % (path, ref))
    return len(rows)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--due-hours', type=float, default=10.0)
    p.add_argument('--stall-hours', type=float, default=16.0)
    p.add_argument('--sit-hours', type=float, default=1.0)
    p.add_argument('--schedule-hours', type=float, default=6.0,
                   help='worst-case gap to the next scheduled run, printed with the status')
    p.add_argument('--now', default=None)
    p.add_argument('--pending-file', default='data/pending_merge.json')
    p.add_argument('--pending-count', type=int, default=None,
                   help='override the pending count, to prove the alarm end to end')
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
        pending = a.pending_count if a.pending_count is not None else pending_rows('origin/main', a.pending_file)
    except Exception as e:
        print('CANNOT TELL: %s' % e)
        return 2

    age = (now - merged).total_seconds() / 3600.0
    sat = (now - open_branches[0][0]).total_seconds() / 3600.0 if open_branches else None
    print('catalog %d rows | merge age %.1f h (last %s) | open merge branches %d%s | rows waiting %d | '
          'next scheduled ~%.0f h (GitHub throttles the cron: detection window %.0f-%.0f h)'
          % (main_rows, age, merged.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
             len(open_branches), '' if sat is None else ' (oldest %.1f h: %s)' % (sat, open_branches[0][1]),
             pending, a.schedule_hours, a.due_hours, a.stall_hours))

    if sat is not None and sat >= a.sit_hours:
        print('DEFECT opened and sat: %s has been ahead of main for %.1f h, past the %.0f h line. '
              'The merge opened; nobody landed it.' % (open_branches[0][1], sat, a.sit_hours))
        return 1
    if not pending:
        print('OK: nothing waiting for a merge (catalog age %.1f h, %d open merge branch(es)); the age lines do not '
              'apply while rows waiting is 0.' % (age, len(open_branches)))
        return 0
    if age >= a.stall_hours:
        print('DEFECT stall: %d row(s) waiting and the catalog has not moved for %.1f h, past the %.0f h line, and '
              '%d merge branch(es) are open.' % (pending, age, a.stall_hours, len(open_branches)))
        return 1
    if age >= a.due_hours and not open_branches:
        print('DEFECT late fire: %d row(s) waiting and the merge was due %.1f h ago with nothing opened '
              '(no merge-* branch ahead of main).' % (pending, age))
        return 1
    print('OK: below the lines, or a merge is in flight (due at %.0f h, sit at %.0f h, stall at %.0f h)'
          % (a.due_hours, a.sit_hours, a.stall_hours))
    return 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""Open the catalog merge PR when the merge is due, with no agent in the loop.

The merge itself is pipeline/4_catalog_pr.py - this only decides that it is time and hands
it the rows. The rows come from data/pending_merge.json, which pypi/flip_rows.py rewrites
in the same commit as every flip in the private queue repository, because an APL workflow
cannot read that repository and a personal token in a public repository's Actions secrets
would put every workflow in this repository behind it.

Two copies of the queue's published set are safe only while someone compares them, so this
refuses to act on a file it cannot trust:
  * the file must carry generated_at newer than the last commit touching data/libraries.json,
    otherwise rows flipped since the last merge are missing from it and opening would ship a
    merge that silently skips them;
  * every row it opens with is checked against the catalog again here.
A stale or missing file exits 2, which fails the run and raises the issue: a merge that
should have fired and did not is a defect.
"""
import argparse
import datetime as dt
import json
import os
import subprocess
import tempfile
import sys

PENDING = 'data/pending_merge.json'
CATALOG = 'data/libraries.json'


def sh(*args, check=True):
    r = subprocess.run(args, capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(' '.join(args) + ': ' + (r.stderr or r.stdout).strip()[:300])
    return (r.stdout + r.stderr)


def parse_iso(s):
    s = s.strip()
    if s.endswith('Z'):
        s = s[:-1] + '+00:00'
    d = dt.datetime.fromisoformat(s)
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--due-hours', type=float, default=3.0)
    p.add_argument('--max-rows', type=int, default=100)
    p.add_argument('--now', default=None)
    a = p.parse_args()

    try:
        merged = parse_iso(sh('git', 'log', '-1', '--format=%cI', 'origin/main', '--', CATALOG))
        now = parse_iso(a.now) if a.now else dt.datetime.now(dt.timezone.utc)
        age = (now - merged).total_seconds() / 3600.0
        if age < a.due_hours:
            print('not due: %.1f h since the last merge, due at %.0f h' % (age, a.due_hours))
            return 0
        if not os.path.exists(PENDING):
            print('CANNOT TELL: %s is missing, so the published rows cannot be trusted' % PENDING)
            return 2
        with open(PENDING, encoding='utf-8') as fh:
            pending = json.load(fh)
        generated = parse_iso(pending['generated_at'])
        with open(CATALOG, encoding='utf-8') as fh:
            # Repo pointer, never the name: the catalog is keyed by module name while a row's
            # repo carries the distribution name, so a name test would re-open rows that are
            # already merged. Same rule as pypi/CATALOG_GAP.md.
            catalog = set()
            for row in json.load(fh):
                tail = (row.get('repo') or '').rstrip('/').split('/')[-1]
                catalog.add((tail or ('apl-' + (row.get('name') or ''))).lower())
    except Exception as e:
        print('CANNOT TELL: %s' % e)
        return 2

    rows = [r for r in pending.get('rows', [])
            if r.get('name') and ('apl-' + r['name']).lower() not in catalog]
    if not rows:
        print('nothing to merge: the file lists %d row(s) and the catalog already holds every one'
              % len(pending.get('rows', [])))
        return 0

    # Only a file that still has work in it can hide work: if it was written before the last
    # merge, a flip since then would be missing from it. With nothing left in it there is
    # nothing to hide, and refusing there would raise an alarm after every merge.
    if generated <= merged:
        print('CANNOT TELL: %s was written %s, before the last merge at %s, and still lists %d '
              'row(s) the catalog lacks. A flip since then would be missing from it, so opening '
              'now could ship a merge that skips rows.'
              % (PENDING, generated.strftime('%Y-%m-%dT%H:%M:%SZ'),
                 merged.strftime('%Y-%m-%dT%H:%M:%SZ'), len(rows)))
        return 2

    rows = rows[:a.max_rows]
    with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False, encoding='utf-8') as fh:
        json.dump(rows, fh, ensure_ascii=False)
        rows_path = fh.name
    print('opening a merge of %d row(s) at merge age %.1f h: %s'
          % (len(rows), age, ', '.join(r['name'] for r in rows[:10]) + (' ...' if len(rows) > 10 else '')))
    print(sh('python3', 'pipeline/4_catalog_pr.py', 'open', rows_path))
    print(sh('python3', 'pipeline/4_catalog_pr.py', 'push'))
    return 0


if __name__ == '__main__':
    sys.exit(main())

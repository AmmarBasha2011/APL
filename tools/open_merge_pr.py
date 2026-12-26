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
import urllib.request

PENDING = 'data/pending_merge.json'
CATALOG = 'data/libraries.json'


def sh(*args, check=True):
    r = subprocess.run(args, capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(' '.join(args) + ': ' + (r.stderr or r.stdout).strip()[:300])
    return (r.stdout + r.stderr)


def api_json(path):
    req = urllib.request.Request('https://api.github.com/repos/AmmarBasha2011/APL' + path,
                                 headers={'Authorization': 'token ' + os.environ['GH_TOKEN'],
                                          'Accept': 'application/vnd.github+json'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def parse_iso(s):
    s = s.strip()
    if s.endswith('Z'):
        s = s[:-1] + '+00:00'
    d = dt.datetime.fromisoformat(s)
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def catalog_rows(rev):
    """How many rows data/libraries.json holds at a revision, or None when it cannot be read."""
    try:
        return len(json.loads(sh('git', 'show', '%s:%s' % (rev, CATALOG))))
    except Exception:
        return None


def last_adding_merge():
    """The newest commit that ADDED rows to the catalog, with the counts either side.

    Why not the last commit of any kind (main, 26 Dec): #872 removed two rows and added none, and
    this guard then refused a pending file that was exactly right - a removal cannot leave the file
    short of rows, so it cannot hide a flip. Only a merge that added rows can. The age that decides
    "is a merge due" is still measured from the last merge of any kind, because a merge just landed.
    """
    lines = sh('git', 'log', '-n', '12', '--format=%H %cI', 'origin/main', '--',
               CATALOG).strip().splitlines()
    for line in lines:
        parts = line.split()
        if len(parts) != 2:
            continue
        sha, when = parts
        now_rows, before_rows = catalog_rows(sha), catalog_rows(sha + '^')
        if now_rows is None or before_rows is None:
            continue
        if now_rows > before_rows:
            return parse_iso(when), now_rows, before_rows
    if lines:
        return parse_iso(lines[0].split()[1]), None, None
    raise RuntimeError('no commit touches %s' % CATALOG)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--due-hours', type=float, default=3.0)
    p.add_argument('--max-rows', type=int, default=100)
    p.add_argument('--now', default=None)
    a = p.parse_args()

    try:
        merged = parse_iso(sh('git', 'log', '-1', '--format=%cI', 'origin/main', '--', CATALOG))
        added_at, rows_now, rows_before = last_adding_merge()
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
    if generated <= added_at:
        print('CANNOT TELL: %s was written %s, before the last merge that added rows at %s '
              '(%s -> %s rows), and still lists %d row(s) the catalog lacks. A flip since then '
              'would be missing from it, so opening now could ship a merge that skips rows.'
              % (PENDING, generated.strftime('%Y-%m-%dT%H:%M:%SZ'),
                 added_at.strftime('%Y-%m-%dT%H:%M:%SZ'), rows_before, rows_now, len(rows)))
        return 2

    # One catalog batch PR at a time (main, 22 Dec). On 22 Dec two PRs carried the same eleven
    # rows: #807 was opened at 14:21 pointing at a branch whose push had been rejected, the lane
    # opened #808 at 14:23 on a fresh branch because #807 looked stale, and both were merged. The
    # row test above cannot catch that - when #808 was opened the rows were not in the catalog
    # yet - so the guard has to be the open PR itself. Refuse, name it, and let the lane merge or
    # close it first; a refused open is visible, a second PR is not.
    try:
        open_prs = api_json('/pulls?state=open&per_page=50')
    except Exception as e:
        print('CANNOT TELL: could not list open pull requests: %s' % e)
        return 2
    blocking = [q for q in open_prs if ((q.get('head') or {}).get('ref') or '').startswith('wave3-')]
    if blocking:
        q = blocking[0]
        print('REFUSING: #%d "%s" is already open with a catalog batch (%s). One at a time: merge '
              'or close it, then open the next.' % (q['number'], (q.get('title') or '')[:60],
                                                    (q.get('head') or {}).get('ref')))
        return 3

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

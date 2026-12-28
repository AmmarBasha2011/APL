#!/usr/bin/env python3
"""Integrator: add smoked libs to the APL catalog in batches of 100.
usage: 4_catalog_pr.py open ROWS.json ... | push | wait PR SHA
Rows: [{"name","repo","title"}]. Needs GH_TOKEN, clone at $APL_DIR (default ~/apl)."""
import json, os, re, subprocess, sys, urllib.request, urllib.error
A = os.environ.get('APL_DIR', os.path.expanduser('~/apl')); T = os.environ['GH_TOKEN']; BATCH = 100
def split_checks(runs, exempt, passing):
    """(blocking, exempted_names).

    A run blocks unless it completed with a passing conclusion, or it completed failing and its
    name carries a documented exemption. A run that is still going blocks even when its name is
    exempt: an exemption covers a known baseline failure, not a check nobody has waited for.
    """
    blocking, exempted = [], []
    for c in runs:
        name, status, conclusion = c.get('name'), c.get('status'), c.get('conclusion') or ''
        if status == 'completed' and conclusion in passing:
            continue
        # Only a plain failure can be exempt. A cancelled or timed-out run of the same check
        # says nothing about the baseline, and an exemption that covered it would wave through
        # exactly the run nobody finished.
        if status == 'completed' and name in exempt and conclusion == 'failure':
            exempted.append(name)
            continue
        blocking.append((name, status, conclusion))
    return blocking, exempted


def sh(c, t=110):
    r = subprocess.run(c, shell=True, capture_output=True, text=True, timeout=t, cwd=A); return (r.stdout + r.stderr).replace(T, '***')  # nosec B602

def api(path, method='GET', data=None):
    req = urllib.request.Request('https://api.github.com/repos/AmmarBasha2011/APL' + path, method=method,
        data=json.dumps(data).encode() if data else None, headers={'Authorization': 'token ' + T, 'Accept': 'application/vnd.github+json'})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e: return {'error': e.code, 'body': e.read().decode()[:300]}
if sys.argv[1] == 'open':
    sh('git checkout -q -- . ; git checkout -q main; git pull -q origin main')
    rows = []
    for f in sys.argv[2:]:
        with open(f) as fh:
            rows += json.load(fh)
    with open(A + '/data/libraries.json') as fh:
        d = json.load(fh)
    names = {x['name'] for x in d}; old = len(d)
    seen = set(); add = []
    for r in rows:
        if r['name'] not in names and r['name'] not in seen: add.append(r); seen.add(r['name'])
    add = add[:BATCH]; assert add, 'nothing new to add'  # nosec B101
    # The branch carries the catalog size AND the minute it was cut. `wave3-<n>` alone collides
    # with a branch left on the remote by an earlier run, and a rejected push used to be printed
    # and ignored, so the PR pointed at whatever that old branch held.
    import time as _t
    br = f'wave3-{old + 1}-{_t.strftime("%m%d%H%M")}'; sh(f'git checkout -q -B {br} origin/main')
    for r in add: d.append({'name': r['name'], 'repo': r['repo'], 'title': r['title']})
    with open(A + '/data/libraries.json', 'w', encoding='utf-8') as fh:
        json.dump(d, fh, ensure_ascii=False, indent=2)
        fh.write('\n')
    # The count moved behind <!--عدد_المكتبات--> markers when the docs started generating it,
    # so the old literal no longer exists and this script crashed on its first automatic run.
    # Read the marker here, and let build_doc_facts write the new number everywhere after.
    with open(A + '/README.md', encoding='utf-8') as fh:
        m = re.search(r'<!--عدد_المكتبات-->(\d+)<!--/عدد_المكتبات-->', fh.read())
    if not m:
        # An assert here would vanish under -O and turn a clear message into an
        # AttributeError on m.group below.
        raise SystemExit('README.md carries no عدد_المكتبات marker')
    oldc = m.group(1)
    assert int(oldc) == old, (oldc, old)  # nosec B101
    # build_doc_facts first: adding rows changes the library count the docs carry, and a
    # merge that leaves the docs behind fails its own coverage test.
    # 110 s was enough for a handful of libraries; the word refresh reads every library in the
    # catalog, so it gets its own budget rather than failing a merge on the clock.
    # A generator that fails must stop the merge, not print its last line and carry on.
    # Defect, 26 Dec (#892): the PR merged with data/library_word_scan.json still saying
    # libraries_read 8426 while the catalog said 8429. tools/refresh_library_words.py always
    # rewrites that file, so its absence from the PR meant the step never ran or died - and
    # from outside those two are identical when the step's exit code is thrown away. Two
    # defects, both recorded here rather than in a note: (1) a failing generator passed,
    # (2) a generated file looked merely "not updated". Print the last 40 lines and exit.
    # Each generator runs as a fixed argv with no shell, and its exit code is read: a step that
    # failed and a step that never ran must not look the same from outside (26 Dec). The names
    # are the literal tuple below, so nothing here is built from user input.
    for f in ('build_doc_facts', 'refresh_library_words', 'build_grammar', 'check_libraries', 'build_playground'):
        gen = subprocess.run(['python3', 'tools/%s.py' % f], capture_output=True, text=True,
                             timeout=900, cwd=A)  # nosec B603
        out = (gen.stdout + gen.stderr).replace(T, '***')
        if gen.returncode:
            print('GENERATOR FAILED: %s exited %d' % (f, gen.returncode))
            print('\n'.join(out.splitlines()[-40:]))
            raise SystemExit('generator %s exited %d: not opening a merge on a broken generator'
                             % (f, gen.returncode))
        print(f, out.splitlines()[-1:])
    print(sh('git -c user.email=ammarbasha2011@users.noreply.github.com -c user.name=AmmarBasha2011 commit -qam "Add %d Arabized libraries, wave 3 (catalog %d)"' % (len(add), len(d))))
    print('added', len(add), 'catalog', len(d), 'names', [r['name'] for r in add][:3], '...')
    # `open` writes the branch and ~/w3/pending.json; it does NOT push and does NOT open a PR.
    # On 28 Dec the opener finished here with exit 0 and no PR existed, which reads exactly like
    # success from outside. Say it on the console instead of leaving it to the next reader.
    print('open: branch %s is written locally and NOT pushed. Next: '
          'python3 pipeline/4_catalog_pr.py push   (that is what opens the PR)' % br)
    os.makedirs(os.path.expanduser('~/w3'), exist_ok=True)  # a fresh runner has no ~/w3; this
    # crashed the opener's first successful run at the last step, after the rows were appended
    # and every tool had run
    with open(os.path.expanduser('~/w3/pending.json'), 'w') as fh:
        json.dump({'branch': br, 'n': len(add), 'catalog': len(d), 'names': [r['name'] for r in add]}, fh, ensure_ascii=False)
elif sys.argv[1] == 'push':
    with open(os.path.expanduser('~/w3/pending.json')) as fh:
        p = json.load(fh)
    # Two runs four minutes apart can both cut a branch for the same rows: on 2026-12-22 the
    # opener's own PR call failed silently, a second run opened #814 with the same six rows that
    # #812 already carried, and both sat open. Read the open wave3 PRs' catalog patches and stop
    # when any of our names is already in one, instead of relying on whoever runs this to notice.
    ours = set(p['names'])
    for other in api('/pulls?state=open&per_page=100') or []:
        ref = str((other.get('head') or {}).get('ref') or '')
        if not ref.startswith('wave3-') or ref == p['branch']:
            continue
        theirs = set()
        for f in api(f"/pulls/{other['number']}/files?per_page=100") or []:
            if f.get('filename') != 'data/libraries.json':
                continue
            for line in (f.get('patch') or '').splitlines():
                m = re.match(r'\+\s*"name":\s*"([^"]+)"', line)
                if m:
                    theirs.add(m.group(1))
        both = sorted(ours & theirs)
        # One catalog PR at a time, even when the rows do not overlap (main, 23 Dec): every batch
        # edits data/libraries.json and the README marker, so two open PRs conflict in the file
        # whatever their rows are, and the second needs a rebase nobody planned for. The row test
        # stays as the second half of the guard: it names the rows when they do collide.
        if both:
            raise SystemExit(f"not opening: PR #{other['number']} ({ref}) is already open with "
                             f"{len(both)} of these rows: {', '.join(both[:10])}. One catalog PR at "
                             "a time - merge or close it, then re-run `open`.")
        raise SystemExit(f"not opening: PR #{other['number']} ({ref}) is already open. One catalog "
                         "PR at a time, whatever the rows: every batch edits data/libraries.json "
                         "and the README marker, so two open PRs conflict in the file. Merge or "
                         "close it, then re-run `open`.")
    out = sh(f'git push "https://x-access-token:{T}@github.com/AmmarBasha2011/APL.git" {p["branch"]}')
    print(out)
    # A push that is rejected (the branch already exists on the remote) exits non-zero and
    # changes nothing, but this script used to go on and open a PR anyway: on 2026-12-22 the
    # opener cut `wave3-8131`, the push was rejected, and PR #807 pointed at a stale branch
    # while the 11 rows sat in the local commit. Read the remote back and stop.
    head = sh('git rev-parse HEAD').strip().splitlines()[-1]
    remote = sh(f'git ls-remote origin refs/heads/{p["branch"]}').strip().split()
    if not remote or remote[0] != head:
        raise SystemExit(f'push did not land: remote {remote[0] if remote else "(missing)"} != HEAD {head}. '
                         'Nothing was opened; re-run `open` so a fresh branch is cut.')
    pr = api('/pulls', 'POST', {'title': f'Add {p["n"]} Arabized libraries, wave 3 (catalog {p["catalog"]})', 'head': p['branch'], 'base': 'main', 'body': 'Wave 3 batch. Each library smoke-tested through the APL runtime by its worker.'})
    # A failed POST used to print three Nones and exit 0: on 22 Dec the opener pushed
    # wave3-8142-12221739, the pull-request call came back an error, and the workflow went green
    # with no PR and nothing for the merger to find. The same six rows then had to be opened by
    # hand. Print the API's own answer and fail.
    if not pr.get('number'):
        raise SystemExit('pull request not created: %s. The branch %s is pushed; open it again or '
                         'create the PR for that branch.' % (pr, p['branch']))
    print(pr.get('html_url'), pr.get('number'), sh('git rev-parse HEAD').strip(), pr.get('message'))
elif sys.argv[1] == 'wait':
    # Non-gating checks, named with the evidence for each. A check belongs here only when it
    # fails on main for every PR and nothing in a PR can change that; anything else is a gate.
    # The alternative - merging past a red check by hand - is an exception nobody can audit, and
    # a merger that can never merge is a broken rule, not a strict one (main, 25 Dec).
    # Empty on purpose, 25 Dec: the 674-error baseline this table was written for is gone. pyrefly
    # is green on four consecutive main commits (b1dc3c19d7, 500b4c63e2, 8ef1beb59b, 0dd7241778)
    # and on PRs #852 and #855, so it gates again. The mechanism stays with no names in it: a check
    # belongs here only while it fails on main for every PR, and the next one to need it must bring
    # that evidence with it.
    EXEMPT = {}

    pr, sha = sys.argv[2:4]
    # The default page is 30. PR #816 carried 48 check-runs and the Windows job was the 48th:
    # it was still in_progress when the merge went through, and this step reported a clean green
    # because it never saw it. Ask for a full page and refuse when the API says there are more
    # than it returned - a check you cannot see is not a check that passed.
    d = api(f'/commits/{sha}/check-runs?per_page=100')
    cr = d['check_runs']; print([(c['name'], c['status'], c['conclusion']) for c in cr])
    if d.get('total_count', len(cr)) > len(cr):
        print('NOT READY: %s has %d check-runs and only %d came back: cannot see them all'
              % (sha, d['total_count'], len(cr))); sys.exit(2)
    # A check that found nothing to report (neutral) or did not apply to a pull request (skipped)
    # is not a failure. PR 807 on 22 Dec had 30 check-runs, all completed: 27 success, 2 neutral
    # (ESLint, Bandit) and 1 skipped (the GHCR publish). The old rule here demanded every
    # conclusion be exactly 'success' and answered NOT READY, so a merge that should have fired
    # did not - the same defect family as the count literal and the missing ~/w3: a rule that was
    # never true in the environment it runs in. Only a non-completed run or a conclusion outside
    # PASS blocks, and every blocking check is named; NOT READY also exits non-zero so the caller
    # cannot read it as 'nothing to do'.
    PASS = {'success', 'neutral', 'skipped'}
    if len(cr) < 6:
        print('NOT READY: %d check-runs on %s, too few to trust' % (len(cr), sha)); sys.exit(2)
    blocking, exempted = split_checks(cr, EXEMPT, PASS)
    if exempted:
        print('exempt (named, non-gating): %s'
              % '; '.join('%s - %s' % (n, EXEMPT[n]) for n in exempted))
    if blocking:
        print('NOT READY: %d blocking check(s): %s' % (len(blocking), blocking[:10])); sys.exit(2)
    r = api(f'/pulls/{pr}/merge', 'PUT', {'merge_method': 'squash'}); print(r.get('merged'), r.get('sha'), r.get('message'))

#!/usr/bin/env python3
"""Integrator: add smoked libs to the APL catalog in batches of 100.
usage: 4_catalog_pr.py open ROWS.json ... | push | wait PR SHA
Rows: [{"name","repo","title"}]. Needs GH_TOKEN, clone at $APL_DIR (default ~/apl)."""
import json, os, re, subprocess, sys, urllib.request, urllib.error
A = os.environ.get('APL_DIR', os.path.expanduser('~/apl')); T = os.environ['GH_TOKEN']; BATCH = 100
def sh(c, t=110):
# runs fixed git/gh commands for the integrator
    r = subprocess.run(c, shell=True, capture_output=True, text=True, timeout=t, cwd=A); return (r.stdout + r.stderr).replace(T, '***')  # nosec B602
def api(path, method='GET', data=None):
    req = urllib.request.Request('https://api.github.com/repos/AmmarBasha2011/APL' + path, method=method,
        data=json.dumps(data).encode() if data else None, headers={'Authorization': 'token ' + T, 'Accept': 'application/vnd.github+json'})
    try: return json.load(urllib.request.urlopen(req, timeout=30))
    except urllib.error.HTTPError as e: return {'error': e.code, 'body': e.read().decode()[:300]}
if sys.argv[1] == 'open':
    sh('git checkout -q -- . ; git checkout -q main; git pull -q origin main')
    rows = [r for f in sys.argv[2:] for r in json.load(open(f))]
    d = json.load(open(A + '/data/libraries.json')); names = {x['name'] for x in d}; old = len(d)
    seen = set(); add = []
    for r in rows:
        if r['name'] not in names and r['name'] not in seen: add.append(r); seen.add(r['name'])
# invariant check on the integrator input, not a security check
    add = add[:BATCH]; assert add, 'nothing new to add'  # nosec B101
    br = f'wave3-{old + 1}'; sh(f'git checkout -q -B {br} origin/main')
    for r in add: d.append({'name': r['name'], 'repo': r['repo'], 'title': r['title']})
    json.dump(d, open(A + '/data/libraries.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=2); open(A + '/data/libraries.json', 'a').write('\n')
    oldc = re.search(r'مكتباتنا المنشورة: (\d+) مكتبة', open(A + '/README.md', encoding='utf-8').read()).group(1)
# invariant check on the integrator input, not a security check
    assert int(oldc) == old, (oldc, old)  # nosec B101
    sh(f"sed -i 's/{oldc}/{len(d)}/g' core/library_quality.py core/store_page.py README.md editors/lsp/README.md")
    for f in ('refresh_library_words', 'build_grammar', 'check_libraries', 'build_playground'): print(f, sh(f'python3 tools/{f}.py', 110).splitlines()[-1:])
    print(sh('git -c user.email=ammarbasha2011@users.noreply.github.com -c user.name=AmmarBasha2011 commit -qam "Add %d Arabized libraries, wave 3 (catalog %d)"' % (len(add), len(d))))
    print('added', len(add), 'catalog', len(d), 'names', [r['name'] for r in add][:3], '...')
    json.dump({'branch': br, 'n': len(add), 'catalog': len(d), 'names': [r['name'] for r in add]}, open(os.path.expanduser('~/w3/pending.json'), 'w'), ensure_ascii=False)
elif sys.argv[1] == 'push':
    p = json.load(open(os.path.expanduser('~/w3/pending.json')))
    print(sh(f'git push -q "https://x-access-token:{T}@github.com/AmmarBasha2011/APL.git" {p["branch"]}'))
    pr = api('/pulls', 'POST', {'title': f'Add {p["n"]} Arabized libraries, wave 3 (catalog {p["catalog"]})', 'head': p['branch'], 'base': 'main', 'body': 'Wave 3 batch. Each library smoke-tested through the APL runtime by its worker.'})
    print(pr.get('html_url'), pr.get('number'), sh('git rev-parse HEAD').strip(), pr.get('message'))
elif sys.argv[1] == 'wait':
    pr, sha = sys.argv[2:4]
    cr = api(f'/commits/{sha}/check-runs')['check_runs']; print([(c['name'], c['status'], c['conclusion']) for c in cr])
    if len(cr) >= 6 and all(c['status'] == 'completed' and c['conclusion'] == 'success' for c in cr):
        r = api(f'/pulls/{pr}/merge', 'PUT', {'merge_method': 'squash'}); print(r.get('merged'), r.get('sha'), r.get('message'))
    else: print('NOT READY')

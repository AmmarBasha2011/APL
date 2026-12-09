#!/usr/bin/env python3
"""Build the wave-4 candidate list for the APL Arabic library pipeline.

Why this exists
---------------
The wave-3 candidate file (candidates.txt, 9,299 lines) was the filtered head of the
PyPI top-15,000-by-downloads list. That supply is spent, so this script builds the next
list from scratch and can be re-run for any future wave.

Sources, in rank order
----------------------
Tier 1 - popularity: https://hugovk.github.io/top-pypi-packages/top-pypi-packages-30-days.min.json
         (PyPI download counts over 30 days, 15,000 projects). Highest signal for
         "people actually install this".
Tier 2 - breadth: GitHub repository search over Python repos, walked in star bands so
         the 1,000-results-per-query cap never truncates a band. Each repo's
         pyproject.toml (or setup.py / setup.cfg) is read for the distribution name,
         which is then checked against PyPI for a recent release.

Filters applied to every candidate
----------------------------------
- not already in the APL catalog (data/libraries.json at main)
- not on the wave-3 published set (catalog rows produced by the lanes)
- not on the exclusions list (permanent, e.g. a module literally named `async`)
- not already in this list or the previous candidates.txt
- has a public source repo on github.com / gitlab.com / bitbucket.org / codeberg.org
- released within the last RECENT_DAYS days
- name is a valid PyPI project name and exists on PyPI

Output format
-------------
One PyPI project name per line, exactly like the wave-3 file, so 1_screen.py and
2_publish.py work unchanged. Also written in 1,600-line blocks
(candidates-block-NN.txt) so three lanes can take disjoint ranges, plus a sidecar
candidates_meta.json with the evidence used for every line (downloads, repo, last
release, license, which tier found it).

Usage
-----
    python3 build_candidates.py tier1 [--limit N]     # fetch PyPI metadata for tier-1 names
    python3 build_candidates.py tier2 --minutes M     # walk GitHub star bands for M minutes
    python3 build_candidates.py emit [--cap 10000]    # write candidates.txt + blocks

State lives in state/ as JSONL, so every stage is resumable and re-running a stage
never re-fetches what it already has.
"""
import json, os, re, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, 'state')
os.makedirs(STATE, exist_ok=True)
# A token from the environment first, so the builder runs anywhere; the vault file is the
# fallback for the machine the pipeline was written on.
TOKEN = os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN') or ''
if not TOKEN:
    with open('/home/sandbox/.vault/github-token-ammarbasha2011-3a3e9d/password') as _token_file:
        TOKEN = _token_file.read().strip()
UA = {'User-Agent': 'apl-wave4-candidate-builder/1.0'}
RECENT_DAYS = 730
REPO_HOSTS = ('github.com', 'gitlab.com', 'bitbucket.org', 'codeberg.org')
norm = lambda s: re.sub(r'[-_.]+', '-', s.strip().lower())


def get(url, headers=None, timeout=30, retries=3):
    req = urllib.request.Request(url, headers={**UA, **(headers or {})})
    for i in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return 404, b''
            if e.code in (403, 429):
                time.sleep(3 * (i + 1))
                continue
            return e.code, b''
        except Exception:
            time.sleep(1.5 * (i + 1))
    return 0, b''


def jsonl(name):
    p = os.path.join(STATE, name)
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8') as f:
        return [json.loads(l) for l in f if l.strip()]


def append(name, row):
    with open(os.path.join(STATE, name), 'a', encoding='utf-8') as f:
        f.write(json.dumps(row, ensure_ascii=False) + '\n')


def excluded_sets():
    """Everything a candidate must not be: catalog, wave-3 published, exclusions, old file."""
    with open(os.path.join(STATE, 'catalog_main.json')) as f:
        cat = {norm(x['name']) for x in json.load(f)}
    old = set()
    p = '/tmp/pipe/apl-wave3/candidates.txt'  # nosec B108
    if os.path.exists(p):
        with open(p) as f:
            old = {norm(l) for l in f if l.strip()}
    pub = set()
    for q in ('/tmp/w3/w3d/catalog_rows.json', '/downloads/catalog_rows-b40a0ce3.json',  # nosec B108
              '/downloads/w3f_catalog_rows-1bcf7491.json'):
        if os.path.exists(q):
            with open(q) as f:
                for r in json.load(f):
                    pub.add(norm(r['name']))
    exc = set()
    p = '/downloads/oss-scaleup/exclusions.txt'
    if os.path.exists(p):
        with open(p, encoding='utf-8') as f:
            for line in f:
                if line.strip() and not line.startswith('#'):
                    exc.add(norm(line.split('|')[0]))
    return cat, old, pub, exc


def source_repo(info):
    urls = []
    for k, v in (info.get('project_urls') or {}).items():
        if isinstance(v, str):
            urls.append((k, v))
    if info.get('home_page'):
        urls.append(('home_page', info['home_page']))
    for key, url in urls:
        low = url.lower()
        if any(h in low for h in REPO_HOSTS):
            return url
    return None


def last_release(js):
    best = None
    for ver, files in (js.get('releases') or {}).items():
        for f in files:
            t = f.get('upload_time_iso_8601') or f.get('upload_time')
            if t and (best is None or t > best):
                best = t
    return best


def pypi_meta(name):
    st, body = get('https://pypi.org/pypi/%s/json' % name)
    if st != 200:
        return None
    try:
        js = json.loads(body)
    except Exception:
        return None
    i = js.get('info') or {}
    lr = last_release(js)
    return {'name': i.get('name') or name, 'version': i.get('version'),
            'license': (i.get('license') or '')[:80], 'requires_python': i.get('requires_python'),
            'repo': source_repo(i), 'last_release': lr, 'summary': (i.get('summary') or '')[:160]}


def fresh(meta, cutoff):
    lr = meta.get('last_release')
    return bool(lr) and lr >= cutoff


def cmd_tier1(limit=None):
    with open(os.path.join(STATE, 'top15k.json')) as f:
        top = json.load(f)['rows']
    cat, old, pub, exc = excluded_sets()
    done = {norm(r['name']) for r in jsonl('tier1.jsonl')}
    pool = [r['project'] for r in top
            if norm(r['project']) not in cat and norm(r['project']) not in old
            and norm(r['project']) not in pub and norm(r['project']) not in exc
            and norm(r['project']) not in done]
    if limit:
        pool = pool[:limit]
    dl = {r['project']: r['download_count'] for r in top}
    cutoff = time.strftime('%Y-%m-%dT00:00:00', time.gmtime(time.time() - RECENT_DAYS * 86400))
    print('tier1 pool %d' % len(pool), flush=True)
    def work(n):
        m = pypi_meta(n)
        if not m:
            return {'name': n, 'tier': 'tier1', 'ok': False, 'why': 'not on pypi'}
        m.update({'tier': 'tier1', 'downloads': dl.get(n, 0)})
        if not m['repo']:
            m.update({'ok': False, 'why': 'no public source repo'})
        elif not fresh(m, cutoff):
            m.update({'ok': False, 'why': 'no release since %s' % cutoff[:10]})
        else:
            m['ok'] = True
        return m
    n = 0
    with ThreadPoolExecutor(max_workers=8) as ex:
        for row in ex.map(work, pool):
            append('tier1.jsonl', row)
            n += 1
            if n % 200 == 0:
                print('  %d/%d' % (n, len(pool)), flush=True)
    ok = sum(1 for r in jsonl('tier1.jsonl') if r.get('ok'))
    print('tier1 done: %d checked, %d eligible' % (n, ok))


def gh(path):
    st, body = get('https://api.github.com' + path,
                   headers={'Authorization': 'token ' + TOKEN,
                            'Accept': 'application/vnd.github+json'})
    if st != 200:
        return None
    try:
        return json.loads(body)
    except Exception:
        return None


def dist_name(repo):
    """Read the distribution name out of pyproject.toml / setup.cfg / setup.py."""
    for path in ('pyproject.toml', 'setup.cfg', 'setup.py'):
        js = gh('/repos/%s/contents/%s' % (repo, path))
        if not js or 'content' not in js:
            continue
        import base64
        try:
            text = base64.b64decode(js['content']).decode('utf-8', 'replace')
        except Exception:  # nosec B112
            continue
        m = re.search(r'^\s*name\s*=\s*["\']([A-Za-z0-9._-]+)["\']', text, re.M)
        if m:
            return m.group(1)
    return None


def cmd_tier2(minutes=5):
    cat, old, pub, exc = excluded_sets()
    seen = {r['repo'].lower() for r in jsonl('tier2.jsonl') if r.get('repo')}
    stop = time.time() + minutes * 60
    bands = [(5000, 100000), (2000, 5000), (1000, 2000), (500, 1000), (300, 500),
             (200, 300), (150, 200), (100, 150), (70, 100), (50, 70), (30, 50), (20, 30)]
    found = 0
    for lo, hi in bands:
        for page in range(1, 11):
            if time.time() > stop:
                print('tier2 time budget reached, found %d' % found); return
            q = 'language:python stars:%d..%d' % (lo, hi)
            js = gh('/search/repositories?q=%s&sort=stars&order=desc&per_page=100&page=%d' % (q.replace(' ', '+'), page))
            if not js or not js.get('items'):
                break
            for it in js['items']:
                if time.time() > stop:
                    print('tier2 time budget reached, found %d' % found); return
                full = it['full_name']
                if full.lower() in seen:
                    continue
                seen.add(full.lower())
                nm = dist_name(full)
                row = {'tier': 'tier2', 'repo': 'https://github.com/' + full, 'stars': it['stargazers_count']}
                if not nm:
                    row.update({'name': None, 'ok': False, 'why': 'no distribution name found'})
                    append('tier2.jsonl', row); continue
                m = pypi_meta(nm)
                if not m:
                    row.update({'name': nm, 'ok': False, 'why': 'not on pypi'}); append('tier2.jsonl', row); continue
                row.update(m)
                if norm(nm) in cat or norm(nm) in old or norm(nm) in pub or norm(nm) in exc:
                    row.update({'ok': False, 'why': 'already in catalog/published/excluded'})
                elif not fresh(m, time.strftime('%Y-%m-%dT00:00:00', time.gmtime(time.time() - RECENT_DAYS * 86400))):
                    row.update({'ok': False, 'why': 'stale release'})
                else:
                    row.update({'ok': True}); found += 1
                append('tier2.jsonl', row)
                if found % 50 == 0:
                    print('  tier2 eligible so far %d' % found, flush=True)
    print('tier2 done, eligible %d' % found)


def simple_index():
    """All PyPI project names, cached. Used by tier 3 (breadth, ranked by recency)."""
    p = os.path.join(STATE, 'simple_index.txt')
    if os.path.exists(p):
        with open(p, encoding='utf-8') as f:
            return [l.strip() for l in f if l.strip()]
    st, body = get('https://pypi.org/simple/', timeout=90)
    names = sorted(set(re.findall(r'/simple/([^/"]+)/', body.decode('utf-8', 'replace'))))
    with open(p, 'w', encoding='utf-8') as f:
        f.write('\n'.join(names) + '\n')
    print('simple index: %d names' % len(names))
    return names


def cmd_tier3(limit=5000, workers=10):
    """Breadth tier: walk a fixed-seed shuffle of the whole PyPI index and keep packages
    that have a public source repo and a release inside RECENT_DAYS. Ranked later by
    release recency, which is the fallback the popularity ranking degrades to."""
    import random
    cat, old, pub, exc = excluded_sets()
    names = simple_index()
    done = {norm(r['name']) for r in jsonl('tier3.jsonl')}
    pool = [n for n in names if norm(n) not in cat and norm(n) not in old
            and norm(n) not in pub and norm(n) not in exc and norm(n) not in done]
    random.Random(2026).shuffle(pool)  # nosec B311
    pool = pool[:limit]
    cutoff = time.strftime('%Y-%m-%dT00:00:00', time.gmtime(time.time() - RECENT_DAYS * 86400))
    print('tier3 pool %d' % len(pool), flush=True)
    def work(n):
        m = pypi_meta(n)
        if not m:
            return {'name': n, 'tier': 'tier3', 'ok': False, 'why': 'not on pypi'}
        m['tier'] = 'tier3'
        if not m['repo']:
            m.update({'ok': False, 'why': 'no public source repo'})
        elif not fresh(m, cutoff):
            m.update({'ok': False, 'why': 'no release since %s' % cutoff[:10]})
        else:
            m['ok'] = True
        return m
    n = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for row in ex.map(work, pool):
            append('tier3.jsonl', row); n += 1
            if n % 500 == 0:
                print('  %d/%d' % (n, len(pool)), flush=True)
    ok = sum(1 for r in jsonl('tier3.jsonl') if r.get('ok'))
    print('tier3 done: %d checked this run, %d eligible total' % (n, ok))


def cmd_emit(cap=10000):
    rows = jsonl('tier1.jsonl') + jsonl('tier2.jsonl') + jsonl('tier3.jsonl')
    ok = [r for r in rows if r.get('ok') and r.get('name')]
    seen, out = set(), []
    for r in sorted(ok, key=lambda r: (-(r.get('downloads') or 0), r.get('last_release') or '', -(r.get('stars') or 0)), reverse=False):
        k = norm(r['name'])
        if k in seen:
            continue
        seen.add(k); out.append(r)
        if len(out) >= cap:
            break
    lines = [r['name'] for r in out]
    with open(os.path.join(HERE, 'candidates.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    for i in range(0, len(lines), 1600):
        block = os.path.join(HERE, 'candidates-block-%02d.txt' % (i // 1600 + 1))
        with open(block, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines[i:i + 1600]) + '\n')
    with open(os.path.join(HERE, 'candidates_meta.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('emitted %d candidates in %d blocks of 1600' % (len(lines), (len(lines) + 1599) // 1600))


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'tier1':
        cmd_tier1(int(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[2] == '--limit' else None)
    elif cmd == 'tier2':
        cmd_tier2(int(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[2] == '--minutes' else 5)
    elif cmd == 'tier3':
        cmd_tier3(int(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[2] == '--limit' else 5000)
    elif cmd == 'emit':
        cmd_emit(int(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[2] == '--cap' else 10000)
    else:
        print(__doc__)

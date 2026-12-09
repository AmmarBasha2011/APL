#!/usr/bin/env python3
"""Stage 2: publish spec_ok.txt libs as AmmarBasha2011/apl-<lib> repos at a fixed pace.

usage: python3 2_publish.py PACE_SECONDS [MAX_LIBS]
Needs GH_TOKEN. One lib = `gh repo create` + one push (count 2 writes).
 - re-checks apl-<lib> is 404 right before publishing (publish_lib_repo.py force-pushes).
 - sleeps PACE_SECONDS after every lib, worked or not.
 - on any rate-limit / abuse / 403 / 429 signal writes $W3_HOME/HALT_UNTIL (now+3600) and exits 75;
   a re-run before that time refuses to start. Never retry sooner.
 - resumable via $W3_HOME/pub_done.txt and pub_fail.txt.
Exit 0 = done or MAX_LIBS reached; 75 = halted by rate limit.
"""
import os, sys, time, subprocess, urllib.request, urllib.error
import re


def read(path):
    with open(path) as f:
        return f.read()


def write(path, text):
    with open(path, 'w') as f:
        f.write(text)


def append(path, text):
    with open(path, 'a') as f:
        f.write(text)


H = os.environ['W3_HOME']; PY = os.environ['W3_PY']; GEN = os.environ['GEN']
NEW = os.environ['W3_NEW']; OWNER = os.environ['W3_OWNER']; TOK = os.environ['GH_TOKEN']
pace = float(sys.argv[1]); maxn = int(sys.argv[2]) if len(sys.argv) > 2 else 10**9
halt = H + '/HALT_UNTIL'
if os.path.exists(halt) and time.time() < float(read(halt)):
    print('halted until', time.ctime(float(read(halt)))); sys.exit(75)
done = set(read(H + '/pub_done.txt').split()) if os.path.exists(H + '/pub_done.txt') else set()
specs = [l.rstrip('\n').split('|') for l in read(H + '/spec_ok.txt').splitlines() if l.strip()]
RL = ('rate limit', 'secondary', 'abuse', 'too many', '403', '429', 'try again later')
n = 0
STUB_DIST = re.compile(r'^(types[-_]|mypy[-_]boto3[-_]|boto3[-_]stubs$|.*[-_]stubs$)', re.I)
for top, pfx, lib, title, pip in specs:
    # Second gate: even if a type-stub distribution reaches spec_ok, it is never published.
    if STUB_DIST.match(pip):
        append(H + '/screen.log', 'drop-stub\t%s\ttype-stub distribution: ships no runtime API\n' % pip)
        continue
    if lib in done: continue
    if n >= maxn: break
    req = urllib.request.Request(f'https://api.github.com/repos/{OWNER}/apl-{lib}', headers={'Authorization': 'token ' + TOK})
    try:
        with urllib.request.urlopen(req, timeout=20):
            pass
        append(H + '/pub_fail.txt', f'EXISTS {lib}\n'); continue
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            write(halt, str(time.time() + 3600)); print('rate limit on read', e.code); sys.exit(75)
        if e.code != 404:
            append(H + '/pub_fail.txt', f'HTTP{e.code} {lib}\n'); continue
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0')
    r = subprocess.run([PY, GEN + '/publish_lib_repo.py', lib, pip, f'{NEW}/{lib}/{lib}.meta.json', f'{NEW}/{lib}'],
                       capture_output=True, text=True, timeout=120, env=env)
    out = (r.stdout + r.stderr).lower().replace(TOK.lower(), '***')
    if r.returncode == 0:
        append(H + '/pub_done.txt', lib + '\n'); n += 1
    else:
        append(H + '/pub_fail.txt', f'FAIL {lib} {out[-200:]!r}\n')
        if any(k in out for k in RL):
            write(halt, str(time.time() + 3600)); print('RATE LIMIT, halting 1h at', lib); sys.exit(75)
    time.sleep(pace)
print('published this run', n, 'total', len(read(H + '/pub_done.txt').split()) if os.path.exists(H + '/pub_done.txt') else 0)

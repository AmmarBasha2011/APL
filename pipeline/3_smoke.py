#!/usr/bin/env python3
"""Stage 3: smoke-test published libs through the real APL runtime. No GitHub writes.

usage: python3 3_smoke.py [APL_CLONE_DIR]     (default $HOME/apl, a read-only clone of AmmarBasha2011/APL main)
For each lib in pub_done.txt: copy $W3_PUB/<lib> into a private library dir, run `اطبع(<first Arabic word>)`
with APL_LIBRARIES pointing at it; FAIL on خطأ/Error/Traceback.
Outputs $W3_HOME/smoke.json and $W3_HOME/catalog_rows.json (OK libs only). Resumable.
NOTE: $W3_PUB must be /tmp/pub, because publish_lib_repo.py builds each repo under /tmp/pub/<lib>.
The APL child runs with PYTHONPATH removed: pynecore-style global import hooks stat every sys.path entry
and an unreadable PYTHONPATH entry makes them raise PermissionError on unrelated imports.
"""
import json, os, re, shutil, subprocess, sys
H = os.environ['W3_HOME']; PY = os.environ['W3_PY']; NEW = os.environ['W3_NEW']; PUB = os.environ['W3_PUB']
APL = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser('~/apl')
S = H + '/smoke.json'
if os.path.exists(S):
    with open(S) as f:
        st = json.load(f)
else:
    st = {}
LIBS = H + '/libs'; os.makedirs(LIBS, exist_ok=True)
libs = []
if os.path.exists(H + '/pub_done.txt'):
    with open(H + '/pub_done.txt') as f:
        libs = f.read().split()
for l in libs:
    if l in st: continue
    d = f'{LIBS}/{l}'
    if not os.path.isdir(d): shutil.copytree(f'{PUB}/{l}', d, ignore=shutil.ignore_patterns('.git'))
    with open(f'{NEW}/{l}/{l}.meta.json') as f:
        m = json.load(f)
    words = (list(m['func_items']) + list(m['const_items']))[:5]
    # PYTHONPATH is dropped on purpose: a package that installs a global import hook (pynecore does)
    # stats every sys.path entry on every import, so an unreadable PYTHONPATH entry (/root) breaks it.
    env = {k: v for k, v in os.environ.items() if k != 'PYTHONPATH'}
    env['APL_LIBRARIES'] = LIBS
    st[l] = 'FAIL no words'
    for k in words:
        with open(H + '/s.apl', 'w') as f:
            f.write(f'اطبع({k})\n')
        try:
            r = subprocess.run([PY, f'{APL}/apl.py', f'{H}/s.apl'], capture_output=True, text=True, timeout=40, cwd=APL, env=env)
        except subprocess.TimeoutExpired:
            st[l] = 'FAIL timeout'; break
        text = r.stdout + r.stderr
        last_text = text
        last = (text.strip().splitlines() or [''])[-1]
        # Strict: non-zero exit or any error marker ANYWHERE in the output is a failure. APL prints the
        # real error above a trailing caret line, so checking only the last line hides failures.
        bad = r.returncode != 0 or any(x in text for x in ('APL-', 'Traceback', 'خطأ', 'لم يتم'))
        st[l] = ('FAIL ' if bad else 'OK ') + last[:100]
        # a word can need an optional dependency (torch, extras); try the next words before failing
        if not bad:
            break
    if st[l].startswith('FAIL'):
        # Tier 2: the package itself imports, but a tried word needs an uninstalled optional dependency
        # (torch, extras). Only when the failure is a missing module that is NOT the library's own top
        # module, so a genuinely broken library (undefined word, bad import of its own module) stays FAIL.
        top = (m.get('top') or (list(m['func_items'].values()) or list(m['const_items'].values()) or [''])[0].split('.')[0])
        miss = re.search(r'مفيش وحدة باسم [\'"]?([\w.]+)|No module named [\'"]?([\w.]+)', last_text)
        missing = (miss.group(1) or miss.group(2)).split('.')[0] if miss else None
        if top and missing and missing != top:
            imp = subprocess.run([PY, '-c', f'import {top}'], capture_output=True, text=True, timeout=40, env=env)
            if imp.returncode == 0:
                st[l] = 'OK-IMPORT-ONLY ' + top + ' (missing: ' + missing + ')'
    with open(S, 'w') as f:
        json.dump(st, f, ensure_ascii=False)
rows = [{'name': l, 'repo': f"{os.environ['W3_OWNER']}/apl-{l}", 'title': f'مكتبة {l} للغة APL'} for l in libs if st.get(l, '').startswith('OK ')]
with open(H + '/ok_import_only.json', 'w') as f:
    json.dump([{'name': l} for l in libs if st.get(l, '').startswith('OK-IMPORT-ONLY')], f, ensure_ascii=False, indent=1)
with open(H + '/catalog_rows.json', 'w') as f:
    json.dump(rows, f, ensure_ascii=False, indent=1)
print(len(st), 'smoked,', len(rows), 'ok, fails:', [k for k, v in st.items() if v.startswith('FAIL')])

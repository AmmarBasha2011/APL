import sys, re, os, importlib.metadata as md
sys.path.insert(0, os.environ.get('GEN', os.path.expanduser('~/gen')))
import gen_lib
for p in sys.argv[1:]:
    d = md.distribution(p)
    tl = (d.read_text('top_level.txt') or '').split()
    mods = [m for m in tl if not m.startswith('_')] or sorted({str(f).split('/')[0] for f in d.files if '/' in str(f) and not str(f).startswith(('..',)) and '.dist-info' not in str(f) and not str(f).startswith('_')})
    if not mods:
        mods = [re.sub(r'[-.]+', '_', p.lower())]
    m = mods[0]
    key = re.sub(r'[-.]+', '_', d.metadata['Name'].lower())
    pfx = '_'.join(gen_lib.ar_word(w) for w in gen_lib.split_words(m))
    print('|'.join([m, pfx, key, f'مكتبة {m} للغة APL', d.metadata['Name']]))

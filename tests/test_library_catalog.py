"""The library catalogue stays current from GitHub and works offline."""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["APL_HOME"] = tempfile.mkdtemp()

from core import library_catalog as lc  # noqa: E402

failures = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name, detail if not ok else "")
    if not ok:
        failures.append(name)


ship = lc.shipped()
check("the shipped list loads", len(ship) > 100, str(len(ship)))

real_fetch = lc.fetch
calls = []

# Offline: nothing fetched, nothing cached -> the shipped list.
lc.fetch = lambda timeout=8: calls.append(1) or []
names = {i["name"] for i in lc.load()}
check("offline falls back to the shipped list", names == {i["name"] for i in ship} and calls, str(len(names)))

# A newly published library shows up without reinstalling.
extra = {"name": "brandnewlib", "repo": "AmmarBasha2011/apl-brandnewlib", "title": "جديدة"}
lc.fetch = lambda timeout=8: [extra] + ship
names = {i["name"] for i in lc.load(force=True)}
check("a new library from GitHub appears", "brandnewlib" in names and len(names) == len(ship) + 1, str(len(names)))

# The fetch result is saved, so offline later still has it.
lc.fetch = real_fetch
data = [extra] + ship
lc.cache_path().write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
lc.fetch = lambda timeout=8: []
check("the saved copy survives offline", "brandnewlib" in {i["name"] for i in lc.load(force=True)})

# Fresh cache: no network call within the hour.
calls.clear()
lc.fetch = lambda timeout=8: calls.append(1) or []
lc.load()
check("a fresh cache skips the network", not calls)

# Stale cache: refetch.
old = time.time() - 2 * lc.TTL
os.utime(lc.cache_path(), (old, old))
lc.load()
check("a stale cache refetches", len(calls) == 1)

# refresh=False never touches the network.
calls.clear()
os.utime(lc.cache_path(), (old, old))
lc.load(refresh=False)
check("refresh=False stays offline", not calls)

# A broken file is ignored.
lc.cache_path().write_text("not json", encoding="utf-8")
check("a corrupt cache is ignored", len(lc.load(refresh=False)) == len(ship))

# Earlier list wins on a name clash.
a = [{"name": "x", "title": "new"}]
b = [{"name": "x", "title": "old"}, {"name": "y"}]
m = lc._merge(a, b)
check("newest wins per name", m == [{"name": "x", "title": "new"}, {"name": "y"}], str(m))

lc.fetch = real_fetch
# The list on GitHub may be older OR newer than the one shipped in this checkout (a PR that adds
# a library is ahead of main until it merges; raw.githubusercontent also lags after a merge).
# So only check that it parses and is plausible, never that it is at least as long as ours.
live = lc.fetch()
check("the live list parses (network)", live == [] or (len(live) > 100 and all(i.get("name") for i in live)), str(len(live)))

print()
print("%d library catalog checks failed" % len(failures) if failures else "library catalog checks passed")
raise SystemExit(1 if failures else 0)

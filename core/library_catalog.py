"""The list of published libraries, kept current from GitHub.

Three sources, newest wins per library name:
  1. the list fetched from the APL repository (refreshed at most once an hour),
  2. the copy saved on this machine from the last successful fetch,
  3. the list that shipped with this install.
Offline, or when GitHub answers badly, the saved copy and the shipped list
still work, so a library published today shows up without reinstalling APL.
"""
import gzip
import json
import os
import sys
import time
from pathlib import Path
from core.homedir import home as _user_home

URL = "https://raw.githubusercontent.com/AmmarBasha2011/APL/main/data/libraries.json"
TTL = 3600


def home():
    return Path(os.environ.get("APL_HOME") or (_user_home() / ".apl"))


def cache_path():
    # جوه مجلد APL: APL_HOME بيعزل الكاش، والاختبارات مابقتش تقرا كاش الجهاز.
    return home() / "libraries-index.json"


def _valid(data):
    return isinstance(data, list) and bool(data) and all(isinstance(i, dict) and i.get("name") for i in data)


def _read(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return data if _valid(data) else []


def shipped():
    paths = [Path(__file__).resolve().parent.parent / "data" / "libraries.json"]
    bundle = getattr(sys, "_MEIPASS", None)
    if bundle:
        paths.append(Path(bundle) / "data" / "libraries.json")
    for path in paths:
        data = _read(path)
        if data:
            return data
    return []


def fetch(timeout=8):
    """The current list from GitHub, saved to the cache. [] when it cannot be had."""
    import urllib.error
    import urllib.request
    request = urllib.request.Request(URL, headers={"User-Agent": "APL-libraries", "Accept-Encoding": "gzip"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read()
            if response.headers.get("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)
        data = json.loads(raw.decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError):
        return []
    if not _valid(data):
        return []
    try:
        cache_path().parent.mkdir(parents=True, exist_ok=True)
        cache_path().write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    except OSError:
        # The catalog cache only saves a fetch; failing to store it is harmless.
        pass
    return data


def _merge(*lists):
    """Union by name; earlier lists win."""
    seen, out = set(), []
    for items in lists:
        for item in items:
            if item["name"] not in seen:
                seen.add(item["name"])
                out.append(item)
    return out


def fresh():
    path = cache_path()
    try:
        return time.time() - path.stat().st_mtime < TTL
    except OSError:
        return False


def load(refresh=True, force=False):
    """The catalogue. refresh=False never touches the network (instant)."""
    fetched = []
    if refresh and (force or not fresh()):
        fetched = fetch()
    return _merge(fetched, _read(cache_path()), shipped())

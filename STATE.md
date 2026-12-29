Last updated: 2026-12-30

# APL additions: state (Dec 6 2026, ~20:57 Cairo)

> Snapshot from 6 December 2026, kept as a record. The additions listed below shipped in
> later releases (the current one is `v1.0.0-alpha.30`); "nothing pushed, no PR" describes
> that day, not the repo now.
Local clone of AmmarBasha2011/APL, base 56c367f, branch apl-additions. Nothing pushed, no PR, data/ untouched (wave 3 is publishing).
Environment: Python 3.10 (repo targets 3.11), standard library only, no pip packages. Network needed only for tools/build_health.py --fetch and the live-catalog test. No docker on the box.

## Done (8 of 20, plus the bidi docs note). "Done" = this test passes
- 15 name validator (tools/check_libraries.py): python3 tests/test_check_libraries.py
- 9 install by Arabic name (core/arabic.py, core/cli.py _index_match): python3 tests/test_library_names.py
- 12 glossary (tools/build_glossary.py): python3 tests/test_glossary.py
- 13 health page (tools/build_health.py, library_smoke.py now records a date): python3 tests/test_health.py
- 17 starter pack (core/starterpack.py, command عمار حزمة-بداية): python3 tests/test_starterpack.py
- 20 Dockerfile + .github/workflows/docker.yml: python3 tests/test_dockerfile.py (static + replay only; real `docker build` happens in CI, never run here; NO registry push, GHCR needs his decision)
- 14 weekly report (.github/workflows/health-report.yml, read-only, artifact + run summary, no publish) and 16 pre-publish check (tools/prepublish_check.py): python3 tests/test_prepublish.py
- docs/خصائص-معروفة.md (direction marks): python3 tests/test_bidi_doc.py
- collision scan: python3 tools/check_libraries.py --rows (network; today finds 8 libs + 2 warnings, see docs/خصائص-معروفة.md); tests in tests/test_check_libraries.py
- Group A started: tools/build_word_index.py (index builder, done) proven by python3 tests/test_word_index.py. Real run: 4,076 libs, 99,925 Arabic segments, 6.5 MB / 1.8 MB gzip in 40 shards. NOT yet done: search UI (1), `عمار بحث-كلمة` (8), sentence search (10), per-library pages (4).
Existing already (no work): 2 playground, 6 python->apl converter, 19 contributor guide.

## Next, cheapest first
Group A index (1, 8, 10, 4), then 5, 7, 18, 3, 11.

## Resume
git clone apl-additions.bundle APL && cd APL && git checkout apl-additions
for t in check_libraries library_names glossary health starterpack dockerfile prepublish bidi_doc word_index; do python3 tests/test_$t.py; done
Health page data: python3 tools/fetch (see tools/build_health.py --fetch --counts counts.json --status status.json --out health.md). status.json: https://raw.githubusercontent.com/AmmarBasha2011/APL-Docs/status/status.json
Facts measured: 4,076 libs, 2,532,335 word rows, median 108, 247 libs under 10 words (2 with zero: hijri, httpkit).
Quirk: APL output is wrapped in RLE/PDF bidi marks even when piped; strip U+202A-202E before comparing.
Limits: no pushes, no PRs, no data/ edits until main says wave done; accounts/domain/hosting/money go to main.

# APL additions: state (Dec 6 2026, ~20:17 Cairo)
Branch apl-additions in a local clone of AmmarBasha2011/APL (base 56c367f). Nothing pushed, no PR, catalog files untouched.
Done (3 of 20): 15 name validator, 9 install by Arabic name, 12 glossary.
Next, cheapest first: 13 health page (add per-library word count + last smoke date, per main), 17 starter pack, 20 Dockerfile (build local, no push), 14 weekly report, then Group A (index: 1, 8, 10, 4).
Resume:
  git clone --depth 1 https://github.com/AmmarBasha2011/APL.git APL && cd APL
  git fetch /path/to/this/bundle apl-additions   # or: git clone apl-additions.bundle
  python3 tests/test_check_libraries.py; python3 tests/test_library_names.py; python3 tests/test_glossary.py
Limits: no pushes, no PRs, no edits to data/ while wave 3 publishes; account/domain/hosting/money items go to main.

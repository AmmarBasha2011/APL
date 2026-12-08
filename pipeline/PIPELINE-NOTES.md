# Wave 3 pipeline notes (shared by w3d, w3e, w3f)

## Base venv pins

Every worker's screen step builds a private venv from `/tmp/pipe/apl-wave3/venv-pins.txt`
(shared file; `1_screen.py` reads it and falls back to `$W3_HOME/venv-pins.txt`).

```
numpy<2
opentelemetry-api==1.46.1
opentelemetry-semantic-conventions==0.67b1
opentelemetry-sdk==1.46.1
```

- numpy is pinned under 2 because rdkit and other compiled packages in these candidate sets are
  built against numpy 1. Under numpy 2 they still work, but every import prints NumPy's
  compatibility warning block, which contains a traceback.
- The opentelemetry trio is pinned because api 1.45.3 with semantic-conventions 0.66b3 makes
  `opentelemetry._logs` import `OTEL_PYTHON_LOGGER_PROVIDER`, which that version does not define,
  and that breaks unrelated libraries (fastcrud) with a misleading error.
- A venv created before this pin keeps whatever numpy it has until it is rebuilt. A worker-local
  numpy version must never be able to change a gate result.

## Gate rule

A word passes when the run exits 0 with an object printed, or prints an object at all, and no
APL error marker appears. It fails only on:

- an APL error marker: `APL-NameError`, `APL-SyntaxError`, `APL-TypeError`, any other `APL-<Code>`; or
- a non-zero exit with no object printed.

A traceback that appears inside a third-party warning block (numpy/rdkit compat, deprecation
shims) is not a failure. This rule is implemented in `~/gen/publish_lib_repo.py` (`smoke_gate`).

## Generators

- `gen_lib2.py` is the screening generator. Measured over 20 already-screened libraries:
  gen_lib3 keeps 8,407 words against gen_lib2's 8,397, both gate 20/20, but gen_lib3 loses 64% of
  the words on `livekit_plugins_speechmatics` (2,986 -> 1,065). No lift on libraries that already
  pass, real coverage risk on some.
- `gen_lib3.py` is the repair tool, used only on libraries the gate refused. It drops paths that
  are not valid Python expressions and paths that do not resolve by walking attributes, which is
  what cleared isaacteleop (regenerated against `isaaccapture`).

## Wave 4 candidate supply

Built by `/tmp/pipe/apl-wave4/build_candidates.py` (documented, resumable, stages
`tier1`, `tier2 --minutes M`, `tier3 --limit N`, `emit --cap N`). Output:
`candidates.txt` (9,952 lines) plus `candidates-block-01..07.txt` of 1,600 lines each,
and `candidates_meta.json` with the evidence per line.

Tiers: tier1 = PyPI top-15,000 by 30-day downloads (only 1,954 were still unused;
1,405 eligible). tier2 = GitHub Python repos walked in star bands, distribution name read
from pyproject.toml (31 eligible, slow and low-yield). tier3 = fixed-seed shuffle of the
whole PyPI index, filtered to public source repo + a release in the last two years,
ranked by release recency (8,516 eligible). PyPI no longer publishes download counts past
the top 15,000, so recency is the long-tail ranking.

Open items for the next wave:
1. tier2 extraction misses about 42% of repos ("no distribution name found"). Star-ranked
   repos are the ones with real users, so fixing the extraction (setup.py kwargs, inline
   tables, `[project]` section variants) is the highest-value improvement to the builder.
2. Bookkeeping gap: 533 of 5,218 `apl-*` repos on the account are not in the catalog
   (list saved at `/tmp/w3/catalog_gap_repos.json`). Only a few are deliberate repair
   holds, so most were published and never cataloged. A reconcile pass should fold them in
   instead of the publish step silently skipping them as EXISTS.

## Running a screening loop inside one shell call

`1_screen.py` is resumable by candidate name, so a slice that gets cut loses nothing: the
next call starts at the first candidate in the range with no decision in `screen.log`. Size
the loop so the shell call itself is never cut, because a killed call prints nothing and
reads like a failure:

- keep `deadline + one slice timeout` under about 110 seconds; the shell call is killed at 120
- working shape: `deadline=$((SECONDS+60..75))` around `timeout 30 python3 1_screen.py N N+8`
- pick the next slice with `next_line.py A B` (first line in the range whose name has no
  decision), never with a stored cursor, so a killed call cannot skip or repeat work

Measured on block 2: 8 candidates per 30-second slice, 12 to 18 a minute depending on how
heavy the packages are. A 1,600-line block is therefore about two hours of clock, not one
long run.

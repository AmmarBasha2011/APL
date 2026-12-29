Last updated: 2026-12-22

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

## Four ways a lane reports a number that is not the number

These all bit us on the same night, in different lanes, and each one made a healthy-looking
report while the work underneath was different from what the report said.

**1. The rebuild lag.** `spec_ok.txt` is rewritten only at the end of a `1_screen.py` run.
A slice cut by its own timeout still logs its decisions and never reaches the rebuild, so the
file silently lags the log. Measured three times: the file showed 94, 90 and 90 fewer specs
than the log already held. Guard: before quoting a pool or starting a publish batch, run one
1-line slice on an already-decided line (2-3 seconds) to force the rebuild.

**2. Subset reclassification.** If a report tracks a subset of names, a completed refresh can
change which names belong to it, and a published count appears to fall. Guard: re-derive
subset membership from the fresh `spec_ok` at the same moment you quote the count, and say in
the report that the subset was reclassified rather than letting a number drop unexplained.

**3. Queue drift.** A lane must state which queue file it reads, by name, in every report, and
must never put two counts that mean different things into one sentence. One lane's publish step
read the wider `spec_ok` while its report tracked a curated sublist, so 23 of 360 published
names were target names and the rest came from the general queue: nothing was broken, the
report just measured a different thing than the work. A curated sublist is only worth chasing
if it earns more per minute of rate budget than the general queue; when it does not, retire it
as a metric rather than keeping it in the report.

**4. Generator bug is not a blocked library.** When a probe raises a parser syntax error before
any API call, with the caret under a hyphenated top module, the package is fine and the
generator is wrong: a direct `importlib` import of the same name succeeds. Two lanes hit this
independently. Rule: blocked means the package genuinely fails to import or run, with the
exception recorded. Anything that dies at the probe or parse stage is a generator bug, it is
excluded from the catalog, and it must never sit in the blocked count, because a false blocked
entry hides a tooling problem behind what looks like a library problem.

**5. One merge path.** `pipeline/4_catalog_pr.py` is the only way a batch reaches the catalog.
The scheduled opener (`.github/workflows/catalog-merge-open.yml` → `tools/open_merge_pr.py`)
runs it, and a person or a lane runs it too. A second, faster path kept for one lane is a path
that stops being exercised, and this file's own history is the proof: the count literal this
script looked for in `README.md` had been gone for days behind the `<!--عدد_المكتبات-->`
markers, so the script crashed the first time a clock ran it, at 23:49Z on 21 Dec, while the
lane merged happily through its own code and nobody saw it. If the script is slow or awkward,
make it faster or clearer, do not go around it. A timeout that fails a merge on the clock
rather than on its content is the same mistake in miniature: the word refresh reads every
library in the catalog and needs a budget that fits that, not one sized for a handful.

**6. Which trigger is primary.** The lane's own wake is the primary trigger for a merge; the
scheduled workflow is the backstop. Observed on the night of 21-22 Dec: the lane opened its
merges at 00:18Z and 03:37:59Z, the second three minutes after the three-hour line; GitHub's
cron produced one scheduled run of `catalog-merge-open` (01:12Z) and one of
`catalog-merge-stall` (23:59Z) across roughly six and a half hours of half-hourly slots. So a
`*/30` cron in this repository is closer to "roughly hourly, when the queue allows it", and a
tighter cron would buy more skipped slots rather than more runs.

Consequences, in order of importance. The lane's read is the real monitor, because it is the
thing that actually runs on time. The stall alarm is a backstop that may itself skip slots,
so a quiet alarm is weak evidence that nothing is wrong; treat a quiet alarm plus a stale
catalog as the case it cannot see. And the opener is worth having because when it does run it
exercises the same `4_catalog_pr.py` a person does, which is how the count-marker bug and the
missing `~/w3` were found at all.

The final shape, written down so the note describes what is in place rather than what was
intended at two in the morning. Four layers, in the order they act:

1. The lane's wake merges on time. It is the mechanism: it opened the catalog at 00:18Z and
   again at 03:37:59Z, three minutes after the three-hour line.
2. The scheduled opener fires every few hours and exercises `4_catalog_pr.py` on a clean
   checkout, which is how the count-marker bug and the missing `~/w3` were found.
3. The stall alarm catches a late fire when its own slot lands. It went red at 23:59Z on a
   real one, and green at 06:30Z.
4. A daily read catches the day all three stay quiet: the 07:00 library backstop reads the
   catalog's last merge time and its size and raises it with main when the catalog has not
   moved for more than eight hours while rows are waiting, naming the merge age and the
   waiting count. It merges nothing.

The eight-hour line is deliberately longer than the three-hour and four-hour lines above it:
it is not a second alarm for a late merge, it is the last one, for when the mechanism and both
backstops have all failed to run.

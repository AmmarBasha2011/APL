Last updated: 2026-12-08

# Wave 3/4 pipeline: durable copy

Everything a fresh task agent needs to screen PyPI candidates, generate Arabized APL
libraries, publish them as `AmmarBasha2011/apl-<lib>` repos, smoke-test them, and hand rows
to the catalog integrator. This copy exists so a new sandbox can clone it instead of
rebuilding the pipeline, including the two fixes that took a full day to get right: the
type-stub filter and the last-decision-wins rebuild of `spec_ok.txt`.

## What is inside

- `gen/` - the generator, unchanged since wave 1/2:
  `gen_lib.py`, `gen_lib2.py` (screening path), `check_dups_shim.py`,
  `publish_lib_repo.py`, `LICENSE`.
- `mkspec.py` - pip package -> spec line `top|pfx|lib|title|pip`.
- `1_screen.py` - screen and generate a candidate range. Read its docstring before use.
- `2_publish.py` - publish repos at a fixed pace, with a rate-limit halt.
- `3_smoke.py` - real APL runtime smoke test.
- `4_catalog_pr.py` - catalog integrator. ONE agent only.
- `run_worker.sh`, `env.sh` - worker entry point and per-worker environment.
- `build_candidates.py` - builds the candidate list for a new wave from scratch
  (PyPI download ranks plus GitHub breadth, with every filter documented inside).
- `candidates.txt` - the wave-4 list, 9,952 PyPI names, one per line. **Line numbers in any
  range assignment refer to this file.**
- `candidates-block-01..07.txt` - the same list in 1,600-line blocks, so lanes can take
  disjoint blocks.
- `exclude.txt` - published library names used as the dedupe set by `1_screen.py`.
- `data/stub_published.txt` - type-stub libraries that were published before the stub filter
  existed. Their catalog rows are excluded on purpose. Never re-publish or re-add them.
- `data/exclusions.txt` - libraries that can never be published, with the reason.
- `PIPELINE-NOTES.md` - venv pins, the gate rule, the generator split, wave-4 supply notes.

## Setup (once per worker, in its own sandbox)

    mkdir -p ~/gen && cp gen/* ~/gen/
    cp candidates.txt ~/apl_candidates.txt
    cp exclude.txt ~/apl_exclude.txt
    git clone --depth 1 https://github.com/AmmarBasha2011/APL ~/apl     # read-only, for the smoke test
    export GH_TOKEN=<vault GitHub token>       # needed from stage 2 on; never print it, never write it to a file a report quotes
    requirements: uv, git, gh, python3.11 via uv venv

Then source the environment once per call:

    export W3_ID=<your id> W3_CAND=~/apl_candidates.txt
    cd <this dir> && source ./env.sh

All state lives under `/tmp/w3/<W3_ID>/`, so workers never collide.

## Stages

    1_screen.py START END      dry-run -> install in a private venv -> mkspec -> generate -> filter.
                               Resumable ($W3_HOME/screen.log). No GitHub writes; one repo-exists
                               GET per survivor. Run in slices that fit a 110 s call.
    2_publish.py PACE [MAX]    create apl-<lib> repos, re-check 404 first, sleep PACE after each,
                               HALT_UNTIL 1h on any rate-limit signal (exit 75).
    3_smoke.py                 APL runtime smoke test; writes catalog_rows.json + smoke.json.
    4_catalog_pr.py open/push/wait   integrator only.
    run_worker.sh START END PACE

## Rules that cost time to learn

- **One library per `2_publish.py` call.** The call is killed during the trailing sleep and that
  library is already recorded in `pub_done.txt`. Check before re-running; never publish twice.
- **Never retry after `HALT_UNTIL`.** Wait it out. Three publishers share one account cap
  (about 4 writes per minute total across all agents).
- **Type stubs are not libraries.** `types-*`, `mypy-boto3-*` and `*-stubs` distributions expose
  aliases, not callables. The filter in `1_screen.py` drops them, and the last-decision-wins
  rebuild never turns a previously logged stub back into a spec.
- **Check a range's first line against the live catalog.** In wave 3, 341 of 1,848 lines were
  already indexed and skipped, so a stale dedupe set wastes most of a range.
- **A library word is usually a function and must be CALLED.** In a smoke test, a
  missing-argument `TypeError` means the name resolved; `NameError` means it did not.
- **Verify a catalog change by reading `data/libraries.json` at the merge sha**, never at `main`.
- **`1_screen.py` rebuilds `spec_ok.txt` from every `ok` line in `screen.log`**, so deleting a
  spec line does not stick on its own. The rebuild is last-decision-wins and applies the stub
  filter.

## Range map for wave 4 (lines of `candidates.txt`, END exclusive)

    1-1600        w3d (block 01)
    1601-3200     block 02, unassigned
    3201-4800     block 03, unassigned
    4801-5600     block 04 head, unassigned
    5601-7449     w3e
    7451-9299     w3f, exhausted
    9300-9952     block 07 tail, unassigned

Ranges are disjoint. Never screen a line another lane holds.

## Bandit annotations

The scripts carry `# nosec` markers for the rules that this tooling trips by design, and the
reason for each rule:

- `B602` / `B606` - the stage helpers run fixed local commands (`uv`, `pip`, `git`, `gh`) with
  `shell=True`. No argument comes from an untrusted source; package names are validated as PyPI
  names before they reach a command.
- `B108` - scratch directories under `/tmp` (`/tmp/w3/<id>`, `/tmp/pub/<lib>`), one writer per
  worker, never shared.
- `B112` - try/except/continue around optional metadata and per-repo reads, where a failure is an
  expected outcome rather than an error.
- `B101` - asserts in the integrator check its own input, not a security boundary.
- `B311` - the star-band sampler in `build_candidates.py`, not used for anything secret.

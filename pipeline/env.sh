# Source this first:  W3_ID=w3a source env.sh
# Every file a worker writes lives under $W3_HOME, so workers never collide.
: "${W3_ID:?set W3_ID, e.g. w3a}"
export W3_HOME="${W3_HOME:-/tmp/w3/$W3_ID}"
export GEN="${GEN:-$HOME/gen}"                        # gen_lib.py gen_lib2.py check_dups_shim.py LICENSE
export W3_VENV="${W3_VENV:-$W3_HOME/venv}"            # private venv; candidates get pip-installed here
export W3_PY="$W3_VENV/bin/python"
export W3_CAND="${W3_CAND:-$HOME/apl_candidates.txt}" # candidate pip names, one per line
export W3_EXCLUDE="${W3_EXCLUDE:-$HOME/apl_exclude.txt}"  # published lib names, read-only
export W3_OWNER="${W3_OWNER:-AmmarBasha2011}"
export W3_PUB="${W3_PUB:-/tmp/pub}"                   # publish_lib_repo.py hardcodes /tmp/pub/<lib>
export W3_NEW="$W3_HOME/newlibs"                      # generated libs + meta.json
mkdir -p "$W3_HOME" "$W3_NEW" "$W3_PUB"
# GH_TOKEN (vault GitHub token) is required by 2_publish.py and 4_catalog_pr.py; stage 1 uses it only if set.

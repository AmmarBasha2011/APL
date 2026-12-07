#!/bin/bash
# usage: W3_ID=w3a GH_TOKEN=... bash run_worker.sh START END PACE_SECONDS
# START/END: 1-based candidate-list lines [START,END). Must not overlap another worker's range.
set -e; cd "$(dirname "$0")"; source ./env.sh
python3 1_screen.py "$1" "$2"        # resumable; run in <=110 s slices if the host kills long calls
python3 2_publish.py "$3"            # exit 75 = rate limit; wait for $W3_HOME/HALT_UNTIL
python3 3_smoke.py
echo "hand $W3_HOME/catalog_rows.json and $W3_HOME/smoke.json to the integrator"

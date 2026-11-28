#!/usr/bin/env python3
"""Measure the reference machine for APL Benchmark and print REFERENCE.

    python tools/calibrate_bench.py > reference.json
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.apps import bench  # noqa: E402

results, _ = bench.run_all(5, lambda kind, payload: None)
print(json.dumps({r["id"]: {"py": round(r["py"], 4), "apl": round(r["apl"], 4)} for r in results if r["ok"]},
                 ensure_ascii=False, indent=1))

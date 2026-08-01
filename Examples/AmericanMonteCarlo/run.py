#!/usr/bin/env python

import os
import sys
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
                                       # Legacy Examples
cases = [ "run_benchmark.py",          # 39
	  "run_scriptedberm.py",       # 54
	  "run_fxtarf.py",             # 55
	  "run_forwardbond.py",        # 73
          "run_overlapping.py",        # 60
          "run_scenariostatistics.py",  # 75
          "run_genericbarrier.py",
          "run_fx_localvol.py"
         ]

# Get max parallel from environment variable, default to 1
max_parallel = int(os.getenv("EXAMPLES_PARALLEL", "1"))

def run_script(script_name):
    cmd = [sys.executable, script_name]
    print("Calling:", " ".join(cmd))
    return subprocess.call(cmd)

# Run scripts in parallel
status = 0
with ThreadPoolExecutor(max_workers=max_parallel) as executor:
    futures = {executor.submit(run_script, case): case for case in cases}
    for future in as_completed(futures):
        case = futures[future]
        try:
            result = future.result()
        except Exception as e:
            print(f"Failed: {case} with error: {e}")
            status = 1
            continue
        print(f"Script {case} finished with exit code: {result}")
        if result != 0:
            status = 1

sys.exit(status)

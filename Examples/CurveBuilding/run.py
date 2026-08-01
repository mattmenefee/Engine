#!/usr/bin/env python

import sys
import subprocess as p
                                     # Legacy Examples
cases = [ "run_consistency.py",      # 26
          "run_discountratio.py",    # 28
          "run_fixedfloatccs.py",    # 29
          "run_prime.py",            # 30
          "run_bondyieldshifted.py", # 49
          "run_centralbank.py",      # 53
          "run_sabr.py"              # 59
         ]

status = 0
for c in cases:
    cmd = [sys.executable, c]
    print ("Calling:", " ".join(cmd))
    if p.call(cmd) != 0:
        status = 1

sys.exit(status)

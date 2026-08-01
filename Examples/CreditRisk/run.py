#!/usr/bin/env python

import sys
import subprocess as p
                             # Legacy Examples
cases = [ "run_saccr.py",    # 68
	  "run_cpm.py"       # 43
         ]

status = 0
for c in cases:
    cmd = [sys.executable, c]
    print ("Calling:", " ".join(cmd))
    if p.call(cmd) != 0:
        status = 1

sys.exit(status)


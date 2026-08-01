#!/usr/bin/env python

import sys, time, subprocess

print("+-----------------------------------------------------+")
print("| ORE-API                                             |")
print("+-----------------------------------------------------+")

proc1 = subprocess.Popen([sys.executable, 'simplefileserver.py'])
time.sleep(5)

proc2 = subprocess.Popen([sys.executable, 'restapi.py'])
time.sleep(5)

# blocking call, so that we wait until it is completed
status = subprocess.call([sys.executable, 'request.py'])

# then terminate the sub processes
proc1.terminate()
proc2.terminate()

sys.exit(status)


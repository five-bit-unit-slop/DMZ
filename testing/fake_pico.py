import random
import time

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))  # anders vind ie wifi.py niet

import wifi  # noqa: E402

# doet alsof de pico regeltjes stuurt, om de wifi kant te testen zonder bluetooth
while True:
    wifi.doorsturen("pir,1")
    time.sleep(5)
    wifi.doorsturen("pir,0")
    time.sleep(5)
    wifi.doorsturen("ldr," + str(random.randint(0, 65535)))
    time.sleep(5)

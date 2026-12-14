import asyncio
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))  # anders vind ie ble.py niet

import ble


async def nep_pico():  # doet alsof we een pico zijn, om dmz te testen zonder hardware
    while True:
        ble.nieuw.append("pir,1")
        await asyncio.sleep(5)
        ble.nieuw.append("pir,0")
        await asyncio.sleep(5)
        ble.nieuw.append("ldr," + str(random.randint(0, 65535)))
        await asyncio.sleep(5)


ble.loop = nep_pico

from dmz import main  # pas hier importeren, anders start dmz al voordat we nep doen

asyncio.run(main())

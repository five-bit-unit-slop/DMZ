#ballz
# pico --bluetooth (nus)--> dmz --wifi--> mitm worker
import time

import config
import wifi
from nus_client import connect


def lees(conn): # nus-client geeft een byte stream, dus zelf op newlines knippen
    buffer = ""

    while conn.is_connected():
        data = conn.read(timeout=1.0)

        if not data:
            continue

        buffer += data.decode("utf-8", "replace")

        while "\n" in buffer:
            regel, buffer = buffer.split("\n", 1)
            regel = regel.strip()

            if regel:
                print("[BT]", regel)
                wifi.doorsturen(regel)


def loop():
    while True:
        print("[BT] zoeken naar", config.pico_name)

        try:
            with connect(name=config.pico_name, timeout=config.scan_timeout) as conn:
                print("[BT] verbonden met", config.pico_name)
                conn.write("interval," + str(config.meet_interval) + "\n")
                lees(conn)
        except Exception as e: # pico weg, bluez jank, whatever, we zoeken gewoon weer
            print("[BT] klapte:", e)

        time.sleep(5)


if __name__ == "__main__":
    loop()

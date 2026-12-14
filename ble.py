import asyncio

import config
from bleak import BleakClient, BleakScanner

nieuw = []  # hier pleurt de ble callback alles in, dmz.py haalt het er weer uit
client = None  # nodig om ook terug te kunnen praten naar de pico


def ontvang(characteristic, data):  # pico stuurt "sensor,waarde"
    regel = data.decode("utf-8", "replace").strip()

    if not regel:
        return

    print("[BT]", regel)
    nieuw.append(regel)


async def stuur(regel):  # dmz -> pico, bv "interval,2"
    if client is None or not client.is_connected:
        return

    try:
        await client.write_gatt_char(config.dmz_naar_pico, regel.encode("utf-8"), response=False)
    except Exception as e:  # als t niet lukt is t ook goed, is maar een instelling
        print("[BT] schrijven mislukt:", e)


async def loop():  # zoeken, verbinden, en als ie wegvalt gewoon weer zoeken
    global client

    while True:
        print("[BT] zoeken naar", config.pico_name)
        device = await BleakScanner.find_device_by_name(config.pico_name, timeout=10)

        if device is None:
            print("[BT] geen pico gevonden, nog een keer")
            continue

        print("[BT] gevonden:", device.address)

        try:
            client = BleakClient(device)
            await client.connect()
            await client.start_notify(config.pico_naar_dmz, ontvang)
            print("[BT] verbonden met", device.name)

            while client.is_connected:
                await asyncio.sleep(1)

            print("[BT] verbinding weg")
        except Exception as e:  # bleak gooit van alles, geen zin om dat allemaal apart te vangen
            print("[BT] klapte:", e)
        finally:
            client = None

        await asyncio.sleep(2)  # anders rammelt ie als een debiel tegen bluez aan

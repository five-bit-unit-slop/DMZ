#ballz
# pico --bluetooth--> dmz --wifi--> mitm worker
import asyncio

import ble
import wifi


async def doorgeef():  # alles wat er via bluetooth binnenkomt over de wifi naar de worker
    while True:
        while ble.nieuw:
            await asyncio.to_thread(wifi.doorsturen, ble.nieuw.pop(0))  # in een thread, anders staat de ble stil
        await asyncio.sleep(0.5)


async def main():
    await asyncio.gather(ble.loop(), doorgeef())


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("doei")

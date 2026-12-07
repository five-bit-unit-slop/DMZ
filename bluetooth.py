import asyncio
from bleak import BleakScanner, BleakClient

async def main(): #connect to the pico
    print("Looking for PICO_setup_ble...")
    device = await BleakScanner.find_device_by_name("PICO_setup_ble", timeout=10)

    if device is None:
        print("Device not found.")
        return

    print(f"Found {device.name}; connecting...")
    async with BleakClient(device) as client:
        print(f"Connected: {client.is_connected}")
        await asyncio.Event().wait()  # Keep the connection open

asyncio.run(main())


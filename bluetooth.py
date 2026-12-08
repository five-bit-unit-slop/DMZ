import asyncio
import json
from bleak import BleakScanner, BleakClient

PICO_DEVICE_NAME = "PICO_setup_ble"

BLE_SERVICE_UUID = "6E400001-B5A3-F393-E0A9-E50E24DCCA9E"
DMZ_TO_PICO_UUID = "6E400002-B5A3-F393-E0A9-E50E24DCCA9E"
PICO_TO_DMZ_UUID = "6E400003-B5A3-F393-E0A9-E50E24DCCA9E"


async def picoBleConnect(ssid, password):

    # scan for the Pico
    print("Searching for Pico...")

    device = await BleakScanner.find_device_by_name(
        PICO_DEVICE_NAME,
        timeout=10.0
    )

    if device is None:
        print("No Pico found")
        return

    print("Found:", device.name)

    # package the Wi-Fi credentials as JSON
    wifi_credentials = json.dumps({
        "ssid": ssid,
        "password": password
    }).encode("utf-8")

    async with BleakClient(device) as client:

        print("Connected:", client.is_connected)

        # find the correct service and characteristic
        pico_rx_characteristic = None

        for service in client.services:
            print("service:", service.uuid)

            for characteristic in service.characteristics:
                print("characteristic:", characteristic.uuid)

                if (
                    service.uuid.lower() == BLE_SERVICE_UUID.lower()
                    and characteristic.uuid.lower() == DMZ_TO_PICO_UUID.lower()
                ):
                    pico_rx_characteristic = characteristic

        if pico_rx_characteristic is None:
            print("Pico RX characteristic not found")
            return

        # send the Wi-Fi credentials to the Pico
        await client.write_gatt_char(
            pico_rx_characteristic,
            wifi_credentials,
            response=True
        )

        print("Wi-Fi credentials sent successfully")


async def main():
    await picoBleConnect("YOUR_WIFI_SSID", "YOUR_WIFI_PASSWORD")


if __name__ == "__main__":
    asyncio.run(main())
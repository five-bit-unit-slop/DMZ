# dmz onboarding: de tkinter app stuurt config via het netwerk (tcp) of bluetooth (nus).
# beide staan altijd tegelijk aan, de app kiest zelf netwerk en anders bluetooth.
import asyncio
import json
import os
import socket
import threading
import time

SETUP_MAGIC = b"DMZ_SETUP_V1"
SETUP_PORT = 5005
BLE_NAAM = "DMZ_setup_ble"
MAX_CONFIG = 65536

VERPLICHT = ("topic", "apparaat", "sensoren", "batch_seconden", "stuur_alerts", "server_url", "hub_token")


def apply_config(nieuw): # zelfde als config_import.py, maar dan vanuit de app
    if not isinstance(nieuw, dict) or not isinstance(nieuw.get("hub_token"), str) or not nieuw["hub_token"].startswith("5bus_h_"):
        raise ValueError("nieuw bestand heeft geen hubtoken")

    if not all(sleutel in nieuw for sleutel in VERPLICHT):
        raise ValueError("nieuw bestand mist velden")

    if not isinstance(nieuw.get("apparaat"), str) or not nieuw["apparaat"].strip():
        raise ValueError("apparaat mist")

    if not isinstance(nieuw.get("sensoren"), dict) or not nieuw["sensoren"]:
        raise ValueError("sensoren mist")

    try:
        with open("config.json", "r", encoding="utf-8") as file:
            oud = json.load(file)
    except FileNotFoundError: # hard reinstall: begin met een lege config
        oud = {}

    for sleutel in ("mqtt_host", "mqtt_username", "mqtt_password"): # broker en inlog horen bij deze pi
        if sleutel in oud:
            nieuw[sleutel] = oud[sleutel]

    if oud.get("wifi_ssid") and not nieuw.get("wifi_ssid"): # cli onboarding gebruikt nog wifi_ssid
        nieuw["wifi_ssid"] = oud["wifi_ssid"]

    fd = os.open("config.json", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)

    with os.fdopen(fd, "w", encoding="utf-8") as file:
        if os.name != "nt":
            os.fchmod(fd, 0o600)
        json.dump(nieuw, file, indent=4, ensure_ascii=False)
        file.write("\n")

    return nieuw


def lees_regel(conn):
    data = b""

    while b"\n" not in data:
        deel = conn.recv(4096)

        if not deel:
            break

        data += deel

        if len(data) > MAX_CONFIG:
            raise ValueError("config is te groot")

    return data.split(b"\n", 1)[0]


def setup_client(conn, adres, on_saved):
    with conn:
        conn.settimeout(10)

        try:
            regel = lees_regel(conn).decode("utf-8")
            nieuw = json.loads(regel)
            config = apply_config(nieuw)
        except Exception as e: # stukke json, geen hubtoken, geen config.json, whatever
            print("[SETUP]", adres[0], "mislukt:", e)
            fout = str(e).replace("\r", " ").replace("\n", " ")

            try:
                conn.sendall(("err,setup," + fout + "\n").encode("utf-8"))
            except OSError:
                pass
            return

        print("[SETUP] config van", adres[0], "overgenomen, apparaat", config["apparaat"])

        try:
            conn.sendall(("ok,setup," + config["apparaat"] + "\n").encode("utf-8"))
        except OSError:
            pass

        threading.Timer(0.5, on_saved).start() # ff tijd voor het antwoord, dan bridge herstarten


def setup_server(on_saved):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("", SETUP_PORT))
        sock.listen(5)
    except OSError as e:
        print("[SETUP] netwerk server starten lukt niet:", e)
        return

    print("[SETUP] luistert op tcp/" + str(SETUP_PORT))

    while True:
        try:
            conn, adres = sock.accept()
        except OSError as e:
            print("[SETUP] accepteren lukt niet:", e)
            continue

        threading.Thread(target=setup_client, args=(conn, adres, on_saved), daemon=True).start()


async def ble_loop(on_saved):
    try:
        from nus_server import NUSServer
    except ImportError:
        print("[BLE] nus-server ontbreekt, run: pip install -r requirements.txt")
        return

    try:
        nus = NUSServer(name=BLE_NAAM)
        await nus.start()
    except Exception as e: # geen ble adapter, bluez jank, extra niet geinstalleerd
        print("[BLE] advertising starten lukt niet:", e)
        return

    print("[BLE] advertising als", nus.advertised_name or BLE_NAAM)

    try:
        while True:
            if not nus.is_connected():
                await nus.wait_for_connection()
                print("[BLE] verbonden")

            regel = (await nus.readline()).decode("utf-8", "replace").strip()

            if not regel:
                await asyncio.sleep(0.05)
                continue

            try:
                nieuw = json.loads(regel)
                config = apply_config(nieuw)
            except Exception as e:
                print("[BLE] config mislukt:", e)
                fout = str(e).replace("\r", " ").replace("\n", " ")

                if nus.is_connected():
                    try:
                        await nus.write("err,setup," + fout + "\n")
                    except Exception:
                        pass
                continue

            print("[BLE] config overgenomen, apparaat", config["apparaat"])

            try:
                await nus.write("ok,setup," + config["apparaat"] + "\n")
            except Exception as e:
                print("[BLE] antwoord sturen mislukt:", e)

            threading.Timer(0.5, on_saved).start() # ff tijd voor t antwoord, dan herstarten
            await asyncio.sleep(0.3)
    finally:
        await nus.close()


def ble_server(on_saved):
    while True:
        try:
            asyncio.run(ble_loop(on_saved))
        except Exception as e:
            print("[BLE] gestopt:", e)

        time.sleep(5) # bluetooth is soms nog niet klaar bij boot, gewoon blijven proberen


def start(on_saved):
    threading.Thread(target=setup_server, args=(on_saved,), daemon=True).start()
    threading.Thread(target=ble_server, args=(on_saved,), daemon=True).start()

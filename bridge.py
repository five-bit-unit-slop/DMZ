import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone

import onboarding_server

try:
    config = json.load(open("config.json")) # zelfde config als dmz.py
except FileNotFoundError: # hard reinstall: nog geen config, de onboarding moet toch kunnen
    config = None
sub = None

DISCOVERY_MAGIC = b"DMZ_DISCOVER_V1"
DISCOVERY_PORT = 5005

metingen = {} # per pico, dan overschrijven ze elkaar niet
laatste = {} # vorige waarde, voor de rising edge van de pir
laatste_post = time.time()
herstarten = False


def discovery_server(): # pico vraagt waar de dmz is, wij antwoorden met ons ip
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("", DISCOVERY_PORT))
    except OSError as e:
        print("[DISCOVERY] starten lukt niet:", e)
        return

    print("[DISCOVERY] luistert op udp/" + str(DISCOVERY_PORT))

    while True:
        try:
            data, adres = sock.recvfrom(1024)
        except OSError as e:
            print("[DISCOVERY] lezen lukt niet:", e)
            continue

        if data.strip() not in (DISCOVERY_MAGIC, onboarding_server.SETUP_MAGIC):
            continue

        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

        try:
            probe.connect(adres) # geen data, alleen kijken welk ip we naar de pico sturen
            ip = probe.getsockname()[0]
        except OSError:
            continue
        finally:
            probe.close()

        if data.strip() == DISCOVERY_MAGIC:
            if ip.startswith("127."): # loopback helpt de pico niet
                continue

            antwoord = {"service": "dmz", "ip": ip, "mqtt_port": 1883}

            if config and config.get("mqtt_username"): # pico haalt z'n mqtt-login hier op, iedereen op de lan kan dit vragen
                antwoord["mqtt_user"] = config["mqtt_username"]
                antwoord["mqtt_password"] = config["mqtt_password"]
        else:
            antwoord = {"service": "dmz-setup", "ip": ip, "port": onboarding_server.SETUP_PORT, "ble": onboarding_server.BLE_NAAM}

        try:
            sock.sendto(json.dumps(antwoord).encode("utf-8"), adres)
            print("[DISCOVERY]", adres[0], "->", ip)
        except OSError as e:
            print("[DISCOVERY] antwoorden lukt niet:", e)


def luisteren():
    commando = ["mosquitto_sub", "-h", config.get("mqtt_host", "localhost"), "-t", config["topic"], "-F", "%t\t%p"]

    if config.get("mqtt_username"): # broker hier wil auth, anders is t anoniem
        commando += ["-u", config["mqtt_username"], "-P", config["mqtt_password"]]

    return subprocess.Popen(
        commando,
        stdout=subprocess.PIPE,
        text=True,
        bufsize=1
    )


def nu():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def post(envelope):
    body = json.dumps(envelope, separators=(",", ":")).encode("utf-8")
    req = urllib.request.Request(config["server_url"], data=body, method="POST", headers={
        "Authorization": "Bearer " + config["hub_token"],
        "Content-Type": "application/json",
        "User-Agent": "DMZ/3.0" # cloudflare haat python-urllib
    })

    try:
        with urllib.request.urlopen(req, timeout=15) as antwoord:
            tekst = antwoord.read().decode("utf-8", "replace")
            print("[MITM]", antwoord.status, tekst[:120])
            return True
    except urllib.error.HTTPError as e:
        tekst = e.read().decode("utf-8", "replace")[:200]
        print("[MITM] http", e.code, tekst)

        if e.code == 429: # rate limit, bewaren die handel
            return False

        if 400 <= e.code < 500: # 404 niet geprovisioneerd, 422 unit mismatch, retryen helpt niet
            return True

        return False # 5xx, volgende ronde weer proberen
    except Exception as e: # netwerk, timeout, whatever
        print("[MITM] mislukt:", e)
        return False


def stuur_metingen():
    for apparaat in list(metingen):
        stuur_batch(apparaat)


def stuur_batch(apparaat):

    payloads = {}

    for sensor, waarde in metingen[apparaat].items():
        payloads[sensor] = {"sensor": sensor, "value": waarde, "unit": config["sensoren"][sensor]}

    envelope = {
        "version": "1.0",
        "request_id": str(uuid.uuid4()),
        "timestamp": nu(),
        "device": {"id": apparaat},
        "action": "sensor.measurement",
        "payloads": payloads
    }

    if post(envelope):
        del metingen[apparaat]


def stuur_alert(apparaat, sensor, beschrijving):
    envelope = {
        "version": "1.0",
        "request_id": str(uuid.uuid4()),
        "timestamp": nu(),
        "device": {"id": apparaat},
        "action": "sensor.alert",
        "payloads": {"1": {
            "sensor": sensor,
            "alert_type": "movement",
            "severity": "warning",
            "description": beschrijving[:2000]
        }}
    }

    post(envelope)


def verwerk(line):
    regel = line.rstrip("\n")

    if not regel or "\t" not in regel:
        return

    topic, tekst = regel.split("\t", 1)
    delen = topic.split("/")
    if topic == "pico/output": # oude firmware, alleen voor 1 pico
        apparaat = config["apparaat"]
    elif len(delen) == 3 and delen[0] == "pico" and delen[2] == "output":
        if "apparaten" in config: # meerdere pico's: alleen ids uit de lijst, topic-id is het device
            apparaat = delen[1]
            if not apparaat or apparaat not in config["apparaten"]:
                return
        else: # onboarding app: 1 pico, naam uit de config telt voor worker en overzicht
            apparaat = config["apparaat"]
    else:
        return

    try:
        data = json.loads(tekst)
    except ValueError:
        print("[MQTT] geen json:", tekst[:120])
        return

    if not isinstance(data, dict):
        print("[MQTT] geen object:", tekst[:120])
        return

    for naam, waarde in data.items():
        if naam not in config["sensoren"]:
            continue

        if isinstance(waarde, bool) or not isinstance(waarde, (int, float)): # worker wil echte nummers
            continue

        if config["stuur_alerts"] and naam == "pir" and waarde == 1 and laatste.get((apparaat, naam)) != 1:
            stuur_alert(apparaat, naam, "beweging gedetecteerd door " + apparaat)

        laatste[apparaat, naam] = waarde
        metingen.setdefault(apparaat, {})[naam] = waarde


def herstart_bridge(): # nieuwe config binnen, main thread doet de execv
    global herstarten
    herstarten = True
    print("[BRIDGE] nieuwe config, herstarten")

    try:
        sub.terminate() # main krijgt eof en start daarna opnieuw
    except Exception:
        pass


def main():
    global laatste_post, sub

    if config is None: # geen config.json: wacht tot de onboarding er een neerzet
        print("[BRIDGE] geen config.json, wacht op onboarding")
        onboarding_server.start(lambda: os.execv(sys.executable, [sys.executable, "-u", os.path.abspath(__file__)]))
        threading.Thread(target=discovery_server, daemon=True).start()

        while True:
            time.sleep(3600) # de callback hierboven herstart pas als de config er is

    sub = luisteren()
    onboarding_server.start(herstart_bridge) # netwerk + bluetooth setup staan beide aan
    threading.Thread(target=discovery_server, daemon=True).start()

    for line in sub.stdout:
        verwerk(line)

        if time.time() - laatste_post >= config["batch_seconden"]: # 60 requests per minuut bij de worker, dus batchen
            stuur_metingen()
            laatste_post = time.time()

    if herstarten:
        try:
            sub.wait(timeout=2) # ff wachten zodat ie geen zombie wordt
        except subprocess.TimeoutExpired:
            sub.kill()
            sub.wait()

        os.execv(sys.executable, [sys.executable, "-u", os.path.abspath(__file__)]) # -u anders blijven logs hangen


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("doei")

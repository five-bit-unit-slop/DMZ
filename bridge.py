import json
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone

config = json.load(open("config.json")) # zelfde config als dmz.py

metingen = {} # laatste waarde per sensor, groeit dus nooit
laatste = {} # vorige waarde, voor de rising edge van de pir
laatste_post = time.time()


def luisteren():
    commando = ["mosquitto_sub", "-h", config["mqtt_host"], "-t", config["topic"], "-F", "%t\t%p"]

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
    if not metingen:
        return

    payloads = {}

    for sensor, waarde in metingen.items():
        payloads[sensor] = {"sensor": sensor, "value": waarde, "unit": config["sensoren"][sensor]}

    envelope = {
        "version": "1.0",
        "request_id": str(uuid.uuid4()),
        "timestamp": nu(),
        "device": {"id": config["apparaat"]},
        "action": "sensor.measurement",
        "payloads": payloads
    }

    if post(envelope):
        metingen.clear()


def stuur_alert(sensor, beschrijving):
    envelope = {
        "version": "1.0",
        "request_id": str(uuid.uuid4()),
        "timestamp": nu(),
        "device": {"id": config["apparaat"]},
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

    _, tekst = regel.split("\t", 1) # topic hebben we niet nodig, alles komt toch van pico/#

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

        if config["stuur_alerts"] and naam == "pir" and waarde == 1 and laatste.get(naam) != 1:
            stuur_alert(naam, "beweging gedetecteerd door " + config["apparaat"])

        laatste[naam] = waarde
        metingen[naam] = waarde


def main():
    global laatste_post

    sub = luisteren()

    for line in sub.stdout:
        verwerk(line)

        if time.time() - laatste_post >= config["batch_seconden"]: # 60 requests per minuut bij de worker, dus batchen
            stuur_metingen()
            laatste_post = time.time()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("doei")

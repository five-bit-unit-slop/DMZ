import json
import urllib.request
import uuid

import config

wachtrij = []  # als de wifi wegvalt bewaren we nog wat, geen sqlite onzin meer


def maak_payload(regel):  # "pir,1" -> het formaat dat de worker wil
    delen = regel.split(",")
    sensor = delen[0]
    waarde = delen[1] if len(delen) > 1 else "?"

    try:
        waarde = int(waarde)
    except ValueError:
        pass  # dan is t gewoon tekst, prima

    if sensor == "pir" and waarde == 1:  # beweging, dus een alert
        return {
            "request_id": str(uuid.uuid4()),
            "action": "sensor.alert",
            "payloads": {
                "0": {
                    "sensor": "pir",
                    "value": 1,
                    "unit": "",
                    "alert_type": "movement",
                    "severity": "low",
                    "description": "beweging gedetecteerd door " + config.pico_name
                }
            }
        }

    return {
        "request_id": str(uuid.uuid4()),
        "action": "sensor.measurement",
        "payloads": {"0": {"sensor": sensor, "value": waarde, "unit": ""}}
    }


def post(payload):
    body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    req = urllib.request.Request(config.server_url, data=body, method="POST", headers={
        "Authorization": "Bearer " + config.hub_token,
        "Content-Type": "application/json",
        "User-Agent": "DMZ/2.0"  # cloudflare haat python-urllib
    })

    try:
        with urllib.request.urlopen(req, timeout=10) as antwoord:
            print("[WIFI]", antwoord.status)
            return True
    except Exception as e:
        print("[WIFI] mislukt:", e)
        return False


def doorsturen(regel):
    if not config.forward:
        return

    wachtrij.append(regel)

    if len(wachtrij) > 100:  # worker te lang weg, oude troep pleuren we weg
        wachtrij.pop(0)

    while wachtrij:
        if not post(maak_payload(wachtrij[0])):
            return  # wifi ligt eruit, volgende ronde weer proberen
        wachtrij.pop(0)

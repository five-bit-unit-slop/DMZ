# nieuwe config.json van de pc overnemen, mqtt wachtwoord blijft van de pi
import json
import os
import sys

if len(sys.argv) < 2:
    print("gebruik: python3 config_import.py /pad/naar/config.nieuw.json")
    sys.exit(1)

nieuw_bestand = sys.argv[1]

try:
    with open("config.json", "r", encoding="utf-8") as file:
        oud = json.load(file)
except FileNotFoundError:
    print("[DMZ] config.json bestaat nog niet, kopieer config.example.json en vul de mqtt-gegevens in")
    sys.exit(1)
except json.JSONDecodeError as e:
    print("[DMZ] config.json is stuk:", e)
    sys.exit(1)

try:
    with open(nieuw_bestand, "r", encoding="utf-8") as file:
        nieuw = json.load(file)
except OSError as e:
    print("[DMZ] kan nieuw bestand niet lezen:", e)
    sys.exit(1)
except json.JSONDecodeError as e:
    print("[DMZ] nieuw bestand is geen geldige json:", e)
    sys.exit(1)

if not isinstance(nieuw, dict) or not isinstance(nieuw.get("hub_token"), str) or not nieuw["hub_token"].startswith("5bus_h_"):
    print("[DMZ] nieuw bestand heeft geen hubtoken, niks aangepast")
    sys.exit(1)

verplicht = ("topic", "apparaat", "sensoren", "batch_seconden", "stuur_alerts", "server_url", "hub_token")

for sleutel in verplicht:
    if sleutel not in nieuw:
        print("[DMZ] nieuw bestand mist", sleutel, "- niks aangepast")
        sys.exit(1)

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

print("[DMZ] config overgenomen, apparaat", nieuw.get("apparaat"), "mqtt gebruiker", nieuw.get("mqtt_username"))

if not nieuw.get("mqtt_username"):
    print("[DMZ] let op: geen mqtt gebruiker, bridge kan niet inloggen")

print("[DMZ] herstart de bridge: sudo systemctl restart mqtt-bridge")

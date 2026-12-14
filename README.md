# DMZ
DMZ pi hub

De DMZ doet de **wifi onboarding** van de pico: hij stuurt de ssid + het wachtwoord over bluetooth (Nordic UART Service) naar de pico, de pico verbindt met het thuisnetwerk en zegt zijn ip terug. Daarna gaat alle data van de pico via **MQTT** naar de broker, niet meer via bluetooth.

Bluetooth doet ie met [`nus-client-plus`](https://pypi.org/project/nus-client-plus/) van 3spress0 (import is `nus_client`).

```text
dmz --bluetooth--> pico:  wifi,<ssid>,<wachtwoord>
pico --> dmz:             ok,bezig / ok,wifi,<ip> / err,wifi,<wat>
pico --wifi+mqtt--> broker:  pico/output  (data, hier komt de dmz niet meer aan te pas)
```

## run

```bash
pip install -r requirements.txt
cp config.example.json config.json   # pico naam + wifi invullen (of leeg laten, dan vraagt ie t)
python3 dmz.py
```

Geen output? Eerst ff kijken of de pico te zien is:

```bash
nus-client-plus --scan
```

De pico moet in setup-mode staan: die adverteert als `PICO_setup_ble` zolang hij nog geen wifi heeft (of als `wifi.json` weg is).

## wat de pico terug zegt

| regel | betekenis |
|---|---|
| `ok,bezig` | pico heeft de gegevens, is nu aan het verbinden |
| `ok,wifi,192.168.1.50` | gelukt, dit is zijn ip |
| `err,wifi,geen verbinding` | wachtwoord fout of te ver weg, gewoon nog een keer proberen |
| `err,onbekend,...` | geen `wifi,...` regel, pico snapte t niet |

## pi klaarzetten

```bash
sudo systemctl enable --now bluetooth
nus-client-plus --scan
```

`nus-client-plus` trekt SimplePyBLE erbij (BUSL-1.1, gratis voor niet-commercieel gebruik). De oude `bluez --compat` / `sdptool` truc is niet meer nodig, dat was voor de SPP COM-poort naar de tkinter app. Dit is BLE GATT.

## wat er uit is

De flask routes, de sqlite queue en het doorsturen naar de MITM worker zijn eruit: de pico praat nu zelf met de broker via MQTT, dus de dmz zit niet meer in de datastroom. Die code staat nog in de git history (`git show 19a8451:dmz/wifi.py`) als we het ooit terug willen.

## mqtt -> mitm worker

`bridge.py` leest mee met de broker (`mosquitto_sub`) en post de metingen in batches naar de worker. Zelfde `config.json` als `dmz.py`.

```bash
python3 bridge.py
```

De systemd units staan in `deploy/` (`dmz.service`, `mqtt-bridge.service`).

## pico vindt de broker

`bridge.py` luistert ook op udp/5005. De pico broadcast `DMZ_DISCOVER_V1` en krijgt het ip terug van de interface waar de vraag binnenkwam, dus een nieuw dhcp-ip van de pi maakt niet uit. Testen:

```bash
python3 testing/discovery_probe.py                    # broadcast
python3 testing/discovery_probe.py 10.60.0.116        # naar een specifiek ip
```

## nog doen

- meerdere pico's onboarden: nu 1 naam per keer
- tkinter app kan later hetzelfde trucje doen als deze dmz (zelfde nus-client)

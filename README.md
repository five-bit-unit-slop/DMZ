# DMZ
DMZ pi hub

De DMZ is de hub tussen de pico en de MITM worker. De pico praat via **MQTT** met de broker op de pi, `bridge.py` leest mee en post de metingen naar de worker.

De **wifi onboarding** gaat via bluetooth (Nordic UART Service). Dat doet nu de tkinter app op je pc, niet de pi: dan hoeft de pi het wifi wachtwoord nergens te bewaren. De pico onthoudt het zelf in `wifi.json` (plaintext, maarja, microcontroller).

```text
tkinter app --bluetooth--> pico:  wifi,<ssid>,<wachtwoord>
pico --> app:                     ok,bezig / ok,wifi,<ip> / err,wifi,<wat>
pico --wifi+mqtt--> broker:       pico/output
bridge --https--> worker:         /api/sensor-data
```

Bluetooth doet ie met [`nus-client-plus`](https://pypi.org/project/nus-client-plus/) van 3spress0 (import is `nus_client`).

## onboarding op je pc

```bash
pip install -r requirements.txt
python3 onboarding_gui.py
```

Vul de pico naam (standaard `PICO_setup_ble`), de ssid en het wachtwoord in. De app stuurt t via bluetooth en laat het ip zien. Het wachtwoord gaat nergens naar een bestand.

De pico moet in setup-mode staan: die adverteert als `PICO_setup_ble` zolang hij nog geen wifi heeft (of als `wifi.json` weg is).

## onboarding op de pi (cli)

Als je pc geen ble heeft, kan t ook vanaf de pi:

```bash
cd /home/espress0/DMZ
.venv/bin/python3 dmz.py
```

`dmz.py` vraagt het wachtwoord met `getpass`, dus het komt niet in `config.json` en niet in je shell history. `wifi_ssid` en `pico_name` staan wel gewoon in `config.json`.

## config.nieuw.json van de pc overnemen

De tkinter app maakt een `config.nieuw.json` met het hubtoken en de pico, maar zonder mqtt-wachtwoord. Die staat al op de pi. Kopieer het bestand naar de pi en draai daar:

```bash
scp config.nieuw.json espress0@dmz:/home/espress0/
ssh espress0@dmz
cd /home/espress0/DMZ
python3 config_import.py /home/espress0/config.nieuw.json
sudo systemctl restart mqtt-bridge
```

`config_import.py` neemt `mqtt_host`, `mqtt_username` en `mqtt_password` (en `wifi_ssid` voor de cli) over uit de bestaande `config.json`. Het hubtoken en de pico-gegevens komen uit het nieuwe bestand. Zet het bestand dus niet zomaar over `config.json` heen, dan is de bridge anoniem en weigert mosquitto.

## wat de pico terug zegt

| regel | betekenis |
|---|---|
| `ok,bezig` | pico heeft de gegevens, is nu aan het verbinden |
| `ok,wifi,192.168.1.50` | gelukt, dit is zijn ip |
| `err,wifi,geen verbinding` | wachtwoord fout of te ver weg, gewoon nog een keer proberen |
| `err,onbekend,...` | geen `wifi,...` regel, pico snapte t niet |

## pi klaarzetten

```bash
sudo systemctl enable --now bluetooth   # alleen nodig voor de cli onboarding op de pi
nus-client-plus --scan
```

`nus-client-plus` trekt SimplePyBLE erbij (BUSL-1.1, gratis voor niet-commercieel gebruik). De oude `bluez --compat` / `sdptool` truc is niet meer nodig, dat was voor de SPP COM-poort naar de tkinter app. Dit is BLE GATT.

## mqtt -> mitm worker

`bridge.py` leest mee met de broker (`mosquitto_sub`) en post de metingen in batches naar de worker. Zelfde `config.json` als `dmz.py`.

```bash
python3 bridge.py
```

De systemd unit voor de bridge staat in `deploy/`. De oude `dmz.service` is weg: de pi hoeft niet meer automatisch te onboarden. Staat ie nog op je pi, disable m:

```bash
sudo systemctl disable --now dmz
```

## pico vindt de broker

`bridge.py` luistert ook op udp/5005. De pico broadcast `DMZ_DISCOVER_V1` en krijgt het ip terug van de interface waar de vraag binnenkwam, dus een nieuw dhcp-ip van de pi maakt niet uit. Testen:

```bash
python3 testing/discovery_probe.py                    # broadcast
python3 testing/discovery_probe.py 10.60.0.116        # naar een specifiek ip
```

## nog doen

- meerdere pico's onboarden: nu 1 naam per keer

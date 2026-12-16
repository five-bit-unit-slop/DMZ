# DMZ
DMZ pi hub

De DMZ is de hub tussen de pico en de MITM worker. De pico praat via **MQTT** met de broker op de pi, `bridge.py` leest mee en post de metingen naar de worker.

De **wifi onboarding** gaat via bluetooth (Nordic UART Service). Dat doet nu de tkinter app op je pc, niet de pi: dan hoeft de pi het wifi wachtwoord nergens te bewaren. De pico onthoudt het zelf in `wifi.json` (plaintext, maarja, microcontroller).

```text
tkinter app --bluetooth--> pico:  broker,<json> (ip + mqtt-login van de dmz)
pico --> app:                     ok,broker / err,broker,<wat>
tkinter app --bluetooth--> pico:  wifi,<ssid>,<wachtwoord>
pico --> app:                     ok,bezig / ok,wifi,<ip> / err,wifi,<wat>
pico --wifi+mqtt--> broker:       pico/<apparaat>/output
bridge --https--> worker:         /api/sensor-data
```

Bluetooth voor de pico doet de tkinter app met [`nus-client-plus`](https://pypi.org/project/nus-client-plus/) van 3spress0 (import is `nus_client`). De dmz zelf adverteert met [`nus-server`](https://pypi.org/project/nus-server/) (import is `nus_server`).

## deployen vanaf je pc

De code op de pi werk je bij met de wizard uit [deploy_scripts](https://github.com/five-bit-unit-slop/deploy_scripts):

```bash
python deploy_dmz.py soft <gebruiker>@<adres>
```

Soft laat `config.json` en `.venv` staan, hard wist `~/DMZ` helemaal. De wizard vraagt zelf om de ssh-gegevens.

## dmz config vanaf de app (zero-copy)

Je hoeft geen bestand meer naar de pi te kopieren. `bridge.py` start altijd `onboarding_server.py` mee, die tegelijk op het netwerk en via bluetooth luistert. De tkinter app zoekt de dmz zodra je het DMZ HUB scherm opent en stuurt na het registreren van de hub de config automatisch.

```text
tkinter app --udp/5005--> dmz:  DMZ_SETUP_V1
dmz --> app:                    {"service":"dmz-setup","ip":"...","port":5005,"ble":"DMZ_setup_ble"}
tkinter app --tcp/5005--> dmz:  config als een json regel
dmz --> app:                    ok,setup,<apparaat> / err,setup,<wat>
tkinter app --bluetooth--> dmz: naam DMZ_setup_ble, zelfde json regel (fallback)
```

De dmz merged de nieuwe config met de lokale `config.json`: `mqtt_host`, `mqtt_username` en `mqtt_password` (en `wifi_ssid` voor de cli) van de pi blijven staan, de rest (hubtoken, apparaat, sensoren, server_url) komt uit de app. Daarna herstart de bridge zichzelf. `config_import.py` bestaat nog voor handmatig inlezen, maar de app heeft het niet meer nodig.

Bestaat `config.json` nog niet (bijvoorbeeld na een harde reinstall), dan start `bridge.py` in wachtstand. De onboarding-server en discovery blijven dan bereikbaar tot de app een config stuurt. De mqtt-login moet je daarna nog zelf in `config.json` zetten; die kan de app niet voor je regelen.

## meerdere pico's

Elke pico heeft een eigen id: `pico-` + de unieke chip-id, bij het opstarten geprint op de console. Die id staat in het topic (`pico/<apparaat>/output`) en in het `device.id` van elke envelope naar de worker, dus metingen en alerts van pico's overschrijven elkaar niet.

Meerdere pico's toestaan doe je in `config.json` op de pi, naast `apparaat` (dat blijft voor oude firmware die nog op `pico/output` post):

```json
"apparaten": ["pico-aaaa", "pico-bbbb"]
```

`bridge.py` accepteert dan alleen ids uit die lijst. Staat `apparaten` niet in de config (zoals bij de onboarding app), dan geldt de config voor 1 pico en worden al zijn topics onder `apparaat` gepost. Registreer elke pico onder dezelfde gateway in MITM met de sensoren `pir` (bool), `ldr` (raw) en `button` (bool), en herstart daarna `bridge.py`. De topicnaam is geen authenticatie: iedereen die op de broker kan publishen kan elk toegestaan apparaat imiteren.

De config gaat als plaintext json over je lan of ble. Doe dit alleen op een netwerk dat je vertrouwt; de config zelf bevat geen mqtt-gegevens, maar de app haalt de broker-login via discovery op en geeft die via ble aan de pico.

## onboarding op je pc

Dat doe je vanuit de tkinter app:

```bash
cd ../TKinter-application
pip install -r requirements.txt
python3 main.py
```

Log in en ga naar **DMZ HUB**. De app zoekt de dmz op het netwerk en stuurt de config. Ziet hij geen dmz, gebruik dan onderaan **Zoek via bluetooth**. Daarna stuur je via **PICO SENSOR** de wifi naar de pico: vul de pico naam (standaard `PICO_setup_ble`), de ssid en het wachtwoord in. De app stuurt t via bluetooth en laat het ip zien. Het wachtwoord gaat nergens naar een bestand.

De pico moet in setup-mode staan: die adverteert als `PICO_setup_ble` zolang hij nog geen wifi heeft (of als `wifi.json` weg is).

## onboarding op de pi (cli)

Als je pc geen ble heeft, kan t ook vanaf de pi:

```bash
cd /home/espress0/DMZ
.venv/bin/python3 dmz.py
```

`dmz.py` vraagt het wachtwoord met `getpass`, dus het komt niet in `config.json` en niet in je shell history. `wifi_ssid` en `pico_name` staan wel gewoon in `config.json`.

## wat de pico terug zegt

| regel | betekenis |
|---|---|
| `ok,broker` | pico heeft de dmz-gegevens in `broker.json` bewaard |
| `ok,bezig` | pico heeft de gegevens, is nu aan het verbinden |
| `ok,wifi,192.168.1.50` | gelukt, dit is zijn ip |
| `err,wifi,geen verbinding` | wachtwoord fout of te ver weg, gewoon nog een keer proberen |
| `err,onbekend,...` | geen `wifi,...` regel, pico snapte t niet |

## pi klaarzetten

```bash
sudo systemctl enable --now bluetooth   # nodig voor ble (bluez >= 5.50) en de cli onboarding
pip install -r requirements.txt         # nus-client-plus + nus-server[linux] (trekt bless erbij)
nus-client-plus --scan
```

`bridge.py` start zelf de onboarding server (tcp/5005 + ble), er is dus geen extra systemd unit nodig. Let op dat `nus-server` in dezelfde python staat als de service (`/usr/bin/python3` in `deploy/mqtt-bridge.service`). Herstart `mqtt-bridge` na het installeren van de nieuwe packages (`systemctl --user restart mqtt-bridge` als je hem als user service draait).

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

`bridge.py` luistert ook op udp/5005. De tkinter app broadcast `DMZ_DISCOVER_V1` en krijgt het ip terug van de interface waar de vraag binnenkwam, plus de mqtt-poort en de broker-login; die geeft de app tijdens de bluetooth onboarding aan de pico (`broker,<json>`), ook als de pc en pico op verschillende subnetten zitten. De pico broadcast `DMZ_DISCOVER_V1` zelf ook nog, met `broker.json` als cache, dus een nieuw dhcp-ip van de pi maakt niet uit en de pico hoeft geen wachtwoord meer in z'n firmware te hebben. Let op: iedereen op de lan die dat bericht stuurt krijgt de login, dus het is geen geheim. De tkinter app gebruikt dezelfde poort met `DMZ_SETUP_V1` om de dmz te vinden voor de config. Testen:

```bash
python3 testing/discovery_probe.py                    # broadcast
python3 testing/discovery_probe.py 10.42.0.117        # naar een specifiek ip
```

## nog doen

- meerdere pico's onboarden: nu 1 naam per keer

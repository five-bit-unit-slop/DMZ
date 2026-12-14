# DMZ
DMZ pi hub

> **AI disclosure:** deze rewrite is met een AI agent op Arena.ai gedaan (de oude flask/sqlite versie was ook zwaar ai, die is weg).

De pico praat via bluetooth (BLE, Nordic UART Service) met de DMZ. De DMZ hangt aan de wifi en stuurt alles door naar de MITM worker. Dus: **pico -> bluetooth -> DMZ -> wifi -> worker**. De pico hoeft zelf geen wifi meer te doen.

Bluetooth doet ie met [`nus-client-plus`](https://pypi.org/project/nus-client-plus/) van 3spress0 (import is `nus_client`), niet meer met mijn eigen bleak gedoe. Geen flask, geen sqlite queue, geen mqtt.

## layout

```text
dmz.py       main loop: nus-client zoeken/verbinden/lezen, door naar wifi
wifi.py      payload maken en naar de worker posten
config.example.py
deploy/      systemd unit
testing/     fake pico, om de wifi kant te testen zonder hardware
```

## protocol

De pico stuurt 1 meting per regel, als platte tekst:

```text
pir,1            # beweging
pir,0            # geen beweging
ldr,41233        # ldr waarde
```

De DMZ maakt daar een worker payload van (`sensor.alert` bij `pir,1`, anders `sensor.measurement`) en post hem naar `server_url`. nus-client levert een byte stream, dus de DMZ knipt zelf op `\n`.

Terug (dmz -> pico), meteen na het verbinden:

```text
interval,5       # pico gaat elke 5 seconden meten
```

## run

```bash
pip install -r requirements.txt
cp config.example.py config.py   # pico naam, worker url en token invullen
python3 dmz.py
```

Zonder pico testen (alleen de wifi/worker kant):

```bash
python3 testing/fake_pico.py
```

## pico naam

`pico_name` in `config.py` moet precies gelijk zijn aan `NUSServer(name=...)` in `PICO/main.py` (nu `PICO_setup_ble`). Weet je hem niet meer:

```bash
nus-client-plus --scan
```

## pi klaarzetten

```bash
sudo systemctl enable --now bluetooth
nus-client-plus --scan    # zie je de pico? dan is de adapter goed
```

`nus-client-plus` trekt SimplePyBLE erbij (BUSL-1.1, gratis voor niet-commercieel gebruik). De oude `bluez --compat` / `sdptool` truc is niet meer nodig, dat was voor de SPP COM-poort naar de tkinter app. Dit is BLE GATT.

Als user service:

```bash
mkdir -p ~/.config/systemd/user
cp deploy/dmz.service ~/.config/systemd/user/dmz.service
systemctl --user daemon-reload
systemctl --user enable --now dmz
sudo loginctl enable-linger $USER
journalctl --user -u dmz -f
```

## nog doen

- meerdere pico's tegelijk: nu 1 naam, dus 1 node. lijst namen + meerdere connecties is de volgende stap
- als de worker lang weg is (>100 metingen) pleuren we de oudste weg, geen echte queue meer
- tkinter app: die leest nu de SPP stream, moet naar de worker api of naar de dmz

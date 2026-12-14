# DMZ
DMZ pi hub

> **AI disclosure:** deze rewrite is met een AI agent op Arena.ai gedaan (de oude flask/sqlite versie was ook zwaar ai, die is weg).

De pico praat via bluetooth (BLE) met de DMZ. De DMZ hangt aan de wifi en stuurt alles door naar de MITM worker. Dus: **pico -> bluetooth -> DMZ -> wifi -> worker**. De pico hoeft zelf geen wifi meer te doen.

Geen flask, geen sqlite queue, geen mqtt. Gewoon 3 kleine bestanden.

## layout

```text
dmz.py       main loop, bluetooth en wifi samen
ble.py       zoeken, verbinden, notifies lezen, commando's terug schrijven
wifi.py      payload maken en naar de worker posten
deploy/      systemd unit
testing/     fake pico, om te testen zonder hardware
```

## protocol

De pico stuurt 1 meting per notify, als platte tekst, want de BLE MTU is maar 20 kut bytes:

```text
pir,1            # beweging
pir,0            # geen beweging
ldr,41233        # ldr waarde
```

De DMZ maakt daar een worker payload van (`sensor.alert` bij `pir,1`, anders `sensor.measurement`) en post hem naar `server_url`.

Terug (dmz -> pico):

```text
interval,5       # pico gaat elke 5 seconden meten
```

## run

```bash
pip install -r requirements.txt
cp config.example.py config.py   # naam, uuids, worker url en token invullen
python3 dmz.py
```

Zonder pico testen:

```bash
python3 testing/fake_pico.py     # doet alsof er een pico verbonden is
```

## pi klaarzetten

Bluetooth moet aan staan en de pi moet BLE centraal mogen zijn:

```bash
sudo systemctl enable --now bluetooth
python3 -c "import bleak; print('ok')"
```

De oude `bluez --compat` / `sdptool` truc is niet meer nodig, dat was voor de SPP COM-poort naar de tkinter app. Dit is BLE GATT, dat werkt met stock bluez.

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

- meerdere pico's tegelijk: nu zoekt ie op 1 naam, dus 1 node. lijst namen + meerdere clients is de volgende stap
- als de worker lang weg is (>100 metingen) pleuren we de oudste weg, geen echte queue meer
- tkinter app eten nog: die leest nu de SPP stream, moet naar de worker api of naar de dmz

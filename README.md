# DMZ
DMZ pi hub

> **AI disclosure:** this DMZ implementation was heavily AI-assisted. I used it to explore how we can Design DMZ

Receives Pico W data, puts it in a SQLite queue and forwards it to the MITM Worker. No MQTT here, only the Worker.

## layout

```text
app/       flask routes, sqlite queue, worker forwarder, bluetooth
config.example.json
deploy/    systemd unit, bluez drop-in
```

## run

```bash
pip install -r requirements.txt
cp config.example.json config.json   # base_url, hub_token en db_path invullen
python app/main.py
```

Of gebruik de systemd service hieronder.

## routes

| Route | Method | What |
|---|---|---|
| `/sensor` | POST | Queue one worker payload |
| `/health` | GET | Queue stats, last forward and bluetooth client |

`/sensor` expects the same JSON as `POST /api/sensor-data` on the Worker. `request_id` must be a UUID, because the TiDB column is `uuid`. The queue is retried every 5 seconds; 4xx errors are marked `failed`, network/5xx errors are retried with backoff.

## bluetooth (optioneel)

De DMZ kan elke meting ook als 1 json-regel naar de tkinter app sturen. Het is one-way SPP: alleen de pi praat, de pc luistert. De worker blijft de echte opslag, bluetooth is alleen voor lokaal alarm.

`config.json`:

```json
{
	"bt_enabled": true,
	"bt_channel": 1,
	"bt_allowed_mac": "10:91:D1:52:5A:C5",
	"bt_key": "verzin_een_lange_string"
}
```

Laat de rest van `config.json` gewoon staan.

BlueZ 5.82 op Debian 13 maakt pas een SDP socket als `bluetoothd` met `--compat` draait. Zonder dat kan Windows geen COM-poort maken. Doe dit een keer als root:

```bash
sudo mkdir -p /etc/systemd/system/bluetooth.service.d
sudo cp deploy/bluetooth-compat.conf /etc/systemd/system/bluetooth.service.d/compat.conf
sudo systemctl daemon-reload
sudo systemctl restart bluetooth
ls -l /run/sdp
```

Pair een keer vanaf Windows:

```bash
bluetoothctl discoverable on
bluetoothctl pairable on
# windows > bluetooth > add device > DMZ
bluetoothctl pairable off
bluetoothctl discoverable off
```

Windows maakt dan een `Standard Serial over Bluetooth link (COMx)` poort. In de tkinter app (andere repo, niet aangepast):

```python
import json, serial, threading

BT_KEY = "verzin_een_lange_string"

def bt_lezer():
    ser = serial.Serial("COM5", 115200, timeout=1) # jouw poort
    while True:
        regel = ser.readline().decode("utf-8", "replace").strip()
        if not regel:
            continue
        try:
            event = json.loads(regel)
        except ValueError:
            continue
        if event.get("key") != BT_KEY or "message" not in event:
            continue
        root.after(0, log_gebeurtenis, event["message"])

threading.Thread(target=bt_lezer, daemon=True).start()
```

`pip install pyserial` aan de windows kant. De tkinter app moet ook eerst die indent/datetime bugs fixen, anders start ie sowieso niet.

## systemd

```bash
mkdir -p ~/.config/systemd/user
cp deploy/dmz.service ~/.config/systemd/user/dmz.service
systemctl --user daemon-reload
systemctl --user enable --now dmz
sudo loginctl enable-linger $USER # start on boot without logging in
systemctl --user status dmz
```

# DMZ
DMZ pi hub

> **AI disclosure:** this DMZ implementation was heavily AI-assisted. I used it to explore what the coding agent can do. Don't read it as my normal hand-written style.

Receives Pico W data, puts it in a SQLite queue and forwards it to the MITM Worker. No MQTT here, only the Worker.

## run

```bash
pip install -r requirements.txt
export MITM_BASE_URL=https://mitm-server.5bus.workers.dev
export HUB_TOKEN=5bus_h_...
python main.py
```

Or copy `dmz.env.example` to `dmz.env`, fill it in and use the systemd service.

## routes

| Route | Method | What |
|---|---|---|
| `/sensor` | POST | Queue one worker payload |
| `/health` | GET | Queue stats and last forward |

`/sensor` expects the same JSON as `POST /api/sensor-data` on the Worker. `request_id` must be a UUID, because the TiDB column is `uuid`. The queue is retried every 5 seconds; 4xx errors are marked `failed`, network/5xx errors are retried with backoff.

## systemd

```bash
mkdir -p ~/.config/systemd/user
cp dmz.service ~/.config/systemd/user/dmz.service
systemctl --user daemon-reload
systemctl --user enable --now dmz
sudo loginctl enable-linger $USER # start on boot without logging in
systemctl --user status dmz
```

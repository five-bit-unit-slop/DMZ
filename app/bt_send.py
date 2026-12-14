import json
import queue
import socket
import threading
import time

config = json.load(open("config.json")) # zelfde bestand als recieve.py, boeien

BT_ENABLED = config["bt_enabled"]
BT_CHANNEL = config["bt_channel"]
BT_ALLOWED_MAC = config["bt_allowed_mac"].upper()
BT_KEY = config["bt_key"]

events = queue.Queue(maxsize=100) # als de pc even weg is bewaren we een beetje
BT_CLIENT = None


def make_message(data): # maak er 1 leesbare regel van voor de tkinter app
    payloads = []

    for payload in data.get("payloads", {}).values():
        if isinstance(payload, dict):
            payloads.append(payload)

    if data.get("action") == "sensor.alert":
        payload = payloads[0] if payloads else {}
        msg = "Alarm: " + str(payload.get("alert_type", "?")) + " (" + str(payload.get("severity", "?")) + ")"
        if payload.get("description"):
            msg = msg + " - " + str(payload["description"])
    else:
        parts = []
        for payload in payloads:
            parts.append(str(payload.get("sensor", "?")) + ": " + str(payload.get("value", "?")) + " " + str(payload.get("unit", "")))
        msg = ", ".join(parts) if parts else "Meting"

    return {"key": BT_KEY, "time": time.strftime("%d-%m-%Y %H:%M:%S"), "message": msg, "request_id": data.get("request_id")}


def publish(data): # meteen naar de pc als die verbonden is
    if not BT_ENABLED:
        return

    try:
        events.put_nowait(make_message(data))
    except queue.Full:
        pass # pc is te langzaam, nieuwe meting pleuren we weg
    except Exception as e: # nooit de /sensor request laten klappen
        print("[BT] publish failed:", e)


def handle_client(conn, peer):
    global BT_CLIENT

    BT_CLIENT = peer[0]
    print("[BT] connected:", peer[0])

    try:
        while True:
            try:
                msg = events.get(timeout=30)
            except queue.Empty:
                msg = {"ping": 1} # keepalive

            conn.send((json.dumps(msg, separators=(",", ":")) + "\n").encode("utf-8"))
    except OSError as e:
        print("[BT] disconnected:", e)
    finally:
        BT_CLIENT = None
        conn.close()


def server():
    while True:
        sock = None

        try:
            sock = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
            sock.bind(("00:00:00:00:00:00", BT_CHANNEL)) # any adapter
            sock.listen(1)
            print("[BT] waiting on channel", BT_CHANNEL)

            while True:
                conn, peer = sock.accept()

                if BT_ALLOWED_MAC and peer[0].upper() != BT_ALLOWED_MAC:
                    print("[BT] denied:", peer[0])
                    conn.close()
                    continue

                handle_client(conn, peer)
        except OSError as e:
            print("[BT] socket fucked:", e)
            time.sleep(5)
        finally:
            if sock:
                sock.close()


def start():
    if not BT_ENABLED:
        return

    if not BT_KEY:
        print("[BT] no BT_KEY set, iedereen die paired kan meelezen")

    threading.Thread(target=server, daemon=True).start()

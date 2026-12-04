import sqlite3
import time
import urllib.error
import urllib.request

from recieve import BASE_URL, HUB_TOKEN, DB_PATH

BATCH_SIZE = 20
FORWARD_INTERVAL = 5
LAST_FORWARD = None


def send_to_mitm(body):
    req = urllib.request.Request(
        BASE_URL + "/api/sensor-data",
        data=body.encode("utf-8"),
        headers={"Authorization": "Bearer " + HUB_TOKEN, "Content-Type": "application/json", "User-Agent": "DMZ/1.0"}, # cloudflare hates python-urllib
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            return response.status, None
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:200] # keep the error small
    except Exception as e:
        return None, str(e)[:200]


def forward_once():
    global LAST_FORWARD

    if not HUB_TOKEN:
        return

    now = int(time.time())
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row

    try:
        rows = conn.execute("SELECT id, body, attempts FROM measurements_queue WHERE status = 'pending' AND next_try <= ? ORDER BY id LIMIT ?;", (now, BATCH_SIZE)).fetchall()

        for row in rows:
            status, error = send_to_mitm(row["body"])

            if status is not None and 200 <= status < 300:
                conn.execute("DELETE FROM measurements_queue WHERE id = ?;", (row["id"],))
                conn.commit()
                LAST_FORWARD = int(time.time())
                print(f"[FORWARD] sent {row['id']} ({status})")
                continue

            if status in (400, 401, 403, 404, 413, 422): # worker says its garbage, dont retry forever
                conn.execute("UPDATE measurements_queue SET status = 'failed', last_error = ? WHERE id = ?;", (error or f"http {status}", row["id"]))
                conn.commit()
                print(f"[FORWARD] dropped {row['id']} ({status})")
                continue

            attempts = row["attempts"] + 1
            delay = min(300, 5 * (2 ** attempts))
            conn.execute("UPDATE measurements_queue SET attempts = ?, next_try = ?, last_error = ? WHERE id = ?;", (attempts, int(time.time()) + delay, error or f"http {status}", row["id"]))
            conn.commit()
            print(f"[FORWARD] retry {row['id']} in {delay}s ({status})")
    finally:
        conn.close()


def forward_loop():
    if not HUB_TOKEN:
        print("[FORWARD] no HUB_TOKEN, queueing only")

    while True:
        try:
            forward_once()
        except Exception as e: # sqlite or urllib can be a dick sometimes
            print("[FORWARD] loop failed:", e)
        time.sleep(FORWARD_INTERVAL)

import sqlite3

from flask import jsonify

import bt_send
import send
from recieve import DB_PATH, HUB_TOKEN


def health_check():
    conn = sqlite3.connect(DB_PATH, timeout=10)

    try:
        pending = conn.execute("SELECT COUNT(*) FROM measurements_queue WHERE status = 'pending';").fetchone()[0]
        failed = conn.execute("SELECT COUNT(*) FROM measurements_queue WHERE status = 'failed';").fetchone()[0]
    finally:
        conn.close()

    return jsonify({
        "status": "online",
        "forwarding": bool(HUB_TOKEN),
        "bluetooth": {"enabled": bt_send.BT_ENABLED, "client": bt_send.BT_CLIENT},
        "queue": {"pending": pending, "failed": failed},
        "last_forward": send.LAST_FORWARD
    }), 200

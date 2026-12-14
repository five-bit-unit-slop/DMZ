import json
import os
import sqlite3
import time
import uuid

from flask import request, jsonify

import bt_send

BASE_URL = os.environ.get("MITM_BASE_URL", "https://mitm-server.5bus.workers.dev").rstrip("/")
HUB_TOKEN = os.environ.get("HUB_TOKEN", "")
DB_PATH = os.environ.get("DMZ_DB", "queue.db")


def init_db(): # make the queue table if its not there yet
    conn = sqlite3.connect(DB_PATH, timeout=10)
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("""CREATE TABLE IF NOT EXISTS measurements_queue (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            request_id TEXT NOT NULL,
            body TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            attempts INTEGER NOT NULL DEFAULT 0,
            next_try INTEGER NOT NULL,
            last_error TEXT,
            created_at INTEGER NOT NULL
        );""")
        conn.commit()
    finally:
        conn.close()


def receive_sensor():
    data = request.get_json(silent=True)

    if data is None:
        return jsonify({"error": "Invalid JSON"}), 400

    if not isinstance(data, dict):
        return jsonify({"error": "JSON must be an object"}), 400

    if not isinstance(data.get("request_id"), str) or not data["request_id"]:
        return jsonify({"error": "Missing request_id"}), 400

    try:
        uuid.UUID(data["request_id"]) # the tidb column is uuid, not text
    except ValueError:
        return jsonify({"error": "request_id must be a UUID"}), 400

    if data.get("action") not in ("sensor.measurement", "sensor.alert"):
        return jsonify({"error": "Invalid action"}), 400

    if not isinstance(data.get("payloads"), dict) or not data["payloads"]:
        return jsonify({"error": "Missing payloads"}), 400

    body = json.dumps(data, separators=(",", ":"))

    if len(body.encode("utf-8")) > 64 * 1024:
        return jsonify({"error": "Payload too large"}), 413

    now = int(time.time())

    conn = sqlite3.connect(DB_PATH, timeout=10)
    try:
        conn.execute("INSERT INTO measurements_queue (request_id, body, status, attempts, next_try, created_at) VALUES (?, ?, 'pending', 0, ?, ?);", (data["request_id"], body, now, now))
        conn.commit()
    except sqlite3.Error as e: # queue is probably fucked
        print("[QUEUE] insert failed:", e)
        return jsonify({"error": "Queue failed"}), 500
    finally:
        conn.close()

    bt_send.publish(data) # ook naar de tkinter app als die luistert

    return jsonify({"status": "queued"}), 200

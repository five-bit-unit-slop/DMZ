#ballz
from flask import Flask
from threading import Thread

from bt_send import start as start_bt
from recieve import receive_sensor, init_db
from request import health_check
from send import forward_loop

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024 # same limit as the worker

app.add_url_rule("/sensor", view_func=receive_sensor, methods=["POST"])
app.add_url_rule("/health", view_func=health_check, methods=["GET"])

if __name__ == "__main__":
    init_db()
    start_bt()
    Thread(target=forward_loop, daemon=True).start()
    app.run(host="0.0.0.0", port=5000)

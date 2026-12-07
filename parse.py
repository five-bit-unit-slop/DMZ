import paho.mqtt.client as mqtt
from paho.mqtt.enums import CallbackAPIVersion
import json

#autoconfig
try:
    with open("conf.json", "r") as file:
        data = json.load(file)
    MQTT_ADDRESS = data["MQTT_ADDRESS"]
    MQTT_USER = data["MQTT_USER"]
    MQTT_PASSWORD = data["MQTT_PASSWORD"]
    MQTT_TOPIC = data["MQTT_TOPIC"]

except FileNotFoundError:
    print("Error: 'data.json' file was not found.")
    raise SystemExit(1)

except json.JSONDecodeError:
    print("Error: Invalid JSON format in the file.")
    raise SystemExit(1)

# https://eclipse.dev/paho/files/paho.mqtt.python/html/
def on_connect(client, userdata, flags, reason_code, properties):
    print(f"Connected with result code {reason_code}")
    client.subscribe(MQTT_TOPIC)

def on_message(client, userdata, msg):
    print(msg.topic+" "+str(msg.payload))

mqttc = mqtt.Client(CallbackAPIVersion.VERSION2)
mqttc.on_connect = on_connect
mqttc.on_message = on_message

mqttc.connect(MQTT_ADDRESS, 1883, 60)

# Blocking call that processes network traffic, dispatches callbacks and
# handles reconnecting.
# Other loop*() functions are available that give a threaded interface and a
# manual interface.
mqttc.loop_forever()
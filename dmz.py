# wifi onboarding: dmz stuurt ssid + wachtwoord over bluetooth naar de pico.
# daarna gaat alle data via mqtt, bluetooth is alleen voor de setup.
import json

from nus_client import connect

config = json.load(open("config.json")) # gewoon json, geen config.py geouwehoer


def vraag_wifi():
    if config["wifi_ssid"]:
        ssid = config["wifi_ssid"]
    else:
        ssid = input("ssid: ")

    if config["wifi_password"]:
        wachtwoord = config["wifi_password"]
    else:
        wachtwoord = input("wachtwoord: ")

    return ssid, wachtwoord


def wacht_op_antwoord(conn): # de pico zegt ok,wifi,<ip> of err,...
    buffer = ""

    while True:
        data = conn.read(timeout=30) # nus-client geeft een byte stream, dus zelf knippen

        if not data:
            print("[BT] geen antwoord van de pico")
            return False

        buffer += data.decode("utf-8", "replace")

        while "\n" in buffer:
            regel, buffer = buffer.split("\n", 1)
            regel = regel.strip()

            if not regel:
                continue

            print("[BT]", regel)

            if regel.startswith("ok,wifi,"):
                print("[DMZ] pico zit op het netwerk, ip", regel.split(",", 2)[2])
                return True

            if regel.startswith("err,"):
                print("[DMZ] kut:", regel)
                return False


def onboarden(ssid, wachtwoord):
    print("[BT] zoeken naar", config["pico_name"])

    with connect(name=config["pico_name"], timeout=config["scan_timeout"]) as conn:
        print("[BT] verbonden, wifi sturen")

        conn.write("wifi," + ssid + "," + wachtwoord + "\n")
        return wacht_op_antwoord(conn)


if __name__ == "__main__":
    ssid, wachtwoord = vraag_wifi()

    try:
        if onboarden(ssid, wachtwoord):
            print("[DMZ] klaar, de pico gaat nu via mqtt verder")
    except Exception as e: # pico niet in de buurt, bluez jank, whatever
        print("[DMZ] klapte:", e)

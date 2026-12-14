# kopieer dit naar config.py (die staat in .gitignore) en pas het aan
pico_name = "PICO_setup_ble"

# dezelfde uuids als in PICO/main.py, nordic uart service
pico_naar_dmz = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"  # pico notifies, dmz luistert
dmz_naar_pico = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"  # dmz schrijft, pico leest

forward = True  # op False = alleen lokaal meelezen, niks naar de worker
server_url = "https://mitm-server.5bus.workers.dev/api/sensor-data"
hub_token = "5bus_h_replace_me"

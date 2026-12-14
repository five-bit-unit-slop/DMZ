# kopieer dit naar config.py (die staat in .gitignore) en pas het aan
pico_name = "PICO_setup_ble" # de naam uit pico/main.py, NUSServer(name=...)
meet_interval = 2 # seconden, wordt naar de pico geschreven na het verbinden
scan_timeout = 12 # seconden dat nus-client blijft zoeken

forward = True # op False = alleen lokaal meelezen, niks naar de worker
server_url = "https://mitm-server.5bus.workers.dev/api/sensor-data"
hub_token = "5bus_h_replace_me"

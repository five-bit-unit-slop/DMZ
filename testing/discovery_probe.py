# probe voor de udp discovery. gebruik: python3 discovery_probe.py [host] [poort]
import json
import socket
import sys

MAGIC = b"DMZ_DISCOVER_V1"
host = sys.argv[1] if len(sys.argv) > 1 else "255.255.255.255"
poort = int(sys.argv[2]) if len(sys.argv) > 2 else 5005

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
sock.settimeout(3)

try:
    sock.sendto(MAGIC, (host, poort))
    data, adres = sock.recvfrom(512)
    print(adres[0], "->", json.loads(data.decode("utf-8")))
except OSError as e:
    print("niemand thuis op", host, "udp/" + str(poort), "-", e)
finally:
    sock.close()

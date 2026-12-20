"""Sonda temporal 2: ¿siguen existiendo las API Self-Service de Amadeus? Solo lectura."""

import re
import socket

import requests

for host in ["test.api.amadeus.com", "api.amadeus.com", "developers.amadeus.com"]:
    try:
        print(host, "DNS ->", sorted({a[4][0] for a in socket.getaddrinfo(host, 443)})[:3])
    except Exception as e:  # noqa: BLE001
        print(host, "DNS -> ERROR", e)
try:
    r = requests.post("https://api.amadeus.com/v1/security/oauth2/token", timeout=30,
                      data={"grant_type": "client_credentials", "client_id": "x", "client_secret": "y"})
    print("api.amadeus.com token ->", r.status_code, r.text[:300])
except Exception as e:  # noqa: BLE001
    print("api.amadeus.com token -> ERROR", type(e).__name__, e)
t = requests.get("https://developers.amadeus.com/", timeout=30, headers={"User-Agent": "Mozilla/5.0"}).text
for pat in [r"<title[^>]*>.*?</title>", r'<meta[^>]+(?:description|og:title|og:description)[^>]+>']:
    print([re.sub(r"\s+", " ", x)[:300] for x in re.findall(pat, t, re.S | re.I)][:4])
for pat in ["decommission", "self-service", "Self-Service", "retire", "sunset", "shut", "discontinu", "2026"]:
    for m in list(re.finditer(pat, t))[:2]:
        print(f"[{pat}] …{re.sub(chr(10), ' ', t[max(0, m.start()-200): m.start()+250])}…")

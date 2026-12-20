"""Sonda temporal: estado del portal Amadeus for Developers (Self-Service). Solo lectura de páginas públicas."""

import re

import requests

for url in ["https://developers.amadeus.com/", "https://developers.amadeus.com/self-service",
            "https://developers.amadeus.com/register", "https://test.api.amadeus.com/v1/security/oauth2/token"]:
    print(f"\n===== {url}")
    try:
        r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
    except Exception as e:  # noqa: BLE001
        print("ERROR", type(e).__name__, e)
        continue
    t = r.text
    print("estado", r.status_code, "| url final", r.url, "| tamaño", len(t))
    texto = re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", t, flags=re.S | re.I))
    texto = re.sub(r"\s+", " ", texto)
    print("  inicio:", texto[:500])
    for pat in ["decommission", "shut", "sunset", "discontinu", "retire", "no longer", "closing", "end of life",
                "2026", "2027", "new registrations", "sign up", "Register"]:
        for m in list(re.finditer(pat, texto, re.I))[:2]:
            print(f"  [{pat}] …{texto[max(0, m.start()-220): m.start()+260]}…")

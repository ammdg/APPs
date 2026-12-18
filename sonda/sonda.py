"""Sonda temporal: ¿qué página devuelve ahora Google Flights? (solo diagnóstico)"""

import re

from fast_flights import FlightQuery, Passengers, create_query, fetch_flights_html

for i, (o, d, ida, vuelta) in enumerate([("MAD", "LIS", "2027-03-20", "2027-03-29"), ("MAD", "GMZ", "2027-03-05", "2027-03-07"),
                                         ("MAD", "OPO", "2027-08-28", "2027-09-04")]):
    q = create_query(flights=[FlightQuery(date=ida, from_airport=o, to_airport=d, max_stops=0),
                              FlightQuery(date=vuelta, from_airport=d, to_airport=o, max_stops=0)],
                     trip="round-trip", passengers=Passengers(adults=1), language="es", currency="EUR")
    print(f"\n===== {o}-{d} {ida}/{vuelta}")
    try:
        t = fetch_flights_html(q)
    except Exception as e:  # noqa: BLE001
        print("ERROR", type(e).__name__, e)
        continue
    tit = re.search(r"<title[^>]*>(.*?)</title>", t, re.S)
    print("tamaño", len(t), "| título:", tit.group(1).strip()[:120] if tit else None)
    print("bloques ds:", re.findall(r"class=\"ds:(\d+)\"", t), "| AF_initDataCallback:", t.count("AF_initDataCallback"))
    for pat in ["consent", "unusual traffic", "tráfico inusual", "sorry", "captcha", "Antes de ir a Google",
                "Before you continue", "enablejs", "noscript", "key: 'ds:", "data:", "errorHasStatus"]:
        print(f"  '{pat}': {t.count(pat)}")
    print("  inicio:", re.sub(r"\s+", " ", t[:400]))
    m = re.search(r"AF_initDataCallback\(\{key: '([^']+)'", t)
    print("  primer AF key:", m.group(1) if m else None)
    if i == 0:
        open("/tmp/pagina.html", "w").write(t)
        claves = re.findall(r"AF_initDataCallback\(\{key: '([^']+)'[^)]{0,200}", t)
        print("  todas las AF keys:", claves[:20])

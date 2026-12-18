"""Sonda temporal: 30 consultas seguidas a Google Flights; de las que fallan, qué devuelve Google."""

import re
import time

from fast_flights import FlightQuery, Passengers, create_query
from primp import Client

URL = "https://www.google.com/travel/flights"
cli = Client(impersonate="chrome_145", impersonate_os="macos", referer=True, cookie_store=True)
destinos = ["LIS", "OPO", "MRS", "BGY", "PMO", "EDI", "GMZ", "FCO", "BER", "VIE"]
ok = mal = 0
for i in range(30):
    d = destinos[i % len(destinos)]
    ida, vuelta = ("2027-03-20", "2027-03-29") if i % 2 else ("2027-08-28", "2027-09-04")
    q = create_query(flights=[FlightQuery(date=ida, from_airport="MAD", to_airport=d, max_stops=0),
                              FlightQuery(date=vuelta, from_airport=d, to_airport="MAD", max_stops=0)],
                     trip="round-trip", passengers=Passengers(adults=1), language="es", currency="EUR")
    try:
        r = cli.get(URL, params=q.params(), timeout=40)
    except Exception as e:  # noqa: BLE001
        print(i, d, "EXCEPCIÓN", type(e).__name__, e)
        mal += 1
        continue
    t = r.text
    bien = "ds:1" in t
    ok += bien
    mal += not bien
    tit = re.search(r"<title[^>]*>(.*?)</title>", t, re.S)
    print(i, d, ida, "estado", r.status_code, "| tamaño", len(t), "| ds:1", bien, "| url final", str(r.url)[:90],
          "| título:", (tit.group(1).strip()[:80] if tit else None))
    if not bien:
        print("   CABECERAS:", {k: v for k, v in dict(r.headers).items() if k.lower() in
                                ("content-type", "location", "retry-after", "server", "x-frame-options")})
        print("   CONTENIDO:", re.sub(r"\s+", " ", t[:1500]))
    time.sleep(2)
print(f"\nRESUMEN: {ok} bien, {mal} mal")

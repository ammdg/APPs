"""Sonda temporal: ¿vuelve Google a incluir los vuelos si se añade tfu=EgQIABABIgA? (solo diagnóstico)"""

import json
import re
import sys
import time

from fast_flights import FlightQuery, Passengers, create_query
from fast_flights.parser import parse
from primp import Client

sys.path.insert(0, "../vuelos-baratos")
from vuelos_baratos import juntar_mejores_opciones  # noqa: E402

URL = "https://www.google.com/travel/flights"
casos = [("LIS", "2027-03-20", "2027-03-29"), ("OPO", "2027-08-28", "2027-09-04"), ("GMZ", "2027-03-05", "2027-03-07"),
         ("BER", "2027-03-19", "2027-03-28"), ("FCO", "2027-08-29", "2027-09-05")]
for con_tfu in (False, True):
    for d, ida, vuelta in casos:
        q = create_query(flights=[FlightQuery(date=ida, from_airport="MAD", to_airport=d, max_stops=1),
                                  FlightQuery(date=vuelta, from_airport=d, to_airport="MAD", max_stops=1)],
                         trip="round-trip", passengers=Passengers(adults=1), language="es", currency="EUR")
        params = dict(q.params())
        if con_tfu:
            params["tfu"] = "EgQIABABIgA"
        cli = Client(impersonate="chrome_145", impersonate_os="macos", referer=True, cookie_store=True)
        for intento in range(1, 5):
            t = cli.get(URL, params=params, timeout=40).text
            if "ds:1" in t:
                break
            time.sleep(3)
        m = re.search(r"key: 'ds:1'.*?data:(.*?), sideChannel", t, re.S)
        largo = None
        if m:
            try:
                largo = len(json.loads(m.group(1)))
            except Exception:  # noqa: BLE001
                largo = "no JSON"
        try:
            r = parse(juntar_mejores_opciones(t))
            res = f"{len(r)} itinerarios, mínimo {min((x.price for x in r), default=None)}"
        except Exception as e:  # noqa: BLE001
            res = f"EXCEPCIÓN {type(e).__name__}"
        print(f"tfu={con_tfu} MAD-{d} {ida}: intentos {intento} | tamaño {len(t)} | ds:1 {'ds:1' in t} | "
              f"payload {largo} | veces {d}: {t.count(d)} | {res}")
        time.sleep(2)

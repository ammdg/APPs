"""Sonda temporal: ¿funcionan fli o un navegador real (Playwright) con Google Flights? (solo diagnóstico)"""

import re
import time

from fast_flights import FlightQuery, Passengers, create_query

CASOS = [("LIS", "2027-03-20", "2027-03-29"), ("GMZ", "2027-03-05", "2027-03-07"), ("BER", "2027-03-19", "2027-03-28")]

print("\n######## fli")
try:
    from fli.models import Airport, FlightSearchFilters, FlightSegment, PassengerInfo, TripType
    from fli.search import SearchFlights

    for d, ida, vuelta in CASOS:
        f = FlightSearchFilters(
            trip_type=TripType.ROUND_TRIP, passenger_info=PassengerInfo(adults=1),
            flight_segments=[
                FlightSegment(departure_airport=[[Airport.MAD, 0]], arrival_airport=[[getattr(Airport, d), 0]], travel_date=ida),
                FlightSegment(departure_airport=[[getattr(Airport, d), 0]], arrival_airport=[[Airport.MAD, 0]], travel_date=vuelta),
            ])
        t0 = time.time()
        try:
            r = SearchFlights().search(f, top_n=2, currency="EUR")
            print(f"fli MAD-{d}: {len(r or [])} resultados en {time.time()-t0:.1f}s;",
                  [(getattr(x[0] if isinstance(x, tuple) else x, 'price', None)) for x in (r or [])[:4]])
        except Exception as e:  # noqa: BLE001
            print(f"fli MAD-{d}: EXCEPCIÓN {type(e).__name__}: {str(e)[:300]}")
except Exception as e:  # noqa: BLE001
    print("fli no se pudo usar:", type(e).__name__, e)

print("\n######## Navegador (Playwright + Chromium)")
from playwright.sync_api import sync_playwright  # noqa: E402

with sync_playwright() as p:
    nav = p.chromium.launch()
    ctx = nav.new_context(locale="es-ES", timezone_id="Europe/Madrid")
    for d, ida, vuelta in CASOS:
        q = create_query(flights=[FlightQuery(date=ida, from_airport="MAD", to_airport=d, max_stops=1),
                                  FlightQuery(date=vuelta, from_airport=d, to_airport="MAD", max_stops=1)],
                         trip="round-trip", passengers=Passengers(adults=1), language="es", currency="EUR")
        url = "https://www.google.com/travel/flights?" + "&".join(f"{k}={v}" for k, v in q.params().items())
        pg = ctx.new_page()
        rpc = []
        pg.on("response", lambda r: rpc.append((r.url.split("?")[0][-60:], r.status)) if "GetShoppingResults" in r.url else None)
        t0 = time.time()
        try:
            pg.goto(url, wait_until="domcontentloaded", timeout=45000)
            if "consent." in pg.url:
                print("  página de consentimiento:", pg.url[:100])
            pg.wait_for_timeout(9000)
            texto = pg.inner_text("body")
            precios = re.findall(r"\d[\d.]*\s?€", texto)
            print(f"nav MAD-{d}: {time.time()-t0:.1f}s | url {pg.url[:80]} | RPC GetShoppingResults: {rpc[:3]} | "
                  f"precios en pantalla: {len(precios)} {precios[:12]}")
            filas = [l for l in texto.splitlines() if re.search(r"\d{1,2}:\d{2}", l)][:6]
            print("   líneas con horas:", filas)
        except Exception as e:  # noqa: BLE001
            print(f"nav MAD-{d}: EXCEPCIÓN {type(e).__name__}: {str(e)[:200]}")
        pg.close()
    nav.close()

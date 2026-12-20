"""Sonda temporal: ¿funciona faster-flights 3.8.0 con Google Flights? (solo diagnóstico, sin Telegram)"""

import time

import fast_flights
from fast_flights import FlightQuery, Passengers, ShoppingOptions, create_query, get_flights

print("versión del paquete:", getattr(fast_flights, "__version__", "?"))
CASOS = [("LIS", "2027-03-20", "2027-03-29"), ("GMZ", "2027-03-05", "2027-03-07"), ("BER", "2027-03-19", "2027-03-28"),
         ("OPO", "2027-08-28", "2027-09-04")]
for modo in ("página", "rpc"):
    for d, ida, vuelta in CASOS:
        q = create_query(flights=[FlightQuery(date=ida, from_airport="MAD", to_airport=d, max_stops=1),
                                  FlightQuery(date=vuelta, from_airport=d, to_airport="MAD", max_stops=1)],
                         trip="round-trip", passengers=Passengers(adults=1), language="es", currency="EUR")
        t0 = time.time()
        try:
            r = get_flights(q, shopping=ShoppingOptions() if modo == "rpc" else None)
            precios = sorted(x.price for x in r if getattr(x, "price", None))
            ej = r[0] if len(r) else None
            desc = ""
            if ej is not None:
                tr = ej.flights
                desc = f" | ej: {ej.price} € {ej.airlines} {tr[0].from_airport.code}>{tr[-1].to_airport.code} sale {tr[0].departure.time}"
            print(f"{modo} MAD-{d}: {len(r)} itinerarios en {time.time()-t0:.1f}s | más baratos {precios[:5]}"
                  f" | diag {getattr(r, 'diagnostics', None)}{desc}")
        except Exception as e:  # noqa: BLE001
            print(f"{modo} MAD-{d}: EXCEPCIÓN {type(e).__name__}: {str(e)[:300]}")
        time.sleep(2)

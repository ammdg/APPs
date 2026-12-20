"""Sonda temporal: condiciones públicas de servicios de vuelos en tiempo real. Solo lectura de páginas."""

import re

import requests

PAGINAS = {
    "SerpApi precios": "https://serpapi.com/pricing",
    "SerpApi Google Flights": "https://serpapi.com/google-flights-api",
    "SearchApi precios": "https://www.searchapi.io/pricing",
    "SearchApi Google Flights": "https://www.searchapi.io/docs/google-flights",
    "Duffel precios": "https://duffel.com/pricing",
    "Kiwi Tequila": "https://tequila.kiwi.com/",
    "Kiwi partners": "https://partners.kiwi.com/",
    "Travelpayouts Flight Search API": "https://support.travelpayouts.com/hc/en-us/articles/203956173-Flights-search-API-Real-time-and-multi-city-search",
    "Scrapingdog Google Flights": "https://www.scrapingdog.com/google-flights-api/",
    "Apify Google Flights": "https://apify.com/store?search=google%20flights",
}
CLAVES = ["free", "gratis", "searches", "month", "/mo", "$", "€", "round", "return", "real-time", "real time",
          "individual", "company", "approval", "apply", "no longer", "closed", "invite", "pay as", "per search",
          "per request", "credits", "trial"]
for nombre, url in PAGINAS.items():
    print(f"\n===== {nombre}\n{url}")
    try:
        r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0 (Macintosh) Chrome/145 Safari/537.36",
                                                   "Accept-Language": "en"})
    except Exception as e:  # noqa: BLE001
        print("ERROR", type(e).__name__, e)
        continue
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", r.text, flags=re.S | re.I)
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))
    print("estado", r.status_code, "| url final", r.url, "| texto", len(t))
    print("  inicio:", t[:600])
    vistos = 0
    for k in CLAVES:
        for m in list(re.finditer(re.escape(k), t, re.I))[:1]:
            print(f"  [{k}] …{t[max(0, m.start()-150): m.start()+200]}…")
            vistos += 1
        if vistos >= 12:
            break

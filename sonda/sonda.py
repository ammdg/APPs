"""Sonda temporal: ¿está viva la API Amadeus Travel Builder y qué dicen sus condiciones? (solo lectura, sin clave)"""
import html, re, urllib.request, urllib.error

def get(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (sonda)", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.geturl(), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, url, e.read().decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        return None, url, f"{type(e).__name__}: {e}"

def texto(h):
    h = re.sub(r"(?is)<(script|style).*?</\1>", " ", h)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h)))

print("=== API sin clave")
for u in ["https://api.amadeus.com/api/v3/search/?origins=MAD,LIS&destinations=LIS,MAD&dates=2027-03-20,2027-03-29&locale=es-ES&flow=NETWORK&adults=1&currency=EUR"]:
    st, fin, c = get(u)
    print(st, c[:400])
    st, fin, c = get(u, {"X-API-Key": "clave-falsa"})
    print("con clave falsa:", st, c[:400])

CLAVES = re.compile(r"(?i)(free|charge|fee|limit|quota|per (day|month)|commercial|personal|non-commercial|scrap|store|cache|display|attribution|approv|eligib|terminat)")
for url in ["https://amadeus.com/en/policies/travel-builder/terms",
            "https://eu1.ironcladapp.com/public-launch/6aaa463f6f95614fe0f6db9d"]:
    st, fin, cuerpo = get(url)
    t = texto(cuerpo)
    print(f"=== {url} -> {st} {fin} ({len(t)} chars)")
    vistos, ult = 0, -1000
    for m in CLAVES.finditer(t):
        if m.start() - ult < 350: continue
        ult = m.start()
        print("   …", t[max(0, m.start()-220): m.end()+260])
        vistos += 1
        if vistos >= 22: break

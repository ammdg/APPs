"""Sonda temporal: documentación y respuesta sin token de la API de Travelpayouts (solo lectura)."""
import html, re, urllib.request, urllib.error

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (sonda)"})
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

CLAVES = re.compile(r"(?i)(token|prices_for_dates|cache|48 hours|7 days|rate limit|requests per|return_at|departure_at|one_way|real[- ]time|marker)")
for url in ["https://travelpayouts.github.io/slate/",
            "https://support.travelpayouts.com/hc/en-us/articles/203956163-Aviasales-Data-API",
            "https://www.travelpayouts.com/developers/api"]:
    st, fin, cuerpo = get(url)
    t = texto(cuerpo)
    print(f"=== {url} -> {st} {fin} ({len(t)} chars)")
    if "Just a moment" in t or "challenge" in t.lower()[:3000]:
        print("   (parece reto de Cloudflare)")
    vistos = 0
    for m in CLAVES.finditer(t):
        frag = t[max(0, m.start()-160): m.end()+200]
        print("   …", frag)
        vistos += 1
        if vistos >= 25: break

print("=== API sin token")
st, fin, cuerpo = get("https://api.travelpayouts.com/aviasales/v3/prices_for_dates?origin=MAD&destination=LIS"
                      "&departure_at=2027-03-20&return_at=2027-03-29&currency=eur&one_way=false&limit=5")
print(st, cuerpo[:500])

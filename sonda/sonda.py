"""Sonda temporal: precios y condiciones de Duffel (solo lectura)."""
import html, re, urllib.request, urllib.error

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (sonda)", "Duffel-Version": "v2"})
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

CLAVES = re.compile(r"(?i)(excess search|search[- ]to[- ]book|ratio|per search|free|\$0\.|live mode|test mode|Duffel Airways|card|verif|KYB|business|individual|personal)")
for url in ["https://duffel.com/pricing",
            "https://duffel.com/docs/guides/getting-started-with-flights",
            "https://help.duffel.com/hc/en-gb/articles/360021056640",
            "https://duffel.com/docs/guides/going-live",
            "https://duffel.com/legal/terms"]:
    st, fin, cuerpo = get(url)
    t = texto(cuerpo)
    print(f"=== {url} -> {st} {fin} ({len(t)} chars)")
    vistos, ult = 0, -1000
    for m in CLAVES.finditer(t):
        if m.start() - ult < 300: continue
        ult = m.start()
        print("   …", t[max(0, m.start()-200): m.end()+250])
        vistos += 1
        if vistos >= 18: break

print("=== API sin token")
st, fin, cuerpo = get("https://api.duffel.com/air/airlines?limit=1")
print(st, cuerpo[:300])

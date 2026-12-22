"""Sonda temporal: lista de herramientas (tools/list) de conectores de vuelos y sus páginas de condiciones. No hace búsquedas."""
import html, json, re, urllib.request, urllib.error

def req(url, body=None, extra=None):
    h = {"User-Agent": "Mozilla/5.0 (sonda)"}
    if body is not None:
        h.update({"Content-Type": "application/json", "Accept": "application/json, text/event-stream"})
    h.update(extra or {})
    r = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None, headers=h,
                               method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(r, timeout=30) as x:
            return x.status, dict(x.headers), x.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        return None, {}, f"{type(e).__name__}: {e}"

def js(c):
    if "data:" in c:
        c = "\n".join(l[5:] for l in c.splitlines() if l.startswith("data:"))
    return json.loads(c)

SERV = {"kiwi": "https://mcp.kiwi.com", "lastminute": "https://mcp.lastminute.com/mcp",
        "edreams": "https://www.edreams.com/ai-travel-assistant/claude/v1/mcp", "expedia": "https://www.expedia.com/mcp"}
for nombre, url in SERV.items():
    print(f"\n######## {nombre} {url}")
    st, hd, c = req(url, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "sonda", "version": "0"}}})
    print("initialize:", st, c[:900].replace("\n", " "))
    if st != 200:
        continue
    sid = {k.lower(): v for k, v in hd.items()}.get("mcp-session-id")
    ex = {"Mcp-Session-Id": sid} if sid else {}
    req(url, {"jsonrpc": "2.0", "method": "notifications/initialized"}, ex)
    st, hd, c = req(url, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, ex)
    try:
        for t in js(c)["result"]["tools"]:
            if t["name"] in ("feedback-to-devs",):
                continue
            print("TOOL", t["name"])
            print("DESC", t.get("description", "")[:6000].replace("\n", " "))
            print("SCHEMA", json.dumps(t.get("inputSchema"), ensure_ascii=False)[:6000])
    except Exception as e:  # noqa: BLE001
        print("tools/list", st, "no legible:", e, c[:800])

def texto(h):
    h = re.sub(r"(?is)<(script|style).*?</\1>", " ", h)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h)))
CLAVES = re.compile(r"(?i)(rate limit|limit|automat|commercial|personal use|terms|free|quota|scrap|airlines|low[- ]cost|coverage)")
for url in ["https://www.kiwi.com/ag/pages/mcp/", "https://technology.lastminute.com/mcp",
            "https://www.expedia.com/playground/mcp/doc/"]:
    st, _, cuerpo = req(url)
    t = texto(cuerpo)
    print(f"\n=== {url} -> {st} ({len(t)} chars)")
    ult, n = -1000, 0
    for m in CLAVES.finditer(t):
        if m.start() - ult < 350: continue
        ult = m.start(); n += 1
        print("   …", t[max(0, m.start()-200): m.end()+250])
        if n >= 14: break

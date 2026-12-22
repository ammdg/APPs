"""Sonda temporal: lista de herramientas (tools/list) del conector público de Kiwi.com. No hace búsquedas."""
import json, urllib.request, urllib.error

URL = "https://mcp.kiwi.com"
H = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream", "User-Agent": "sonda"}

def post(body, extra=None):
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={**H, **(extra or {})}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, dict(r.headers), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode("utf-8", "replace")

st, hd, c = post({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                  "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "sonda", "version": "0"}}})
print("initialize:", st, c[:600])
sid = hd.get("mcp-session-id") or hd.get("Mcp-Session-Id")
extra = {"Mcp-Session-Id": sid} if sid else {}
post({"jsonrpc": "2.0", "method": "notifications/initialized"}, extra)
st, hd, c = post({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, extra)
print("tools/list:", st)
txt = c
if "data:" in c:
    txt = "\n".join(l[5:] for l in c.splitlines() if l.startswith("data:"))
try:
    d = json.loads(txt)
    for t in d["result"]["tools"]:
        print("TOOL", t["name"], "::", t.get("description", "")[:1500])
        print("SCHEMA", json.dumps(t.get("inputSchema"), ensure_ascii=False)[:3000])
except Exception as e:  # noqa: BLE001
    print("no se pudo leer:", e, txt[:1500])

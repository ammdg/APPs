#!/usr/bin/env python3
"""Descarga calendario, resultados y clasificación de Juegos Deportivos ECM y los guarda en
partidos/datos.json del repositorio (vía la API de GitHub).

Se ejecuta en un servidor en España (la web oficial rechaza conexiones desde fuera de España).
Hace lo mismo que el marcador `marcador.js`, con las mismas llamadas que usa la propia web:
  /Calendarios/ObtenerDatosJornadaGrupo                      -> jornadas del grupo
  /api/JornadaEnfrentamientosPorGrupo (ObtenerEnfrentamientosGrupoListado) -> partidos
  /api/JornadaResultadosPorGrupo (ObtenerResultadosGrupoListado)           -> resultados
  /Clasificaciones/ObtenerClasificacionJornadaGrupo          -> clasificación

Solo usa la biblioteca estándar de Python (3.9 o superior).

Uso:
  actualizar.py --config config.json --token-file /etc/partidos/token   # sube a GitHub si hay cambios
  actualizar.py --config config.json --salida datos.json                # solo escribe el archivo
"""
import argparse
import base64
import datetime as dt
import json
import re
import sys
import time
import urllib.parse
import urllib.request

try:
    from zoneinfo import ZoneInfo
    MADRID = ZoneInfo("Europe/Madrid")
except Exception:  # sin zoneinfo/tzdata: las fechas con zona se dejan en UTC
    MADRID = None

UA = "Mozilla/5.0 (compatible; partidos-ecm/1.0; consulta del calendario de un equipo)"
DESPROGRAMADO = 12


def log(*a):
    print(dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), *a, flush=True)


class Web:
    def __init__(self, base):
        self.base = base.rstrip("/")
        self.n = 0

    def leer(self, ruta, params):
        url = self.base + ruta + ("&" if "?" in ruta else "?") + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={
            "User-Agent": UA, "Accept": "application/json", "X-Requested-With": "XMLHttpRequest"})
        ultimo = None
        for intento in range(3):
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    texto = r.read().decode("utf-8")
                self.n += 1
                time.sleep(0.5)  # sin prisas: no cargar la web
                j = json.loads(texto)
                if isinstance(j, str):  # algunas llamadas devuelven el JSON dentro de una cadena
                    j = json.loads(j)
                return j
            except Exception as e:  # noqa: BLE001
                ultimo = e
                time.sleep(5 * (intento + 1))
        raise RuntimeError(f"{ruta.split('?')[0]}: {ultimo}")


def lista(r):
    if isinstance(r, list):
        return r
    if isinstance(r, dict):
        return r.get("data") or r.get("items") or []
    return []


def fecha(v):
    """Devuelve «AAAA-MM-DDTHH:MM» en hora de Madrid, como el marcador."""
    if v in (None, ""):
        return None
    s = str(v)
    m = re.search(r"Date\((-?\d+)", s)
    try:
        if m:
            d = dt.datetime.fromtimestamp(int(m.group(1)) / 1000, tz=dt.timezone.utc)
        else:
            d = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    if d.tzinfo is not None and MADRID is not None:
        d = d.astimezone(MADRID)
    return d.strftime("%Y-%m-%dT%H:%M")


def escudo(base, u):
    return urllib.parse.urljoin(base + "/", u) if u else ""


def descargar(cfg):
    web = Web(cfg.get("base", "https://juegosdeportivos.ecmadrid.org"))
    ids = cfg["ids"]
    base = {k: ids[k] for k in ("IdDeporte", "IdCompeticion", "IdCategoria", "IdGrupo")}
    info = web.leer("/Calendarios/ObtenerDatosJornadaGrupo", dict(base, IdJornada=0, IdEquipo=0))
    jornadas = (info or {}).get("jornadas") or []
    if not jornadas:
        raise RuntimeError("la web no devolvió jornadas (¿han cambiado los Id del grupo?)")
    ahora = dt.datetime.now(MADRID) if MADRID else dt.datetime.now()
    partidos, n_res, fallos_res = [], 0, 0
    for jo in jornadas:
        num = jo.get("NumeroJornada")
        r = web.leer("/api/JornadaEnfrentamientosPorGrupo?action=ObtenerEnfrentamientosGrupoListado",
                     dict(base, IdJornada=jo["Id"], IdEquipo=0))
        for it in lista(r):
            c = it.get("CampoJuego") or {}
            sin_campo = str(it.get("Campo") or "").strip().lower() == "sin campo asignado"
            mod = bool(it.get("CambioAdministrador")) or any(
                (s or {}).get("IdEstadoSolicitud") == 6 for s in (it.get("SolicitudesModificaciones") or []))
            partidos.append({
                "id": it.get("Id"), "j": num, "f": fecha(it.get("FechaHora")),
                "l": it.get("EquipoLocal") or "", "v": it.get("EquipoVisitante") or "",
                "il": it.get("IdEquipoLocal") or 0, "iv": it.get("IdEquipoVisitante") or 0,
                "el": escudo(web.base, it.get("URLEscudoEquipoLocal")),
                "ev": escudo(web.base, it.get("URLEscudoEquipoVisitante")),
                "campo": "" if sin_campo else (c.get("Nombre") or it.get("Campo") or ""),
                "dir": ", ".join(x for x in [c.get("Direccion"), " - ".join(x for x in [c.get("CP"), c.get("Municipio")] if x)] if x),
                "lat": it.get("Latitud") or None, "lon": it.get("Longitud") or None,
                "est": it.get("IdEstadoPartido") or 0, "mod": mod,
            })
        # Resultados: solo jornadas que ya han empezado (o sin fecha).
        fj = fecha(jo.get("Fecha"))
        empezada = not fj or fj[:10] <= (ahora + dt.timedelta(days=1)).strftime("%Y-%m-%d")
        if empezada:
            try:
                rr = web.leer("/api/JornadaResultadosPorGrupo?action=ObtenerResultadosGrupoListado",
                              {"IdGrupo": ids["IdGrupo"], "IdJornada": jo["Id"], "IdEquipo": 0})
                for x in lista(rr):
                    if x.get("ResultadoEquipoLocal") is None and x.get("ResultadoEquipoVisitante") is None:
                        continue
                    for p in partidos:
                        if p["j"] == num and (p["id"] == x.get("Id") or (p["il"] == x.get("IdEquipoLocal") and p["iv"] == x.get("IdEquipoVisitante"))):
                            p["rl"], p["rv"], p["gan"] = x.get("ResultadoEquipoLocal"), x.get("ResultadoEquipoVisitante"), x.get("IdEquipoGanador") or 0
                            n_res += 1
                            break
            except Exception as e:  # noqa: BLE001
                fallos_res += 1
                log("aviso: resultados de la jornada", num, "->", e)
    clasificacion = None
    try:
        cl = web.leer("/Clasificaciones/ObtenerClasificacionJornadaGrupo",
                      {"IdGrupo": ids["IdGrupo"], "IdJornada": 0, "IdDeporte": ids["IdDeporte"], "IdEquipo": 0})
        filas = (cl or {}).get("clasificacionJornada") or []
        if filas:
            clasificacion = {
                "jornada": (cl.get("jornada") or {}).get("NumeroJornada"),
                "filas": [{"pos": x.get("Posicion"), "eq": x.get("Equipo") or "", "esc": escudo(web.base, x.get("URLEscudo")),
                           "pts": x.get("Puntos"), "pj": x.get("Disputados"), "g": x.get("Ganados"), "e": x.get("Empatados"),
                           "p": x.get("Perdidos"), "gf": x.get("Favor"), "gc": x.get("Contra"), "dif": x.get("Diferencia")}
                          for x in filas],
            }
    except Exception as e:  # noqa: BLE001
        log("aviso: clasificación ->", e)
    datos = {
        "v": 1, "at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"), "origen": "servidor",
        "sel": cfg.get("sel", {}), "ids": base,
        "jornadas": [{"id": x.get("Id"), "n": x.get("NumeroJornada"), "f": fecha(x.get("Fecha"))} for x in jornadas],
        "partidos": partidos,
        "resultados": {"leidos": n_res, "fallos": fallos_res},
        "clasificacion": clasificacion,
    }
    log(f"leídos {len(partidos)} partidos, {n_res} resultados, clasificación: {'sí' if clasificacion else 'no'} ({web.n} peticiones)")
    return datos


def sin_fecha(d):
    """Contenido sin la hora de descarga: para no hacer un commit si solo cambia eso."""
    d = dict(d)
    d.pop("at", None)
    return json.dumps(d, sort_keys=True, ensure_ascii=False)


def github(metodo, url, token, cuerpo=None):
    req = urllib.request.Request(url, method=metodo, data=json.dumps(cuerpo).encode() if cuerpo is not None else None, headers={
        "Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "partidos-ecm"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404 and metodo == "GET":
            return None
        raise RuntimeError(f"GitHub {metodo} {e.code}: {e.read().decode('utf-8', 'replace')[:300]}")


def subir(datos, cfg, token):
    repo, ruta, rama = cfg["github"]["repo"], cfg["github"]["ruta"], cfg["github"].get("rama", "main")
    url = f"https://api.github.com/repos/{repo}/contents/{urllib.parse.quote(ruta)}"
    actual = github("GET", url + "?ref=" + urllib.parse.quote(rama), token)
    if actual:
        try:
            previo = json.loads(base64.b64decode(actual["content"]).decode("utf-8"))
            antiguedad = dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(previo["at"].replace("Z", "+00:00"))
            # Sin cambios: no se sube nada, salvo una vez al día para que la app sepa que los datos están al día.
            if sin_fecha(previo) == sin_fecha(datos) and antiguedad < dt.timedelta(hours=20):
                log("sin cambios: no se sube nada")
                return False
        except Exception:  # noqa: BLE001
            pass
    texto = json.dumps(datos, ensure_ascii=False, separators=(",", ":")) + "\n"
    hora = dt.datetime.now(MADRID) if MADRID else dt.datetime.now()
    cuerpo = {"message": "Partidos: datos del " + hora.strftime("%d/%m/%Y %H:%M"),
              "content": base64.b64encode(texto.encode("utf-8")).decode(), "branch": rama}
    if actual:
        cuerpo["sha"] = actual["sha"]
    github("PUT", url, token, cuerpo)
    log("subido", ruta, "a", repo, rama)
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--token-file")
    ap.add_argument("--salida", help="escribir aquí el JSON en vez de subirlo a GitHub")
    ap.add_argument("--base", help="otra dirección de la web (pruebas)")
    a = ap.parse_args()
    with open(a.config, encoding="utf-8") as f:
        cfg = json.load(f)
    if a.base:
        cfg["base"] = a.base
    datos = descargar(cfg)
    if not datos["partidos"]:
        raise RuntimeError("no se ha leído ningún partido: no se sube nada")
    if a.salida:
        with open(a.salida, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=1)
        log("escrito", a.salida)
        return
    if not a.token_file:
        raise SystemExit("falta --token-file o --salida")
    with open(a.token_file, encoding="utf-8") as f:
        token = f.read().strip()
    subir(datos, cfg, token)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        log("ERROR:", e)
        sys.exit(1)

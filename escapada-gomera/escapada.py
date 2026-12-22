"""Escapada al Parador de La Gomera: los fines de semana con el vuelo + hotel más baratos, a Telegram.

Para cada viernes entre `desde` y `hasta` se busca el billete de ida y vuelta más barato Madrid → La Gomera
(GMZ) saliendo el viernes por la mañana y volviendo el domingo por la tarde (horas en config.json), y se
mandan cada día los fines de semana más baratos.

Desde diciembre de 2026 las búsquedas las hace una tarea programada de Claude con los conectores de
Kiwi.com (vuelos) y lastminute.com (precio del Parador) y se pasan aquí en un JSON (`--datos`); este
programa vuelve a comprobar los filtros (horas, escalas, 7 h por trayecto), ordena y manda el mensaje.
La búsqueda antigua en Google Flights (sin `--datos`) dejó de funcionar cuando Google cambió su página.

Uso:
    python escapada.py --datos datos.json   # filtra los datos de Kiwi/lastminute y manda el mensaje
    python escapada.py                      # búsqueda antigua en Google Flights
    python escapada.py --probar-aviso       # envía una notificación de prueba
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
import urllib.parse
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "vuelos-baratos"))
import vuelos_baratos as vb  # noqa: E402  (lectura de Google Flights y aviso por Telegram, ya probados)

MAX_ERRORES_SEGUIDOS = 6


@dataclass
class Config:
    origen: str
    destino: str
    desde: date
    hasta: date
    noches: int = 2
    personas: int = 2
    ida_hora_desde: int = 6
    ida_hora_hasta: int = 12
    vuelta_hora_desde: int = 16
    vuelta_hora_hasta: int = 22
    max_escalas: int = 1
    duracion_max_minutos: int = 420  # duración máxima de cada trayecto, escala incluida (7 h)
    mostrar: int = 8
    pausa_segundos: float = 2
    hotel: str = "Parador de La Gomera"

    @classmethod
    def desde_archivo(cls, path: Path) -> "Config":
        d = json.loads(path.read_text(encoding="utf-8"))
        d["desde"], d["hasta"] = date.fromisoformat(d["desde"]), date.fromisoformat(d["hasta"])
        return cls(**d)

    def viernes(self, hoy: date) -> list[date]:
        """Los viernes del periodo cuyo domingo de vuelta aún cabe en él, sin los que ya han pasado."""
        primero = self.desde + timedelta(days=(4 - self.desde.weekday()) % 7)
        dias = []
        v = primero
        while v + timedelta(days=self.noches) <= self.hasta:
            if v > hoy:
                dias.append(v)
            v += timedelta(days=7)
        return dias


@dataclass(frozen=True)
class FinDeSemana:
    ida: date
    vuelta: date
    precio: float  # billete de ida y vuelta de 1 adulto (se multiplica por las personas)
    salida: str  # hora de salida de la ida
    llegada: str  # hora de llegada de la ida
    aerolinea: str
    ruta: str  # p. ej. "MAD → LPA → GMZ"
    duracion_min: int = 0  # duración de la ida, escala incluida
    vuelta_salida: str = ""  # horario de la vuelta (solo con los datos de Kiwi)
    vuelta_llegada: str = ""
    vuelta_ruta: str = ""
    vuelta_duracion_min: int = 0
    enlace: str = ""  # enlace para reservar ese vuelo (Kiwi)
    hotel: float | None = None  # precio del hotel por las noches y personas (lastminute), si se conoce

    def total(self, personas: int) -> float:
        return self.precio * personas + (self.hotel or 0)


Buscador = Callable[[Config, date, date], "FinDeSemana | None"]


def duracion_minutos(tramos: list[Any]) -> int:
    """Duración total del trayecto: lo que duran los vuelos más las esperas en las escalas.

    No se restan horas de llegada y salida porque son locales y Canarias va una hora por detrás.
    """
    vuelos = sum(t.duration or 0 for t in tramos)
    esperas = sum(
        int((datetime(*b.departure.date, *b.departure.time) - datetime(*a.arrival.date, *a.arrival.time))
            .total_seconds() // 60)
        for a, b in zip(tramos, tramos[1:]))
    return vuelos + esperas


def buscar_fin_de_semana(cfg: Config, ida: date, vuelta: date) -> FinDeSemana | None:
    """El billete de ida y vuelta más barato de ese fin de semana con los horarios pedidos (1 adulto).

    Google solo devuelve los vuelos de ida (con el precio del billete completo); la vuelta se filtra por hora
    de salida y duración en la propia consulta. La duración de la ida se comprueba además aquí, con los
    tramos y las esperas (las horas son locales: Madrid y Canarias van con una hora de diferencia).
    """
    from fast_flights import FlightQuery, FlightsNotFound, Passengers, create_query
    from fast_flights.parser import parse

    consulta = create_query(
        flights=[
            FlightQuery(date=ida.isoformat(), from_airport=cfg.origen, to_airport=cfg.destino,
                        max_stops=cfg.max_escalas, earliest_departure_hour=cfg.ida_hora_desde,
                        latest_departure_hour=cfg.ida_hora_hasta, max_duration_minutes=cfg.duracion_max_minutos),
            FlightQuery(date=vuelta.isoformat(), from_airport=cfg.destino, to_airport=cfg.origen,
                        max_stops=cfg.max_escalas, earliest_departure_hour=cfg.vuelta_hora_desde,
                        latest_departure_hour=cfg.vuelta_hora_hasta, max_duration_minutes=cfg.duracion_max_minutos),
        ],
        trip="round-trip",
        passengers=Passengers(adults=1),
        language="es",
        currency="EUR",
        hide_separate_and_self_transfer=True,
    )
    html = vb.descargar_resultados(consulta)  # repite la consulta si Google devuelve la portada genérica
    try:
        itinerarios = parse(vb.juntar_mejores_opciones(html))
    except (FlightsNotFound, TypeError, IndexError):
        return None  # Google no tiene (o no incluye en la página) vuelos para ese fin de semana
    mejor = None
    for r in itinerarios:
        tramos = r.flights
        if not tramos or not r.price or date(*tramos[0].departure.date) != ida:
            continue
        hora = tramos[0].departure.time[0]
        if not cfg.ida_hora_desde <= hora <= cfg.ida_hora_hasta:
            continue
        duracion = duracion_minutos(tramos)
        if duracion > cfg.duracion_max_minutos:
            continue
        f = FinDeSemana(
            ida=ida, vuelta=vuelta, precio=float(r.price),
            salida="%02d:%02d" % tramos[0].departure.time, llegada="%02d:%02d" % tramos[-1].arrival.time,
            aerolinea=", ".join(r.airlines) or "?",
            ruta=" → ".join([tramos[0].from_airport.code] + [t.to_airport.code for t in tramos]),
            duracion_min=duracion,
        )
        if mejor is None or f.precio < mejor.precio:
            mejor = f
    return mejor


def buscar(cfg: Config, hoy: date, buscador: Buscador = buscar_fin_de_semana,
           pausa_reintento: float = 10) -> tuple[list[FinDeSemana], list[date], list[date], list[str]]:
    """Devuelve los fines de semana con vuelo (ordenados por precio), los que no tienen, los que no se
    pudieron consultar y avisos. Google a veces devuelve la página sin la lista de vuelos (o sin datos) para
    un fin de semana que sí tiene vuelos, así que los que fallan o salen sin vuelo se reintentan una vez al
    final, con más pausa."""
    encontrados: list[FinDeSemana] = []
    sin_vuelo: list[date] = []
    fallidos: list[date] = []
    avisos: list[str] = []
    errores_seguidos = 0

    def consultar(v: date) -> None:
        nonlocal errores_seguidos
        try:
            f = buscador(cfg, v, v + timedelta(days=cfg.noches))
            errores_seguidos = 0
        except Exception as e:  # noqa: BLE001 - un fin de semana que falla no debe parar el resto
            errores_seguidos += 1
            print(f"ERROR {v}: {e!r}", file=sys.stderr)
            fallidos.append(v)
            return
        print(f"{v}: {f.precio:.0f} € {f.ruta} {f.salida}" if f else f"{v}: sin vuelo")
        (encontrados if f else sin_vuelo).append(f or v)

    for v in cfg.viernes(hoy):
        if errores_seguidos >= MAX_ERRORES_SEGUIDOS:
            fallidos.append(v)
            continue
        consultar(v)
        time.sleep(cfg.pausa_segundos * random.uniform(0.7, 1.3))
    if errores_seguidos >= MAX_ERRORES_SEGUIDOS:
        avisos.append(f"Google Flights falló {errores_seguidos} veces seguidas; búsqueda interrumpida.")
    else:
        pendientes = sorted(fallidos + sin_vuelo)
        fallidos[:], sin_vuelo[:] = [], []
        for v in pendientes:  # segundo intento
            time.sleep(pausa_reintento * random.uniform(0.7, 1.3))
            consultar(v)
    return sorted(encontrados, key=lambda f: f.precio), sorted(sin_vuelo), sorted(fallidos), avisos


# --------------------------------------------------------------------------- datos de Kiwi / lastminute


def _tramo(t: dict) -> tuple[datetime, datetime, int, list[str], str]:
    """Un trayecto de los datos: salida y llegada (horas locales), duración real en minutos, ruta y aerolíneas."""
    sale, llega = datetime.fromisoformat(t["sale"]), datetime.fromisoformat(t["llega"])
    return sale, llega, int(t["segundos"]) // 60, [str(x) for x in t["ruta"]], ", ".join(t.get("cias") or []) or "?"


def opcion_valida(cfg: Config, viernes: date, o: dict) -> FinDeSemana | None:
    """Convierte una opción de Kiwi en FinDeSemana si cumple todos los filtros; si no, None.

    La duración es la que da Kiwi (`segundos`), que ya tiene en cuenta la hora de diferencia con Canarias.
    """
    try:
        ida_s, ida_l, ida_min, ida_ruta, cias = _tramo(o["ida"])
        vue_s, vue_l, vue_min, vue_ruta, cias_v = _tramo(o["vuelta"])
        precio = float(o["precio"])
    except (KeyError, TypeError, ValueError):
        return None
    domingo = viernes + timedelta(days=cfg.noches)
    if (ida_s.date() != viernes or vue_s.date() != domingo or precio <= 0
            or not cfg.ida_hora_desde <= ida_s.hour <= cfg.ida_hora_hasta
            or not cfg.vuelta_hora_desde <= vue_s.hour <= cfg.vuelta_hora_hasta
            or max(ida_min, vue_min) > cfg.duracion_max_minutos
            or len(ida_ruta) - 2 > cfg.max_escalas or len(vue_ruta) - 2 > cfg.max_escalas
            or ida_ruta[-1] != cfg.destino or vue_ruta[-1] != cfg.origen):
        return None
    if cias_v != cias:
        cias = ", ".join(dict.fromkeys((cias + ", " + cias_v).split(", ")))
    return FinDeSemana(
        ida=viernes, vuelta=domingo, precio=precio / cfg.personas,
        salida=f"{ida_s:%H:%M}", llegada=f"{ida_l:%H:%M}", aerolinea=cias, ruta=" → ".join(ida_ruta),
        duracion_min=ida_min, vuelta_salida=f"{vue_s:%H:%M}", vuelta_llegada=f"{vue_l:%H:%M}",
        vuelta_ruta=" → ".join(vue_ruta), vuelta_duracion_min=vue_min, enlace=str(o.get("url") or ""))


def leer_datos(cfg: Config, datos: dict, hoy: date) -> tuple[list[FinDeSemana], list[date], list[date], list[str]]:
    """Lo mismo que `buscar`, pero a partir del JSON de la tarea programada de Claude.

    Formato: {"fines": [{"viernes": "2027-03-05", "error": null, "hotel": 346.8,
               "opciones": [{"precio": 320, "url": "https://kiwi.com/u/…",
                             "ida": {"sale": "2027-03-05T11:35:00", "llega": "…", "segundos": 18900,
                                     "ruta": ["MAD", "LPA", "GMZ"], "cias": ["Binter Canarias"]},
                             "vuelta": {…}}]}],
              "avisos": ["…"]}
    `precio` es el total del billete para todas las personas; `hotel`, el precio del hotel por todas las
    noches (null si no se encontró). Un viernes del periodo que no viene en los datos cuenta como no consultado.
    """
    por_viernes: dict[date, dict] = {}
    for f in datos.get("fines") or []:
        try:
            por_viernes[date.fromisoformat(f["viernes"])] = f
        except (KeyError, TypeError, ValueError):
            continue
    encontrados, sin_vuelo, fallidos = [], [], []
    avisos = [str(a) for a in datos.get("avisos") or []]
    for v in cfg.viernes(hoy):
        f = por_viernes.get(v)
        if f is None or f.get("error"):
            fallidos.append(v)
            continue
        validas = [x for x in (opcion_valida(cfg, v, o) for o in f.get("opciones") or []) if x]
        if not validas:
            sin_vuelo.append(v)
            continue
        mejor = min(validas, key=lambda x: x.precio)
        hotel = f.get("hotel")
        encontrados.append(replace(mejor, hotel=float(hotel)) if isinstance(hotel, (int, float)) and hotel > 0
                           else mejor)
    # Primero los que tienen precio de hotel (se comparan por vuelo + hotel), luego el resto por vuelo.
    encontrados.sort(key=lambda x: (x.hotel is None, x.total(cfg.personas)))
    return encontrados, sorted(sin_vuelo), sorted(fallidos), avisos


# --------------------------------------------------------------------------- mensaje


def enlace_hotel(cfg: Config, entrada: date, salida: date) -> str:
    """Búsqueda del hotel en Booking con las fechas (para verlo a mano; no se consulta de forma automática)."""
    q = {"ss": cfg.hotel, "checkin": entrada.isoformat(), "checkout": salida.isoformat(),
         "group_adults": cfg.personas, "no_rooms": 1, "group_children": 0, "selected_currency": "EUR"}
    return "https://www.booking.com/searchresults.es.html?" + urllib.parse.urlencode(q)


def _dia(d: date) -> str:
    return f"{vb.DIAS[d.weekday()]} {d.day} {vb.MESES[d.month - 1]}"


def _euros(x: float) -> str:
    return f"{x:,.0f} €".replace(",", ".")


def _hm(minutos: int) -> str:
    return f"{minutos // 60}h{minutos % 60:02d}"


def formatear_mensaje(cfg: Config, encontrados: list[FinDeSemana], sin_vuelo: list[date], fallidos: list[date],
                      avisos: list[str], ahora: datetime, fuente: str = "google") -> str:
    h = vb._html
    kiwi = fuente == "kiwi"
    total = len(encontrados) + len(sin_vuelo) + len(fallidos)
    lineas = [
        f"🏝️ <b>Escapada al {h(cfg.hotel)}</b> · {cfg.personas} pers. · {cfg.noches} noches",
        f"Ida viernes {cfg.ida_hora_desde}-{cfg.ida_hora_hasta} h · vuelta domingo "
        f"{cfg.vuelta_hora_desde}-{cfg.vuelta_hora_hasta} h · máx. {cfg.duracion_max_minutos // 60} h por trayecto · "
        f"{_dia(cfg.desde)} - {_dia(cfg.hasta)} {cfg.hasta:%Y}",
        f"🕐 {ahora:%d/%m %H:%M} · vuelo encontrado para {len(encontrados)} de {total} fines de semana",
        "",
        (f"✈️🏨 Los {min(cfg.mostrar, len(encontrados))} fines de semana más baratos:" if kiwi else
         f"✈️ Los {min(cfg.mostrar, len(encontrados))} fines de semana con el vuelo más barato:") if encontrados
        else "Ningún fin de semana con vuelo hoy.",
    ]
    bloques = []
    for i, f in enumerate(encontrados[: cfg.mostrar], 1):
        total_vuelo = f.precio * cfg.personas
        if f.hotel is not None:
            texto = (f"{i}. {_dia(f.ida)} → {_dia(f.vuelta)}: {_euros(f.total(cfg.personas))} "
                     f"(vuelo {_euros(total_vuelo)} + Parador {_euros(f.hotel)})")
        else:
            texto = f"{i}. {_dia(f.ida)} → {_dia(f.vuelta)}: {_euros(total_vuelo)} vuelo ({_euros(f.precio)}/pers)"
            if kiwi:
                texto += " · Parador sin precio"
        bloque = [f"<b>{h(texto)}</b>" if i <= 3 else h(texto),
                  h(f"   ida {f.salida} {f.ruta} {f.llegada} ({_hm(f.duracion_min)}) · {f.aerolinea}")]
        if f.vuelta_salida:
            bloque.append(h(f"   vuelta {f.vuelta_salida} {f.vuelta_ruta} {f.vuelta_llegada} "
                            f"({_hm(f.vuelta_duracion_min)})"))
        vuelo = f.enlace or vb.enlace_google_flights(cfg.origen, cfg.destino, f.ida, f.vuelta)
        bloque.append(f'   🏨 <a href="{h(enlace_hotel(cfg, f.ida, f.vuelta))}">'
                      f'{"Parador en Booking" if kiwi else "precio del Parador"}</a> · '
                      f'<a href="{h(vuelo)}">{"reservar vuelo" if f.enlace else "ver vuelo"}</a>')
        bloques.append(bloque)
    resto = encontrados[cfg.mostrar:]
    pie = []
    if resto:
        pie += ["", h("Siguientes: " + ", ".join(f"{f.ida.day} {vb.MESES[f.ida.month - 1]} "
                                                 f"{_euros(f.total(cfg.personas))}" for f in resto))]
    if sin_vuelo:
        pie += ["", h(("Sin vuelos en Kiwi que cumplan horarios, escalas y 7 h por trayecto: " if kiwi else
                       "Sin vuelos en Google con esos horarios (tras dos intentos; a veces Google no los da "
                       "aunque existan): ") + ", ".join(f"{v.day} {vb.MESES[v.month - 1]}" for v in sin_vuelo))]
    if fallidos:
        pie += ["", h(("⚠️ No se pudo consultar: " if kiwi else "⚠️ No se pudo consultar (Google no respondió): ")
                      + ", ".join(f"{v.day} {vb.MESES[v.month - 1]}" for v in fallidos))]
    for a in avisos:
        pie += ["", f"⚠️ {h(a)}"]
    if kiwi:
        pie += ["", h(f"Vuelo = billete de ida y vuelta más barato en Kiwi.com para {cfg.personas} personas, sin "
                      "equipaje facturado. Parador = precio orientativo de lastminute.com para esas noches "
                      "(se confirma al reservar). Ordenado por vuelo + hotel.")]
    else:
        pie += ["", h(f"Vuelo = billete de ida y vuelta más barato de Google Flights (1 adulto × {cfg.personas}), "
                      "sin equipaje facturado; de la vuelta se elige el horario al reservar. El precio del Parador "
                      "no se puede consultar automáticamente: el enlace abre Booking con esas fechas.")]
    # Se quitan fines de semana del final si el mensaje no cabe en Telegram (nunca se corta un enlace a medias).
    while bloques and len("\n".join(lineas + [l for b in bloques for l in b] + pie)) > vb.LIMITE_TELEGRAM:
        bloques.pop()
    return "\n".join(lineas + [l for b in bloques for l in b] + pie)


def ejecutar(cfg: Config, buscador: Buscador = buscar_fin_de_semana, ahora: datetime | None = None,
             pausa_reintento: float = 10) -> int:
    ahora = ahora or datetime.now(vb.ZONA)
    encontrados, sin_vuelo, fallidos, avisos = buscar(cfg, ahora.date(), buscador, pausa_reintento)
    texto = formatear_mensaje(cfg, encontrados, sin_vuelo, fallidos, avisos, ahora)
    print(texto)
    vb.notificar(texto)
    return 0 if encontrados else 1


def ejecutar_con_datos(cfg: Config, datos: dict, ahora: datetime | None = None, enviar: bool = True) -> int:
    ahora = ahora or datetime.now(vb.ZONA)
    encontrados, sin_vuelo, fallidos, avisos = leer_datos(cfg, datos, ahora.date())
    texto = formatear_mensaje(cfg, encontrados, sin_vuelo, fallidos, avisos, ahora, fuente="kiwi")
    print(texto)
    if enviar:
        vb.notificar(texto)
    return 0 if encontrados else 1


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", type=Path, default=AQUI / "config.json")
    p.add_argument("--datos", type=Path, help="JSON con las búsquedas de Kiwi/lastminute")
    p.add_argument("--no-enviar", action="store_true", help="con --datos: solo muestra el mensaje")
    p.add_argument("--viernes", action="store_true", help="lista los viernes que quedan por buscar")
    p.add_argument("--probar-aviso", action="store_true")
    a = p.parse_args()
    if a.viernes:
        print("\n".join(v.isoformat() for v in Config.desde_archivo(a.config).viernes(datetime.now(vb.ZONA).date())))
        return 0
    if a.probar_aviso:
        return 0 if vb.notificar("✅ Prueba de la escapada a La Gomera") else 1
    cfg = Config.desde_archivo(a.config)
    if a.datos:
        return ejecutar_con_datos(cfg, json.loads(a.datos.read_text(encoding="utf-8")), enviar=not a.no_enviar)
    return ejecutar(cfg)


if __name__ == "__main__":
    sys.exit(main())

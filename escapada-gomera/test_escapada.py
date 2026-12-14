"""Pruebas sin red: Google Flights se sustituye por un buscador falso."""

from datetime import date, datetime, timedelta

import escapada as e

AHORA = datetime(2026, 12, 14, 6, 58, tzinfo=e.vb.ZONA)


def cfg(**kw):
    base = dict(origen="MAD", destino="GMZ", desde=date(2027, 1, 1), hasta=date(2027, 5, 31), mostrar=3,
                pausa_segundos=0)
    return e.Config(**{**base, **kw})


def fin(ida, precio, salida="07:00"):
    return e.FinDeSemana(ida, ida + timedelta(days=2), float(precio), salida, "11:35", "Binter Canarias",
                         "MAD → LPA → GMZ", 335)


PRECIOS = {date(2027, 3, 5): 221, date(2027, 1, 15): 268, date(2027, 2, 12): 250, date(2027, 4, 9): 300}


def falso(c, ida, vuelta):
    assert ida.weekday() == 4 and vuelta == ida + timedelta(days=2)
    return fin(ida, PRECIOS[ida]) if ida in PRECIOS else None


def test_viernes_del_periodo():
    v = cfg().viernes(date(2026, 12, 14))
    assert v[0] == date(2027, 1, 1) and v[-1] == date(2027, 5, 28) and len(v) == 22
    assert all(d.weekday() == 4 for d in v)
    # El 4 de junio no cabe (su domingo es 6 de junio); los viernes pasados no se buscan.
    assert cfg().viernes(date(2027, 3, 10))[0] == date(2027, 3, 12)


def test_ordenados_por_precio_y_sin_vuelo():
    encontrados, sin_vuelo, fallidos, avisos = e.buscar(cfg(), date(2026, 12, 14), falso, 0)
    assert fallidos == [] and [f.ida for f in encontrados] == [date(2027, 3, 5), date(2027, 2, 12), date(2027, 1, 15), date(2027, 4, 9)]
    assert len(sin_vuelo) == 18 and avisos == []


def test_mensaje():
    encontrados, sin_vuelo, fallidos, avisos = e.buscar(cfg(), date(2026, 12, 14), falso, 0)
    texto = e.formatear_mensaje(cfg(), encontrados, sin_vuelo, fallidos, avisos, AHORA)
    assert texto.startswith("🏝️ <b>Escapada al Parador de La Gomera</b> · 2 pers. · 2 noches")
    assert "vuelo encontrado para 4 de 22 fines de semana" in texto
    assert "<b>1. vie 5 mar → dom 7 mar: 442 € vuelo (221 €/pers)</b>" in texto
    assert "   ida 07:00 MAD → LPA → GMZ 11:35 (5h35) · Binter Canarias" in texto
    assert "máx. 7 h por trayecto" in texto
    assert "checkin=2027-03-05&amp;checkout=2027-03-07&amp;group_adults=2" in texto
    assert "Siguientes: 9 abr 600 €" in texto
    assert "Sin vuelos en Google con esos horarios (tras dos intentos; a veces Google no los da aunque existan): 1 ene, 8 ene" in texto


def test_mensaje_cabe_en_telegram():
    muchos = [fin(date(2027, 1, 1) + timedelta(weeks=i), 200 + i) for i in range(22)]
    texto = e.formatear_mensaje(cfg(mostrar=22), muchos, [], [], [], AHORA)
    assert len(texto) <= e.vb.LIMITE_TELEGRAM and texto.count('<a href="') % 2 == 0


def test_interrumpe_si_google_bloquea():
    llamadas = []

    def roto(c, ida, vuelta):
        llamadas.append(ida)
        raise RuntimeError("429")

    encontrados, sin_vuelo, fallidos, avisos = e.buscar(cfg(), date(2026, 12, 14), roto, 0)
    assert len(llamadas) == e.MAX_ERRORES_SEGUIDOS and len(fallidos) == 22 and "interrumpida" in avisos[0]


def test_ejecutar_manda_mensaje(monkeypatch):
    enviados = []
    monkeypatch.setattr(e.vb, "notificar", enviados.append)
    assert e.ejecutar(cfg(), falso, AHORA, 0) == 0 and len(enviados) == 1
    assert e.ejecutar(cfg(), lambda *a: None, AHORA, 0) == 1  # ningún vuelo: el workflow sale en rojo


def test_config_real():
    c = e.Config.desde_archivo(e.AQUI / "config.json")
    assert (c.origen, c.destino, c.personas, c.noches) == ("MAD", "GMZ", 2, 2)
    assert (c.ida_hora_desde, c.ida_hora_hasta, c.vuelta_hora_desde, c.vuelta_hora_hasta) == (6, 12, 16, 22)
    assert c.duracion_max_minutos == 420


def test_reintenta_los_que_fallan():
    intentos = {}

    def a_veces(c, ida, vuelta):
        intentos[ida] = intentos.get(ida, 0) + 1
        if ida == date(2027, 1, 15) and intentos[ida] == 1:
            raise RuntimeError("página sin datos")  # falla la primera vez y va bien al reintentar
        if ida == date(2027, 1, 22):
            raise RuntimeError("página sin datos")  # falla siempre
        return falso(c, ida, vuelta)

    encontrados, sin_vuelo, fallidos, avisos = e.buscar(cfg(), date(2026, 12, 14), a_veces, 0)
    assert date(2027, 1, 15) in [f.ida for f in encontrados] and intentos[date(2027, 1, 15)] == 2
    assert fallidos == [date(2027, 1, 22)] and date(2027, 1, 22) not in sin_vuelo and avisos == []
    texto = e.formatear_mensaje(cfg(), encontrados, sin_vuelo, fallidos, avisos, AHORA)
    assert "⚠️ No se pudo consultar (Google no respondió): 22 ene" in texto
    assert "vuelo encontrado para 4 de 22 fines de semana" in texto


def test_reintenta_los_sin_vuelo():
    intentos = {}

    def primero_vacio(c, ida, vuelta):
        intentos[ida] = intentos.get(ida, 0) + 1
        return falso(c, ida, vuelta) if intentos[ida] > 1 else None  # la primera vez Google no da la lista

    encontrados, sin_vuelo, fallidos, avisos = e.buscar(cfg(), date(2026, 12, 14), primero_vacio, 0)
    assert len(encontrados) == 4 and len(sin_vuelo) == 18 and all(n == 2 for n in intentos.values())


# ------------------------------------------------------------------ duración máxima (escalas largas)

import fast_flights
import fast_flights.parser
from fast_flights.model import Airport, CarbonEmission, Flights, SimpleDatetime, SingleFlight


def tramo(o, d, sale, llega, minutos, dia=(2027, 3, 5)):
    return SingleFlight(Airport(o, o), Airport(d, d), SimpleDatetime(dia, sale), SimpleDatetime(dia, llega),
                        minutos, "ATR72")


# Madrid va una hora por delante de Canarias: 07:00 MAD → 08:45 LPA son 2h45 de vuelo.
CORTO = [tramo("MAD", "LPA", (7, 0), (8, 45), 165), tramo("LPA", "GMZ", (10, 0), (10, 50), 50)]  # 4h50
LARGO = [tramo("MAD", "LPA", (7, 0), (8, 45), 165), tramo("LPA", "GMZ", (16, 0), (16, 50), 50)]  # 10h50


def test_duracion_con_escala():
    assert e.duracion_minutos(CORTO) == 165 + 75 + 50
    assert e.duracion_minutos(LARGO) == 165 + 435 + 50
    assert e.duracion_minutos(CORTO[:1]) == 165


def test_descarta_trayectos_de_mas_de_7_horas(monkeypatch):
    pedidas = []
    monkeypatch.setattr(fast_flights, "fetch_flights_html", lambda q: pedidas.append(q) or "ds:1")
    monkeypatch.setattr(fast_flights.parser, "parse", lambda h: [
        Flights("x", 111, ["Binter Canarias"], LARGO, CarbonEmission(0, 0)),  # más barato, pero 10h50
        Flights("x", 133, ["Binter Canarias"], CORTO, CarbonEmission(0, 0)),
    ])
    f = e.buscar_fin_de_semana(cfg(), date(2027, 3, 5), date(2027, 3, 7))
    assert (f.precio, f.duracion_min, f.llegada) == (133, 290, "10:50")
    info = pedidas[0].pb()
    assert info.data[0].max_duration_minutes == 420 and info.data[1].max_duration_minutes == 420
    monkeypatch.setattr(fast_flights.parser, "parse", lambda h: [
        Flights("x", 111, ["Binter Canarias"], LARGO, CarbonEmission(0, 0))])
    assert e.buscar_fin_de_semana(cfg(), date(2027, 3, 5), date(2027, 3, 7)) is None

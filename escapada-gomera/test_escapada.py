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


# ------------------------------------------------------------------ datos de Kiwi / lastminute (tarea de Claude)


def tray(sale, llega, minutos, ruta, cias=("Binter Canarias",)):
    return {"sale": sale, "llega": llega, "segundos": minutos * 60, "ruta": list(ruta), "cias": list(cias)}


# Las tres primeras opciones reales de Kiwi para el 5-7 de marzo de 2027 (2 personas), pedidas el 22/12/2026.
VUELTA_TFN = tray("2027-03-07T17:50:00", "2027-03-07T22:45:00", 235, ["GMZ", "TFN", "MAD"])
OPCIONES_5_MAR = [
    {"precio": 270, "url": "https://kiwi.com/u/a",  # ida de 9h50 + 1 h de diferencia horaria: 10h50
     "ida": tray("2027-03-05T07:00:00", "2027-03-05T16:50:00", 650, ["MAD", "LPA", "GMZ"]), "vuelta": VUELTA_TFN},
    {"precio": 320, "url": "https://kiwi.com/u/b",
     "ida": tray("2027-03-05T11:35:00", "2027-03-05T16:50:00", 375, ["MAD", "LPA", "GMZ"]), "vuelta": VUELTA_TFN},
    {"precio": 654, "url": "https://kiwi.com/u/c",
     "ida": tray("2027-03-05T06:25:00", "2027-03-05T10:00:00", 275, ["MAD", "TFN", "GMZ"],
                 ["Iberia Express", "Binter Canarias"]), "vuelta": VUELTA_TFN},
]


def datos(**fines):
    return {"fines": [{"viernes": v, **f} for v, f in fines.items()]}


def test_datos_elige_la_opcion_mas_barata_que_cumple():
    d = {"fines": [{"viernes": "2027-03-05", "hotel": 346.8, "opciones": OPCIONES_5_MAR}]}
    encontrados, sin_vuelo, fallidos, avisos = e.leer_datos(cfg(), d, date(2026, 12, 22))
    assert len(encontrados) == 1 and len(fallidos) == 21 and sin_vuelo == [] and avisos == []
    f = encontrados[0]
    assert (f.precio, f.salida, f.llegada, f.duracion_min, f.enlace) == (160, "11:35", "16:50", 375,
                                                                         "https://kiwi.com/u/b")
    assert (f.vuelta_salida, f.vuelta_ruta, f.hotel, f.total(2)) == ("17:50", "GMZ → TFN → MAD", 346.8, 666.8)


def test_datos_filtros():
    base = OPCIONES_5_MAR[1]
    malas = [
        {**base, "ida": {**base["ida"], "sale": "2027-03-05T13:00:00"}},  # sale después de las 12
        {**base, "vuelta": {**base["vuelta"], "sale": "2027-03-07T15:00:00"}},  # vuelve antes de las 16
        {**base, "vuelta": {**base["vuelta"], "sale": "2027-03-08T17:00:00"}},  # vuelve el lunes
        {**base, "vuelta": {**base["vuelta"], "segundos": 421 * 60}},  # vuelta de más de 7 h
        {**base, "ida": {**base["ida"], "ruta": ["MAD", "BCN", "LPA", "GMZ"]}},  # 2 escalas
        {**base, "precio": "x"},  # datos rotos
    ]
    for m in malas:
        assert e.opcion_valida(cfg(), date(2027, 3, 5), m) is None
    assert e.opcion_valida(cfg(), date(2027, 3, 5), base) is not None


def test_datos_sin_vuelo_error_y_orden():
    d = datos(**{
        "2027-03-05": {"hotel": 346.8, "opciones": OPCIONES_5_MAR},
        "2027-03-12": {"hotel": None, "opciones": [  # más barato, pero sin precio de hotel: va detrás
            {**OPCIONES_5_MAR[1], "precio": 200,
             "ida": {**OPCIONES_5_MAR[1]["ida"], "sale": "2027-03-12T11:35:00"},
             "vuelta": {**VUELTA_TFN, "sale": "2027-03-14T17:50:00"}}]},
        "2027-03-19": {"hotel": 300, "opciones": [
            {**OPCIONES_5_MAR[1], "precio": 300,
             "ida": {**OPCIONES_5_MAR[1]["ida"], "sale": "2027-03-19T11:35:00"},
             "vuelta": {**VUELTA_TFN, "sale": "2027-03-21T17:50:00"}}]},
        "2027-03-26": {"opciones": [OPCIONES_5_MAR[0]]},  # opción de otro día: no vale
        "2027-04-02": {"error": "Kiwi no respondió"},
    })
    d["avisos"] = ["lastminute no respondió para 2 fines de semana"]
    encontrados, sin_vuelo, fallidos, avisos = e.leer_datos(cfg(), d, date(2026, 12, 22))
    assert [f.ida.day for f in encontrados] == [19, 5, 12]  # 600 €, 666,8 €, y el que no tiene hotel
    assert sin_vuelo == [date(2027, 3, 26)] and date(2027, 4, 2) in fallidos and len(fallidos) == 18
    texto = e.formatear_mensaje(cfg(), encontrados, sin_vuelo, fallidos, avisos, AHORA, fuente="kiwi")
    assert "<b>1. vie 19 mar → dom 21 mar: 600 € (vuelo 300 € + Parador 300 €)</b>" in texto
    assert "<b>2. vie 5 mar → dom 7 mar: 667 € (vuelo 320 € + Parador 347 €)</b>" in texto
    assert "<b>3. vie 12 mar → dom 14 mar: 200 € vuelo (100 €/pers) · Parador sin precio</b>" in texto
    assert "   ida 11:35 MAD → LPA → GMZ 16:50 (6h15) · Binter Canarias" in texto
    assert "   vuelta 17:50 GMZ → TFN → MAD 22:45 (3h55)" in texto
    assert '<a href="https://kiwi.com/u/b">reservar vuelo</a>' in texto
    assert "Sin vuelos en Kiwi que cumplan horarios, escalas y 7 h por trayecto: 26 mar" in texto
    assert "⚠️ lastminute no respondió para 2 fines de semana" in texto and "Kiwi.com" in texto
    assert len(texto) <= e.vb.LIMITE_TELEGRAM


def test_ejecutar_con_datos(monkeypatch, tmp_path):
    enviados = []
    monkeypatch.setattr(e.vb, "notificar", enviados.append)
    d = {"fines": [{"viernes": "2027-03-05", "hotel": 346.8, "opciones": OPCIONES_5_MAR}]}
    assert e.ejecutar_con_datos(cfg(), d, AHORA) == 0 and "667 €" in enviados[0]
    assert e.ejecutar_con_datos(cfg(), {"fines": []}, AHORA) == 1

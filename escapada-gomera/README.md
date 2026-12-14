# Escapada al Parador de La Gomera

Cada mañana (06:52, hora de Madrid) busca en Google Flights, para cada fin de semana entre el 1 de enero
y el 31 de mayo de 2027, el billete de ida y vuelta más barato **Madrid → La Gomera (GMZ)** saliendo el
**viernes por la mañana** (6-12 h) y volviendo el **domingo por la tarde** (16-22 h), y manda por Telegram
los fines de semana más baratos (mismos secretos que la app de vuelos baratos).

- No hay vuelos directos: Binter vuela con escala en Gran Canaria o Tenerife Norte.
- Precio = billete de ida y vuelta de 1 adulto × personas (2), sin equipaje facturado. Google solo da el
  horario de la ida; el de la vuelta (dentro de 16-22 h) se elige al reservar.
- **Precio del Parador**: no se puede consultar de forma automática (probado en diciembre de 2026: la web
  de Paradores no responde desde GitHub; Google Hoteles y Trivago cargan los precios después; Booking
  bloquea los robots; Kayak y Trip.com lo prohíben en sus condiciones o en su robots.txt). Cada fin de
  semana lleva un enlace a Booking con esas fechas para verlo a mano.
- Usa la lectura de Google Flights y el envío a Telegram de `../vuelos-baratos/vuelos_baratos.py`.

## Configuración: `config.json`

`origen`, `destino` (códigos IATA), `desde`/`hasta` (periodo), `noches`, `personas`, horas de salida de
la ida (`ida_hora_desde`/`ida_hora_hasta`) y de la vuelta (`vuelta_hora_desde`/`vuelta_hora_hasta`),
`max_escalas`, `duracion_max_minutos` (duración máxima de cada trayecto con la escala incluida; 420 = 7 h), `mostrar` (cuántos fines de semana con detalle), `pausa_segundos` y `hotel` (nombre que se
busca en Booking).

## Ejecución

- Automática: `.github/workflows/escapada-gomera.yml`, con intentos de reserva cada hora si GitHub se
  salta el primero.
- Manual: *Actions → Escapada La Gomera → Run workflow*.
- Pruebas: `pip install pytest && python -m pytest -q`.

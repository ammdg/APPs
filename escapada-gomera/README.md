# Escapada al Parador de La Gomera

Cada mañana busca, para cada fin de semana entre el 1 de enero y el 31 de mayo de 2027, el billete de
ida y vuelta más barato **Madrid → La Gomera (GMZ)** para 2 personas, saliendo el **viernes por la
mañana** (6-12 h) y volviendo el **domingo por la tarde** (16-22 h), como mucho con 1 escala y 7 h por
trayecto, más el **precio del Parador** para esas 2 noches, y manda por Telegram los fines de semana más
baratos (vuelo + hotel). Usa los mismos secretos que la app de vuelos baratos.

## Cómo funciona (desde diciembre de 2026)

1. Una **tarea programada de Claude** (06:41, hora de Madrid) sigue [`TAREA.md`](TAREA.md):
   - busca los vuelos con el conector de **Kiwi.com**;
   - busca el precio del Parador con el de **lastminute.com**;
   - lanza el workflow `escapada-gomera.yml` con los resultados en el input `datos` (JSON).
2. El workflow ejecuta `python escapada.py --datos …`. Vuelve a comprobar horarios, escalas y duración,
   ordena por vuelo + hotel y manda el mensaje.

Detalles:

- No hay vuelos directos: Binter vuela con escala en Gran Canaria o Tenerife Norte. La duración de cada
  trayecto es la que da Kiwi y ya incluye la hora de diferencia con Canarias.
- Vuelo = total para 2 personas, sin equipaje facturado. Parador = precio orientativo de lastminute.com
  (se confirma al reservar). Si lastminute no da precio, el fin de semana va detrás, con un enlace a Booking.
- La búsqueda antigua en Google Flights (`python escapada.py` sin `--datos`) dejó de funcionar cuando
  Google cambió su página en diciembre de 2026. Se queda por si fast-flights se arregla.

## Configuración: `config.json`

| Campo | Qué es |
|---|---|
| `origen`, `destino` | Códigos IATA |
| `desde`, `hasta` | Periodo de búsqueda |
| `noches`, `personas` | Noches de estancia y número de viajeros |
| `ida_hora_desde`, `ida_hora_hasta` | Franja de salida de la ida |
| `vuelta_hora_desde`, `vuelta_hora_hasta` | Franja de salida de la vuelta |
| `max_escalas` | Máximo de escalas por trayecto |
| `duracion_max_minutos` | Duración máxima de cada trayecto; 420 = 7 h |
| `mostrar` | Cuántos fines de semana salen con detalle |
| `pausa_segundos` | Pausa entre búsquedas (solo la búsqueda antigua) |
| `hotel` | Nombre del hotel para el enlace a Booking |

Si cambias horarios o personas, cambia también los parámetros de `TAREA.md`.

## Ejecución

- **Automática:** la tarea programada de Claude.
- **Ver el mensaje sin enviarlo:** `python escapada.py --datos datos.json --no-enviar`.
- **Pruebas:** `pip install pytest && python -m pytest -q`.

# Partidos

Página web (`index.html`, sin servidor) con el calendario de partidos de un equipo en los
[Juegos Deportivos de Escuelas Católicas de Madrid](https://juegosdeportivos.ecmadrid.org/Calendarios/CalendarioTemporada)
(ahora: Fútbol Sala · Alevín Mixto · Grupo 8 · Jesús Maestro FET «Verde»). Se publica con GitHub Pages en
https://ammdg.github.io/APPs/partidos/ (cuando está en la rama `main`).

## Por qué un marcador y no una descarga automática

La web oficial no responde a conexiones desde servidores en la nube: probado desde GitHub Actions
(se queda colgada y falla a los 60 s) y desde Claude Code (corta la conexión). Desde un móvil o un
ordenador de casa sí funciona. Por eso los datos se leen **desde el navegador**, con un marcador.

## Cómo funciona

- `marcador.js`: código del marcador «Actualizar partidos». Se pulsa estando en la página del
  calendario de la web oficial con el grupo elegido. Usa la misma API que la propia web:
  - `GET /Calendarios/ObtenerDatosJornadaGrupo?IdDeporte&IdCompeticion&IdCategoria&IdGrupo&IdJornada=0&IdEquipo=0`
    → lista de jornadas (`jornadas[]`: `Id`, `NumeroJornada`, `Fecha`).
  - `GET /api/JornadaEnfrentamientosPorGrupo?action=ObtenerEnfrentamientosGrupoListado&…&IdJornada=<id>`
    → partidos de la jornada (`EquipoLocal`, `EquipoVisitante`, `FechaHora`, `CampoJuego`, `Latitud`, …).
  - `GET /api/JornadaResultadosPorGrupo?action=ObtenerResultadosGrupoListado&IdGrupo&IdJornada&IdEquipo=0`
    → resultados de la jornada (`ResultadoEquipoLocal`, `ResultadoEquipoVisitante`, `IdEquipoGanador`),
    la misma API que la página «Resultados» de la web. Solo se pide para jornadas que ya han empezado.
  - `GET /Clasificaciones/ObtenerClasificacionJornadaGrupo?IdGrupo&IdJornada=0&IdDeporte&IdEquipo=0`
    → clasificación del grupo tras la última jornada (`clasificacionJornada[]`: `Posicion`, `Equipo`,
    `Puntos`, `Disputados`, `Ganados`, `Empatados`, `Perdidos`, `Favor`, `Contra`, `Diferencia`, `URLEscudo`),
    la misma que usa la página «Clasificación» de la web.

  Los Id de deporte, competición y grupo los coge de los desplegables de la página, así que vale
  para cualquier grupo. Después abre esta app con los datos en la parte `#datos=…` de la dirección
  (esa parte no se envía a ningún servidor).
- `index.html`: guarda los datos en el `localStorage` del navegador (clave `partidos.v1`, y el
  equipo elegido en `partidos.equipo`) y muestra:
  - el próximo partido (fecha, hora, rival, local o fuera, campo y enlace al mapa);
  - «Calendario»: solo los partidos pendientes (un partido pasa a jugado 2 h después de su hora;
    sin hora, al acabar el día), del equipo o de todo el grupo, con descansos y avisos de
    *desprogramado* o *modificado*;
  - «Resultados»: la clasificación del grupo (tal como la publica la web, con el equipo resaltado)
    y los partidos ya jugados, del más reciente al más antiguo, con el marcador y si el equipo
    ganó, empató o perdió;
  - «Añadir al calendario»: un `.ics` con los partidos del equipo (1 hora por partido; si no
    hay hora, día completo). Si se importa otra vez, el calendario del iPhone puede duplicarlos;
  - «Compartir»: un enlace con el calendario incluido, para abrirlo en otro móvil.
- La sección «Instalar el marcador» de la propia página explica cómo crearlo en Safari (iPhone)
  o arrastrarlo a la barra de marcadores en un ordenador.

## Limitaciones

- No es una API oficial: si la web cambia, el marcador puede dejar de funcionar.
- Los datos no se actualizan solos: solo cuando se pulsa el marcador. La app avisa si tienen más de 4 días.
- La web oficial marca con 00:00 los partidos sin hora; aquí salen como «Hora por confirmar».

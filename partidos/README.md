# Partidos

Página web (`index.html`, sin servidor) con el calendario de partidos de un equipo en los
[Juegos Deportivos de Escuelas Católicas de Madrid](https://juegosdeportivos.ecmadrid.org/Calendarios/CalendarioTemporada)
(ahora: Fútbol Sala · Alevín Mixto · Grupo 8 · Jesús Maestro FET «Verde»). Se publica con GitHub Pages en
https://ammdg.github.io/APPs/partidos/ (cuando está en la rama `main`).

## De dónde salen los datos

La web oficial solo acepta conexiones desde IPs españolas (comprobado: falla desde GitHub Actions y
con VPN fuera de España; funciona desde el móvil) y no deja que otras webs lean sus respuestas (CORS:
comprobado desde la app en un iPhone). Por eso la app no puede leerla por sí misma.

Todo el equipo lee `partidos/datos.json`, que sirve GitHub Pages: solo hay que abrir la dirección.
Ese archivo lo publica:

1. **Quien publica, desde su móvil:** abre la web oficial y pulsa el marcador «Actualizar partidos»
   (`marcador.js`; si en la página no hay un grupo elegido usa el del equipo, Id 2/113/306/184). La app
   recibe los datos y, si ese navegador tiene guardada la clave de publicación (sección «Para quien
   publica los datos»), los sube a `partidos/datos.json` con la API de GitHub. La clave es un token
   *fine-grained* con acceso solo a `ammdg/APPs` y permiso *Contents: Read and write*; se guarda en el
   `localStorage` de ese navegador. Ojo: ese almacenamiento es común a todas las páginas de
   `ammdg.github.io`, así que solo deben publicarse ahí páginas de confianza.
2. **Servidor en Madrid** (opcional, `servidor/`): sube `partidos/datos.json` cada 2 horas.

Además, **intermediario en Cloudflare Workers** (`cloudflare/worker.js`, plan gratuito): cada vez que
alguien abre la app (si sus datos tienen más de 10 minutos), la app se los pide al Worker. Cloudflare lo
ejecuta en su centro de Madrid para quien está en España, la web oficial lo acepta (comprobado con
`cloudflare/prueba.js` el 12/12/2026: salida por 104.22.136.14, Madrid) y el Worker devuelve los datos
con permiso CORS. Reutiliza la última lectura 15 minutos. La dirección del Worker va en `URL_CLOUDFLARE`
en `index.html`. Riesgo: Cloudflare no garantiza desde qué IP sale, así que si un día sale por una que
la web no considera española, fallará y la app seguirá con los últimos datos que tenga.

La app usa siempre los datos más recientes entre los publicados y los que tenga guardados el navegador.

### Servidor (Oracle Cloud, región Madrid)

- `servidor/actualizar.py`: hace lo mismo que el marcador, con Python estándar. Sube el archivo con la
  API de GitHub y solo hace un commit si los datos cambian (o una vez al día, para que la app sepa que
  siguen al día). Se puede probar sin subir nada: `python3 actualizar.py --config config.json --salida datos.json`.
- `servidor/config.json`: Id del grupo en la web oficial (deporte 2, competición 113, categoría 306,
  grupo 184 = Fútbol Sala · Alevín Mixto · Grupo 8) y destino en GitHub. Para otro grupo, cambiar los
  Id (se ven en el marcador o en las páginas guardadas de la web).
- `servidor/instalar.sh`: se ejecuta una vez al crear la máquina (script de inicialización de Oracle):
  hora de Madrid, usuario `partidos`, token en `/etc/partidos/token` y tarea programada en
  `/etc/cron.d/partidos`. En cada ejecución descarga la última versión de `actualizar.py` y
  `config.json` de este repositorio, así que basta con cambiarlos aquí. Registro: `/var/log/partidos.log`.
- Token: *fine-grained personal access token* de GitHub con acceso solo a `ammdg/APPs` y el permiso
  **Contents: Read and write**. Queda guardado en la máquina y en los metadatos de la instancia de Oracle.
  Si caduca, hay que crear otro y escribirlo en `/etc/partidos/token` (o recrear la máquina).
- Oracle puede reclamar las máquinas gratuitas que pasan mucho tiempo sin apenas uso. Si se
  para, se nota porque la app vuelve a avisar de que los datos son antiguos.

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

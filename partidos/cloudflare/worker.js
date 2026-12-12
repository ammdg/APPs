// Intermediario de la app de partidos en Cloudflare Workers.
// La web oficial solo responde a conexiones de España y no deja que otras webs lean sus datos (CORS).
// Este Worker, que Cloudflare ejecuta en Madrid para quien usa la app desde España, pide los datos
// con las mismas llamadas que la web oficial y se los devuelve a la app con permiso para leerlos.
// Solo consulta el grupo configurado abajo: no sirve como intermediario para otras webs.
//
// Se pega tal cual en el editor del Worker (dash.cloudflare.com → Workers → Edit code → Deploy).

const WEB = 'https://juegosdeportivos.ecmadrid.org';
const IDS = { IdDeporte: 2, IdCompeticion: 113, IdCategoria: 306, IdGrupo: 184 };
const SEL = { deporte: 'FÚTBOL SALA', competicion: 'ALEVÍN MIXTO', categoria: '', grupo: 'Grupo 8' };
const CACHE_MIN = 15;        // minutos que se reutiliza la última lectura (no cargar la web oficial)
const MAX_PETICIONES = 45;   // el plan gratuito permite 50 peticiones externas por visita
const UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1';

let memoria = null; // { t, cuerpo }: última lectura mientras Cloudflare mantiene vivo el Worker

function cabeceras(extra) {
  return Object.assign({
    'content-type': 'application/json; charset=utf-8',
    'access-control-allow-origin': '*',
    'cache-control': 'no-store'
  }, extra || {});
}

function lista(r) { return Array.isArray(r) ? r : ((r && (r.data || r.items)) || []); }

// «AAAA-MM-DDTHH:MM» en hora de Madrid. El Worker funciona en UTC, así que no se usa la hora local.
const fmtMadrid = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Europe/Madrid', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
function fecha(v) {
  if (v == null || v === '') return null;
  const s = String(v);
  const m = s.match(/Date\((-?\d+)/);
  if (m) return fmtMadrid.format(new Date(Number(m[1]))).replace(' ', 'T');
  const iso = s.match(/^(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2})/);
  if (!iso) return null;
  if (/(Z|[+-]\d{2}:?\d{2})$/.test(s)) return fmtMadrid.format(new Date(s)).replace(' ', 'T');
  return iso[1] + 'T' + iso[2]; // sin zona: ya es hora de Madrid
}
function escudo(u) { if (!u) return ''; try { return new URL(u, WEB).href; } catch (e) { return ''; } }

async function descargar() {
  let n = 0;
  async function leer(ruta, params) {
    if (++n > MAX_PETICIONES) throw new Error('demasiadas peticiones');
    const url = WEB + ruta + (ruta.indexOf('?') >= 0 ? '&' : '?') + new URLSearchParams(params).toString();
    const r = await fetch(url, { headers: { 'User-Agent': UA, 'Accept': 'application/json', 'X-Requested-With': 'XMLHttpRequest' } });
    if (!r.ok) throw new Error('la web oficial respondió ' + r.status + ' en ' + ruta.split('?')[0]);
    let j = JSON.parse(await r.text());
    if (typeof j === 'string') j = JSON.parse(j);
    return j;
  }

  const info = await leer('/Calendarios/ObtenerDatosJornadaGrupo', Object.assign({}, IDS, { IdJornada: 0, IdEquipo: 0 }));
  const jornadas = (info && info.jornadas) || [];
  if (!jornadas.length) throw new Error('la web oficial no devolvió jornadas');
  const manana = fmtMadrid.format(new Date(Date.now() + 86400000)).slice(0, 10);
  const partidos = [];
  let nRes = 0, fallosRes = 0;

  for (const jo of jornadas) {
    const r = await leer('/api/JornadaEnfrentamientosPorGrupo?action=ObtenerEnfrentamientosGrupoListado', Object.assign({}, IDS, { IdJornada: jo.Id, IdEquipo: 0 }));
    for (const it of lista(r)) {
      const c = it.CampoJuego || {};
      partidos.push({
        id: it.Id, j: jo.NumeroJornada, f: fecha(it.FechaHora),
        l: it.EquipoLocal || '', v: it.EquipoVisitante || '', il: it.IdEquipoLocal || 0, iv: it.IdEquipoVisitante || 0,
        el: escudo(it.URLEscudoEquipoLocal), ev: escudo(it.URLEscudoEquipoVisitante),
        campo: (String(it.Campo || '').trim().toLowerCase() === 'sin campo asignado') ? '' : (c.Nombre || it.Campo || ''),
        dir: [c.Direccion, [c.CP, c.Municipio].filter(Boolean).join(' - ')].filter(Boolean).join(', '),
        lat: it.Latitud || null, lon: it.Longitud || null, est: it.IdEstadoPartido || 0,
        mod: !!(it.CambioAdministrador || (it.SolicitudesModificaciones || []).some(s => s && s.IdEstadoSolicitud === 6))
      });
    }
  }
  // Resultados: solo jornadas que ya han empezado (o sin fecha). Se piden después de todos los partidos
  // para que, si se llega al límite de peticiones, falten resultados y no partidos.
  for (const jo of jornadas) {
    const fj = fecha(jo.Fecha);
    if (fj && fj.slice(0, 10) > manana) continue;
    try {
      const rr = await leer('/api/JornadaResultadosPorGrupo?action=ObtenerResultadosGrupoListado', { IdGrupo: IDS.IdGrupo, IdJornada: jo.Id, IdEquipo: 0 });
      for (const x of lista(rr)) {
        if (x.ResultadoEquipoLocal == null && x.ResultadoEquipoVisitante == null) continue;
        const p = partidos.find(q => q.j === jo.NumeroJornada && (q.id === x.Id || (q.il === x.IdEquipoLocal && q.iv === x.IdEquipoVisitante)));
        if (!p) continue;
        p.rl = x.ResultadoEquipoLocal; p.rv = x.ResultadoEquipoVisitante; p.gan = x.IdEquipoGanador || 0; nRes++;
      }
    } catch (e) { fallosRes++; }
  }

  let clasificacion = null;
  try {
    n = Math.min(n, MAX_PETICIONES - 1); // la clasificación siempre se intenta
    const cl = await leer('/Clasificaciones/ObtenerClasificacionJornadaGrupo', { IdGrupo: IDS.IdGrupo, IdJornada: 0, IdDeporte: IDS.IdDeporte, IdEquipo: 0 });
    const filas = (cl && cl.clasificacionJornada) || [];
    if (filas.length) clasificacion = {
      jornada: cl.jornada ? cl.jornada.NumeroJornada : null,
      filas: filas.map(x => ({ pos: x.Posicion, eq: x.Equipo || '', esc: escudo(x.URLEscudo), pts: x.Puntos, pj: x.Disputados, g: x.Ganados, e: x.Empatados, p: x.Perdidos, gf: x.Favor, gc: x.Contra, dif: x.Diferencia }))
    };
  } catch (e) { clasificacion = null; }

  return {
    v: 1, at: new Date().toISOString(), origen: 'cloudflare', sel: SEL, ids: IDS,
    jornadas: jornadas.map(x => ({ id: x.Id, n: x.NumeroJornada, f: fecha(x.Fecha) })),
    partidos, resultados: { leidos: nRes, fallos: fallosRes }, clasificacion
  };
}

export default {
  async fetch(request) {
    if (request.method === 'OPTIONS') return new Response(null, { headers: cabeceras({ 'access-control-allow-methods': 'GET', 'access-control-max-age': '86400' }) });
    if (request.method !== 'GET') return new Response('{"error":"solo GET"}', { status: 405, headers: cabeceras() });
    if (memoria && Date.now() - memoria.t < CACHE_MIN * 60000) return new Response(memoria.cuerpo, { headers: cabeceras({ 'x-partidos-cache': 'si' }) });
    try {
      const cuerpo = JSON.stringify(await descargar());
      memoria = { t: Date.now(), cuerpo };
      return new Response(cuerpo, { headers: cabeceras() });
    } catch (e) {
      // Si falla, se devuelve la última lectura buena (aunque sea más antigua) antes que un error.
      if (memoria) return new Response(memoria.cuerpo, { headers: cabeceras({ 'x-partidos-cache': 'antigua' }) });
      return new Response(JSON.stringify({ error: String(e && e.message || e), centro: request.cf && request.cf.colo }), { status: 502, headers: cabeceras() });
    }
  }
};

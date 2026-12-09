/* Marcador «Actualizar partidos».
   Se ejecuta DENTRO de la web de Juegos Deportivos ECM (desde el iPhone, que sí puede abrirla) y lee el
   calendario del grupo elegido en la página con la misma API que usa la propia web:
     /Calendarios/ObtenerDatosJornadaGrupo  -> lista de jornadas del grupo
     /api/JornadaEnfrentamientosPorGrupo    -> partidos de cada jornada
   Después abre la app de partidos con los datos en la parte «#» de la dirección (no se envía a ningún servidor).
   Reglas para que funcione como marcador: solo comentarios de bloque, y cada instrucción terminada en «;». */
(async function () {
  var APP = 'https://ammdg.github.io/APPs/partidos/';
  var CAL = 'https://juegosdeportivos.ecmadrid.org/Calendarios/CalendarioTemporada';
  var H = String.fromCharCode(35);
  /* Grupo del equipo (Fútbol Sala · Alevín Mixto · Grupo 8). Se usa si en la página no hay otro grupo elegido. */
  var FIJO = { IdDeporte: 2, IdCompeticion: 113, IdCategoria: 306, IdGrupo: 184 };
  var FIJO_SEL = { deporte: 'FÚTBOL SALA', competicion: 'ALEVÍN MIXTO', categoria: '', grupo: 'Grupo 8' };
  if (location.hostname !== 'juegosdeportivos.ecmadrid.org') {
    if (confirm('Este botón se usa en la web de Juegos Deportivos ECM. ¿Abrirla ahora? Cuando cargue, vuelve a pulsar el marcador.')) location.href = CAL;
    return;
  }
  function combo(id) {
    try {
      var i = window.jQuery(H + id).dxSelectBox('instance');
      if (!i) return { id: 0, nombre: '' };
      var s = i.option('selectedItem') || {};
      return { id: i.option('value') || 0, nombre: s.Nombre || '' };
    } catch (e) { return { id: 0, nombre: '' }; }
  }
  var dep = combo('cmbCalendarioDeporte'), com = combo('cmbCalendarioCompeticion'), cat = combo('cmbCalendarioCategoria'), gru = combo('cmbCalendarioGrupo'), tem = combo('cmbCalendarioTemporada');
  var elegido = gru.id > 0 && dep.id > 0 && com.id > 0;
  if (!elegido) {
    dep = { id: FIJO.IdDeporte, nombre: FIJO_SEL.deporte }; com = { id: FIJO.IdCompeticion, nombre: FIJO_SEL.competicion };
    cat = { id: FIJO.IdCategoria, nombre: FIJO_SEL.categoria }; gru = { id: FIJO.IdGrupo, nombre: FIJO_SEL.grupo };
  }
  var aviso = document.createElement('div');
  aviso.style.cssText = 'position:fixed;left:12px;right:12px;bottom:24px;z-index:2147483647;padding:14px 16px;border-radius:12px;background:rgba(20,24,33,.92);color:#fff;font:600 15px/1.35 -apple-system,system-ui,sans-serif;text-align:center;box-shadow:0 6px 24px rgba(0,0,0,.35)';
  aviso.textContent = 'Leyendo el calendario…';
  document.body.appendChild(aviso);
  async function leer(url, params) {
    var r = await fetch(url + (url.indexOf('?') >= 0 ? '&' : '?') + new URLSearchParams(params).toString(), {
      credentials: 'same-origin', headers: { 'Accept': 'application/json', 'X-Requested-With': 'XMLHttpRequest' }
    });
    if (!r.ok) throw new Error('La web respondió con un error (' + r.status + ') en ' + url.split('?')[0]);
    var t = await r.text();
    var j;
    try { j = JSON.parse(t); } catch (e) { throw new Error('La web no devolvió datos (¿ha caducado la sesión o ha cambiado la página?)'); }
    if (typeof j === 'string') j = JSON.parse(j);
    return j;
  }
  function fecha(v) {
    if (v == null || v === '') return null;
    var m = String(v).match(/Date\((-?\d+)/);
    var d = m ? new Date(Number(m[1])) : new Date(v);
    if (isNaN(d)) return null;
    function p(n) { return String(n).padStart(2, '0'); }
    return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()) + 'T' + p(d.getHours()) + ':' + p(d.getMinutes());
  }
  function escudo(u) {
    if (!u) return '';
    try { return new URL(u, location.origin).href; } catch (e) { return ''; }
  }
  try {
    var base = { IdDeporte: dep.id, IdCompeticion: com.id, IdCategoria: cat.id, IdGrupo: gru.id };
    var info = await leer('/Calendarios/ObtenerDatosJornadaGrupo', Object.assign({}, base, { IdJornada: 0, IdEquipo: 0 }));
    var jornadas = (info && info.jornadas) || [];
    if (!jornadas.length) throw new Error('La web no devolvió jornadas para este grupo.');
    var partidos = [], nRes = 0, fallosRes = 0;
    for (var k = 0; k < jornadas.length; k++) {
      var jo = jornadas[k];
      aviso.textContent = 'Leyendo jornada ' + (k + 1) + ' de ' + jornadas.length + '…';
      var r = await leer('/api/JornadaEnfrentamientosPorGrupo?action=ObtenerEnfrentamientosGrupoListado', Object.assign({}, base, { IdJornada: jo.Id, IdEquipo: 0 }));
      var lista = Array.isArray(r) ? r : ((r && (r.data || r.items)) || []);
      lista.forEach(function (it) {
        var c = it.CampoJuego || {};
        partidos.push({
          id: it.Id, j: jo.NumeroJornada, f: fecha(it.FechaHora),
          l: it.EquipoLocal || '', v: it.EquipoVisitante || '', il: it.IdEquipoLocal || 0, iv: it.IdEquipoVisitante || 0,
          el: escudo(it.URLEscudoEquipoLocal), ev: escudo(it.URLEscudoEquipoVisitante),
          campo: (String(it.Campo || '').trim().toLowerCase() === 'sin campo asignado') ? '' : (c.Nombre || it.Campo || ''),
          dir: [c.Direccion, [c.CP, c.Municipio].filter(Boolean).join(' - ')].filter(Boolean).join(', '),
          lat: it.Latitud || null, lon: it.Longitud || null,
          est: it.IdEstadoPartido || 0,
          mod: !!(it.CambioAdministrador || (it.SolicitudesModificaciones || []).some(function (s) { return s.IdEstadoSolicitud === 6; }))
        });
      });
      /* Resultados de la jornada (solo si ya ha empezado): misma API que la página «Resultados» de la web. */
      if (!jo.Fecha || new Date(jo.Fecha).getTime() <= Date.now() + 86400000) {
        try {
          var rr = await leer('/api/JornadaResultadosPorGrupo?action=ObtenerResultadosGrupoListado', { IdGrupo: gru.id, IdJornada: jo.Id, IdEquipo: 0 });
          var lr = Array.isArray(rr) ? rr : ((rr && (rr.data || rr.items)) || []);
          lr.forEach(function (x) {
            if (x.ResultadoEquipoLocal == null && x.ResultadoEquipoVisitante == null) return;
            var p = partidos.filter(function (q) { return q.j === jo.NumeroJornada && (q.id === x.Id || (q.il === x.IdEquipoLocal && q.iv === x.IdEquipoVisitante)); })[0];
            if (!p) return;
            p.rl = x.ResultadoEquipoLocal; p.rv = x.ResultadoEquipoVisitante; p.gan = x.IdEquipoGanador || 0;
            nRes++;
          });
        } catch (e) { fallosRes++; }
      }
    }
    /* Clasificación del grupo (misma llamada que la página «Clasificación» de la web; IdJornada=0 = la última). */
    var clasificacion = null;
    try {
      aviso.textContent = 'Leyendo la clasificación…';
      var cl = await leer('/Clasificaciones/ObtenerClasificacionJornadaGrupo', { IdGrupo: gru.id, IdJornada: 0, IdDeporte: dep.id, IdEquipo: 0 });
      var filas = (cl && cl.clasificacionJornada) || [];
      if (filas.length) clasificacion = {
        jornada: cl.jornada ? cl.jornada.NumeroJornada : null,
        filas: filas.map(function (x) {
          return { pos: x.Posicion, eq: x.Equipo || '', esc: escudo(x.URLEscudo), pts: x.Puntos, pj: x.Disputados, g: x.Ganados, e: x.Empatados, p: x.Perdidos, gf: x.Favor, gc: x.Contra, dif: x.Diferencia };
        })
      };
    } catch (e) { clasificacion = null; }
    var datos = {
      v: 1, at: new Date().toISOString(),
      sel: { temporada: tem.nombre, deporte: dep.nombre, competicion: com.nombre, categoria: cat.id > 0 ? cat.nombre : '', grupo: gru.nombre },
      ids: base,
      jornadas: jornadas.map(function (x) { return { id: x.Id, n: x.NumeroJornada, f: fecha(x.Fecha) }; }),
      partidos: partidos,
      resultados: { leidos: nRes, fallos: fallosRes },
      clasificacion: clasificacion
    };
    var bytes = new TextEncoder().encode(JSON.stringify(datos));
    var bin = '';
    for (var b = 0; b < bytes.length; b += 8192) bin += String.fromCharCode.apply(null, bytes.subarray(b, b + 8192));
    var b64 = btoa(bin).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
    aviso.textContent = partidos.length + ' partidos y ' + nRes + ' resultados leídos. Abriendo la app…';
    location.href = APP + H + 'datos=' + b64;
  } catch (e) {
    aviso.remove();
    alert('No se pudo leer el calendario: ' + (e && e.message ? e.message : e));
  }
})();

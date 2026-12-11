// Prueba: ¿acepta la web oficial las peticiones que salen de Cloudflare?
// Se pega en el editor de un Worker de Cloudflare y se abre su dirección desde el móvil.
export default {
  async fetch(request) {
    const UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1';
    const WEB = 'https://juegosdeportivos.ecmadrid.org';
    const out = { centroCloudflare: request.cf && request.cf.colo, paisDelMovil: request.cf && request.cf.country };
    // 1. ¿Desde qué IP y país sale el Worker?
    try { out.salidaDelWorker = await (await fetch('https://ipinfo.io/json')).json(); } catch (e) { out.salidaDelWorker = 'error: ' + e.message; }
    // 2. Página del calendario (y su cookie, por si la API la pide)
    let cookie = '';
    try {
      const r = await fetch(WEB + '/Calendarios/CalendarioTemporada', { headers: { 'User-Agent': UA } });
      cookie = (r.headers.get('set-cookie') || '').split(';')[0];
      out.pagina = { estado: r.status, bytes: (await r.text()).length };
    } catch (e) { out.pagina = 'error: ' + e.message; }
    // 3. Datos del grupo (Fútbol Sala · Alevín Mixto · Grupo 8)
    try {
      const h = { 'User-Agent': UA, 'Accept': 'application/json', 'X-Requested-With': 'XMLHttpRequest' };
      if (cookie) h.Cookie = cookie;
      const r = await fetch(WEB + '/Calendarios/ObtenerDatosJornadaGrupo?IdDeporte=2&IdCompeticion=113&IdCategoria=306&IdGrupo=184&IdJornada=0&IdEquipo=0', { headers: h });
      const t = await r.text();
      out.datos = { estado: r.status, inicio: t.slice(0, 200) };
    } catch (e) { out.datos = 'error: ' + e.message; }
    out.resultado = (out.datos && out.datos.estado === 200 && /jornadas/i.test(out.datos.inicio)) ? 'FUNCIONA' : 'NO FUNCIONA';
    return new Response(JSON.stringify(out, null, 2), { headers: { 'content-type': 'application/json; charset=utf-8' } });
  }
};

/* CrearIA Studio — UNA GRÁFICA, ADAPTADA A CADA RED (rama graficas-6-redes, 22-12-2026).
 *
 * «Adaptar a las redes», las versiones de cada gráfica, «Tus plantillas» y la
 * descarga con una carpeta por red. Se carga con el editor (`cargarEditorCapas`
 * en app.js) y usa sus mismos botones. Todo lo decide y lo guarda el servidor
 * (pasos/graficas_redes.py): aquí solo se enseña y se pregunta. Abrir una
 * pantalla no guarda nada (regla 1). Sin IA: no cuesta dinero.
 *
 * La CSP no deja `style=""` ni blob: en <img>: el estilo va por CSSOM o en
 * graficas_redes.css, y las imágenes se piden con la clave y van como data:. */
(function () {
  'use strict';

  function el(etiqueta, props, ...hijos) {
    const n = document.createElement(etiqueta);
    for (const [k, v] of Object.entries(props || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === 'clase') n.className = v;
      else if (k.startsWith('on')) n.addEventListener(k.slice(2), v);
      else if (k === 'value') n.value = v;
      else if (v === true) n.setAttribute(k, '');
      else n.setAttribute(k, v);
    }
    for (const hijo of hijos.flat(3)) {
      if (hijo === null || hijo === undefined || hijo === false) continue;
      n.appendChild(hijo instanceof Node ? hijo : document.createTextNode(String(hijo)));
    }
    return n;
  }
  const plural = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;
  const boton = (texto, clase, alPulsar, mas) => el('button', Object.assign({ type: 'button', clase: `ce-btn ${clase || ''}`, onclick: alPulsar }, mas), texto);
  const esperar = ms => new Promise(ok => setTimeout(ok, ms));

  /* ================================================================ la app encima
   * Un dibujo genérico, sin copiar ninguna marca, de lo que cada red pone sobre
   * la imagen; la zona a evitar; y cómo recorta el perfil. Lo usan esta pantalla
   * y el editor («Ver lo que tapa la red»). */

  const ICONOS = {
    corazon: 'M12 21C5 15 2 11.5 2 7.8A5 5 0 0 1 12 6a5 5 0 0 1 10 1.800C22 11.5 19 15 12 21z',
    comentar: 'M3 4h18v13H10l-5 4v-4H3z', guardar: 'M6 3h12v18l-6-5-6 5z', enviar: 'M3 11 21 3l-6 18-4-7z',
  };
  function icono(cual) {
    const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    const p = document.createElementNS(s.namespaceURI, 'path');
    s.setAttribute('viewBox', '0 0 24 24');
    p.setAttribute('d', ICONOS[cual]);
    s.appendChild(p);
    return s;
  }
  const caja = (clase, x, y, w, h) => {
    const n = el('div', { clase });
    Object.assign(n.style, { left: `${x}%`, top: `${y}%`, width: `${w}%`, height: `${h}%` });
    return n;
  };
  const DIBUJOS = {
    h916: () => [el('div', { clase: 'gr-velo' }), el('div', { clase: 'gr-ui gr-h-linea' }),
      el('div', { clase: 'gr-ui gr-h-quien' }, el('i'), 'tu_marca  2 h'), el('div', { clase: 'gr-ui gr-h-mensaje' }, 'Enviar mensaje'),
      el('div', { clase: 'gr-ui gr-h-me-gusta' }, icono('corazon'))],
    red_tiktok: () => [el('div', { clase: 'gr-velo' }), el('div', { clase: 'gr-ui gr-t-arriba' }, 'Siguiendo  |  Para ti'),
      el('div', { clase: 'gr-ui gr-t-botones' }, el('i'), icono('corazon'), icono('comentar'), icono('guardar'), icono('enviar')),
      el('div', { clase: 'gr-ui gr-t-texto' }, el('b', {}, 'tu_marca'), 'Aquí va el texto de tu publicación y sus #etiquetas')],
    red_miniatura: () => [el('div', { clase: 'gr-duracion' }, '10:24')],
  };

  /** Lo que tiene cada tamaño para enseñar: {app, zona, corte}. */
  function vistasDe(cat, f) {
    return { app: !!DIBUJOS[f.id], zona: !!(f.zT || f.zR || f.zB || f.zL || (f.evita || []).length), corte: !!((cat.cortes || {})[f.id] || []).length };
  }

  /** La capa que se pone encima de la imagen. `ver`: {app, zona, corte}. */
  function encima(cat, f, ver) {
    const c = el('div', { clase: 'gr-encima', 'aria-hidden': 'true' });
    if (ver.zona) {
      const zonas = [[0, 0, 100, f.zT], [0, 100 - f.zB, 100, f.zB], [0, f.zT, f.zL, 100 - f.zT - f.zB], [100 - f.zR, f.zT, f.zR, 100 - f.zT - f.zB], ...(f.evita || [])];
      for (const [x, y, w, h] of zonas) if (w > 0 && h > 0) c.appendChild(caja('gr-zona', x, y, w, h));
    }
    if (ver.app && DIBUJOS[f.id]) c.append(...DIBUJOS[f.id]());
    if (ver.corte) {
      ((cat.cortes || {})[f.id] || []).forEach((q, i) => {
        const k = caja(`gr-corte${i ? ' otro' : ''}`, ...q.caja);
        k.appendChild(el('b', {}, q.nombre));
        c.appendChild(k);
      });
    }
    return c;
  }

  /* ================================================================ la pantalla */

  let P = null;                                             // la pantalla abierta
  const ESTADO = { al_dia: ['bien', 'Al día'], revisala: ['ojo', 'Revísala'], cambio: ['ojo', 'La original cambió'], retocada: ['tuya', 'Retocada por ti'] };

  const formatoDe = id => [...P.opc.catalogo.formatos, ...(P.opc.catalogo.formatos_red || [])].find(f => f.id === id) || P.opc.catalogo.formatos[0];
  const api = ruta => P.opc.api(P.cid, ruta);

  /** Una imagen del Studio, con la clave del proyecto. Se recuerda por dirección (lleva el sello). */
  async function comoDatos(url) {
    const S = P;
    if (S.imagenes.has(url)) return S.imagenes.get(url);
    const pedida = (async () => {
      const pases = S.opc.pases ? S.opc.pases() : '';
      const r = await fetch(url, { headers: pases ? { 'X-Estudio-Abiertos': pases } : {} });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const blob = await r.blob();
      return new Promise((ok, mal) => { const l = new FileReader(); l.onload = () => ok(l.result); l.onerror = () => mal(l.error); l.readAsDataURL(blob); });
    })();
    S.imagenes.set(url, pedida);
    pedida.catch(() => S.imagenes.delete(url));
    return pedida;
  }

  /** El marco de una gráfica con su proporción; la imagen llega después. */
  function marco(formatoId, url, alt, mas) {
    const f = formatoDe(formatoId);
    const img = el('img', { alt: alt || '' });
    const m = el('span', { clase: `gr-marco ${(mas || {}).clase || ''}` }, img);
    m.style.aspectRatio = `${f.W} / ${f.H}`;
    m.style.setProperty('--gr-forma', String(f.W / f.H));
    m.dataset.formato = formatoId;
    if (url) comoDatos(url).then(d => { img.src = d; }).catch(() => { m.classList.add('sin-imagen'); });
    return m;
  }
  const urlDe = (id, sello) => api(`/piezas/${id}/fichero.jpg?v=${encodeURIComponent(sello || '')}`);
  const urlLamina = (v, n) => (v.laminas > 1 ? api(`/piezas/${v.id}/lamina/${n + 1}.jpg?v=${encodeURIComponent(v.sello || '')}`) : urlDe(v.id, v.sello));

  function decir(texto, mal) { P.opc.toast(texto, !!mal); }

  /** `que`: {pantalla, pieza?, version?, plantilla?}. */
  async function abrir(opc, que) {
    if (P) cerrar();
    const raiz = el('div', { clase: 'gr', id: 'graficas-redes', role: 'dialog', 'aria-modal': 'true', 'aria-label': 'Gráficas para cada red' });
    const S = P = { opc, cid: opc.cid, raiz, pantalla: que.pantalla || 'elegir', pieza: que.pieza || '', cat: null, datos: null, marcadas: null,
      trabajo: null, version: '', sitio: '', lamina: 0, ver: { app: true, zona: false, corte: false }, imagenes: new Map(), cambio: false,
      plantillas: null, plantilla: que.plantilla || '', usar: {}, guardando: null, cerrada: false, previa: 0 };
    S.antes = document.activeElement;
    S.teclas = ev => {
      if (P !== S) return;
      if (ev.key === 'Escape') { ev.preventDefault(); ev.stopPropagation(); salir(); }
      encerrar(ev, raiz);
    };
    document.addEventListener('keydown', S.teclas, true);
    for (const tipo of ['keydown', 'keyup', 'keypress']) raiz.addEventListener(tipo, ev => ev.stopPropagation());
    document.body.appendChild(raiz);
    document.body.classList.add('ce-abierto');
    raiz.appendChild(el('p', { clase: 'gr-cargando' }, 'Abriendo…'));
    try {
      S.cat = await opc.pedir(`${opc.base}/api/graficas/redes/catalogo`);
      if (S.pieza) await leer();
      if (P !== S) return;
      if (que.version) {
        const v = todas().find(q => q.id === que.version);
        if (v) { S.pantalla = v.igual_que_original ? 'versiones' : 'detalle'; S.version = v.diseno; }
      }
      if (S.pantalla === 'plantillas') await leerPlantillas();
      if (S.pantalla === 'guardar') await prepararPlantilla();
    } catch (e) {
      if (P === S) { cerrar(); opc.toast(`No se ha podido abrir: ${e.message}`, true); }
      return;
    }
    if (P !== S) return;
    pintar(true);
    if (S.datos && S.datos.trabajo) seguir(S.datos.trabajo, null);
  }

  /** Tab da la vuelta dentro de la pantalla: no se va a la de detrás. */
  function encerrar(ev, caja) {
    if (ev.key !== 'Tab') return;
    const todos = [...caja.querySelectorAll('button, input, select, textarea, summary, [tabindex="0"]')].filter(n => !n.disabled && n.getClientRects().length);
    if (!todos.length) return;
    const i = todos.indexOf(document.activeElement), fin = todos.length - 1;
    if (!caja.contains(document.activeElement) || (ev.shiftKey ? i <= 0 : i === fin)) {
      ev.preventDefault();
      todos[ev.shiftKey ? fin : 0].focus();
    }
  }

  /** ¿Hay algo escrito que se perdería? */
  const hayEscrito = () => !!P && !P.trabajo && ((P.pantalla === 'plantillas' && Object.values(P.usar).some(u => u.tocado))
    || (P.pantalla === 'guardar' && !!P.guardando && P.guardando.tocado));
  const sePuedePerder = () => !hayEscrito() || window.confirm('¿Salir y perder lo que has escrito?');
  const salir = () => { if (sePuedePerder()) cerrar(); };

  /** Lo que hay que decir cuando acaba un trabajo, o null si ha ido bien -> {texto, mal}. */
  function comoAcabo(t) {
    const r = t.resultado || {};
    if (t.estado === 'error' && t.codigo !== 499) return { texto: `No se ha podido terminar: ${t.error}`, mal: true };
    if (t.codigo === 499 || r.cancelado) return { texto: 'Cancelado. Lo que ya estaba hecho se queda.', mal: false };
    if ((r.fallos || []).length) return { texto: `No ha salido todo. ${r.fallos.map(f => `${f.nombre}: ${f.error}`).join('; ')}`, mal: true };
    if ((r.tocadas || []).length) return { texto: `No he cambiado ${r.tocadas.join(' ni ')}: se acaba de retocar en otra ventana.`, mal: true };
    return null;
  }

  /** `sinFoco`: se cierra para abrir otra pantalla, no para volver a la lista. */
  function cerrar(sinFoco) {
    if (!P) return;
    const S = P;
    S.cerrada = true;
    clearTimeout(S.previa);
    if (S.parar) S.parar.abort();
    document.removeEventListener('keydown', S.teclas, true);
    S.raiz.remove();
    document.body.classList.remove('ce-abierto');
    P = null;
    if (!sinFoco && S.antes && S.antes !== document.body && S.antes.isConnected) S.antes.focus({ preventScroll: true });
    if (S.trabajo && !S.trabajo.cancelando) S.opc.toast('Se sigue haciendo aunque cierres: lo verás en la lista al terminar.');
    if (S.trabajo && S.trabajo.tid) S.opc.vigilar(S.trabajo.tid);
    if (S.opc.alCerrar) S.opc.alCerrar(S.cambio);
  }

  async function leer() {
    const S = P;
    const r = await S.opc.pedir(S.opc.api(S.cid, `/piezas/${S.pieza}/redes`));
    if (P !== S) return;
    ponerDatos(r);
  }

  function ponerDatos(r) {
    P.datos = r;
    P.pieza = r.id;
    if (!P.marcadas) P.marcadas = new Set(r.redes.sitios.length ? r.redes.sitios : P.cat.sitios.filter(s => !s.video).map(s => s.id));
  }

  const todas = () => (P.datos ? P.datos.redes.versiones.concat(P.datos.redes.sin_usar) : []);
  const sitio = id => P.cat.sitios.find(s => s.id === id);
  const sitiosDe = red => P.datos.redes.sitios.map(sitio).filter(s => s && s.red === red);
  const versionDe = diseno => P.datos.redes.versiones.find(v => v.diseno === diseno) || null;
  const esOriginal = diseno => diseno === P.datos.redes.diseno_original;

  function ir(pantalla, mas) {
    Object.assign(P, { pantalla, lamina: 0 }, mas);
    pintar(true);
  }

  /** Repinta la pantalla. `arriba`: es otra pantalla (sube y pone el foco en su título). */
  function pintar(arriba) {
    const S = P;
    if (!S) return;
    const antes = document.activeElement && S.raiz.contains(document.activeElement) ? document.activeElement.id : '';
    const y = S.raiz.scrollTop;
    const dibujo = { elegir, versiones, detalle, descargar, guardar: guardarPlantilla, plantillas }[S.pantalla]();
    S.raiz.replaceChildren(el('div', { clase: `gr-caja gr-p-${S.pantalla}` }, ...dibujo.filter(Boolean)));
    S.raiz.scrollTop = arriba ? 0 : y;
    const foco = (!arriba && antes && document.getElementById(antes)) || (arriba && S.raiz.querySelector('h2'));
    if (foco) foco.focus({ preventScroll: true });
    // en el móvil la fila de versiones no cabe: que se vea la que está abierta
    const actual = S.raiz.querySelector('.gr-hermanas [aria-pressed="true"]');
    if (actual) actual.parentElement.scrollLeft = actual.offsetLeft - actual.parentElement.offsetLeft - 40;
  }

  function cabecera(titulo, pista, atras) {
    return el('header', { clase: 'gr-cab' },
      atras ? boton('←', 'gr-atras', atras[1], { 'aria-label': atras[0], title: atras[0] }) : null,
      el('div', { clase: 'ce-crece' }, el('h2', { tabindex: '-1' }, titulo), pista ? el('p', { clase: 'gr-pista' }, pista) : null),
      boton('✕', 'gr-cerrar', salir, { 'aria-label': 'Cerrar', title: 'Cerrar (Esc)' }));
  }

  /* ---------------------------------------------------------------- elegir redes */

  function elegir() {
    const S = P, d = S.datos, ocupado = !!S.trabajo;
    const disenos = new Set([...S.marcadas].map(id => sitio(id).diseno));
    const casilla = s => el('label', { clase: 'gr-casilla' },
      el('input', { type: 'checkbox', id: `gr-${s.id}`, checked: S.marcadas.has(s.id), disabled: ocupado,
        onchange: ev => { S.marcadas[ev.target.checked ? 'add' : 'delete'](s.id); pintar(); } }),
      el('span', {}, s.nombre, el('small', {}, `${formatoDe(s.diseno).W}×${formatoDe(s.diseno).H}`
        + (esOriginal(s.diseno) ? ' · es tu original' : (S.cat.solo_portada.includes(s.diseno) && d.laminas > 1 ? ' · solo la portada' : '')))));
    const ya = d.redes.sitios.length > 0;
    const n = S.marcadas.size;
    return [
      cabecera('¿A qué redes va?', 'Marca dónde la quieres y salen sus versiones. Tu gráfica no cambia.', ya ? ['Volver a las versiones', () => ir('versiones')] : null),
      el('div', { clase: 'gr-dos' },
        el('section', { clase: 'gr-panel gr-la-original' }, marco(d.redes.diseno_original, urlDe(d.id, `${d.sello}-${d.cambiada}`), d.nombre),
          el('b', {}, d.nombre), el('span', { clase: 'gr-pista' }, d.medida + (d.laminas > 1 ? ` · ${d.laminas} imágenes` : ''))),
        el('section', { clase: 'gr-panel' },
          el('div', { clase: 'gr-redes' }, ...S.cat.redes.map(red => {
            const suyos = S.cat.sitios.filter(s => s.red === red);
            return el('fieldset', { clase: 'gr-red' }, el('legend', {}, red), ...suyos.filter(s => !s.video).map(casilla),
              el('div', { clase: 'gr-si-video' }, 'Si es para un vídeo'), ...suyos.filter(s => s.video).map(casilla));
          })),
          el('p', { clase: 'gr-cuenta', role: 'status' }, n ? `${plural(n, 'sitio', 'sitios')}, ${plural(disenos.size, 'diseño', 'diseños')}. Gratis.` : 'Marca al menos una.'),
          barra(),
          el('div', { clase: 'gr-botones' },
            boton(ocupado ? 'Adaptando…' : (ya ? 'Guardar y poner al día' : 'Adaptar a las redes'), 'ce-primario gr-adaptar', () => adaptar([...S.marcadas]), { disabled: !n || ocupado }),
            ocupado ? null : boton('Marcar todas', 'gr-todas', () => { S.cat.sitios.forEach(s => S.marcadas.add(s.id)); pintar(); })))),
    ];
  }

  function barra() {
    const T = P.trabajo;
    if (!T) return null;
    const relleno = el('div');
    relleno.style.width = `${T.total ? Math.round((T.hechas + 0.4) / T.total * 100) : 5}%`;
    return el('div', { clase: 'gr-progreso' }, el('div', { clase: 'gr-barra' }, relleno),
      el('p', { clase: 'gr-pista', role: 'status' }, T.cancelando ? 'Parando al acabar esta…'
        : (T.total ? `${Math.min(T.hechas + 1, T.total)} de ${T.total}${T.nombre ? `: ${T.nombre}` : ''}…` : 'Empezando…')),
      boton('Cancelar', 'gr-cancelar', cancelar, { disabled: !T.tid || T.cancelando }));
  }

  /** Lanza el trabajo de adaptar. `mas`: {rehacer, opciones}; `despues`: qué pantalla enseñar. */
  async function adaptar(sitios, mas, despues) {
    const S = P;
    if (S.trabajo) return;
    S.trabajo = { hechas: 0, total: 0, nombre: '' };
    pintar();
    try {
      const r = await S.opc.pedir(S.opc.api(S.cid, `/piezas/${S.pieza}/redes`), { method: 'POST', cuerpo: Object.assign({ sitios }, mas) });
      if (P !== S) { S.opc.vigilar(r.trabajo); return; }       // se cerró justo al pulsar
      S.trabajo = null;
      await seguir(r.trabajo, despues, S);
    } catch (e) {
      S.trabajo = null;
      if (P === S) { decir(`No se ha podido adaptar: ${e.message}`, true); pintar(); }
    }
  }

  /** Pregunta cómo va un trabajo hasta que acaba y vuelve a leer las versiones. */
  async function seguir(tid, despues, de) {
    const S = de || P;
    const T = S.trabajo = { tid, hechas: 0, total: 0, nombre: '' };
    if (P === S) pintar();
    let fallos = 0, fin = null;
    while (P === S) {
      let e;
      try {
        e = await S.opc.pedir(S.opc.api(S.cid, `/capas/trabajo/${tid}`));
        fallos = 0;
      } catch (fallo) {
        if (fallo.status === 404 || ++fallos > 8) { fin = { estado: 'error', error: 'se ha perdido el seguimiento (¿se reinició el servicio?). Lo que ya estaba hecho se queda: vuelve a pulsar «Adaptar»' }; break; }
        await esperar(1500);
        continue;
      }
      if (e.estado !== 'pintando') { fin = e; break; }
      if (e.hechas !== T.hechas || e.total !== T.total || e.nombre !== T.nombre) {
        Object.assign(T, { hechas: e.hechas, total: e.total, nombre: e.nombre });
        if (P === S) pintarBarra();
      }
      await esperar(500);
    }
    if (P !== S) return null;                               // se cerró: el servidor sigue
    S.trabajo = null;
    S.cambio = true;
    const r = fin.resultado || {}, dicho = comoAcabo(fin);
    if (dicho) decir(dicho.texto, dicho.mal);
    if (r.id) S.pieza = r.id;
    try {
      if (S.pieza) { S.marcadas = null; await leer(); }
    } catch (e) {
      if (P === S) { decir(e.message, true); cerrar(); }
      return null;
    }
    if (P !== S) return null;
    const listo = fin.estado === 'listo';
    const bien = listo && !dicho;
    if (bien && !despues) decir('Listas. La original sigue igual.');
    // solo se cambia de pantalla si se sigue donde se pulsó: lo demás puede tener algo a medio escribir
    if (despues) despues(bien, listo);
    else if (S.pantalla === 'elegir' && S.datos.redes.sitios.length && listo) ir('versiones');
    else if (S.pantalla !== 'guardar') pintar();
    return fin;
  }

  function pintarBarra() {
    const vieja = P.raiz.querySelector('.gr-progreso');
    const nueva = barra();
    if (vieja && nueva) {
      const conFoco = vieja.contains(document.activeElement);
      vieja.replaceWith(nueva);
      if (conFoco) nueva.querySelector('button').focus();
    }
  }

  async function cancelar() {
    const T = P.trabajo;
    if (!T || !T.tid || T.cancelando) return;
    T.cancelando = true;
    pintar();
    try { await P.opc.pedir(api(`/redes/trabajo/${T.tid}`), { method: 'DELETE' }); } catch (_) { /* ya había acabado */ }
  }

  /* ---------------------------------------------------------------- las versiones */

  function chapa(v) {
    const [clase, texto] = !v ? (P.datos.redes.original_antigua ? ['ojo', 'Con el Kit de antes'] : ['', 'Es la original']) : (v.estado === 'al_dia' && v.aceptado ? ['bien', 'La diste por buena'] : ESTADO[v.estado]);
    return el('span', { clase: `gr-chapa ${clase}` }, texto);
  }

  const hayQueActualizar = () => P.datos.redes.versiones.filter(v => v.estado === 'cambio' && !v.retocada).length;
  const actualizar = () => adaptar(P.datos.redes.sitios, { original: P.datos.redes.original_antigua }, bien => {
    if (bien) decir('Todo al día. Las que retocaste siguen como las dejaste.');
    if (P.pantalla !== 'guardar') pintar();
  });
  const botonActualizar = () => boton(!P.datos.redes.original_antigua ? 'Actualizar las que no retocaste'
    : (hayQueActualizar() ? 'Actualizar la original y las que no retocaste' : 'Ponerle el Kit de ahora'), 'gr-actualizar', actualizar, { disabled: !!P.trabajo });
  const DE_ANTES = 'Cambiaste el Kit y tu original sigue guardada con los colores, letras o logo de antes. Al actualizarla no cambia su diseño.';
  const faltan = n => `${n === 1 ? 'Falta' : 'Faltan'} ${plural(n, 'versión', 'versiones')} por hacer.`;

  function avisoDeCambio() {
    const viejas = P.datos.redes.versiones.filter(v => v.estado === 'cambio');
    const antigua = P.datos.redes.original_antigua, solas = hayQueActualizar();
    if (!viejas.length && !antigua) return null;
    return el('div', { clase: 'gr-nota ojo gr-nota-cambio' },
      antigua ? el('p', {}, DE_ANTES) : null,
      viejas.length ? el('p', {}, solas ? 'Cambiaste la original (o el Kit) después de hacer estas versiones.'
        : 'Cambiaste la original (o el Kit). Abre las que retocaste para decidir.') : null,
      solas || antigua ? botonActualizar() : null);
  }

  function versiones() {
    const S = P, d = S.datos;
    if (!d.redes.sitios.length && !d.redes.sin_usar.length) return elegir();
    const tarjeta = s => {
      const v = versionDe(s.diseno), original = esOriginal(s.diseno), falta = !v && !original;
      return el('button', { type: 'button', clase: 'gr-version', 'data-sitio': s.id, 'data-diseno': s.diseno, disabled: falta,
        onclick: () => ir('detalle', { version: s.diseno, sitio: s.id }) },
      marco(s.diseno, original ? urlDe(d.id, `${d.sello}-${d.cambiada}`) : (v ? urlDe(v.id, v.sello) : ''), `${s.red}, ${s.nombre}`),
      el('span', {}, s.nombre, el('small', {}, `${formatoDe(s.diseno).W}×${formatoDe(s.diseno).H}` + (v && v.laminas > 1 ? ` · ${v.laminas} imágenes` : ''))),
      falta ? el('span', { clase: 'gr-chapa ojo' }, 'Falta hacerla') : chapa(v));
    };
    return [
      cabecera(`${d.nombre}, en cada red`, 'Toca una para verla dentro de la app y retocarla.'),
      avisoDeCambio(), barra(),
      d.redes.faltan.length && !S.trabajo ? el('div', { clase: 'gr-nota ojo' }, el('p', {}, faltan(d.redes.faltan.length)),
        boton('Hacerlas', 'gr-hacerlas', () => adaptar(d.redes.sitios))) : null,
      ...S.cat.redes.map(red => {
        const suyos = sitiosDe(red);
        return suyos.length ? el('section', { clase: 'gr-grupo' }, el('h3', {}, red), el('div', { clase: 'gr-tira', tabindex: '0', role: 'group', 'aria-label': `Versiones de ${red}` }, ...suyos.map(tarjeta))) : null;
      }),
      sinUsar(),
      el('div', { clase: 'gr-botones gr-pie' },
        boton('Descargar por redes', 'ce-primario gr-ir-descargar', () => ir('descargar'), { disabled: !d.redes.sitios.length || !!S.trabajo }),
        boton('Cambiar las redes', 'gr-cambiar', () => { S.marcadas = null; ponerDatos(d); ir('elegir'); }),
        boton('Editar la original', 'gr-editar-original', () => editar(d.id), { disabled: !!S.trabajo }),
        boton('Guardar como plantilla', 'gr-ir-plantilla', irAGuardar)),
    ];
  }

  function sinUsar() {
    const lista = P.datos.redes.sin_usar;
    if (!lista.length) return null;
    return el('section', { clase: 'gr-grupo gr-sin-usar' }, el('h3', {}, 'Sin usar'),
      el('p', { clase: 'gr-pista' }, 'No salen en la descarga, pero no se han borrado.'),
      el('div', { clase: 'gr-tira' }, ...lista.map(v => el('div', { clase: 'gr-version' }, marco(v.diseno, urlDe(v.id, v.sello), v.nombre),
        el('span', {}, v.nombre, el('small', {}, v.igual_que_original ? 'Tu original ya tiene este tamaño' : 'Desmarcaste su red')),
        el('div', { clase: 'gr-botones' },
          v.igual_que_original ? boton('Usar como gráfica aparte', 'gr-aparte', () => editar(v.id, true), { disabled: !!P.trabajo }) : boton('Volver a usar', 'gr-volver-a-usar', () => adaptar(P.datos.redes.sitios.concat(P.cat.sitios.filter(s => s.diseno === v.diseno).map(s => s.id))), { disabled: !!P.trabajo }),
          boton('Borrar', 'ce-peligro gr-borrar-version', () => borrarVersion(v), { disabled: !!P.trabajo }))))));
  }

  async function borrarVersion(v) {
    const S = P;
    if (!window.confirm(`¿Borrar la versión «${v.nombre}»? No se puede deshacer.`)) return;
    try {
      await S.opc.pedir(api(`/piezas/${v.id}`), { method: 'DELETE' });
      S.cambio = true;
      S.marcadas = null;
      await leer();
      if (P === S) ir('versiones');
    } catch (e) { if (P === S) decir(e.message, true); }
  }

  /** Abre una pieza en el editor; al cerrarlo se vuelve aquí. */
  function editar(id, copia) {
    const S = P;
    const volver = { pantalla: S.pantalla === 'detalle' ? 'detalle' : 'versiones', pieza: S.datos.id, version: id === S.datos.id ? '' : id };
    S.opc.alCerrar = null;
    cerrar(true);
    S.opc.editar(id, volver, !!copia);
  }

  /* ---------------------------------------------------------------- una versión, de cerca */

  function detalle() {
    const S = P, d = S.datos, diseno = S.version, f = formatoDe(diseno);
    const v = esOriginal(diseno) ? null : versionDe(diseno) || d.redes.sin_usar.find(q => q.diseno === diseno) || null;
    if (!v && !esOriginal(diseno)) { S.pantalla = 'versiones'; return versiones(); }
    const s = sitio(S.sitio) || S.cat.sitios.find(q => q.diseno === diseno && d.redes.sitios.includes(q.id)) || S.cat.sitios.find(q => q.diseno === diseno);
    const pieza = v || { id: d.id, sello: `${d.sello}-${d.cambiada}`, laminas: d.laminas };
    const solo = S.cat.solo_portada.includes(diseno);
    const total = solo ? 1 : pieza.laminas || 1;
    S.lamina = Math.min(S.lamina, total - 1);
    const grande = marco(diseno, urlLamina(pieza, S.lamina), `${s.red}, ${s.nombre}`, { clase: 'gr-grande' });
    const puede = vistasDe(S.opc.catalogo, f);
    // el recorte del perfil es de la red que se está mirando: la de fotos y el feed de Facebook no lo tienen
    if (s.red === 'YouTube' || (s.red === 'Facebook' && diseno === 'v45')) puede.corte = false;
    grande.appendChild(encima(S.opc.catalogo, f, { app: puede.app && S.ver.app, zona: puede.zona && S.ver.zona, corte: puede.corte && S.ver.corte }));
    const alterna = (clave, texto) => (puede[clave] ? boton(texto, `gr-ver-${clave}`, () => { S.ver[clave] = !S.ver[clave]; pintar(); },
      { id: `gr-ver-${clave}`, 'aria-pressed': String(S.ver[clave]) }) : null);
    const orden = [...new Set(d.redes.sitios)].map(sitio);
    return [
      cabecera(`${s.red}: ${s.nombre.charAt(0).toLowerCase()}${s.nombre.slice(1)}`, d.nombre, ['Todas las versiones', () => ir('versiones')]),
      el('nav', { clase: 'gr-hermanas', 'aria-label': 'Las demás versiones' }, ...orden.map(q => boton(`${q.red} · ${q.nombre}`, '',
        () => ir('detalle', { version: q.diseno, sitio: q.id }), { 'aria-pressed': String(q.id === s.id), disabled: !esOriginal(q.diseno) && !versionDe(q.diseno) }))),
      el('div', { clase: 'gr-det' },
        el('div', { clase: 'gr-escena' },
          el('div', { clase: 'gr-botones' }, alterna('app', 'La app encima'), alterna('zona', 'Zona a evitar'), alterna('corte', 'Recorte del perfil')),
          grande,
          total > 1 ? el('div', { clase: 'gr-botones gr-paso' },
            boton('←', '', () => { S.lamina -= 1; pintar(); }, { id: 'gr-antes', 'aria-label': 'Imagen anterior', disabled: S.lamina === 0 }),
            el('span', {}, `${S.lamina + 1} de ${total}`),
            boton('→', '', () => { S.lamina += 1; pintar(); }, { id: 'gr-sigue', 'aria-label': 'Imagen siguiente', disabled: S.lamina === total - 1 })) : null),
        el('section', { clase: 'gr-panel' }, v ? panelVersion(v) : [chapa(null), el('p', {}, 'Este sitio usa tu gráfica tal cual: no hace falta otra versión.'),
          d.redes.original_antigua ? el('div', { clase: 'gr-nota ojo' }, el('p', {}, DE_ANTES), botonActualizar()) : null,
          boton('Editar la original', 'gr-editar-original', () => editar(d.id), { disabled: !!S.trabajo })], barra())),
    ];
  }

  function rehacer(v, opciones, pregunta) {
    if (v.retocada && !window.confirm(pregunta || 'Si la rehaces, pierdes tus retoques en esta versión. ¿Seguir?')) return;
    const sitios = P.datos.redes.sitios.some(id => sitio(id).diseno === v.diseno) ? P.datos.redes.sitios
      : P.datos.redes.sitios.concat(P.cat.sitios.filter(s => s.diseno === v.diseno).map(s => s.id));
    adaptar(sitios, { rehacer: [v.diseno], vistos: { [v.diseno]: v.sello }, opciones: opciones ? { [v.diseno]: opciones } : {} }, () => pintar());
  }

  async function aceptar(v, dicho) {
    const S = P;
    try {
      const r = await S.opc.pedir(api(`/piezas/${v.id}/redes/aceptar`), { method: 'POST', cuerpo: { huella: S.datos.redes.huella } });
      if (P !== S) return;
      S.cambio = true;
      ponerDatos(r);
      decir(dicho);
      pintar();
    } catch (e) {
      if (P !== S) return;
      decir(e.message, true);
      if (e.status !== 409) return;
      try { await leer(); if (P === S) pintar(); } catch (_) { /* ya se ha dicho */ }
    }
  }

  function panelVersion(v) {
    const S = P, ocupado = !!S.trabajo;
    const uno = [chapa(v)];
    if (v.estado === 'cambio' && v.retocada) {
      uno.push(el('div', { clase: 'gr-nota ojo' }, el('p', {}, 'Cambiaste la original (o el Kit) y esta la habías retocado. No se pisa sola. Si la rehaces, pierdes tus retoques.'),
        el('div', { clase: 'gr-botones' }, boton('Mantener la mía', 'gr-mantener', () => aceptar(v, 'Se queda como la dejaste.'), { disabled: ocupado }),
          boton('Rehacerla', 'gr-rehacer', () => rehacer(v), { disabled: ocupado }))));
    } else if (v.estado === 'cambio') {
      uno.push(el('div', { clase: 'gr-nota ojo' }, el('p', {}, 'Cambiaste la original (o el Kit) después de hacer esta versión.'),
        botonActualizar()));
    }
    if (v.avisos.length) {
      uno.push(el('div', { clase: 'gr-nota ojo gr-avisos' }, el('ul', {}, ...v.avisos.map(a => el('li', {}, a))),
        v.estado === 'revisala' ? boton('Está bien así', 'gr-esta-bien', () => aceptar(v, 'Vale, se queda así.'), { disabled: ocupado }) : null));
    } else if (v.estado === 'al_dia' && v.aceptado) {
      uno.push(el('p', { clase: 'gr-nota' }, 'Tenía avisos y la diste por buena. Si cambias la original, se vuelve a mirar.'));
    } else if (v.estado === 'al_dia') {
      uno.push(el('p', { clase: 'gr-nota bien' }, 'Los textos caben y nada queda debajo de la app. Si algo se pisa, ya era así en tu original.'));
    }
    if (v.movida) {
      uno.push(el('div', { clase: 'gr-nota' }, el('p', {}, v.colocacion ? 'Lleva tu colocación: todo junto y a la misma escala.' : 'En la original moviste textos a mano. Aquí uso la colocación del estilo.'),
        boton(v.colocacion ? 'Usar la del estilo' : 'Respetar mi colocación', 'gr-colocacion', () => rehacer(v, { colocacion: !v.colocacion }), { disabled: ocupado })));
    }
    if (v.estilo) {
      uno.push(el('div', { clase: 'gr-nota' }, el('p', {}, `Lleva el estilo «${nombreEstilo(v.estilo)}».`), boton('Volver a la mía', 'gr-quitar-estilo', () => rehacer(v, { estilo: null }), { disabled: ocupado })));
    } else if (v.a_mano) {
      const sel = el('select', { id: 'gr-estilo', 'aria-label': 'Estilo', disabled: ocupado }, ...S.opc.catalogo.plantillas.map(p => el('option', { value: String(p.n) }, p.nombre)));
      sel.value = '2';
      uno.push(el('div', { clase: 'gr-nota gr-pon-estilo' }, el('p', {}, 'La hiciste a mano: se ha movido entera, a la misma escala. Si no te convence aquí, ponle un estilo solo a esta versión.'),
        el('div', { clase: 'gr-botones' }, sel, boton('Ponerle ese estilo', 'gr-poner-estilo', () => rehacer(v, { estilo: parseInt(sel.value, 10) }), { disabled: ocupado }))));
    }
    uno.push(el('div', { clase: 'gr-botones' },
      boton('Retocar esta versión', 'ce-primario gr-retocar', () => editar(v.id), { disabled: ocupado }),
      v.retocada && v.estado === 'retocada' ? boton('Quitar mis retoques', 'gr-quitar-retoques', () => rehacer(v), { disabled: ocupado }) : null,
      v.laminas > 1 ? null : boton('Descargar JPG', 'gr-jpg', () => S.opc.descargar({ id: v.id, laminas: 1 }, 'jpg')),
      boton('Duplicarla aparte', 'gr-duplicar', () => editar(v.id, true), { disabled: ocupado, title: 'Una gráfica nueva y suelta a partir de esta versión' })));
    uno.push(el('p', { clase: 'gr-pista' }, 'Los retoques son solo de esta versión. Para cambiarlas todas, edita la original.'));
    if (v.diseno === 'red_tiktok') uno.push(el('p', { clase: 'gr-pista' }, 'TikTok no publica qué tapa: estas son las medidas más prudentes. En anuncios tapa más.'));
    return uno;
  }
  const nombreEstilo = n => (P.opc.catalogo.plantillas.find(p => p.n === n) || {}).nombre || `Estilo ${n}`;

  /* ---------------------------------------------------------------- descargar */

  function descargar() {
    const S = P, d = S.datos;
    const suyas = d.redes.sitios.map(sitio);
    const cuantas = s => { const v = versionDe(s.diseno); return S.cat.solo_portada.includes(s.diseno) ? 1 : (v ? v.laminas : d.laminas); };
    const total = suyas.reduce((n, s) => n + cuantas(s), 0);
    const viejas = d.redes.versiones.filter(v => v.estado === 'cambio').length;
    const conAvisos = d.redes.versiones.filter(v => v.estado === 'revisala' || (v.estado === 'retocada' && v.avisos.length)).length;
    const pasadas = suyas.filter(s => s.tope && cuantas(s) > s.tope);
    const porHacer = d.redes.faltan.length;
    return [
      cabecera('Un ZIP con una carpeta por red', `${plural(total, 'imagen', 'imágenes')} de «${d.nombre}» en JPG, más la descripción de cada imagen para personas ciegas y una hoja con dónde va cada cosa.`,
        ['Volver a las versiones', () => ir('versiones')]),
      d.redes.original_antigua ? el('div', { clase: 'gr-nota ojo' }, el('p', {}, DE_ANTES), botonActualizar()) : null,
      porHacer ? el('div', { clase: 'gr-nota ojo' }, el('p', {}, faltan(porHacer)), boton('Hacerlas', 'gr-hacerlas', () => adaptar(d.redes.sitios))) : null,
      viejas ? el('p', { clase: 'gr-nota ojo' }, `Hay ${plural(viejas, 'versión que no está al día', 'versiones que no están al día')} con la original: revísalas antes de bajar el ZIP.`) : null,
      conAvisos ? el('p', { clase: 'gr-nota ojo' }, `${plural(conAvisos, 'versión tiene', 'versiones tienen')} avisos de diseño: míralos en su ficha.`) : null,
      ...pasadas.map(s => el('p', { clase: 'gr-nota ojo' }, `${s.red} · ${s.nombre}: caben ${s.tope} imágenes y tienes ${cuantas(s)}.`)),
      el('section', { clase: 'gr-panel' }, el('ul', { clase: 'gr-arbol' }, ...S.cat.redes.map(red => {
        const q = suyas.filter(s => s.red === red);
        return q.length ? el('li', {}, el('h3', {}, red), el('ul', {}, ...q.map(s => el('li', {},
          el('code', {}, `${s.carpeta}/`), ` ${plural(cuantas(s), 'imagen', 'imágenes')} de ${formatoDe(s.diseno).W}×${formatoDe(s.diseno).H}`, el('small', {}, s.donde))))) : null;
      }), el('li', {}, el('code', {}, 'textos-alternativos.txt'), ' ', el('code', {}, 'LEEME.txt')))),
      el('div', { clase: 'gr-botones gr-pie' }, boton(S.bajando ? 'Preparando el ZIP…' : 'Descargar por redes (ZIP)', 'ce-primario gr-bajar', bajarZip, { disabled: !!porHacer || S.bajando || !!S.trabajo }), barra()),
    ];
  }

  async function bajarZip() {
    const S = P;
    if (S.bajando) return;
    S.bajando = true;
    pintar();
    try {
      const pases = S.opc.pases ? S.opc.pases() : '';
      const r = await fetch(api(`/piezas/${S.datos.id}/redes.zip`), { headers: pases ? { 'X-Estudio-Abiertos': pases } : {} });
      if (!r.ok) throw new Error(((await r.json().catch(() => ({}))).error) || `HTTP ${r.status}`);
      const nombre = ((r.headers.get('content-disposition') || '').match(/filename="?([^";]+)"?/) || [])[1] || 'redes.zip';
      const url = URL.createObjectURL(await r.blob());
      const enlace = el('a', { href: url, download: nombre });
      document.body.appendChild(enlace);
      enlace.click();
      enlace.remove();
      setTimeout(() => URL.revokeObjectURL(url), 30000);
    } catch (e) { S.opc.toast(`No se ha podido descargar: ${e.message}`, true); } finally {
      S.bajando = false;
      if (P === S) pintar();
    }
  }

  /* ================================================================ tus plantillas */

  async function prepararPlantilla() {
    const S = P;
    const r = await S.opc.pedir(api(`/piezas/${S.pieza}/textos`));
    if (P !== S) return;
    const titular = r.textos.filter(t => t.titular).map(t => t.clave);
    S.guardando = { textos: r.textos, conFoto: r.foto, nombre: r.nombre, cambian: new Set(titular.length ? titular : r.textos.slice(0, 1).map(t => t.clave)), foto: r.foto, laminas: r.laminas };
  }

  async function irAGuardar() {
    const S = P;
    try { await prepararPlantilla(); } catch (e) { if (P === S) decir(e.message, true); return; }
    if (P === S) ir('guardar');
  }

  const corto = t => { const u = String(t).split(/\s+/).join(' ').trim(); return u.length > 70 ? `${u.slice(0, 69)}…` : u; };

  function guardarPlantilla() {
    const S = P, g = S.guardando, d = S.datos;
    const bien = boton('Guardar plantilla', 'ce-primario gr-guardar-plantilla', async () => {
      bien.disabled = true;
      try {
        await S.opc.pedir(api('/plantillas'), { method: 'POST', cuerpo: { pieza: d.id, nombre: g.nombre.trim(), cambian: [...g.cambian], foto: g.foto } });
        if (P !== S) return;
        S.cambio = true;
        S.plantilla = '';
        await leerPlantillas();
        if (P !== S) return;
        decir('Guardada. Tu gráfica no ha cambiado.');
        ir('plantillas');
      } catch (e) { if (P === S) { decir(e.message, true); mira(); } }
    });
    const mira = () => { bien.disabled = !g.nombre.trim() || !(g.cambian.size || g.foto); };
    const casilla = (id, texto, puesta, alCambiar) => el('label', { clase: 'gr-casilla' },
      el('input', { type: 'checkbox', id, checked: puesta, onchange: ev => { alCambiar(ev.target.checked); mira(); } }), el('span', {}, texto));
    mira();
    return [
      cabecera('Guardar como plantilla', 'Marca lo que cambiarás cada vez. Lo demás se queda fijo.', d.redes.sitios.length ? ['Volver a las versiones', () => { if (sePuedePerder()) ir('versiones'); }] : null),
      el('div', { clase: 'gr-dos' },
        el('section', { clase: 'gr-panel gr-la-original' }, marco(d.redes.diseno_original, urlDe(d.id, `${d.sello}-${d.cambiada}`), d.nombre)),
        el('section', { clase: 'gr-panel' },
          el('label', { clase: 'gr-campo' }, el('span', {}, 'Nombre'), el('input', { type: 'text', id: 'gr-nombre', maxlength: '60', value: g.nombre, oninput: ev => { g.tocado = true; g.nombre = ev.target.value; mira(); } })),
          el('div', { clase: 'gr-lista-casillas' }, ...g.textos.map(t => casilla(`gr-t-${t.clave.replace(':', '-')}`,
            (g.laminas > 1 ? `Imagen ${t.lamina + 1}: ` : '') + `«${corto(t.txt)}»`, g.cambian.has(t.clave), si => { g.tocado = true; g.cambian[si ? 'add' : 'delete'](t.clave); })),
          g.conFoto ? casilla('gr-la-foto', 'La foto', g.foto, si => { g.tocado = true; g.foto = si; }) : null),
          el('p', { clase: 'gr-pista' }, 'Hace falta un nombre y algo que cambie. Guarda también lo que retocaste en cada red.'),
          el('div', { clase: 'gr-botones' }, bien, boton('Cancelar', '', () => (d.redes.sitios.length ? ir('versiones') : cerrar()))))),
    ];
  }

  async function leerPlantillas() {
    const S = P;
    const r = await S.opc.pedir(api('/plantillas'));
    if (P !== S) return;
    S.plantillas = r.plantillas;
    if (!S.plantillas.some(p => p.id === S.plantilla)) S.plantilla = (S.plantillas[0] || {}).id || '';
  }

  function usoDe(p) {
    return P.usar[p.id] || (P.usar[p.id] = { textos: Object.fromEntries(p.cambian.map(t => [t.clave, t.txt])), foto: p.foto_src, encuadre: Object.assign({}, p.encuadre || { x: 50, y: 50, zoom: 1 }), tocado: false });
  }

  function plantillas() {
    const S = P;
    const p = (S.plantillas || []).find(q => q.id === S.plantilla);
    if (!p) {
      return [cabecera('Tus plantillas', ''), el('section', { clase: 'gr-panel' }, el('p', {}, 'Todavía no hay plantillas. En la lista de gráficas, pulsa «Guardar como plantilla» en la que te guste.'),
        boton('Ir a mis gráficas', 'ce-primario', cerrar))];
    }
    const u = usoDe(p), ocupado = !!S.trabajo;
    const falta = el('p', { clase: 'gr-nota ojo gr-falta', role: 'status' }, 'Escribe el titular para poder crearla.');
    const crear = boton('Crear la gráfica', 'gr-crear', () => crearConPlantilla(p, []));
    const crearTodo = boton(ocupado ? 'Creando…' : 'Crear y adaptar a las redes', 'ce-primario gr-crear-todo', () => crearConPlantilla(p, S.cat.sitios.filter(s => !s.video).map(s => s.id)));
    const mira = () => {
      const vacio = p.cambian.some(t => t.titular && !u.textos[t.clave].trim());
      falta.hidden = !vacio;
      crear.disabled = crearTodo.disabled = vacio || ocupado;
      return !vacio;
    };
    const tocar = () => {
      u.tocado = true;
      mira();
      // lo que se ve ya no es lo que hay escrito: se dice al momento, no al repintar
      for (const m of S.raiz.querySelectorAll('.gr-previas .gr-marco')) m.classList.add('vieja');
      for (const c of S.raiz.querySelectorAll('.gr-previas .gr-chapa')) { c.className = 'gr-chapa'; c.textContent = 'Pintando…'; }
      programarPrevias(p);
    };
    const campos = p.cambian.map((t, i) => {
      const a = el('textarea', { id: `gr-campo-${i}`, rows: '2', maxlength: '400', disabled: ocupado });
      a.value = u.textos[t.clave];
      a.addEventListener('input', () => { u.textos[t.clave] = a.value; tocar(); });
      return el('label', { clase: 'gr-campo' }, el('span', {}, (p.laminas > 1 ? `Imagen ${t.lamina + 1}. ` : '') + (t.titular ? 'Titular' : `En lugar de «${corto(t.txt)}» (vacío, no sale)`)), a);
    });
    mira();
    programarPrevias(p, true);
    return [
      cabecera('Tus plantillas', 'Solo cambias el texto y la foto. Usan los colores y la letra del Kit de hoy.'),
      el('div', { clase: 'gr-plantillas' }, ...S.plantillas.map(q => el('button', { type: 'button', clase: 'gr-plantilla', 'data-plantilla': q.id, 'aria-pressed': String(q.id === p.id), disabled: ocupado,
        onclick: () => { S.plantilla = q.id; pintar(); } }, marco(q.formato, api(`/plantillas/${q.id}/miniatura.jpg?v=${encodeURIComponent(q.creada)}`), ''), el('span', {}, q.nombre)))),
      el('div', { clase: 'gr-dos gr-dos-ancho' },
        el('section', { clase: 'gr-panel' }, ...campos, p.foto ? fotoDePlantilla(p, u, tocar) : null,
          p.fijos.length || !p.foto ? el('p', { clase: 'gr-pista' }, `Se queda fijo: ${p.fijos.map(t => `«${corto(t)}»`).concat(p.foto ? [] : ['la imagen']).join(', ')}.`) : null,
          falta, barra(), el('div', { clase: 'gr-botones' }, crearTodo, crear),
          el('div', { clase: 'gr-botones gr-gestion' }, boton('Cambiar el nombre', 'gr-renombrar', () => renombrar(p), { disabled: ocupado }), boton('Borrar esta plantilla', 'ce-peligro gr-borrar-plantilla', () => borrarPlantilla(p), { disabled: ocupado }))),
        el('section', { clase: 'gr-panel' }, el('h3', {}, 'Así sale en cada red'), el('div', { clase: 'gr-tira gr-previas', id: 'gr-previas' }, ...disenosDePrevia(p).map(d => cajaPrevia(p, u, d))),
          el('p', { clase: 'gr-pista' }, 'Lo que retocaste en cada red al guardarla se respeta. Si aquí cambias la foto o su encuadre, vale para todas.'))),
    ];
  }

  const disenosDePrevia = p => [...new Set([p.formato, 'v45', 'h916', 'red_tiktok', 'red_comunidad'])];
  const firmaDeUso = u => JSON.stringify([u.textos, u.foto, u.encuadre]);

  function cajaPrevia(p, u, d) {
    const hecha = (u.previas || {})[d];
    const m = marco(d, '', '');
    if (hecha) m.querySelector('img').src = hecha.img;
    m.classList.toggle('vieja', !hecha || hecha.firma !== firmaDeUso(u));
    const nombre = d === p.formato && !P.cat.nombres[d] ? formatoDe(d).nombre : (d === 'v45' ? 'Instagram y Facebook' : P.cat.nombres[d]);
    const mal = hecha && hecha.avisos.length;
    return el('div', { clase: 'gr-version', 'data-previa': d }, m, el('span', {}, nombre),
      el('span', { clase: `gr-chapa ${hecha ? (mal ? 'ojo' : 'bien') : ''}`, title: mal ? hecha.avisos.join(' ') : null }, hecha ? (mal ? 'Revísala' : 'Bien') : 'Pintando…'),
      mal ? el('small', { clase: 'gr-pista' }, hecha.avisos[0]) : null);
  }

  /** Vuelve a pintar las vistas tras una pausa (se piden de una en una; lo que venía en camino se corta). */
  function programarPrevias(p, ya) {
    const S = P;
    clearTimeout(S.previa);
    if (S.trabajo) return;
    S.previa = setTimeout(() => pedirPrevias(p), ya ? 30 : 800);
  }

  async function pedirPrevias(p) {
    const S = P;
    if (!S || S.pantalla !== 'plantillas' || S.plantilla !== p.id) return;
    const u = usoDe(p), firma = firmaDeUso(u);
    if (p.cambian.some(t => t.titular && !u.textos[t.clave].trim())) return;
    if (S.parar) S.parar.abort();
    const parar = S.parar = new AbortController();
    u.previas = u.previas || {};
    for (const d of disenosDePrevia(p)) {
      if ((u.previas[d] || {}).firma === firma) continue;
      try {
        const r = await S.opc.pedir(api(`/plantillas/${p.id}/vista`), { method: 'POST', signal: parar.signal,
          cuerpo: { textos: u.textos, foto: u.foto, encuadre: u.encuadre, diseno: d === p.formato ? '' : d } });
        if (P !== S || parar.signal.aborted) return;
        u.previas[d] = { img: r.img, avisos: r.avisos, firma };
        const vieja = S.raiz.querySelector(`[data-previa="${d}"]`);
        if (vieja) vieja.replaceWith(cajaPrevia(p, u, d));
      } catch (e) {
        if (P !== S || parar.signal.aborted || e.name === 'AbortError') return;
        const mal = S.raiz.querySelector(`[data-previa="${d}"] .gr-chapa`);
        if (mal) { mal.textContent = 'No se ha podido pintar'; mal.title = e.message; mal.className = 'gr-chapa ojo'; }
      }
    }
  }

  /** La foto: subir, una de tus vídeos, y tocar lo importante para encuadrarla. */
  function fotoDePlantilla(p, u, tocar) {
    const S = P, o = S.opc;
    const url = u.foto ? api(`/imagen/${encodeURIComponent(u.foto)}`) : '';
    const punto = el('span', { clase: 'gr-punto' });
    const poner = () => { punto.style.left = `${u.encuadre.x}%`; punto.style.top = `${u.encuadre.y}%`; };
    const img = el('img', { alt: 'La foto' });
    if (url) comoDatos(url).then(dato => { img.src = dato; }).catch(() => {});
    const lim = n => Math.max(0, Math.min(100, Math.round(n)));
    const mover = (x, y) => { u.encuadre = Object.assign({}, u.encuadre, { x: lim(x), y: lim(y) }); poner(); };
    const foco = el('button', { type: 'button', clase: 'gr-foco', id: 'gr-foco', 'aria-label': 'Lo importante de la foto: tócalo, o usa las flechas' }, img, punto);
    const donde = ev => { const r = foco.getBoundingClientRect(); mover((ev.clientX - r.left) / r.width * 100, (ev.clientY - r.top) / r.height * 100); };
    foco.addEventListener('pointerdown', ev => { foco.setPointerCapture(ev.pointerId); donde(ev); });
    foco.addEventListener('pointermove', ev => { if (ev.buttons) donde(ev); });
    foco.addEventListener('pointerup', () => tocar());
    foco.addEventListener('keydown', ev => {
      const m = { ArrowLeft: [-5, 0], ArrowRight: [5, 0], ArrowUp: [0, -5], ArrowDown: [0, 5] }[ev.key];
      if (m) { ev.preventDefault(); mover(u.encuadre.x + m[0], u.encuadre.y + m[1]); tocar(); }
    });
    poner();
    const ponerFoto = nombre => { u.foto = nombre; u.encuadre = { x: 50, y: 50, zoom: 1 }; u.tocado = true; pintar(); };
    const conFallo = async (dicho, fn) => {
      decir(dicho);
      try { const r = await fn(); if (P === S) ponerFoto(r.nombre); } catch (e) { if (P === S) decir(`No se ha podido: ${e.message}`, true); }
    };
    const sube = el('input', { type: 'file', accept: 'image/png,image/jpeg,image/webp', clase: 'ce-oculto', id: 'gr-subir', onchange: ev => {
      const f = ev.target.files[0];
      ev.target.value = '';
      if (!f) return;
      conFallo('Subiendo la foto…', () => { const c = new FormData(); c.append('imagen', f); return o.pedir(api('/imagen'), { method: 'POST', cuerpo: c }); });
    } });
    const videos = typeof o.videos === 'function' ? o.videos() : [];
    const rejilla = el('div', { clase: 'gr-planos' });
    const deVideo = videos.length ? el('details', { clase: 'gr-de-video' }, el('summary', {}, 'O una imagen de tus vídeos (gratis)'),
      el('select', { id: 'gr-video', 'aria-label': 'De qué vídeo', onchange: ev => verPlanos(ev.target.value) }, el('option', { value: '' }, 'Elige un vídeo…'), ...videos.map(v => el('option', { value: v.id }, v.nombre || v.id))), rejilla) : null;
    const verPlanos = async pid => {
      rejilla.replaceChildren(el('span', { clase: 'gr-pista' }, pid ? 'Buscando sus imágenes…' : ''));
      if (!pid) return;
      let planos;
      try { planos = await o.planos(pid); } catch (e) { rejilla.replaceChildren(el('span', { clase: 'gr-pista' }, `No se han podido leer: ${e.message}`)); return; }
      rejilla.replaceChildren(...(planos.length ? planos.map(pl => {
        const m = el('img', { alt: pl.texto || 'Imagen del vídeo' });
        o.miniatura(m, pid, pl.sid);
        return el('button', { type: 'button', clase: 'gr-plano', title: pl.texto || '', onclick: () => conFallo('Copiando la imagen del vídeo…', () => o.pedir(api('/imagen/de-plano'), { method: 'POST', cuerpo: { pid, sid: pl.sid } })) }, m);
      }) : [el('span', { clase: 'gr-pista' }, 'Este vídeo aún no tiene imágenes.')]));
    };
    return el('div', { clase: 'gr-foto' }, el('p', { clase: 'gr-pista' }, 'La foto. Toca lo importante para que se vea en todas.'), foco,
      el('div', { clase: 'gr-botones' }, sube, boton('Subir otra foto', 'gr-subir-foto', () => sube.click()),
        u.foto !== p.foto_src ? boton('La de la plantilla', '', () => { u.foto = p.foto_src; u.encuadre = Object.assign({}, p.encuadre); pintar(); }) : null), deVideo);
  }

  async function crearConPlantilla(p, sitios) {
    const S = P, u = usoDe(p);
    if (S.trabajo) return;
    if (S.parar) S.parar.abort();
    clearTimeout(S.previa);
    S.trabajo = { hechas: 0, total: 0, nombre: '' };
    pintar();
    S.pieza = '';
    try {
      const r = await S.opc.pedir(api(`/plantillas/${p.id}/crear`), { method: 'POST', cuerpo: { textos: u.textos, foto: u.foto, encuadre: u.encuadre, sitios } });
      if (P !== S) { S.opc.vigilar(r.trabajo); return; }
      await seguir(r.trabajo, (bien, listo) => {
        if (!S.pieza) { pintar(); return; }
        delete S.usar[p.id];
        if (sitios.length) {
          if (bien) decir('Creada, con sus versiones.'); else decir('Tu gráfica está creada, pero faltan versiones: pulsa «Hacerlas».', true);
          ir('versiones');
          return;
        }
        if (listo) { decir('Creada: está en tus gráficas.'); editar(S.pieza); }
      }, S);
    } catch (e) {
      S.trabajo = null;
      if (P === S) { decir(`No se ha podido crear: ${e.message}`, true); pintar(); }
    }
  }

  async function renombrar(p) {
    const S = P;
    const nombre = window.prompt('Nombre de la plantilla', p.nombre);
    if (nombre === null || !nombre.trim()) return;
    try { await S.opc.pedir(api(`/plantillas/${p.id}`), { method: 'PUT', cuerpo: { nombre } }); await leerPlantillas(); if (P === S) pintar(); } catch (e) { if (P === S) decir(e.message, true); }
  }

  async function borrarPlantilla(p) {
    const S = P;
    if (!window.confirm(`¿Borrar la plantilla «${p.nombre}»? Las gráficas que hiciste con ella se quedan.`)) return;
    try { await S.opc.pedir(api(`/plantillas/${p.id}`), { method: 'DELETE' }); S.plantilla = ''; await leerPlantillas(); if (P === S) { decir('Borrada.'); pintar(); } } catch (e) { if (P === S) decir(e.message, true); }
  }

  /* ================================================================ borrar una original con versiones */

  /** -> 'soltar', 'borrar' o '' (cancelar). */
  function preguntarBorrar(nombre, cuantas) {
    return new Promise(ok => {
      const fin = que => { document.removeEventListener('keydown', teclas, true); capa.remove(); if (antes && antes.isConnected) antes.focus({ preventScroll: true }); ok(que); };
      const antes = document.activeElement;
      const teclas = ev => { if (ev.key === 'Escape') { ev.preventDefault(); ev.stopPropagation(); fin(''); } encerrar(ev, capa); };
      const capa = el('div', { clase: 'ce-modal gr-borrar', role: 'dialog', 'aria-modal': 'true', 'aria-label': `Borrar ${nombre}` },
        el('div', { clase: 'ce-modal-cuerpo' }, el('h2', {}, `¿Borrar «${nombre}»?`),
          el('p', {}, `Tiene ${plural(cuantas, 'versión para otra red', 'versiones para otras redes')}. No se puede deshacer.`),
          el('div', { clase: 'gr-botones' }, boton('Borrar solo esta', 'gr-solo-esta', () => fin('soltar'), { title: 'Sus versiones se quedan como gráficas sueltas' }),
            boton('Borrar todo', 'ce-peligro gr-borrar-todo', () => fin('borrar')), boton('Cancelar', 'gr-no-borrar', () => fin(''))),
          el('p', { clase: 'gr-pista' }, 'Con «Borrar solo esta», sus versiones se quedan en la lista como gráficas sueltas.')));
      capa.addEventListener('pointerdown', ev => { if (ev.target === capa) fin(''); });
      document.addEventListener('keydown', teclas, true);
      document.body.appendChild(capa);
      capa.querySelector('.gr-no-borrar').focus();
    });
  }

  window.GraficasRedes = { abrir, encima, vistasDe, preguntarBorrar, comoAcabo, _estado: () => P };
}());

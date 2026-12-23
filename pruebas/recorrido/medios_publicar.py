"""Recorrido de la rama medios-publicar (23-12-2026): los fallos medios y leves de
Publicar, Configuración y la página del móvil que se ven en la pantalla (informes
B y E de la revisión del 22-12). Upload-Post va simulado: nada sale ni se paga."""
import datetime as dt
import json
import os
import time

from prueba_recorrido import (  # noqa: F401
    Pagina, escenario, ok, _paso_ficha, _panel_casa, _red_ficha)


def _preparar(api, pid, redes=("tiktok", "instagram")):
    api.libre(pid)
    _r, f = api.get(f"/api/publicar/videos/{pid}")
    cid = f.get("cliente") or "_sin"
    api.post(f"/api/publicar/proyectos/{cid}/perfil", {})
    api.post(f"/api/publicar/proyectos/{cid}/conectar",
             {"redes": ["tiktok", "instagram", "youtube", "facebook", "x"]})
    api.post(f"/api/publicar/proyectos/{cid}/cuentas")
    api.put(f"/api/publicar/videos/{pid}", {"redes": list(redes), "textos": {
        r: {"descripcion": f"Texto de {r}"} for r in redes}})
    return cid


def _ficha(api, pid):
    return api.get(f"/api/publicar/videos/{pid}")[1]


def _abrir(pg, pid):
    pg.js(f"abrirPublicarVideo('{pid}');")
    return pg.esperar(".pasos-publicar .paso-carril", segundos=20)


@escenario
def medios_publicar_redes_y_textos(navegador, datos):
    """E1b, B1/E2b, B2 y E3b: lo que se marca y se escribe es lo que se manda."""
    api, pid = datos["api"], datos["video"]
    _preparar(api, pid, ("tiktok",))
    pg = Pagina(navegador, datos, nombre="medios: redes y textos")
    ruta = f"**/api/publicar/videos/{pid}"
    try:
        ok(_abrir(pg, pid), "la ficha del vídeo")

        # E1b: dos casillas seguidas, con el servidor lento
        _paso_ficha(pg, "redes")

        def lento(r):
            if r.request.method == "PUT":
                time.sleep(0.7)
            r.continue_()
        pg.p.route(ruta, lento)
        pg.p.evaluate("""() => { for (const r of ['instagram', 'facebook'])
          [...document.querySelectorAll('.tarjeta-red-publicar')].find(t => t.textContent.includes(NOMBRES_RED[r])).querySelector('input').click(); }""")
        pg.p.wait_for_timeout(3500)
        pg.p.unroute_all(behavior="ignoreErrors")
        quedan = set(_ficha(api, pid)["redes"])
        ok(quedan == {"tiktok", "instagram", "facebook"}, f"dos redes marcadas deprisa: se guardan las dos ({sorted(quedan)})")
        marcadas = pg.p.evaluate("() => [...document.querySelectorAll('.tarjeta-red-publicar input[type=checkbox]:checked')].length")
        ok(marcadas == 3, f"y la pantalla enseña las tres ({marcadas})")
        api.put(f"/api/publicar/videos/{pid}", {"redes": ["tiktok"]})

        # B1: con el guardado roto, «Programar» no manda el texto viejo
        _abrir(pg, pid)
        _red_ficha(pg, "tiktok")
        mandados = []
        pg.p.route(ruta, lambda r: r.fulfill(status=500, json={"error": "disco lleno"})
                   if r.request.method == "PUT" else r.continue_())
        pg.p.route(f"{ruta}/enviar", lambda r: (mandados.append(1), r.continue_()))
        pg.p.locator('.texto-red[data-red="tiktok"] textarea').first.fill("El texto NUEVO")
        pg.p.wait_for_timeout(2500)
        ok(pg.visible(".barra-publicar", "no se han guardado"), "la barra dice que lo último no se guardó")
        pg.captura("medios_barra_sin_guardar", entera=False)
        pg.p.locator(".barra-publicar button.principal").first.click()
        _panel_casa(pg, segundos=4)
        pg.p.wait_for_timeout(1200)
        ok(not mandados, "y al programar NO se manda nada con el texto viejo")
        ok(pg.visible("#toast", "No se ha enviado nada"), "y lo dice")
        ok(pg.p.locator('.texto-red[data-red="tiktok"] textarea').first.input_value() == "El texto NUEVO",
           "sin perder lo escrito")
        pg.p.unroute_all(behavior="ignoreErrors")

        # B2: «Cancelar = ver lo nuevo» enseña lo nuevo y no envía
        api.put(f"/api/publicar/videos/{pid}", {"textos": {"tiktok": {"descripcion": "Lo del móvil"}}})
        pg.p.route(f"{ruta}/enviar", lambda r: (mandados.append(1), r.continue_()))
        pg.p.evaluate("() => { window.confirm = t => { window.__pregunta = t; return false; }; }")
        pg.p.locator('.texto-red[data-red="tiktok"] textarea').first.fill("Lo del ordenador")
        pg.p.wait_for_timeout(200)
        pg.p.locator(".barra-publicar button.principal").first.click()
        _panel_casa(pg, segundos=4)
        pg.p.wait_for_timeout(2500)
        ok("otro sitio" in (pg.p.evaluate("() => window.__pregunta || ''")), "avisa de que se cambió en otro sitio")
        ok(not mandados, "con «ver lo nuevo» no se manda nada todavía")
        visto = pg.p.locator('.texto-red[data-red="tiktok"] textarea').first.input_value()
        ok(visto == "Lo del móvil", f"y en el campo está lo nuevo ({visto!r})")
        ok(_ficha(api, pid)["textos"]["tiktok"]["descripcion"] == "Lo del móvil", "que sigue guardado")
        pg.p.unroute_all(behavior="ignoreErrors")

        # E3b: el contador, y el texto entero aunque se pase
        api.put(f"/api/publicar/videos/{pid}", {"redes": ["x"], "textos": {"x": {"descripcion": "Corto"}}})
        _abrir(pg, pid)
        _red_ficha(pg, "x")
        ok(pg.visible('.contador-texto[data-contador="x"]'), "cada red dice cuánto ocupa su texto")
        ok(not pg.visible(".contador-texto.pasado"), "sin rojo si cabe")
        largo = "una palabra más " * 30 + "FIN"
        pg.p.locator('.texto-red[data-red="x"] textarea').first.fill(largo)
        pg.p.wait_for_timeout(2500)
        ok(pg.esperar(".contador-texto.pasado", segundos=5), "al pasarse, el contador se pone en rojo")
        ok(_ficha(api, pid)["textos"]["x"]["descripcion"] == largo, "y se guarda entero, con su final")
        pg.captura("medios_contador", entera=False)
        pg.sin_errores("redes y textos deprisa")
    finally:
        pg.p.unroute_all(behavior="ignoreErrors")
        api.put(f"/api/publicar/videos/{pid}", {"redes": ["tiktok"]})
        pg.cerrar()


@escenario
def medios_publicar_envios_y_barra(navegador, datos):
    """B3, E5b, E6b, E9b y E12b, a 1300 px y en el móvil."""
    api, pid = datos["api"], datos["video"]
    _preparar(api, pid)
    ruta_ficha = os.path.join(datos["proyectos"], "_sistema", "publicar", "videos", f"{pid}.json")
    with open(ruta_ficha, encoding="utf-8") as fh:
        original = fh.read()
    hoy = dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    d = json.loads(original)
    d["envios"] = [{"id": f"cm_{r}", "red": r, "lote": "lote_cm", "estado": "comprobar", "modo": "ahora",
                    "cuando": hoy, "creado": hoy, "error": "no contestó"} for r in ("tiktok", "instagram")]
    with open(ruta_ficha, "w", encoding="utf-8") as fh:
        json.dump(d, fh)
    pg = Pagina(navegador, datos, nombre="medios: envíos y barra")
    try:
        # B3: la pregunta nombra TODAS las redes que se mandan
        _abrir(pg, pid)
        _paso_ficha(pg, "envios")
        pg.p.locator("#modulo button:visible", has_text="Reintentar").first.click()
        texto = _panel_casa(pg, aceptar=False)
        ok("TikTok" in texto and "Instagram" in texto and "se mandan juntas" in texto,
           f"«Reintentar» dice todas las redes que salen ({texto[:80]!r})")

        # E9b: «Atrás» cierra la ventana de encima, no la pantalla de debajo
        pg.p.locator("#modulo button:visible", has_text="Reintentar").first.click()
        ok(pg.esperar(".capa-dialogo", segundos=5), "una pregunta abierta")
        pg.p.evaluate("() => history.back()")
        pg.p.wait_for_timeout(1300)
        donde = pg.p.evaluate("() => [location.href, MODULOS.actual, PUB.seccion, history.length, !!document.querySelector('.capa-dialogo')]")
        ok(not donde[4] and pg.visible(".pasos-publicar"),
           f"«Atrás» cierra la pregunta y deja la ficha donde estaba ({donde})")

        with open(ruta_ficha, "w", encoding="utf-8") as fh:
            json.dump(dict(d, envios=[]), fh)

        # E5b: una hora que ya pasó se dice antes de pulsar
        _abrir(pg, pid)
        pg.js("PUB.modoEnvio = 'programar'; PUB.cuandoEnvio = '2026-01-02T10:00'; pintarModulo();")
        ok(pg.esperar(".barra-publicar .texto-estado", "ya pasó", 5), "la barra dice que esa hora ya pasó")
        ok(pg.p.locator(".barra-publicar button.principal").first.is_disabled(), "y no deja programar para entonces")

        # E12b: el motivo, en su línea
        for ancho, alto in ((1300, 850), (390, 844)):
            pg.p.set_viewport_size({"width": ancho, "height": alto})
            pg.js("pintarModulo();")
            pg.p.wait_for_timeout(500)
            m = pg.p.evaluate("""() => { const b = document.querySelector('.barra-publicar'), t = b.querySelector('.texto-estado');
              return { alto: b.offsetHeight, corta: t.scrollWidth > t.clientWidth + 1 && getComputedStyle(t).whiteSpace === 'nowrap' }; }""")
            ok(m["alto"] <= 150 and not m["corta"], f"a {ancho} px el motivo se lee entero y la barra no crece ({m})")
            pg.captura(f"medios_barra_{ancho}", entera=False)
            tapa = pg.p.evaluate("""() => { const a = document.querySelector('.burbuja-asistente').getBoundingClientRect(),
              b = document.querySelector('.barra-publicar button.principal').getBoundingClientRect();
              return !(a.right <= b.left || a.left >= b.right || a.bottom <= b.top || a.top >= b.bottom); }""")
            ok(not tapa, f"y a {ancho} px la burbuja del asistente no tapa su botón")
        y = pg.p.evaluate("() => { document.querySelector('#modulo').scrollTop = 0; window.scrollTo(0, 0); return Math.round(document.querySelector('.cab-paso-publicar').getBoundingClientRect().top); }")
        ok(y < 520, f"en el móvil, el contenido del paso empieza antes de media pantalla ({y} px)")
        pg.p.set_viewport_size({"width": 1300, "height": 850})

        # E6b: la segunda vez que se deja esperando, se dice; y se puede cancelar
        cuando = (dt.datetime.now() + dt.timedelta(days=3)).strftime("%Y-%m-%dT10:00")
        api.post(f"/api/publicar/videos/{pid}/enviar", {"redes": ["tiktok"], "modo": "pendiente",
                                                         "cuando": cuando, "confirmado": True})
        r, e = api.post(f"/api/publicar/videos/{pid}/enviar", {"redes": ["tiktok"], "modo": "pendiente",
                                                                "cuando": cuando, "confirmado": True, "repetir": True})
        ok(r.status_code == 409 and "esperando tu OK" in json.dumps(e, ensure_ascii=False), "no se deja esperando dos veces")
        pg.js("irASeccionPublicar('cola');")
        boton = ".franja-necesitan button"
        ok(pg.esperar(boton, "Ver", 15), "sale en «Te necesitan»")
        if not pg.visible(boton, "Cancelar"):
            pg.pulsar(boton, "Ver")
        ok(pg.esperar(boton, "Cancelar", 5), "lo que espera tu OK se puede cancelar desde ahí")
        pg.p.locator(f"{boton}:visible", has_text="Cancelar").first.click()
        _panel_casa(pg)
        pg.p.wait_for_timeout(1000)
        ok(not [x for x in _ficha(api, pid)["envios"] if x["estado"] == "espera_ok"], "y se cancela")
        pg.sin_errores("envíos y barra")
    finally:
        with open(ruta_ficha, "w", encoding="utf-8") as fh:
            fh.write(original)
        pg.cerrar()


@escenario
def medios_configuracion_y_guia(navegador, datos):
    """E22b, E14b, E9b y E15b en Configuración."""
    pg = Pagina(navegador, datos, nombre="medios: configuración")
    try:
        pg.js("await abrirConfig();" if pg.p.evaluate("() => typeof abrirConfig === 'function'") else "conmutarConfig(true);")
        ok(pg.esperar("#config input[type=password]", segundos=15), "Configuración, con sus claves")
        pg.p.wait_for_timeout(1500)
        campos = pg.p.locator("#config input[type=password]:visible")
        campos.first.fill("sk-a-medio-pegar")
        pg.js("pintarConfig();")
        pg.p.wait_for_timeout(500)
        ok(campos.first.input_value() == "sk-a-medio-pegar", "una clave a medio pegar sigue ahí cuando la pantalla se repinta")
        pg.p.wait_for_timeout(300)
        ok(not pg.visible(".burbuja-asistente"), "con Configuración abierta la burbuja no tapa botones, tampoco en el ordenador")
        pg.captura("medios_config", entera=False)
        pg.p.evaluate("() => history.back()")
        pg.p.wait_for_timeout(1300)
        ok(pg.p.evaluate("() => document.querySelector('#config').classList.contains('plegado')"), "«Atrás» cierra Configuración")
        ok(pg.visible(".burbuja-asistente"), "y la burbuja vuelve")
        r, d = datos["api"].put("/api/ajustes", {"revisor_max_imagenes": 9999})
        ok("revisor_max" not in json.dumps(d) if r.status_code >= 400 else True,
           "un tope fuera de rango se explica con el nombre de la pantalla")
        pg.sin_errores("Configuración")
    finally:
        pg.cerrar()


@escenario
def medios_movil_del_piloto(navegador, datos):
    """B10: las redes marcadas y sin guardar se avisan antes de «Publicar así»."""
    pg = Pagina(navegador, datos, nombre="medios: aprobar")
    try:
        mandados = []
        pg.p.route("**/api/aprobar/**", lambda r: (mandados.append(r.request.url) if r.request.method == "POST" else None,
                                                   r.fulfill(status=404, json={"error": "no existe"})))
        pg.p.goto(datos["url"] + "/aprobar.html?video=abcdefabcdef")
        pg.p.wait_for_timeout(1000)
        preguntas = pg.p.evaluate("""async () => { const t = []; window.confirm = x => { t.push(x); return false; };
          AP.datos = { rev: 1, hueco_texto: 'lunes', redes: ['tiktok', 'instagram'] };
          AP.redesBorrador = ['tiktok']; await publicar();
          AP.redesBorrador = ['instagram', 'tiktok']; await publicar(); return t; }""")
        ok("no las has guardado" in preguntas[0] and "instagram" in preguntas[0].lower(),
           f"dice en qué redes saldría ({preguntas[0][:90]!r})")
        ok(len(preguntas) == 2 and "Se publicará" in preguntas[1], "con las mismas redes, pregunta lo de siempre")
        ok(not mandados, "y al decir que no, no se publica")
    finally:
        pg.p.unroute_all(behavior="ignoreErrors")
        pg.cerrar()


@escenario
def medios_graficas(navegador, datos):
    """E17b, E18b, E20b y el dibujo de «Carrusel» en «+ Crear» del móvil."""
    api = datos["api"]
    _r, d = api.post("/api/clientes", {"nombre": "Cliente de los medios"})
    cid = d.get("id") or (d.get("cliente") or {}).get("id")
    pg = Pagina(navegador, datos, ancho=1300, alto=760, nombre="medios: gráficas")
    try:
        pg.js(f"elegirCliente({json.dumps(cid)});")
        ok(pg.esperar(".seccion-graficas .crear-en-graficas", segundos=20), "las gráficas del proyecto")

        # E20b: un lote que no vale vuelve con lo pegado
        pg.p.evaluate(f"() => {{ carruselesEnLoteGraficas({json.dumps(cid)}); }}")
        ok(pg.esperar(".capa-dialogo textarea", segundos=10), "el diálogo del lote")
        pegado = "Familia: Inventada\n\nUn titular\n\nUna lámina"
        pg.p.route("**/capas/lote", lambda r: r.fulfill(status=400, json={"error": "no hay ninguna familia «Inventada»"}))
        pg.p.locator(".capa-dialogo textarea").fill(pegado)
        pg.p.locator(".capa-dialogo button[type=submit]").click()
        ok(pg.esperar(".capa-dialogo", "Inventada", 8), "el fallo se dice dentro del diálogo, que sigue abierto")
        ok(pg.p.locator(".capa-dialogo textarea").input_value() == pegado, "con todo lo pegado")
        pg.p.locator(".capa-dialogo .dialogo-botones button[type=button]").click()
        pg.p.wait_for_timeout(400)
        ok(not pg.visible(".capa-dialogo"), "y cancelar sale")

        # el dibujo de «Carrusel» en el móvil no pisa su palabra
        pg.p.set_viewport_size({"width": 390, "height": 844})
        pg.pulsar(".seccion-graficas .crear-en-graficas", "+ Crear")
        ok(pg.esperar(".gc-que-carrusel", segundos=10), "«+ Crear» en el móvil")
        hueco = pg.p.evaluate("""() => { const b = document.querySelector('.gc-que-carrusel');
          return b.querySelector('b').getBoundingClientRect().left - b.querySelector('.gc-que-dibujo').getBoundingClientRect().right; }""")
        ok(hueco >= 20, f"las láminas de detrás (20 px) no pisan «Carrusel» ({hueco:.0f} px)")
        pg.captura("medios_crear_movil", entera=False)

        # E18b: al abrir, el lienzo cabe entero en su sitio
        pg.p.set_viewport_size({"width": 1300, "height": 760})
        pg.pulsar("#crear-grafica .gc-avanzado .nueva-en-capas", "Empezar en blanco")
        ok(pg.esperar("#editor-capas .ce-lienzo [data-c]", segundos=40), "el editor")
        pg.p.wait_for_timeout(1500)
        m = pg.p.evaluate("""() => { const l = document.querySelector('.ce-lienzo').getBoundingClientRect(),
          t = document.querySelector('.ce-tira').getBoundingClientRect(); return [Math.round(l.top), Math.round(l.bottom), Math.round(t.top)]; }""")
        ok(m[1] <= m[2] + 1, f"el lienzo no queda debajo de la tira de láminas ({m})")

        # E17b: un texto que no cabe se avisa al guardar
        pg.p.evaluate("""() => { const E = EditorCapas._estado(); const c = E.doc.laminas[0].capas.find(x => x.rol === 'titulo');
          c.txt = 'PALABRAS '.repeat(80); }""")
        pg.p.keyboard.press("Escape")
        cap = pg.p.evaluate("() => EditorCapas._estado().doc.laminas[0].capas.find(x => x.rol === 'titulo').id")
        pg.p.locator(f".ce-capas [data-id='{cap}']").first.click()
        pg.p.keyboard.press("Shift+ArrowRight")
        pg.p.wait_for_timeout(800)
        ok(pg.p.locator(".ce-lienzo [data-no-cabe]").count() == 1, "el texto que no cabe ni con la letra pequeña queda señalado")
        pg.captura("medios_no_cabe", entera=False)
        pg.sin_errores("gráficas")
    finally:
        pg.p.unroute_all(behavior="ignoreErrors")
        pg.cerrar()


@escenario
def medios_doble_clic_y_guia(navegador, datos):
    """E23b y E24b: un doble clic no guarda ni pregunta dos veces. E25b: la
    clave pegada en la guía no se pierde al pulsar «Siguiente»."""
    pg = Pagina(navegador, datos, nombre="medios: doble clic")
    pedidas = []
    try:
        def nota(r):
            if r.request.method != "POST":
                return r.continue_()
            pedidas.append("nota")
            time.sleep(0.5)
            r.continue_()
        pg.p.route("**/api/sistema/notas*", nota)
        pg.js("conmutarConfig(true);")
        ok(pg.esperar(".nota-nueva textarea", segundos=15), "las notas de Configuración")
        pg.p.locator(".nota-nueva textarea").first.fill("Nota de los medios")
        pg.p.evaluate("""() => { const b = [...document.querySelectorAll('.nota-nueva button')].pop(); b.click(); b.click(); }""")
        pg.p.wait_for_timeout(2000)
        ok(pedidas == ["nota"], f"doble clic en «Añadir»: UNA nota ({len(pedidas)})")
        pg.js("conmutarConfig(false);")

        # la guía: «Siguiente» guarda la clave pegada antes de pasar
        guardadas = []
        pg.p.route("**/api/claves*", lambda r: (guardadas.append(r.request.post_data or ""),
                                                      r.fulfill(status=400, json={"error": "clave de prueba"}))
                   if r.request.method in ("PUT", "POST") else r.continue_())
        pg.js("abrirInicio(0);")
        for _ in range(8):
            if pg.visible("#inicio .fila-clave input[type=password]"):
                break
            pg.p.locator("#inicio button.primario").last.click()
            pg.p.wait_for_timeout(500)
        campo = pg.p.locator("#inicio .fila-clave input[type=password]").first
        campo.fill("clave-de-mentira-0001")
        paso = pg.p.evaluate("() => INICIO.paso")
        pg.p.locator("#inicio button.primario").last.click()
        pg.p.wait_for_timeout(1500)
        ok(any("clave-de-mentira-0001" in g for g in guardadas), "«Siguiente» guarda la clave pegada")
        ok(pg.p.evaluate("() => INICIO.paso") == paso, "y si no vale, no pasa de tarjeta")
        ok(pg.p.locator("#inicio .fila-clave input[type=password]").first.input_value() == "clave-de-mentira-0001",
           "ni la borra")
    finally:
        pg.p.unroute_all(behavior="ignoreErrors")
        pg.cerrar()


@escenario
def medios_asistente_doble_clic(navegador, datos):
    """E24b: dos pulsaciones en la primera pregunta abren UNA charla (la segunda gastaba cupo)."""
    pg = Pagina(navegador, datos, nombre="medios: asistente")
    try:
        pg.p.locator("#burbuja-asistente").click()
        pg.p.wait_for_timeout(1500)
        n = pg.p.evaluate("""async () => {
          const real = window.pedir; const vistas = [];
          const f = window.fetch; window.fetch = (u, o) => { if (o && o.method === 'POST' && /asistente/.test(String(u))) {
              vistas.push(String(u)); return new Promise(r => setTimeout(() => r(new Response('{"error":"prueba"}', { status: 400,
                headers: { 'content-type': 'application/json' } })), 400)); } return f(u, o); };
          const t = document.querySelector('#asistente-texto'), b = document.querySelector('#btn-enviar-asistente');
          t.value = '¿Qué me falta?'; t.dispatchEvent(new Event('input', { bubbles: true })); b.disabled = false;
          b.click(); t.value = '¿Qué me falta?'; b.disabled = false; b.click();
          await new Promise(r => setTimeout(r, 1200)); window.fetch = f; return vistas; }""")
        ok(len(n) == 1, f"dos pulsaciones, UNA petición ({n})")
    finally:
        pg.cerrar()

"""Recorrido de la rama medios-pantallas: los fallos medios y leves de Crear,
Automatizar e Inicio de la revisión del 22-12-2026. No paga nada: lo que cuesta
se pregunta y se dice que no, o la petición no sale de aquí."""
import json

from prueba_recorrido import Pagina, escenario, ok  # noqa: F401

GUION = ("{0} — Un guion de prueba\nUso: adaptar\nFormato: vertical\nDuración: 30 s\nCTA: Escríbenos\n\n"
         "ESCENA 1\nVoz: «El texto de siempre.»\n")


def _bloques(api, pid):
    _r, d = api.get(f"/api/proyectos/{pid}")
    guion = next(x for x in d["pasos"] if x["id"] == "guion")
    return (guion.get("params") or {}).get("bloques") or {}


def _al_guion(pg, pid, cual=0):
    pg.js(f"await abrirVideoLight('{pid}'); APP.light.video.vista = 'guion'; pintarLight();")
    pg.p.wait_for_timeout(1200)
    pg.p.locator("#panel button:visible", has_text="Editar").nth(cual).click()
    pg.esperar("textarea.texto-bloque", segundos=10)


def _guion_nuevo(api, cid, codigo):
    _r, d = api.post(f"/api/parrilla/proyectos/{cid}/guiones", {"texto": GUION.format(codigo), "nombre": "Medios"})
    return d["guiones"][0]


@escenario
def medios_escribir_y_salir_del_video(navegador, datos):
    """Escribir en el guion y abrir otro vídeo antes de 0,7 s; y dos pestañas."""
    api, pid = datos["api"], datos["video"]
    api.libre(pid)
    _r, d = api.post("/api/proyectos", {"nombre": "otro video de medios"})
    otro = (d.get("proyecto") or d).get("id")
    antes = _bloques(api, pid)
    uno = Pagina(navegador, datos, nombre="pestaña uno")
    dos = Pagina(navegador, datos, nombre="pestaña dos")
    try:
        _al_guion(uno, pid)
        _al_guion(dos, pid, 1)
        uno.p.locator("textarea.texto-bloque:visible").first.fill("Escrito en la primera pestaña.")
        uno.js(f"abrirVideoLight({json.dumps(otro)});")
        uno.p.wait_for_timeout(2500)
        guardado = json.dumps(_bloques(api, pid), ensure_ascii=False)
        ok("Escrito en la primera pestaña." in guardado, "salir del vídeo enseguida no pierde lo escrito (D2)")
        ok("primera pestaña" not in json.dumps(_bloques(api, otro), ensure_ascii=False),
           "ni lo escribe en el otro vídeo")
        dos.p.locator("textarea.texto-bloque:visible").first.fill("Escrito en la segunda pestaña.")
        dos.p.wait_for_timeout(2500)
        guardado = json.dumps(_bloques(api, pid), ensure_ascii=False)
        ok("primera pestaña" in guardado and "segunda pestaña" in guardado,
           "la segunda pestaña no borra lo de la primera (D5)")
        uno.sin_errores("salir del vídeo escribiendo")
        dos.sin_errores("la segunda pestaña")
    finally:
        uno.cerrar()
        dos.cerrar()
        cambios = {b: antes.get(b) for b in set(antes) | set(_bloques(api, pid))}
        api.put(f"/api/proyectos/{pid}/pasos/guion/params", {"params": {"bloques": antes}})
        api.libre(pid)
        ok(_bloques(api, pid) == antes, f"todo queda como estaba ({len(cambios)} bloques)")


@escenario
def medios_doble_clic_al_crear(navegador, datos):
    """«Generar el guion» dos veces: un vídeo. Y recargar con el encargo escrito pregunta."""
    pg = Pagina(navegador, datos, nombre="doble clic")
    pedidos = []

    def ruta(r):
        pedidos.append(r)                    # se contesta después de mirar el botón
    try:
        pg.p.route("**/api/presets-light/*/video", ruta)
        pg.js(f"irALight('elegido', {{ abierto: {json.dumps(datos['preset'])} }}); recordarVideoLight('');"
              "encargoVideoLight().material = 'Un texto que no se puede perder'; pintarLight();")
        ok(pg.esperar(".light-form", "Un vídeo nuevo", 10), "el formulario de un vídeo nuevo")
        ok(pg.visible(".sin-laminas") == pg.p.evaluate(
            "() => (((fichaLight(APP.light.abierto).datos || {}).estilo || {}).referencias || []).length < 3"),
           "si al estilo le faltan láminas, se dice antes de empezar (D15)")
        pg.p.evaluate("() => { const b = [...document.querySelectorAll('.barra-accion button')]"
                      ".find(x => x.textContent.includes('Generar el guion')); b.click(); b.click(); }")
        pg.p.wait_for_timeout(300)
        ok(pg.p.locator(".barra-accion button", has_text="Generar el guion").first.is_disabled(),
           "mientras se crea, el botón se apaga")
        ok(len(pedidos) == 1, f"dos clics seguidos crean un solo vídeo (D7: {len(pedidos)})")
        for r in pedidos:
            r.fulfill(status=400, json={"error": "prueba: no se crea"})
        pg.p.wait_for_timeout(1500)
        ok(pg.p.locator(".barra-accion button", has_text="Generar el guion").first.is_enabled(),
           "y al acabar se puede volver a pulsar")
        pg.dialogos.clear()
        pg.p.mouse.click(5, 5)               # el navegador solo pregunta si alguien ha tocado la página
        pg.p.reload()
        pg.p.wait_for_timeout(1500)
        ok(len(pg.dialogos) == 1, f"recargar con el encargo escrito pregunta antes (D11: {pg.dialogos})")
    finally:
        pg.p.unroute_all(behavior="ignoreErrors")
        pg.cerrar()


@escenario
def medios_parrilla_sin_pisar(navegador, datos):
    """Guardar dos veces, repetir un código, dos pestañas y cambiar de proyecto."""
    api, cid = datos["api"], datos["cliente"]
    ruta = f"/api/parrilla/proyectos/{cid}/guiones"

    def cuantos(codigo):
        _r, d = api.get(f"/api/parrilla/proyectos/{cid}")
        return sum(g["codigo"] == codigo for m in d["matrices"] for g in m["guiones"])
    pg = Pagina(navegador, datos, nombre="parrilla sin pisar")
    try:
        pg.pulsar("#barra-modulos .boton-modulo", "Automatizar")
        pg.js(f"elegirProyectoParrilla({json.dumps(cid)});")
        pg.p.wait_for_timeout(1200)
        pon = ("PAR.seccion = 'anadir'; Object.assign(PAR.form, { origen: 'pegar', yaFormato: true, texto: %s,"
               " nombre: 'Medios' }); pintarModulo();")
        pg.js(pon % json.dumps(GUION.format("MD1")))
        pg.p.evaluate("() => { const b = document.querySelector('#modulo .lanzar-parrilla'); b.click(); b.click(); }")
        pg.p.wait_for_timeout(2000)
        ok(cuantos("MD1") == 1, f"dos clics en «Guardar en la Parrilla» guardan un guion (D8: {cuantos('MD1')})")
        pg.js(pon % json.dumps(GUION.format("MD1")))
        pg.p.locator("#modulo .lanzar-parrilla").click()
        ok(pg.esperar(".capa-dialogo", "MD1", 8), "con un código que ya está, lo dice y pregunta")
        pg.captura("medios_guion_repetido", entera=False)
        pg.pulsar(".capa-dialogo button", "Cancelar")
        pg.p.wait_for_timeout(800)
        ok(cuantos("MD1") == 1 and pg.p.evaluate("() => PAR.form.texto.includes('MD1')"),
           "al decir que no, ni se duplica ni se pierde lo pegado")

        # cambiar de proyecto con algo escrito
        ok(pg.p.locator(".chip-proyecto-auto select option").count() > 1, "hay otro proyecto al que ir")
        destino = pg.p.evaluate(f"() => PAR.proyectos.map(p => p.id).find(x => x !== {json.dumps(cid)})")
        pg.p.locator(".chip-proyecto-auto select").select_option(destino)
        ok(pg.esperar(".capa-dialogo", "Añadir guiones", 8), "cambiar de proyecto con texto escrito pregunta (D11)")
        pg.pulsar(".capa-dialogo button", "Cancelar")
        pg.p.wait_for_timeout(500)
        ok(pg.p.evaluate("() => PAR.cid") == cid and pg.p.locator(".chip-proyecto-auto select").input_value() == cid,
           "y al decir que no se queda, también en el desplegable")
        pg.js("vaciarFormParrilla(); irASeccionParrilla('marca');")
        pg.esperar("#modulo .campos-marca textarea", segundos=10)
        pg.p.locator("#modulo .campos-marca textarea").first.fill("Una marca a medias")
        pg.p.locator(".chip-proyecto-auto select").select_option(destino)
        ok(pg.esperar(".capa-dialogo", "la marca del cliente", 8), "con la marca a medias, también")
        pg.pulsar(".capa-dialogo button", "Cancelar")
        pg.dialogos.clear()
        pg.p.reload()
        pg.p.wait_for_timeout(1500)
        ok(len(pg.dialogos) == 1, f"y recargar pregunta ({pg.dialogos})")

        # el mismo guion en dos sitios
        gid = _guion_nuevo(api, cid, "MD2")
        pg.js(f"irAModulo('automatizar'); elegirProyectoParrilla({json.dumps(cid)});")
        pg.p.wait_for_timeout(1200)
        pg.js(f"await abrirGuionParrilla({json.dumps(gid)});")
        pg.esperar("#modulo textarea.texto-guion", segundos=10)
        _r, g = api.get(f"{ruta}/{gid}")
        api.put(f"{ruta}/{gid}", {"texto": g["texto"].replace("de siempre", "de la otra pestaña")})
        area = pg.p.locator("#modulo textarea.texto-guion").first
        area.fill(area.input_value().replace("de siempre", "de aquí"))
        pg.js("guardarGuionParrilla({ texto: PAR.borradorTexto });")
        ok(pg.esperar(".capa-dialogo", "cambió en otro sitio", 8), "si el guion cambió fuera, pregunta (D5)")
        pg.pulsar(".capa-dialogo button", "Cancelar")
        pg.p.wait_for_timeout(700)
        _r, g = api.get(f"{ruta}/{gid}")
        ok("de la otra pestaña" in g["texto"], "y al decir que no, no lo pisa")
        ok("de aquí" in pg.p.locator("#modulo textarea.texto-guion").first.input_value(), "ni pierde lo escrito aquí")
        pg.js("PAR.borradorTexto = null; await cerrarFichaParrilla();")

        # Escape y la pestaña activa en el móvil
        pg.js("irASeccionParrilla('parrilla');")
        pg.p.locator("#modulo .boton-matrices").click()
        ok(pg.visible("#modulo .chips-matrices"), "la lista de grupos se abre")
        pg.p.keyboard.press("Escape")
        pg.p.wait_for_timeout(300)
        ok(not pg.visible("#modulo .chips-matrices"), "y Escape la cierra (D21)")
        pg.p.set_viewport_size({"width": 390, "height": 800})
        pg.js("irASeccionParrilla('recibidos');")
        pg.p.wait_for_timeout(600)
        ok(pg.p.evaluate("() => { const a = document.querySelector('.pestanas-automatizar .activa').getBoundingClientRect();"
                         " return a.left >= -1 && a.right <= innerWidth + 1; }"), "en el móvil se ve la pestaña en la que estás")
        pg.sin_errores("la Parrilla sin pisar")
    finally:
        _r, d = api.get(f"/api/parrilla/proyectos/{cid}")
        for m in d["matrices"]:
            for g in m["guiones"]:
                if g["codigo"] in ("MD1", "MD2"):
                    api._r("DELETE", f"{ruta}/{g['id']}")
        pg.cerrar()


@escenario
def medios_servidor_caido_y_errores_ajenos(navegador, datos):
    """El encargo con el servidor caído se reintenta; un error no pasa a otro vídeo."""
    api, pid = datos["api"], datos["video"]
    api.libre(pid)
    _r, d = api.post("/api/proyectos", {"nombre": "sin errores ajenos"})
    otro = (d.get("proyecto") or d).get("id")
    pg = Pagina(navegador, datos, nombre="servidor caído")
    caido = [True]

    def corta(r):
        if caido[0] and r.request.method == "PUT":
            r.abort()
        else:
            r.fallback()
    try:
        pg.js(f"await abrirVideoLight('{pid}'); irAPasoDelCarril('encargo');")
        ok(pg.esperar("[data-foco='encargo-nombre']", segundos=10), "el encargo del vídeo")
        nombre = pg.p.locator("[data-foco='encargo-nombre']").input_value()
        pg.p.route(f"**/api/proyectos/{pid}", corta)
        pg.p.locator("[data-foco='encargo-nombre']").fill(nombre + " B")
        ok(pg.esperar(".barra-accion", "Sin guardar", 10), "con el servidor caído la barra dice «Sin guardar» (D12)")
        pg.captura("medios_sin_guardar", entera=False)
        caido[0] = False
        pg.p.wait_for_timeout(7500)
        _r, d = api.get(f"/api/proyectos/{pid}")
        ok(d["proyecto"]["nombre"] == nombre + " B", "y se guarda solo cuando vuelve")
        ok(not pg.visible(".barra-accion", "Sin guardar"), "la barra deja de decirlo")
        api.put(f"/api/proyectos/{pid}", {"nombre": nombre})

        muerto = {"trabajos": [
            {"id": "t-muerta", "nombre": "generar:video", "estado": "error",
             "error": "RuntimeError: se acabó el saldo de OpenAI", "proyecto": pid}]}
        pg.p.route("**/api/trabajos?proyecto=*", lambda r: r.fulfill(json=muerto) if pid in r.request.url
                   and "activos" not in r.request.url else r.fulfill(json={"trabajos": []}))
        pg.js(f"await abrirVideoLight('{pid}');")
        ok(pg.esperar("#panel .caja-error", "se acabó el saldo", 10), "el fallo de este vídeo se ve")
        ok("RuntimeError" not in pg.p.locator("#panel .caja-error").first.inner_text().split("\n")[0],
           "en palabras, sin el nombre de la clase")
        pg.js(f"await abrirVideoLight({json.dumps(otro)});")
        pg.p.wait_for_timeout(1500)
        ok(not pg.visible("#panel .caja-error", "se acabó el saldo"), "y no se queda pegado en el siguiente (N1)")
        # el fallo enseñado se apunta también en la consola: ese es el que se ha puesto aquí
        pg.errores = [e for e in pg.errores if "se acabó el saldo" not in e]
        pg.sin_errores("errores de otro vídeo")
    finally:
        pg.p.unroute_all(behavior="ignoreErrors")
        api.put(f"/api/proyectos/{pid}", {"nombre": nombre})
        pg.cerrar()


@escenario
def medios_precio_recarga_y_movimiento(navegador, datos):
    """Rehacer una imagen dice su precio y pregunta; F5 se queda en el vídeo; y
    cambiar el movimiento de una imagen no salta arriba."""
    api, pid = datos["api"], datos["video"]
    api.libre(pid)
    pg = Pagina(navegador, datos, nombre="precio y recarga")
    nota = ""
    try:
        pg.js(f"await abrirVideoLight('{pid}'); irAPasoDelCarril('imagenes');")
        ok(pg.esperar(".light-previa", segundos=15), "las imágenes del vídeo")
        pg.p.wait_for_timeout(1500)
        sid = pg.p.evaluate("() => PREVIA.ficha.escenas[PREVIA.i].id")
        pg.js(f"PREVIA.borrador[{json.dumps(sid)}] = 'La pared, más clara'; const e = PREVIA.ficha.escenas[PREVIA.i];"
              "guardarNotaEscena(e); await guardarNotaEscena(e);")
        pg.p.wait_for_timeout(1500)
        ok(not any("escribe qué cambiarías" in a for a in pg.avisos()), "el doble clic en la nota no riñe (D21)")
        _r, r = api.get(f"/api/proyectos/{pid}/repaso")
        notas = [n for n in (r.get("notas") or []) if n.get("texto") == "La pared, más clara"]
        ok(len(notas) == 1, f"y guarda una ({len(notas)})")
        nota = notas[0]["id"] if notas else ""
        pg.js("COLA_IMG.usdPorImagen = 0.047; repintarVideo();")
        boton = pg.p.locator("button:visible", has_text="Rehacer esta imagen").first
        ok("≈ 0,047 $" in boton.inner_text(), f"«{boton.inner_text()}» lleva su precio (D6)")
        pg.aceptar = False
        pg.dialogos.clear()
        mandado = []
        pg.p.on("request", lambda q: mandado.append(q.url) if "/rehacer" in q.url else None)
        boton.click()
        pg.p.wait_for_timeout(600)
        ok(len(pg.dialogos) == 1 and "0,047 $" in pg.dialogos[0] and not mandado,
           f"y pregunta antes: al decir que no, no se manda nada ({pg.dialogos})")
        pg.aceptar = True

        # el movimiento de una imagen
        pg.p.evaluate("() => window.scrollTo(0, 300)")
        ficha = pg.p.evaluate("() => { window.__ficha = PREVIA.ficha; return !!PREVIA.ficha; }")
        cambios = pg.p.evaluate("() => (MONTAJE_PLANOS.datos || {}).planos || {}").get(sid) or {}
        otra = "sobrio" if cambios.get("movimiento") != "sobrio" else "vivo"
        pg.js(f"await cambiarMontajeDelPlano('{pid}', '{sid}', {{ movimiento: '{otra}' }});")
        ok(ficha and pg.p.evaluate("() => PREVIA.ficha === window.__ficha"),
           "cambiar el movimiento de una imagen no relee la pantalla ni salta arriba (D18)")
        pg.js(f"await cambiarMontajeDelPlano('{pid}', '{sid}', "
              f"{{ movimiento: {json.dumps(cambios.get('movimiento'))} }});")

        # F5
        pg.js("irAPasoDelCarril('guion');")
        pg.p.wait_for_timeout(800)
        pg.p.reload()
        ok(pg.esperar(".light-guion", segundos=20), "F5 dentro de un vídeo se queda en él y en su paso (D20)")
        ok(pg.p.evaluate("() => APP.light.video.pid") == pid, "en el mismo vídeo")
        pg.p.wait_for_timeout(1500)
        ok(pg.p.locator(".gasto-video b").first.inner_text() not in ("—", "…"), "y el gasto del carril llega (D21)")
        pg.js("irAPasoDelCarril('encargo');")
        ok(pg.esperar(".sin-personas-puesta", segundos=10), "el Encargo dice si «Sin personas» está puesta (F6)")
        ok(pg.p.locator(".sin-personas-puesta input").count() == 0, "sin nada que tocar")
        pg.captura("medios_sin_personas")
        pg.sin_errores("precio, movimiento y F5")
    finally:
        if nota:
            api._r("DELETE", f"/api/proyectos/{pid}/repaso/{nota}")
        api.libre(pid)
        pg.cerrar()


@escenario
def medios_nombres_avisos_e_inicio(navegador, datos):
    """Nombres vacíos, el aviso de error, los ajustes del piloto e Inicio."""
    pg = Pagina(navegador, datos, nombre="nombres y avisos")
    try:
        pg.js("crearCliente();")
        pg.esperar(".capa-dialogo", "Nuevo proyecto", 5)
        pg.pulsar(".capa-dialogo button", "Crear")
        pg.p.wait_for_timeout(400)
        ok(any("escribe el nombre del proyecto" in a for a in pg.avisos()), "un proyecto sin nombre lo dice (D21)")
        pg.js("toast('no se ha podido', true); toast('guardado');")
        ok(pg.visible("#toast .linea-buena", "guardado") and pg.visible("#toast .linea-mala", "no se ha podido"),
           "un «guardado» tras un error sale aparte, no en amarillo")
        pg.captura("medios_avisos", entera=False)
        pg.js("await cargarPiloto(); PIL.borrador = Object.assign({}, PIL.datos.ajustes, { umbral_pct: '' });"
              "await guardarAjustesPiloto();")
        ok(any("el umbral (%" in a for a in pg.avisos()) and not any("umbral_pct" in a for a in pg.avisos()),
           "un ajuste del piloto vacío se dice con su nombre")
        pg.js("PIL.borrador = Object.assign({}, PIL.datos.ajustes, { vueltas: 99999 }); await guardarAjustesPiloto();")
        ok(any("tiene que estar entre" in a for a in pg.avisos()), "y uno que se sale no se cambia por su cuenta")
        pg.js("PIL.borrador = null;")

        pg.pulsar("#barra-modulos .boton-modulo", "Inicio")
        pg.esperar(".te-necesitan", segundos=15)
        pg.p.wait_for_timeout(2500)
        saludo = pg.p.locator(".saludo-inicio p.meta").first.inner_text()
        tarjeta = pg.p.locator(".te-necesitan .cab-tarjeta .meta").first.inner_text()
        ok(saludo.split()[0] == tarjeta.split()[0], f"Inicio echa una sola cuenta: «{saludo}» y «{tarjeta}» (F8)")
        fechas = pg.p.locator(".reciente .meta").all_inner_texts()
        ok(fechas and not any("2026-" in t for t in fechas), f"y las fechas, legibles ({fechas[:1]})")
        pg.captura("medios_inicio")
        pg.sin_errores("nombres, avisos e Inicio")
    finally:
        pg.cerrar()

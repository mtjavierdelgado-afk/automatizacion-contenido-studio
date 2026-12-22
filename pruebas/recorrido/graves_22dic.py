"""Recorrido de la rama graves-22dic: los fallos graves de la revisión del
22-12-2026 que se ven en la pantalla. No paga nada. Cada comprobación se vio
fallar SIN el arreglo."""
import datetime as dt
import json
import time

from prueba_recorrido import Pagina, escenario, ok  # noqa: F401


@escenario
def graves_borrar_y_devolver_un_proyecto(navegador, datos):
    """Borrar un proyecto dice qué se deja de ver, y vuelve de la Papelera con
    un vídeo apartado y sin ningún estilo borrado (así salía vacía)."""
    api = datos["api"]
    _r, d = api.post("/api/clientes", {"nombre": "Proyecto de ida y vuelta"})
    cid = d["cliente"]["id"]
    api.post(f"/api/parrilla/proyectos/{cid}/guiones", {"texto": (
        "Z01 — Un guion que no se pierde\nUso: adaptar\nFormato: vertical\nDuración: 30 s\n"
        "CTA: Escríbenos\n\nESCENA 1\nVoz: «Hola.»\n")})
    pg = Pagina(navegador, datos, nombre="borrar proyecto")
    try:
        pg.js("await cargarClientes(); irALight('galeria');")
        pg.js(f"borrarCliente(APP.light.clientes.clientes.find(c => c.id === {json.dumps(cid)}));")
        ok(pg.esperar(".capa-dialogo", "1 guion de la Parrilla", 10),
           "antes de borrar dice qué deja de verse: «1 guion de la Parrilla»")
        ok(pg.visible(".capa-dialogo", "Papelera"), "y que se puede devolver desde la Papelera")
        pg.captura("graves_borrar_proyecto", entera=False)
        pg.pulsar(".capa-dialogo button", "Borrar el proyecto")
        pg.p.wait_for_timeout(1500)
        _r, d = api.get("/api/clientes")
        ok(cid not in [c["id"] for c in d["clientes"]], "se borra")
        pg.js("abrirPapelera();")
        fila = f"#papelera tr[data-cliente='{cid}']"
        ok(pg.esperar(fila, "Proyecto de ida y vuelta", 15), "y sale en la Papelera, que no se rompe")
        ok("TypeError" not in pg.p.locator("#papelera").inner_text(), "sin ningún error a la vista")
        pg.captura("graves_papelera", entera=False)
        pg.p.locator(f"{fila} button", has_text="Devolver").click()
        pg.p.wait_for_timeout(1500)
        _r, d = api.get("/api/clientes")
        ok(cid in [c["id"] for c in d["clientes"]], "«Devolver» lo trae de vuelta")
        _r, d = api.get(f"/api/parrilla/proyectos/{cid}")
        ok("Un guion que no se pierde" in json.dumps(d, ensure_ascii=False), "con su guion dentro")
        ok(not pg.visible(fila), "y ya no está en la Papelera")
        pg.sin_errores("borrar y devolver un proyecto")
    finally:
        api._r("DELETE", f"/api/clientes/{cid}")
        pg.cerrar()


@escenario
def graves_papelera_solo_con_un_video(navegador, datos):
    """La Papelera con vídeos y sin estilos apartados: antes daba un error."""
    pg = Pagina(navegador, datos, nombre="papelera")
    try:
        pg.p.route("**/api/presets-canal", lambda r: r.fulfill(json={"presets": [], "papelera": []}))
        pg.p.route("**/api/clientes", lambda r: r.fulfill(json={"clientes": [], "estilos": {}, "videos": {}}))
        pg.p.route("**/api/proyectos/papelera", lambda r: r.fulfill(json={"raiz": "/x", "papelera": [
            {"carpeta": "vid__1", "id": "vid", "nombre": "Un vídeo apartado", "apartado": "2026-12-20 10:00"}]}))
        pg.js("abrirPapelera();")
        ok(pg.esperar("#papelera", "Un vídeo apartado", 10), "con un vídeo y ningún estilo, se ve el vídeo")
        ok(not pg.visible("#papelera .caja-error"), "y no sale ningún error")
        pg.sin_errores("la papelera con un vídeo")
    finally:
        pg.p.unroute_all(behavior="ignoreErrors")
        pg.cerrar()


@escenario
def graves_piloto_con_texto_sin_guardar(navegador, datos):
    """Con el guion a medio escribir, el piloto no puede salir con el de antes."""
    api, cid = datos["api"], datos["cliente"]
    texto = ("PG9 — Texto a medias\nUso: adaptar\nFormato: vertical\nDuración: 30 s\nCTA: Escríbenos\n"
             "Tono: cercano\n\nESCENA 1\nVoz: «El texto viejo.»\n\nPARA EL ENCARGO\n- Material: El texto viejo.\n"
             "- Indicaciones: cercano\n- Llamadas a la acción: Escríbenos\n- Duración: 30 s · Formato: vertical\n")
    _r, d = api.post(f"/api/parrilla/proyectos/{cid}/guiones", {"texto": texto, "nombre": "Graves"})
    gid = d["guiones"][0]
    pg = Pagina(navegador, datos, nombre="piloto a medias")
    try:
        pg.pulsar("#barra-modulos .boton-modulo", "Automatizar")
        pg.js(f"elegirProyectoParrilla({json.dumps(cid)});")
        pg.p.wait_for_timeout(1200)
        pg.js(f"await abrirGuionParrilla({json.dumps(gid)});")
        ok(pg.esperar("#modulo textarea.texto-guion", segundos=10), "la ficha del guion con su texto")
        piloto = pg.p.locator("#modulo .boton-piloto-guion").first
        ok(piloto.is_enabled(), "sin cambios, el piloto se puede pulsar")
        area = pg.p.locator("#modulo textarea.texto-guion").first
        original = area.input_value()
        area.fill(original.replace("viejo", "nuevo"))
        pg.p.wait_for_timeout(300)
        ok(piloto.is_disabled() and "Guarda antes" in (piloto.get_attribute("title") or ""),
           "con el texto a medias se apaga y dice «Guarda antes el texto»")
        pg.captura("graves_piloto_a_medias", entera=False)
        pg.js("abrirDialogoPiloto(PAR.guion, 0, PAR.estiloElegido);")
        pg.p.wait_for_timeout(800)
        ok(not pg.visible(".dialogo-piloto"), "y aunque se llame por otro lado, no abre")
        area.fill(original)
        pg.p.wait_for_timeout(300)
        ok(piloto.is_enabled(), "al dejarlo como estaba, vuelve a poderse")
        pg.sin_errores("el piloto con texto a medias")
    finally:
        pg.cerrar()


@escenario
def graves_escribir_y_deshacer_en_el_guion(navegador, datos):
    """Escribir en un bloque y dejarlo como estaba: la voz sigue hecha."""
    api, pid = datos["api"], datos["video"]
    api.libre(pid)

    def voz():
        _r, d = api.get(f"/api/proyectos/{pid}")
        return next(x["estado"] for x in d["pasos"] if x["id"] == "voz")
    antes = voz()
    pg = Pagina(navegador, datos, nombre="escribir y deshacer")
    try:
        pg.js(f"await abrirVideoLight('{pid}'); APP.light.video.vista = 'guion'; pintarLight();")
        pg.p.wait_for_timeout(1500)
        if not pg.visible("textarea.texto-bloque"):
            pg.p.locator("#panel button:visible", has_text="Editar").first.click()
        ok(pg.esperar("textarea.texto-bloque", segundos=10), "los bloques del guion se pueden escribir")
        area = pg.p.locator("textarea.texto-bloque:visible").first
        original = area.input_value()
        area.fill(original + " y algo más")
        pg.p.wait_for_timeout(2500)
        api.libre(pid)
        ok(voz() != antes, "un cambio de verdad sí pide la voz")
        area = pg.p.locator("textarea.texto-bloque:visible").first
        area.fill(original)
        pg.p.wait_for_timeout(2500)
        api.libre(pid)
        ok(voz() == antes, f"al dejarlo como estaba, la voz vuelve a estar como antes ({voz()} / {antes})")
        area = pg.p.locator("textarea.texto-bloque:visible").first
        area.fill("")
        area.press("Tab")
        pg.p.wait_for_timeout(2500)
        api.libre(pid)
        ok(pg.p.locator("textarea.texto-bloque:visible").first.input_value() == original and voz() == antes,
           "un bloque vaciado recupera su texto original y no pide la voz")
        pg.sin_errores("escribir y deshacer")
    finally:
        pg.cerrar()


@escenario
def graves_programado_con_texto_viejo(navegador, datos):
    """Cambiar el texto de algo ya programado lo dice al momento, y «Cancelar y
    volver a programar» deja la hora puesta sin mandar nada."""
    api, pid = datos["api"], datos["video"]
    api.libre(pid)

    def programados():
        _r, f = api.get(f"/api/publicar/videos/{pid}")
        return [e for e in f["envios"] if e["red"] == "tiktok" and e["estado"] in ("programado", "enviando", "comprobar")]

    def cancelar():
        fin = time.time() + 40
        while programados() and time.time() < fin:
            for e in programados():
                if e["estado"] == "programado":
                    api.post(f"/api/publicar/videos/{pid}/envios/{e['id']}/cancelar", {})
            time.sleep(1)
    cancelar()
    _r, ficha = api.get(f"/api/publicar/videos/{pid}")
    cid = ficha.get("cliente") or "_sin"
    api.post(f"/api/publicar/proyectos/{cid}/perfil", {})
    api.post(f"/api/publicar/proyectos/{cid}/conectar", {"redes": ["tiktok"]})
    api.post(f"/api/publicar/proyectos/{cid}/cuentas")
    api.put(f"/api/publicar/videos/{pid}", {"redes": ["tiktok"], "textos": {
        "tiktok": {"descripcion": "Oferta a 50 soles"}}})
    cuando = f"{(dt.date.today() + dt.timedelta(days=30)).isoformat()}T17:30"
    r, d = api.post(f"/api/publicar/videos/{pid}/enviar", {
        "redes": ["tiktok"], "modo": "programar", "cuando": cuando, "confirmado": True, "repetir": True})
    ok(r.status_code == 202, f"programado en TikTok ({r.status_code} {str(d)[:160]})")
    fin = time.time() + 20
    while time.time() < fin and not any(e["estado"] == "programado" for e in programados()):
        time.sleep(0.5)
    pg = Pagina(navegador, datos, nombre="programado viejo")
    aviso = ".aviso-programados-cambiados .caja-aviso"
    try:
        pg.js("irAModulo('publicar');")
        pg.js(f"abrirPublicarVideo('{pid}');")
        ok(pg.esperar(".pasos-publicar .paso-carril", segundos=15), "la ficha del vídeo en Publicar")
        ok(not pg.visible(aviso), "sin tocar nada, no avisa")
        paso = pg.p.locator(".pasos-publicar .paso-carril[data-paso='textos']").first
        if paso.is_enabled():
            paso.click()
        area = pg.p.locator(".texto-red textarea:visible").first
        area.fill("Oferta a 80 soles")
        ok(pg.esperar(aviso, "ha cambiado el texto", 10), "al cambiar el texto avisa sin salir de la pantalla")
        ok(pg.p.locator(".texto-red textarea:visible").first.input_value() == "Oferta a 80 soles",
           "y no le quita lo escrito a nadie")
        pg.captura("graves_programado_viejo", entera=False)
        pg.pulsar(f"{aviso} button", "Cancelar y volver a programar")
        pg.p.wait_for_timeout(800)
        if pg.visible(".capa-dialogo button", "Cancelar lo programado"):
            pg.pulsar(".capa-dialogo button", "Cancelar lo programado")
        else:
            pg.p.locator("button:visible", has_text="Cancelar lo programado").first.click()
        fin = time.time() + 15
        while programados() and time.time() < fin:
            time.sleep(0.5)
        ok(not programados(), "lo viejo queda cancelado y no se ha mandado nada nuevo")
        ok(pg.esperar(".barra-publicar button.principal", "Programar para", 10)
           and pg.p.evaluate("() => PUB.cuandoEnvio") == cuando, "con la misma hora puesta, a un clic de «Programar»")
        ok(not pg.visible(aviso), "y el aviso se va")
        pg.sin_errores("lo programado con texto viejo")
    finally:
        cancelar()
        pg.cerrar()


@escenario
def graves_editor_por_escenas(navegador, datos):
    """El guion visual de un vídeo de la Parrilla: se elige escena, y se ve su voz."""
    api, pid = datos["api"], datos["video"]
    api.libre(pid)
    _r, f = api.get(f"/api/proyectos/{pid}/guion_visual")
    modo = (f or {}).get("del_video") or None
    guardado = f["guion_visual"]
    bloques = f["bloques"]
    escenas = [b["texto"] for b in bloques[:3]]
    falsa = dict(f, modo="guion", escenas=escenas, propuesta=[], guion_visual=dict(
        guardado, corte_escenas=2, planos=[
            {"id": "V001", "bloque": bloques[0]["id"], "escena": 0, "visual": "Una sala"},
            {"id": "V002", "bloque": bloques[1]["id"], "escena": 1, "visual": "Una mesa"}]))
    mandado = []

    def ruta(r):
        if r.request.method == "PUT":
            mandado.append(r.request.post_data_json)
        r.fulfill(json=falsa)
    pg = Pagina(navegador, datos, nombre="editor por escenas")
    try:
        api.put(f"/api/proyectos/{pid}/guion_visual/modo", {"imagenes": "guion"})
        pg.p.route(f"**/api/proyectos/{pid}/guion_visual", ruta)
        pg.js(f"await abrirVideoLight('{pid}'); APP.light.video.vista = 'previa'; "
              "APP.light.video.gv = null; pintarLight();")
        ok(pg.esperar(".plano-gv label", "Escena de la Parrilla", 20), "cada imagen elige su escena, no un bloque")
        ok(not pg.visible(".plano-gv label", "Bloque de la voz"), "sin el bloque, que lo pone el Studio")
        pg.p.locator(".plano-gv").nth(1).locator("select").first.select_option("2")
        ok(pg.esperar(".plano-gv .meta", escenas[2][-25:].strip(), 8), "al cambiarla se ve la voz de esa escena")
        pg.pulsar(".editor-gv button", "+ Añadir plano")
        ok(pg.p.locator(".plano-gv").count() == 3, "«+ Añadir plano» lo añade en el acto")
        pg.p.locator(".plano-gv").nth(2).locator("textarea").first.fill("Un detalle")
        pg.captura("graves_editor_escenas")
        pg.pulsar(".editor-gv button", "Guardar")
        pg.p.wait_for_timeout(1000)
        ok(mandado and [p.get("escena") for p in mandado[-1]["planos"]] == [0, 2, 2],
           f"y se guarda la escena de cada una ({mandado and [p.get('escena') for p in mandado[-1]['planos']]})")
        pg.sin_errores("el editor por escenas")
    finally:
        pg.p.unroute_all(behavior="ignoreErrors")
        api.libre(pid)
        api.put(f"/api/proyectos/{pid}/guion_visual/modo", {"imagenes": modo})
        pg.cerrar()

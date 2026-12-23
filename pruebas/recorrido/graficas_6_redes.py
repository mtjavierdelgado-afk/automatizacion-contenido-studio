"""Recorrido de la rama graficas-6-redes: una gráfica, adaptada a cada red.

En el ordenador (tema oscuro): una publicación guardada → «Adaptar a las redes»
→ elegir sitios → la barra → las versiones → una de cerca, con la app encima y
la zona → retocarla en el editor (tamaño fijo) y volver → cambiar la original
no pisa la retocada → descargar por redes → «Guardar como plantilla» → crear
con ella → borrar la original preguntando. En el móvil de 360 px (tema claro):
las mismas pantallas, sin salirse por los lados.
"""
import io
import json
import zipfile

from prueba_recorrido import Pagina, escenario, ok  # noqa: F401


def _esperar_js(pg, expresion, segundos=20, arg=None):
    try:
        pg.p.wait_for_function(expresion, arg=arg, timeout=segundos * 1000)
        return True
    except Exception:                                        # noqa: BLE001
        return False


def _png(color=(60, 90, 140), lado=(900, 700)):
    from PIL import Image, ImageDraw                         # noqa: PLC0415
    im = Image.new("RGB", lado, color)
    ImageDraw.Draw(im).ellipse([lado[0] * .3, lado[1] * .25, lado[0] * .7, lado[1] * .8], fill=(230, 180, 90))
    salida = io.BytesIO()
    im.save(salida, "PNG")
    return salida.getvalue()


def _sin_salirse(pg, que):
    """Nada se sale por los lados y los botones se pueden tocar con el dedo."""
    r = pg.p.evaluate("""() => { const g = document.getElementById('graficas-redes'); if (!g) return null;
      const ancho = document.documentElement.clientWidth;
      const dentro = n => { for (let p = n.parentElement; p && p !== g; p = p.parentElement) { if (/auto|scroll|hidden/.test(getComputedStyle(p).overflowX)) return true; } return false; };
      const fuera = [...g.querySelectorAll('*')].filter(n => { const r = n.getBoundingClientRect(); return r.width && (r.right > ancho + 1 || r.left < -1) && !dentro(n); }).map(n => n.className || n.tagName);
      const bajos = [...g.querySelectorAll('button')].filter(b => { const r = b.getBoundingClientRect(); return r.height && r.height < 43; }).map(b => b.textContent);
      return { ancho: g.scrollWidth <= g.clientWidth + 1, fuera: fuera.slice(0, 5), bajos }; }""")
    ok(r and r["ancho"] and not r["fuera"], f"{que}: nada se sale por los lados ({r})")
    ok(r and not r["bajos"], f"{que}: los botones miden 44 px ({r and r['bajos']})")


def _sin_restos(pg, que):
    malo = pg.p.evaluate("() => (document.getElementById('graficas-redes').innerText.match(/undefined|NaN|\\bnull\\b|\\[object/g) || [])")
    ok(not malo, f"{que}: sin textos rotos {malo}")


def _imagenes_puestas(pg, cuantas, segundos=40):
    return _esperar_js(pg, "n => [...document.querySelectorAll('#graficas-redes .gr-marco img')].filter(i => i.src && i.naturalWidth).length >= n", segundos, cuantas)


def _marcar(pg, sitios):
    todas = pg.p.evaluate("() => [...document.querySelectorAll('#graficas-redes .gr-red input')].map(n => n.id)")
    for i in todas:
        if pg.p.locator(f"#{i}").is_checked() != (i[3:] in sitios):
            pg.p.locator(f"#{i}").click()


@escenario
def graficas_6_redes(navegador, datos):
    api = datos["api"]
    r, d = api.post("/api/clientes", {"nombre": "Cliente Redes"})
    ok(r.status_code in (200, 201), "un proyecto para probar las redes")
    cid = d.get("id") or (d.get("cliente") or {}).get("id")
    base = f"/api/graficas/{cid}"
    foto = api.s.post(f"{api.base}{base}/imagen", files={"imagen": ("f.png", _png(), "image/png")}).json()["nombre"]
    r, d = api.post(f"{base}/capas/montar", {"plantilla": 2, "formato": "v45", "textos": {
        "marca": "Sala Uno", "titulo": "Tu sala lista en 3 semanas", "apoyo": "Diseño y obra con un solo equipo", "cta": "Escríbenos"}})
    doc = d["doc"]
    doc["nombre"] = "Sala lista"
    for c in doc["laminas"][0]["capas"]:
        if c["tipo"] == "imagen" and c.get("rol") == "foto":
            c["src"] = foto
    r, d = api.post(f"{base}/capas", {"doc": doc})
    ok(r.status_code in (200, 201), f"una publicación guardada ({r.status_code})")
    original = d["id"]

    pg = Pagina(navegador, datos, ancho=1300, alto=950, nombre="redes")
    try:
        pg.js("document.documentElement.removeAttribute('data-tema');")
        pg.js(f"elegirCliente({json.dumps(cid)});")
        ok(pg.esperar(".tarjeta-pieza .adaptar-redes", "Adaptar a las redes", 20), "la tarjeta ofrece «Adaptar a las redes»")
        pg.pulsar(".tarjeta-pieza .adaptar-redes")
        ok(pg.esperar("#graficas-redes h2", "¿A qué redes va?", 20), "pregunta a qué redes va")
        ok(pg.p.locator("#graficas-redes .gr-red").count() == 4, "las cuatro redes")
        ok(_imagenes_puestas(pg, 1), "se ve la original")
        _sin_restos(pg, "elegir")
        pg.captura("redes-1-elegir", False)
        _marcar(pg, [])
        ok(pg.p.locator("#graficas-redes .gr-adaptar").is_disabled(), "sin marcar nada no se puede adaptar")
        _marcar(pg, ["ig_publicacion", "ig_historia", "tt_fotos", "yt_miniatura"])
        ok(pg.esperar("#graficas-redes .gr-cuenta", "4 sitios", 5), "cuenta los sitios")
        ok(len(api.get(f"{base}/piezas")[1]["piezas"]) == 1, "marcar no ha creado nada")
        pg.pulsar("#graficas-redes .gr-adaptar")
        ok(pg.esperar("#graficas-redes .gr-progreso", segundos=5), "sale la barra")
        ok(pg.esperar("#graficas-redes h2", "en cada red", 90), "al acabar, las versiones")
        ok(_imagenes_puestas(pg, 4), "las cuatro imágenes se ven")
        _sin_restos(pg, "versiones")
        pg.captura("redes-2-versiones", False)

        # ---------------------------------------------------- de cerca
        pg.pulsar('#graficas-redes .gr-version[data-sitio="tt_fotos"]')
        ok(pg.esperar("#graficas-redes h2", "TikTok", 10), "una versión de cerca")
        ok(pg.p.locator("#graficas-redes .gr-t-botones").count() == 1, "con la app encima")
        ok(_imagenes_puestas(pg, 1), "la imagen se ve")
        pg.captura("redes-3-tiktok", False)
        pg.pulsar("#gr-ver-app")
        pg.pulsar("#gr-ver-zona")
        ok(pg.p.locator("#graficas-redes .gr-zona").count() == 4 and pg.p.locator("#graficas-redes .gr-t-botones").count() == 0, "la zona a evitar, sin la app")
        pg.captura("redes-3-zona", False)

        # ---------------------------------------------------- retocarla y volver
        pg.pulsar("#graficas-redes .gr-retocar")
        ok(pg.esperar("#editor-capas .ce-barra", segundos=30), "«Retocar esta versión» abre el editor")
        ok(_esperar_js(pg, "() => { const E = EditorCapas._estado(); return E && E.doc && E.doc.formato === 'red_tiktok'; }", 20), "con el tamaño de TikTok")
        if pg.p.evaluate("() => EditorCapas._estado().sencillo"):
            pg.pulsar("#editor-capas .ce-cambiar-modo")
        ok(pg.p.locator('#editor-capas select[aria-label="Tamaño"]').is_disabled(), "cuyo tamaño no se cambia")
        pg.pulsar("#editor-capas .ce-barra button", "Ver lo que tapa la red")
        pg.pulsar("#editor-capas .ce-ver-app")
        ok(pg.p.locator("#editor-capas .gr-t-botones").count() == 1, "en el editor también se ve la app encima")
        pg.captura("redes-4-editor", False)
        pg.p.evaluate("""() => { const E = EditorCapas._estado(); const c = E.doc.laminas[0].capas.find(x => x.rol === 'titulo');
          c.txt = 'Mi titular para TikTok'; }""")
        pg.pulsar("#editor-capas .ce-a-redes", "Ver las versiones de cada red")
        ok(pg.esperar("#graficas-redes .gr-chapa.tuya", "Retocada por ti", 60), "guarda, vuelve a la versión y dice «Retocada por ti»")

        # ---------------------------------------------------- cambiar la original no pisa lo retocado
        r, d = api.get(f"{base}/piezas/{original}/capas")
        nuevo = d["doc"]
        for c in nuevo["laminas"][0]["capas"]:
            if c.get("rol") == "titulo":
                c["txt"] = "Tu sala lista en 15 días"
        r = api.s.put(f"{api.base}{base}/piezas/{original}/capas", json={"doc": nuevo})
        ok(r.status_code == 200, "se cambia la original")
        pg.pulsar("#graficas-redes .gr-cerrar")
        ok(_esperar_js(pg, "() => !document.getElementById('graficas-redes')", 5), "se cierra")
        pg.js(f"GRAF.piezas[{json.dumps(cid)}] = undefined; pintarLight();")
        ok(pg.esperar(".tarjeta-pieza .versiones-de-red", "3 versiones", 20), "la tarjeta dice cuántas versiones tiene")
        ok(pg.p.locator(".tarjeta-pieza").count() == 1, "y no salen como tarjetas sueltas")
        pg.captura("redes-5-lista", False)
        pg.pulsar(".tarjeta-pieza .ver-versiones")
        ok(pg.esperar("#graficas-redes .gr-nota-cambio", "Cambiaste la original", 20), "avisa de que la original cambió")
        pg.pulsar("#graficas-redes .gr-actualizar")
        ok(_esperar_js(pg, "() => !document.querySelector('#graficas-redes .gr-actualizar') && !document.querySelector('#graficas-redes .gr-progreso')", 90), "se ponen al día")
        ok(pg.p.locator('#graficas-redes [data-sitio="tt_fotos"] .gr-chapa.ojo').count() == 1, "la retocada sigue pidiendo una decisión")
        pg.pulsar('#graficas-redes .gr-version[data-sitio="tt_fotos"]')
        pg.pulsar("#graficas-redes .gr-mantener")
        ok(pg.esperar("#graficas-redes .gr-chapa.tuya", "Retocada por ti", 10), "«Mantener la mía»")

        # ---------------------------------------------------- descargar
        pg.pulsar("#graficas-redes .gr-atras")
        pg.pulsar("#graficas-redes .gr-ir-descargar")
        ok(pg.esperar("#graficas-redes .gr-arbol", "TikTok", 10), "dice qué lleva el ZIP")
        pg.captura("redes-6-descargar", False)
        with pg.p.expect_download(timeout=60000) as baja:
            pg.pulsar("#graficas-redes .gr-bajar")
        with zipfile.ZipFile(baja.value.path()) as z:
            nombres = z.namelist()
        ok(sum(n.endswith(".jpg") for n in nombres) == 4 and any("LEEME" in n for n in nombres), f"el ZIP trae una carpeta por red: {nombres}")

        # ---------------------------------------------------- plantilla
        pg.pulsar("#graficas-redes .gr-atras")
        pg.pulsar("#graficas-redes .gr-ir-plantilla")
        ok(pg.esperar("#graficas-redes h2", "Guardar como plantilla", 10), "se guarda como plantilla")
        pg.p.fill("#gr-nombre", "Oferta de sala")
        if pg.p.locator("#gr-la-foto").count():
            pg.p.locator("#gr-la-foto").set_checked(True)
        pg.captura("redes-7-guardar", False)
        pg.pulsar("#graficas-redes .gr-guardar-plantilla")
        ok(pg.esperar("#graficas-redes h2", "Tus plantillas", 30), "y se abre «Tus plantillas»")
        ok(_esperar_js(pg, "() => document.querySelectorAll('#graficas-redes .gr-previas .gr-marco:not(.vieja) img[src]').length >= 4", 60), "con la vista de cada red")
        pg.p.fill("#gr-campo-0", "")
        ok(pg.esperar("#graficas-redes .gr-falta", "Escribe el titular", 5) and pg.p.locator("#graficas-redes .gr-crear-todo").is_disabled(), "sin titular no se crea")
        pg.p.fill("#gr-campo-0", "Cocinas con 20 % menos")
        pg.aceptar = False
        pg.p.keyboard.press("Escape")
        ok(any("perder lo que has escrito" in d for d in pg.dialogos) and pg.visible("#gr-campo-0"), "Esc con algo escrito pregunta antes de perderlo")
        pg.aceptar = True
        ok(_esperar_js(pg, "() => document.querySelectorAll('#graficas-redes .gr-previas .gr-marco:not(.vieja) img[src]').length >= 4", 60), "la vista se pone al día al escribir")
        _sin_restos(pg, "plantillas")
        pg.captura("redes-8-plantillas", False)
        pg.pulsar("#graficas-redes .gr-crear-todo")
        ok(pg.esperar("#graficas-redes h2", "en cada red", 120), "crea la gráfica y sus versiones")
        ok(pg.esperar("#graficas-redes h2", "Cocinas con 20", 5), "con el titular nuevo")
        ok(_imagenes_puestas(pg, 4), "y se ven")
        nueva = pg.p.evaluate("() => GraficasRedes._estado().datos")
        for v in nueva["redes"]["versiones"]:
            doc_v = api.get(f"{base}/piezas/{v['id']}/capas")[1]["doc"]
            dicho = [c["txt"] for c in doc_v["laminas"][0]["capas"] if c.get("rol") == "titulo"]
            ok(dicho == ["Cocinas con 20 % menos"], f"{v['nombre']}: lleva el titular nuevo, también donde se retocó ({dicho})")
        pg.captura("redes-9-de-plantilla", False)
        pg.p.keyboard.press("Escape")
        ok(_esperar_js(pg, "() => !document.getElementById('graficas-redes')", 5), "Esc cierra")
        ok(_esperar_js(pg, "() => document.querySelectorAll('.tarjeta-pieza').length === 2", 20), "la lista tiene dos gráficas")

        # ---------------------------------------------------- «+ Crear» enseña las plantillas
        pg.pulsar(".seccion-graficas .crear-en-graficas", "+ Crear")
        pg.pulsar("#crear-grafica .gc-que-publicacion")
        ok(pg.esperar("#crear-grafica .gc-mia", "Oferta de sala", 20), "«+ Crear» enseña «Tus plantillas» primero")
        ok(_esperar_js(pg, "() => (document.querySelector('.gc-mia img') || {}).naturalWidth > 0", 20), "con su miniatura")
        pg.captura("redes-10-crear", False)
        pg.pulsar("#crear-grafica .gc-mia")
        ok(pg.esperar("#graficas-redes h2", "Tus plantillas", 20), "elegirla va a su pantalla")
        pg.pulsar("#graficas-redes .gr-cerrar")

        # ---------------------------------------------------- el teclado no se va a la página de detrás
        pg.pulsar(".tarjeta-pieza .ver-versiones")
        ok(pg.esperar("#graficas-redes .gr-version", segundos=20), "se abren las versiones")
        for _ in range(40):
            pg.p.keyboard.press("Tab")
            if not pg.p.evaluate("() => document.getElementById('graficas-redes').contains(document.activeElement)"):
                ok(False, "Tab se sale de la pantalla")
                break
        else:
            ok(True, "Tab da la vuelta dentro de la pantalla")

        # ---------------------------------------------------- otra ventana retoca mientras miras
        foco = "() => { const n = document.activeElement; return (n.closest('.tarjeta-pieza') ? 'tarjeta' : '') + (n.closest('#editor-capas') ? 'editor' : ''); }"
        pg.pulsar('#graficas-redes .gr-version[data-sitio="tt_fotos"]')
        ok(pg.esperar("#graficas-redes .gr-retocar", segundos=10), "se abre la de TikTok")
        pg.pulsar("#graficas-redes .gr-retocar")
        ok(pg.esperar("#editor-capas .ce-barra", segundos=30) and _esperar_js(pg, f"() => ({foco})() === 'editor'", 5),
           "«Retocar» deja el teclado en el editor, no en la lista de detrás")
        pg.p.locator("#editor-capas .ce-barra button").first.click()
        ok(pg.esperar("#graficas-redes .gr-retocar", segundos=20), "al cerrarlo se vuelve a la versión")
        pg.p.keyboard.press("Escape")
        ok(_esperar_js(pg, f"() => ({foco})() === 'tarjeta'", 5), "y al salir, el teclado queda en su tarjeta")
        pg.pulsar(".tarjeta-pieza .ver-versiones")
        ok(pg.esperar("#graficas-redes .gr-version", segundos=20), "se vuelven a abrir las versiones")

        # ---------------------------------------------------- cancelar, y cerrar a medias
        pg.pulsar("#graficas-redes .gr-cambiar")
        pg.pulsar("#graficas-redes .gr-todas")
        pg.pulsar("#graficas-redes .gr-adaptar")
        ok(pg.esperar("#graficas-redes .gr-progreso .gr-cancelar", segundos=5), "«Cancelar» va con la barra")
        pg.js("""window.__dicho = []; new MutationObserver(m => m.forEach(x => x.addedNodes.forEach(n => window.__dicho.push(n.textContent || ''))))
            .observe(document.body, { childList: true, subtree: true });""")
        pg.p.wait_for_function("() => !document.querySelector('#graficas-redes .gr-cancelar').disabled", timeout=10000)
        pg.pulsar("#graficas-redes .gr-cancelar")
        ok(_esperar_js(pg, "() => window.__dicho.some(t => /^Cancelado/.test(t)) && !document.querySelector('#graficas-redes .gr-progreso')", 8),
           "al cancelar lo dice al acabar la que estaba haciendo")
        ok(not pg.p.evaluate("() => window.__dicho.some(t => /perdido el seguimiento/.test(t))"), "y no dice que se perdió el seguimiento")
        if not pg.visible("#graficas-redes .gr-adaptar"):
            pg.pulsar("#graficas-redes .gr-cambiar")
        pg.pulsar("#graficas-redes .gr-todas")
        pg.pulsar("#graficas-redes .gr-adaptar")
        ok(pg.esperar("#graficas-redes .gr-progreso .gr-cancelar", segundos=5), "y se vuelve a lanzar")
        pg.p.keyboard.press("Escape")
        ok(_esperar_js(pg, "() => !document.getElementById('graficas-redes')", 5), "se puede cerrar a medias")
        ok(_esperar_js(pg, "() => [...document.querySelectorAll('.versiones-de-red')].some(n => /5 versiones/.test(n.textContent))", 60),
           "y al acabar la lista se pone al día sola")

        # ---------------------------------------------------- guardar el Kit: se nota y el panel no salta
        pg.js(f"abrirAjustesProyecto({json.dumps(cid)})")
        ok(pg.esperar(".cajon-proyecto .guardar-kit", segundos=15), "se abren los ajustes del proyecto")
        pg.p.wait_for_timeout(800)
        pg.p.locator(".ajustes-kit-marca input[type=color]").nth(3).fill("#003311")
        # con textos largos: los cuadros crecen y el panel no debe moverse
        pg.p.locator(".ajustes-kit-marca textarea").last.fill("\n".join(f"Regla {n}" for n in range(14)))
        pg.p.wait_for_timeout(200)
        pg.p.locator(".cajon-proyecto .guardar-kit").scroll_into_view_if_needed()
        bajado = pg.p.evaluate("() => document.querySelector('.cajon-proyecto').scrollTop")
        pg.p.locator(".cajon-proyecto .guardar-kit").click()
        ok(_esperar_js(pg, "() => [...document.querySelectorAll('.versiones-de-red')].some(n => /por revisar/.test(n.textContent))", 15),
           "guardar el Kit marca las gráficas que se quedan con los colores de antes")
        pg.p.wait_for_timeout(300)
        luego = pg.p.evaluate("() => document.querySelector('.cajon-proyecto').scrollTop")
        ok(bajado > 0 and abs(luego - bajado) < 40, f"y el panel no salta arriba ({bajado} -> {luego})")
        pg.p.keyboard.press("Escape")
        ok(_esperar_js(pg, "() => !document.querySelector('.cajon-proyecto')", 5), "se cierran los ajustes")

        # ---------------------------------------------------- borrar la original
        antes = len(api.get(f"{base}/piezas")[1]["piezas"])
        pg.p.locator(".tarjeta-pieza", has_text="Sala lista").locator("button", has_text="Borrar").click()
        ok(pg.esperar(".gr-borrar", "3 versiones", 10), "borrar pregunta qué hacer con las versiones")
        pg.captura("redes-11-borrar", False)
        pg.pulsar(".gr-borrar .gr-solo-esta")
        ok(_esperar_js(pg, "() => document.querySelectorAll('.tarjeta-pieza').length === 4", 20), "«Borrar solo esta» deja sus versiones sueltas")
        ok(len(api.get(f"{base}/piezas")[1]["piezas"]) == antes - 1, "y solo borra una")
    finally:
        pg.cerrar()

    # ------------------------------------------------------------ móvil, tema claro
    pg = Pagina(navegador, datos, ancho=360, alto=760, nombre="redes-movil")
    try:
        pg.js("document.documentElement.setAttribute('data-tema', 'claro');")
        pg.js(f"elegirCliente({json.dumps(cid)});")
        ok(pg.esperar(".tarjeta-pieza .ver-versiones", segundos=20), "en el móvil, la tarjeta con sus versiones")
        pg.pulsar(".tarjeta-pieza .ver-versiones")
        ok(pg.esperar("#graficas-redes h2", "en cada red", 20) and _imagenes_puestas(pg, 3), "las versiones en el móvil")
        _sin_salirse(pg, "versiones en 360")
        pg.captura("redes-m1-versiones", False)
        pg.pulsar('#graficas-redes .gr-version[data-sitio="ig_historia"]')
        ok(pg.esperar("#graficas-redes .gr-h-mensaje", segundos=10) and _imagenes_puestas(pg, 1), "la historia de cerca")
        _sin_salirse(pg, "de cerca en 360")
        pg.captura("redes-m2-historia", False)
        pg.pulsar("#graficas-redes .gr-atras")
        pg.pulsar("#graficas-redes .gr-cambiar")
        ok(pg.esperar("#graficas-redes h2", "¿A qué redes va?", 10), "elegir en el móvil")
        _sin_salirse(pg, "elegir en 360")
        pg.captura("redes-m3-elegir", False)
        pg.pulsar("#graficas-redes .gr-atras")
        pg.pulsar("#graficas-redes .gr-ir-descargar")
        _sin_salirse(pg, "descargar en 360")
        pg.pulsar("#graficas-redes .gr-atras")
        pg.pulsar("#graficas-redes .gr-ir-plantilla")
        ok(pg.esperar("#gr-nombre", segundos=10), "guardar como plantilla en el móvil")
        _sin_salirse(pg, "guardar en 360")
        pg.captura("redes-m4-guardar", False)
        pg.pulsar("#graficas-redes .gr-cerrar")
        pg.pulsar(".tus-plantillas")
        ok(pg.esperar("#graficas-redes .gr-plantilla", "Oferta de sala", 20), "tus plantillas en el móvil")
        ok(_esperar_js(pg, "() => document.querySelectorAll('#graficas-redes .gr-previas .gr-marco:not(.vieja) img[src]').length >= 2", 60), "con sus vistas")
        _sin_salirse(pg, "plantillas en 360")
        pg.captura("redes-m5-plantillas", False)
    finally:
        pg.cerrar()

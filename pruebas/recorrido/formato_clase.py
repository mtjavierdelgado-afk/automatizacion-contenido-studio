"""Recorrido de la rama formato-clase (17-12-2026): «La estructura del guion».

En «Un vídeo nuevo» sale el bloque, sin elegir no se manda nada (regla 1) y
con «Clase» la pista explica la clase (y avisa si el vídeo es de 2 minutos o
menos). Un vídeo creado con «Clase» guarda la estructura en el guion y nace
con el montaje vivo; uno sin ella, nada. En el Encargo de un vídeo hecho
abrirlo no escribe nada, y cambiarlo se guarda solo."""
import time

from prueba_recorrido import Pagina, escenario, ok  # noqa: F401


def _params(api, pid, paso):
    _r, ficha = api.get(f"/api/proyectos/{pid}/pasos/{paso}")
    return (ficha or {}).get("params") or {}


def _bloque(pg):
    return pg.p.locator(".bloque-light").filter(has_text="La estructura del guion").first


@escenario
def formato_clase(navegador, datos):
    api = datos["api"]
    pg = Pagina(navegador, datos, nombre="formato clase")
    creados = []
    try:
        # (1) UN VÍDEO NUEVO: el bloque, sin elegir nada
        pg.js(f"await cargarGaleriaLight(true); elegirEstiloLight(fichaLight('{datos['preset']}'));")
        ok(pg.esperar("h2", "Un vídeo nuevo"), "(1) «Un vídeo nuevo» se abre")
        ok(pg.esperar(".bloque-light h3", "La estructura del guion", 10),
           "(1) con el bloque «La estructura del guion»")
        ok(pg.p.evaluate("() => APP.light.video.encargo.estructura") == "",
           "(1) pintarlo no elige nada (regla 1)")
        ok(pg.visible(".estructura-guion .pista", "Elige «Clase»"), "(1) la pista explica cuándo elegir «Clase»")
        # (1b) con «Clase» y diez minutos
        pg.js("APP.light.video.encargo.duracion_objetivo_s = 600; pintarLight();")
        _bloque(pg).locator("select").first.select_option("clase")
        pg.p.wait_for_timeout(400)
        ok(pg.p.evaluate("() => APP.light.video.encargo.estructura") == "clase", "(1b) elegir «Clase» la guarda en el borrador")
        ok(pg.visible(".estructura-guion .pista", "4 partes") and pg.visible(".estructura-guion .pista", "capítulo de YouTube"),
           "(1b) la pista dice cuántas partes salen y que son capítulos")
        ok(pg.visible(".estructura-guion .pista", "sin pagar ninguna imagen más"), "(1b) y que el montaje vivo no cuesta imágenes")
        _bloque(pg).scroll_into_view_if_needed()
        pg.captura("formato_clase_nuevo")
        pg.js("APP.light.video.encargo.duracion_objetivo_s = 60; pintarLight();")
        ok(pg.esperar(".estructura-guion .pista", "2 minutos o menos", 5), "(1c) con un minuto, avisa de que manda la de los cortos")
        pg.js("APP.light.video.encargo.estructura = ''; pintarLight();")
        ok(pg.esperar(".estructura-guion .pista", "está apagada", 5)
           and pg.p.evaluate("() => document.querySelector('.estructura-guion option[value=\"clase\"]').disabled"),
           "(1d) en un corto, «Clase» sale apagada y la pista dice por qué")
        pg.js("APP.light.video.encargo.estructura = ''; APP.light.video.encargo.duracion_objetivo_s = 240; pintarLight();")
        pg.sin_errores("«La estructura del guion» en un vídeo nuevo")

        # (2) CREAR: con «clase» se guarda y nace con el montaje vivo; sin ella, nada
        r, d = api.post(f"/api/presets-light/{datos['preset']}/video", {
            "nombre": "Clase de prueba", "duracion_objetivo_s": 600, "estructura": "clase",
            "material": "Cómo se usa BUSCARV en una hoja de cálculo, paso a paso."})
        clase = (d.get("proyecto") or {}).get("id") or ""
        creados.append(clase)
        ok(r.status_code == 201 and clase, f"(2) se crea un vídeo de clase ({r.status_code})")
        ok(_params(api, clase, "guion").get("estructura") == "clase", "(2) el guion guarda «clase»")
        montaje = _params(api, clase, "callouts").get("montaje") or {}
        ok(montaje.get("cifras") is True and montaje.get("barra") is True
           and montaje.get("movimiento") in ("vivo", "dinamico"),
           f"(2) y nace con movimiento vivo, cifras y barra: {montaje}")
        r, d = api.post(f"/api/presets-light/{datos['preset']}/video", {
            "nombre": "Relato de prueba", "duracion_objetivo_s": 600,
            "material": "Un vídeo de siempre, sin estructura de clase."})
        relato = (d.get("proyecto") or {}).get("id") or ""
        creados.append(relato)
        ok("estructura" not in _params(api, relato, "guion"), "(2b) sin elegirla, el guion no lleva la clave")
        r, _d = api.post(f"/api/presets-light/{datos['preset']}/video", {
            "nombre": "Mal", "duracion_objetivo_s": 600, "estructura": "rara", "material": "x"})
        ok(r.status_code == 400, f"(2c) una estructura que no existe es un 400 ({r.status_code})")

        # (3) EL ENCARGO DE UN VÍDEO HECHO: abrirlo no escribe; cambiarlo se guarda solo
        antes = _params(api, relato, "guion")
        pg.js(f"await abrirVideoLight('{relato}'); APP.light.video.vista = 'encargo_video'; pintarLight();")
        ok(pg.esperar(".bloque-light h3", "La estructura del guion", 15), "(3) el Encargo de un vídeo hecho trae el bloque")
        pg.p.wait_for_timeout(1500)
        ok(_params(api, relato, "guion") == antes, "(3) abrirlo no escribe nada en el guion (regla 1)")
        pg.js(f"await abrirVideoLight('{clase}'); APP.light.video.vista = 'encargo_video'; pintarLight();")
        ok(pg.esperar(".bloque-light h3", "La estructura del guion", 15), "(3b) el de la clase también")
        ok(_bloque(pg).locator("select").first.input_value() == "clase", "(3b) con «Clase» elegida")
        ok(pg.visible(".estructura-guion .pista", "El montaje de este vídeo no cambia"),
           "(3b) y dice que cambiarla no toca el montaje")
        _bloque(pg).locator("select").first.select_option("")
        fin = time.time() + 8
        while time.time() < fin and "estructura" in _params(api, clase, "guion"):
            time.sleep(0.5)
        ok("estructura" not in _params(api, clase, "guion"),
           "(3c) volver a «Relato» se guarda solo, quitando la clave (no escribe «»)")
        ok((_params(api, clase, "callouts").get("montaje") or {}).get("barra") is True,
           "(3c) y el montaje del vídeo sigue como estaba")
        # (3d) LA CARRERA: «Clase» elegida y, antes de que se guarde, la duración
        # baja a 90 s. No viaja «Clase» (sería un 409 en bucle) y lo demás sí
        pg.js("const c = APP.light.video.pedido.copia; c.estructura = 'clase'; "
              "c.duracion_objetivo_s = 90; c.indicaciones = 'Más ejemplos, por favor.'; "
              "programarGuardadoEncargo();")
        fin = time.time() + 8
        while time.time() < fin and _params(api, clase, "guion").get("prompt_general") != "Más ejemplos, por favor.":
            time.sleep(0.5)
        ok(_params(api, clase, "guion").get("prompt_general") == "Más ejemplos, por favor.",
           "(3d) bajar a 90 s con «Clase» elegida: las demás claves del guion se guardan")
        ok("estructura" not in _params(api, clase, "guion"), "(3d) y «Clase» no se manda (sin 409)")
        ok(_params(api, clase, "brief").get("duracion_objetivo_s") == 90, "(3d) la duración también se guarda")
        ok(not any("no se ha podido guardar" in a for a in pg.avisos()), "(3d) sin ningún error al guardar")
        ok(_bloque(pg).locator("select").first.input_value() == ""
           and pg.p.evaluate("() => APP.light.video.pedido.copia.estructura") == "",
           "(3d) y el selector vuelve a mostrar «Relato», que es lo guardado")
        ok(pg.visible(".estructura-guion .pista", "está apagada"), "(3d) con la pista de por qué")
        _bloque(pg).scroll_into_view_if_needed()
        pg.captura("formato_clase_encargo")
        pg.sin_errores("«La estructura del guion» en el Encargo")

        # (4) UN VÍDEO CON VOZ: avisa de lo que cuesta cambiarla, con el cotizador
        api.libre(datos["video"])
        antes = _params(api, datos["video"], "guion")
        pg.js(f"await abrirVideoLight('{datos['video']}'); APP.light.video.vista = 'encargo_video'; pintarLight();")
        ok(pg.esperar(".aviso-estructura", "reescribe el guion ENTERO", 15),
           "(4) con voz, avisa de que se reescribe el guion entero")
        ok(pg.esperar(".aviso-estructura", "$", 15), "(4) y de cuánto cuesta rehacer voz e imágenes")
        pg.p.wait_for_timeout(1500)
        ok(_params(api, datos["video"], "guion") == antes, "(4) enseñar el aviso no escribe nada")
        _bloque(pg).scroll_into_view_if_needed()
        pg.captura("formato_clase_aviso_voz")
        # (4b) un corto de 90 s con voz: no se puede cambiar, así que sin aviso
        pg.js("APP.light.video.pedido.copia.duracion_objetivo_s = 90; pintarLight();")
        pg.p.wait_for_timeout(600)
        ok(pg.visible(".estructura-guion .pista", "está apagada") and not pg.visible(".aviso-estructura"),
           "(4b) en un corto de 90 s con voz, «Clase» apagada y sin aviso de precio")
        pg.js("APP.light.video.pedido.copia.duracion_objetivo_s = APP.light.video.pedido.guardado.duracion_objetivo_s; pintarLight();")
        pg.p.wait_for_timeout(1500)
        ok(_params(api, datos["video"], "guion") == antes, "(4b) y no se ha escrito nada")
    finally:
        for pid in creados:
            if pid:
                api._r("DELETE", f"/api/proyectos/{pid}")
        pg.cerrar()

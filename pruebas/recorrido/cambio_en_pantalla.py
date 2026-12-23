"""Recorrido de la rama cambio-en-pantalla (23-12-2026): «Cambio cada pocos
segundos» en Vídeo → Movimiento y efectos. Se mira que el interruptor sale, que
encenderlo guarda SOLO su clave, que no monta ni dibuja nada, y se deja como
estaba."""
from prueba_recorrido import Pagina, escenario, ok


@escenario
def cambio_cada_pocos_segundos(navegador, datos):
    pid = datos["video"]
    api = datos["api"]
    api.libre(pid)
    _r, antes = api.get(f"/api/proyectos/{pid}/montaje")
    estaba = bool((antes.get("montaje") or {}).get("reencuadres"))
    pg = Pagina(navegador, datos, nombre="cambio en pantalla")
    try:
        pg.js(f"await abrirVideoLight('{pid}'); APP.light.video.vista = 'video'; pintarLight();")
        pg.p.wait_for_timeout(1200)
        fila = pg.p.locator(".ajustes-en-video .fila-ajuste").filter(has_text="Movimiento y efectos").first
        ok(fila.count() > 0, "en Vídeo sale la fila «Movimiento y efectos»")
        fila.locator("button", has_text="Cambiar").click()
        ok(pg.esperar(".editor-montaje .casilla", "Cambio cada pocos segundos", 10),
           "con el interruptor «Cambio cada pocos segundos»")
        pg.captura("cambio_en_pantalla", entera=False)
        casilla = pg.p.locator(".editor-montaje .casilla", has_text="Cambio cada pocos segundos").first
        casilla.locator("input").click()
        pg.p.wait_for_timeout(1500)
        _r, ahora = api.get(f"/api/proyectos/{pid}/montaje")
        ok((ahora.get("montaje") or {}).get("reencuadres") is (not estaba), "pulsarlo lo guarda")
        ok({k: v for k, v in ahora["montaje"].items() if k != "reencuadres"}
           == {k: v for k, v in antes["montaje"].items() if k != "reencuadres"}, "y no toca ningún otro ajuste")
        ok(pg.p.evaluate("() => ((APP.trabajos[CLAVE_VIDEO_LIGHT] || {}).estado) !== 'ejecutando'"),
           "sin montar nada todavía")
        pg.sin_errores("cambio en pantalla")
    finally:
        api.put(f"/api/proyectos/{pid}/montaje", {"montaje": {"reencuadres": estaba}})
        pg.cerrar()

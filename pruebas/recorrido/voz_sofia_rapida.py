"""Recorrido de la rama voz-sofia-rapida (23-12-2026): la velocidad «enérgica» y
el color «determination» se eligen en la ficha del estilo, se guardan los dos y
la escucha sale con ellos. Se deja la voz como estaba."""
from prueba_recorrido import Pagina, escenario, ok


@escenario
def voz_de_la_muestra(navegador, datos):
    api, pid = datos["api"], datos["preset"]

    def ficha():
        _r, d = api.get("/api/presets-light")
        return next((p for p in d.get("presets") or [] if p.get("id") == pid), {})

    original = ficha()
    api.post("/api/presets-canal", {
        "tipo": "canal", "nombre": original.get("nombre"), "id": pid,
        "datos": dict(original.get("datos") or {},
                      voz={"voz_id": "voz-de-prueba", "modelo": "sonic-3.6"})})
    pg = Pagina(navegador, datos, nombre="voz de la muestra")
    try:
        pg.js(f"await cargarGaleriaLight(true); irALight('preset', {{ abierto: '{pid}' }});")
        pg.pulsar(".pestanas-estilo button", "Cómo suena")
        pg.pulsar(".bloque-voz summary", "la velocidad")
        velocidad = pg.p.locator(".bloque-voz select").filter(
            has=pg.p.locator("option[value=energica]")).first
        velocidad.select_option("energica")
        pg.p.locator(".bloque-voz button.mini", has_text="determination").first.click()
        pg.p.locator(".bloque-voz button.escuchar", has_text="Escuchar").first.click()
        pg.p.wait_for_timeout(2500)
        voz = (ficha().get("datos") or {}).get("voz") or {}
        ok(voz.get("velocidad") == "energica" and voz.get("emociones") == ["determination"]
           and voz.get("modelo") == "sonic-3.6",
           f"se guardan la velocidad y el color, y el modelo no se pierde ({voz})")
        for _ in range(40):
            if pg.p.evaluate("() => Object.keys(APP.light.escuchas || {}).length > 0"):
                break
            pg.p.wait_for_timeout(500)
        ok(pg.p.evaluate("() => Object.keys(APP.light.escuchas || {}).length > 0"),
           "y la escucha sale con ellos")
        pg.captura("voz_de_la_muestra")
        pg.sin_errores("la voz de la muestra")
    finally:
        pg.cerrar()
        api.post("/api/presets-canal", {"tipo": "canal", "nombre": original.get("nombre"),
                                        "id": pid, "datos": original.get("datos") or {}})

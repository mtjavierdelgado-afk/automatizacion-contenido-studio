"""Recorrido de la rama medios-motor: los avisos nuevos de Imágenes. No paga
nada: se pinta lo que diría el servidor (lo calcula `pasos/prueba_medios_motor.py`)."""
from prueba_recorrido import Pagina, escenario, ir_al_paso, ok  # noqa: F401


@escenario
def medios_avisos_de_imagenes(navegador, datos):
    """Una imagen hecha con otra línea «Visual:» y un rótulo con el diseño de
    antes se dicen en la diapositiva, y rehacer el rótulo manda SOLO sus capas."""
    api, pid = datos["api"], datos["video"]
    api.libre(pid)
    pg = Pagina(navegador, datos, nombre="avisos de imagenes")
    pedido = []

    def ejecutar(ruta):
        pedido.append((ruta.request.url, ruta.request.post_data_json))
        ruta.fulfill(status=409, json={"error": "de mentira: no se lanza nada"})
    try:
        pg.p.route("**/pasos/*/ejecutar", ejecutar)
        pg.js(f"await abrirVideoLight('{pid}');")
        ir_al_paso(pg, "Imágenes")
        ok(pg.esperar(".previa-feedback textarea", segundos=20), "la diapositiva de una imagen")
        ok(not pg.visible("#panel", "diseño anterior"), "sin rótulos de antes no se dice nada")
        pg.js("PREVIA.ficha.rotulos_de_antes = ['S002', 'S005'];"
              "Object.assign(PREVIA.ficha.escenas[PREVIA.i],"
              "  { obsoleta: true, linea_cambiada: 'una nevera abierta y vacía' });"
              "repintarVideo();")
        ok(pg.esperar("#panel", "2 rótulos con el diseño anterior", 10), "se dice cuántos rótulos llevan el diseño de antes")
        ok(pg.visible("#panel", "no paga ninguna imagen"), "y que rehacerlos no paga imágenes")
        ok(pg.visible("#panel", "se hizo con otra línea"), "la imagen hecha con otra línea lo dice")
        ok(pg.visible("#panel", "una nevera abierta y vacía"), "con lo que se pide ahora")
        pg.captura("medios_avisos_de_imagenes", entera=False)
        pg.pulsar("#panel button", "Rehacer los rótulos · gratis")
        pg.p.wait_for_timeout(800)
        ok(len(pedido) == 1 and "/pasos/callouts/ejecutar" in pedido[0][0]
           and pedido[0][1] == {"unidades": ["escena:S002", "escena:S005"]},
           f"pide solo las capas de esos dos planos ({pedido})")
    finally:
        pg.p.unroute_all(behavior="ignoreErrors")
        pg.cerrar()

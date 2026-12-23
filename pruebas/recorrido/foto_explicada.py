"""Recorrido de la rama foto-explicada (22-12-2026): «📐 Medidas sobre las
fotos» en el paso Imágenes. El vídeo de prueba es de ilustración, así que las
respuestas del servidor se simulan en el navegador (lo que se comprueba aquí es
la pantalla; las rutas las prueba pasos/prueba_foto_explicada.py). Nada se
guarda ni se paga: «Aplicar» también se simula y se mira lo que manda."""
import base64
import json

from prueba_recorrido import Pagina, escenario, ok  # noqa: F401

# un PNG de 4x4 gris (la vista de cómo queda)
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAQAAAAECAIAAAAmkwkpAAAAEklEQVR4nGNoaGhgQAJMKBwiBQBS"
    "XAPBkBNlbwAAAABJRU5ErkJggg==")

TRAZO = {"tipo": "cota", "texto": "80 cm", "x": 0.3, "y": 0.5, "x2": 0.6, "y2": 0.5,
         "rol": "explica", "en": "foto", "huella": "abcd", "palabra": 3, "color": "acento"}


def _leido(con_trazos=False):
    planos = {"S002": {"medidas": ["80 cm"], "trazos": [TRAZO] if con_trazos else [],
                       "quieto_por_explica": con_trazos, "montaje_ajeno": False}}
    return {"foto": True, "planos": planos, "candidatos": ["S002"], "maximo": 8, "por_plano": 3}


@escenario
def foto_explicada(navegador, datos):
    """Imágenes → el bloque sale en un vídeo de foto → «Proponer» → la propuesta
    con su vista → «Aplicar» manda solo lo marcado → y lo puesto se puede quitar."""
    pid = datos["video"]
    pg = Pagina(navegador, datos, nombre="foto explicada")
    enviado = {}
    estado = {"aplicado": False}

    def ruta(route):
        url = route.request.url
        if url.endswith("/explicadas"):
            route.fulfill(status=200, content_type="application/json",
                          body=json.dumps(_leido(estado["aplicado"])))
        elif url.endswith("/explicadas/proponer"):
            route.fulfill(status=202, content_type="application/json",
                          body=json.dumps({"id": "r1", "estado": "pensando", "planos": ["S002"]}))
        elif "/explicadas/proponer/" in url:
            route.fulfill(status=200, content_type="application/json", body=json.dumps({
                "estado": "listo", "planos": ["S002"], "propuesta": {"S002": [TRAZO]},
                "descartes": [{"plano": "S002", "por_que": "cota «95 cm»: esa medida no la dice la voz"}],
                "sin_trazos": [], "trazos": 1}))
        elif url.endswith("/explicadas/vista"):
            route.fulfill(status=200, content_type="image/png", body=PNG)
        elif url.endswith("/explicadas/aplicar"):
            enviado["cuerpo"] = json.loads(route.request.post_data or "{}")
            estado["aplicado"] = bool((enviado["cuerpo"].get("planos") or {}).get("S002"))
            cuerpo = dict(_leido(estado["aplicado"]), cambiados=["S002"], saltados=[], pendiente=True)
            route.fulfill(status=200, content_type="application/json", body=json.dumps(cuerpo))
        else:
            route.continue_()

    try:
        pg.p.route("**/explicadas**", ruta)
        pg.p.route("**/planos/*/explicadas/vista", ruta)
        pg.js(f"await abrirVideoLight('{pid}'); APP.light.video.vista = 'previa'; "
              "APP.light.video.explicadas = null; pintarLight();")
        ok(pg.esperar(".bloque-light h3", "Medidas sobre las fotos", 20),
           "(1) en un vídeo de foto con medidas en la voz sale «📐 Medidas sobre las fotos»")
        ok(pg.esperar(".foto-explicada .meta", "S002 «80 cm»", 5), "(1) y dice qué imagen dice qué medida")
        pg.pulsar(".foto-explicada button", "Proponer medidas")
        ok(pg.esperar(".foto-explicada-plano", "S002", 15), "(2) la propuesta sale, imagen a imagen")
        ok(pg.esperar(".foto-explicada-plano img.vista-elementos", None, 10), "(2) con la vista de cómo queda")
        ok(pg.visible(".foto-explicada .meta", "95 cm"), "(2) y lo descartado se dice, con su porqué")
        pg.captura("foto_explicada_propuesta")
        pg.js("ELEMENTOS_PLANOS.propuesta = { estado: 'listo', propuesta: { S002: [{ tipo: 'texto', texto: 'A' }], "
              "S003: [{ tipo: 'texto', texto: 'B' }] } };")
        pg.pulsar(".foto-explicada button", "Aplicar en 1")
        pg.p.wait_for_timeout(800)
        planos = (enviado.get("cuerpo") or {}).get("planos") or {}
        ok(list(planos) == ["S002"] and planos["S002"][0].get("texto") == "80 cm"
           and planos["S002"][0].get("huella") == "abcd",
           f"(3) «Aplicar» manda la medida de S002 con su huella ({list(planos)})")
        ok(any("medidas puestas" in a for a in pg.avisos()), "(3) y avisa de que se aplica al montar, gratis")
        quedan = pg.p.evaluate("() => Object.keys((ELEMENTOS_PLANOS.propuesta || {}).propuesta || {})")
        ok(quedan == ["S003"], f"(3) la propuesta pendiente de «✨ Elementos» suelta ese plano ({quedan})")
        pg.js("APP.light.video.explicadas = null; pintarLight();")
        ok(pg.esperar(".foto-explicada .meta", "Ya puestas: S002 (1)", 10), "(4) lo puesto se ve")
        pg.pulsar(".foto-explicada button", "Quitar todas")
        pg.p.wait_for_timeout(600)
        igual = (enviado.get("cuerpo") or {}).get("planos")
        ok(igual == {"S002": []}, f"(4) «Quitar todas» manda la lista vacía ({igual})")
        # en un vídeo de ilustración (la respuesta de verdad) no sale nada
        pg.p.unroute("**/explicadas**")
        pg.p.unroute("**/planos/*/explicadas/vista")
        pg.js("APP.light.video.explicadas = null; pintarLight();")
        pg.p.wait_for_timeout(1500)
        ok(not pg.visible(".bloque-light h3", "Medidas sobre las fotos"),
           "(5) en un vídeo de ilustración el bloque no sale")
    finally:
        pg.sin_errores("foto explicada")
        pg.cerrar()

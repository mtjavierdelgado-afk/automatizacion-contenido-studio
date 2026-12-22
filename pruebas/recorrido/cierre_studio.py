"""Recorrido de la rama cierre-studio: una sola clave de YouTube para los dos
bloques de Configuración, y «Estructura: clase» de un guion que llega elegida
al Encargo."""
import json

from prueba_recorrido import Pagina, escenario, ok  # noqa: F401

CUENTAS = "#conf-cuentas .fila-clave:has(input[data-conexion=youtube_clave])"
SEO = "#cuerpo-config section:has(h3:text-is('YouTube (búsquedas SEO)'))"


@escenario
def cierre_studio_una_clave_de_youtube(navegador, datos):
    api = datos["api"]
    pg = Pagina(navegador, datos, nombre="cierre-studio clave")
    try:
        pg.js("conmutarConfig(true);")
        ok(pg.esperar(SEO, "no hace falta ponerla allí", 15), "sin clave, dice que basta con ponerla una vez")
        pg.p.locator(f"{SEO} input[type=password]").fill("AIzaRecorridoUnaSola4321")
        pg.pulsar(f"{SEO} button", "Cambiar")
        ok(pg.esperar("#conf-cuentas", "es la misma", 10) and pg.esperar("#conf-cuentas .pastilla", "4321", 5),
           "guardada en las búsquedas, «Analizar cuentas» la enseña puesta sin recargar")
        ok(not pg.visible(f"{CUENTAS} button", "Quitar"), "y ahí no ofrece quitarla: no es suya")
        pg.pulsar(f"{SEO} button", "Quitar")
        ok(pg.esperar(f"{CUENTAS} button", "Guardar", 10), "«Quitar» la quita de los dos")
        pg.p.locator("#conf-cuentas input[data-conexion=youtube_clave]").fill("AIzaRecorridoOtraMas8765")
        pg.pulsar(f"{CUENTAS} button", "Guardar")
        ok(pg.esperar(SEO, "Ya está", 10) and pg.visible(f"{SEO} .pastilla", "8765"),
           "y al revés: puesta en «Analizar cuentas», las búsquedas la usan")
        ok(not pg.visible(f"{SEO} button", "Quitar"), "sin «Quitar» donde no está")
        pg.captura("cierre_studio_clave_youtube")
        pg.p.locator(f"{CUENTAS} button", has_text="Quitar").click()
        pg.p.wait_for_timeout(1200)
        _r, c = api.get("/api/claves")
        ok(not c["youtube"]["puesta"], "y se queda como estaba")
        pg.sin_errores("una sola clave de YouTube")
    finally:
        pg.cerrar()


@escenario
def cierre_studio_estructura_clase(navegador, datos):
    api = datos["api"]
    _r, cl = api.post("/api/clientes", {"nombre": "Clases del cierre"})
    cid = ((cl or {}).get("cliente") or {}).get("id")
    texto = ("K01 — Calcular el IGV\nUso: adaptar\nFormato: horizontal\nDuración: 300 s\nCTA: suscríbete\n"
             "Estructura: clase\n\nESCENA 1\nVisual: una calculadora\nVoz: «Hoy aprendes a calcular el IGV.»\n")
    r, g = api.post(f"/api/parrilla/proyectos/{cid}/guiones", {"texto": texto})
    ok(r.status_code in (200, 201), f"el guion se guarda ({r.status_code})")
    gid = ((g or {}).get("guion") or ((g or {}).get("guiones") or [{}])[0]).get("id")
    r, e = api.post(f"/api/parrilla/proyectos/{cid}/guiones/{gid}/encargo", {"indice": 0, "estilo": ""})
    if r.status_code == 200:
        ok((e or {}).get("encargo", {}).get("estructura") == "clase", "el encargo del guion trae la clase")
    pg = Pagina(navegador, datos, nombre="cierre-studio estructura")
    try:
        pg.pulsar("#barra-modulos .boton-modulo", "Automatizar")
        pg.js(f"elegirProyectoParrilla({json.dumps(cid)});")
        pg.js("irASeccionParrilla('guiones');")
        ok(pg.esperar("#cuerpo", "Calcular el IGV", 15), "el guion sale en la Parrilla")
        pg.sin_errores("un guion con «Estructura: clase»")
    finally:
        pg.cerrar()

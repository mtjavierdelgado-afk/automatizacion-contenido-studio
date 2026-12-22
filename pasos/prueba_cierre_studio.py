"""Rama cierre-studio (22-12-2026), sin pagar nada ni salir a la red:

  1] «Estructura: clase» en la cabecera de un guion de la Parrilla llega al
     encargo; donde no haría nada (exacto, 2 minutos o menos) no viaja y se
     avisa; y sin la línea, el encargo es el de siempre;
  2] UNA sola clave de YouTube: puesta en «Analizar cuentas» o en «YouTube
     (búsquedas SEO)», la usan los dos; ninguna se copia y la pantalla solo ve
     sus cuatro últimos caracteres;
  3] un rótulo nuevo sale en la frase para la que se decidió aunque el corte
     haya cambiado, y corregir una palabra de la voz no lo quita;
  4] «volver a cortar» desde la API no lleva detrás el revisor (puede pagar);
  5] el piloto por calendario no usa otro estilo si «Estilo:» no existe;
  6] la 2.5D en los vídeos «sin personas» y con manos o bebés.

    python pasos/prueba_cierre_studio.py
"""
import json
import os
import shutil
import sys
import tempfile

CARPETA = tempfile.mkdtemp(prefix="estudio_cierre_")
os.environ["ESTUDIO_SECRETOS"] = os.path.join(CARPETA, "secretos")
os.environ["ESTUDIO_SIMULAR"] = "1"
os.environ.pop("YOUTUBE_API_KEY", None)
os.environ["ESTUDIO_PRESETS"] = os.path.join(CARPETA, "presets.json")
os.environ["ESTUDIO_BANCO_PRESETS"] = os.path.join(CARPETA, "banco")
os.environ["ESTUDIO_AJUSTES"] = os.path.join(CARPETA, "ajustes.json")
os.environ["ESTUDIO_PROYECTOS"] = os.path.join(CARPETA, "proyectos")
os.makedirs(os.environ["ESTUDIO_SECRETOS"], exist_ok=True)

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "pasos"))

import claves as C  # noqa: E402
import cuentas_ajenas as CA  # noqa: E402
import p3_guion as P3  # noqa: E402
import parrilla as PAR  # noqa: E402
import publicar as P  # noqa: E402

_cuenta, _fallos = [0], []


def ok(cond, texto):
    _cuenta[0] += 1
    print(f"  {'ok  ' if cond else 'FALLO'} {texto}")
    if not cond:
        _fallos.append(texto)


GUION = ("C01 — Calcular el IGV\nUso: adaptar\nFormato: horizontal\nDuración: 300 s\nCTA: suscríbete\n"
         "Estructura: clase\n\nESCENA 1\nVisual: una calculadora\nVoz: «Hoy aprendes a calcular el IGV.»\n")


def prueba_estructura():
    print("\n[1] «Estructura: clase» en la Parrilla")

    def enc(viejo="", nuevo=""):
        return PAR.encargo_de(PAR.leer_guion(GUION.replace(viejo, nuevo) if viejo else GUION))

    def avisa(e):
        return any("Estructura:" in a for a in e["avisos"])

    e = enc()
    ok(e.get("estructura") == "clase" and not avisa(e), "viaja en el encargo, sin avisos")
    ok(enc("Estructura: clase", "ESTRUCTURA: «Clase».").get("estructura") == "clase",
       "sin importar mayúsculas, comillas ni el punto")
    sin = enc("Estructura: clase\n", "")
    ok("estructura" not in sin and not avisa(sin), "sin la línea, el encargo no la lleva")
    for valor in ("relato", "", "relato | clase (deja uno)", "… (opcional: «clase» si enseña algo)"):
        e = enc("Estructura: clase", f"Estructura: {valor}")
        ok(e == sin, f"«{valor}» no elige nada: el encargo es el de siempre")
    e = enc("Estructura: clase", "Estructura: novela")
    ok("estructura" not in e and any("novela" in a for a in e["avisos"]), "un valor raro no se aplica y se dice")
    e = enc("Uso: adaptar", "Uso: exacto")
    ok("estructura" not in e and any("Uso: exacto" in a and "Estructura" in a for a in e["avisos"]),
       "con «Uso: exacto» no viaja y se dice por qué")
    e = enc("300 s", "120 s")
    ok("estructura" not in e and any("2 minutos o menos" in a for a in e["avisos"]), "en 2 minutos, tampoco")
    ok(enc("300 s", "121 s").get("estructura") == "clase", "a partir de ahí, sí")
    ok(enc("300 s", "la elijo en el Encargo").get("estructura") == "clase",
       "sin duración se trata como largo, igual que el guion")
    ok(PAR.CLASE_DESDE_S == P3.DURACION_CORTA_S, "y el tope es el mismo que el del guion")
    ok("estructura" not in enc("Estructura: clase", "Tipo de relato: clase"),
       "«Tipo de relato: clase» es otra cosa y no la elige")


def prueba_clave_youtube():
    print("\n[2] una sola clave de YouTube")
    una, otra = "AIzaSyUNACLAVE00000001111", "AIzaSyOTRACLAVE0000002222"
    ok(P.clave_youtube() == "" and not CA.claves_publicas()["youtube"]["puesta"]
       and not C.resumen()["youtube"]["puesta"], "sin ninguna, nadie dice que esté")
    CA.guardar_claves({"youtube_clave": una})
    r = C.resumen()["youtube"]
    ok(P.clave_youtube() == una, "puesta en «Analizar cuentas», la usan las búsquedas")
    ok(r["puesta"] and r["prestada"] and r["cola"] == "…1111", f"y su casilla lo dice ({r})")
    ok(not CA.claves_publicas()["youtube"]["prestada"], "en su sitio no sale como prestada")
    ok(C._leer_json(C.FICHERO, {}).get("youtube", {}).get("clave", "") == "", "sin copiarse al otro almacén")
    C.guardar({"youtube": {"clave": otra}})
    ok(P.clave_youtube() == otra and CA._clave_youtube(CA._claves()) == una,
       "con las dos puestas, cada una manda en su sitio")
    CA.guardar_claves({"youtube_clave": ""})
    y = CA.claves_publicas()["youtube"]
    ok(y == {"puesta": True, "cola": "…2222", "prestada": True}, "al quitar la de cuentas, usa la de las búsquedas")
    CA.guardar_claves({"tope_usd": 4})
    ok(CA._claves().get("youtube_clave") == "", "y guardar otra cosa no la copia")
    via = CA.plan(CARPETA, "youtube", "canal")["vias"][0]
    ok(via["lista"] and not via["motivo"], "la vía gratis de YouTube sale lista")
    ficha = next(f for f in CA.probar_conexiones() if f["proveedor"] == "lectura_youtube")
    ok(ficha["estado"] == "ok", "y «Probar todas las claves» la prueba")
    todo = json.dumps([C.resumen(), CA.claves_publicas()])
    ok(una not in todo and otra not in todo, "la clave entera no sale en ninguna ficha")
    C.guardar({"youtube": {"clave": ""}})
    ok(P.clave_youtube() == "" and not CA.claves_publicas()["youtube"]["puesta"],
       "«Quitar» donde está la quita de los dos sitios")


def prueba_guion_guardado_antes():
    print("\n[1b] un guion guardado antes de esta versión")
    raiz = os.path.join(CARPETA, "parrilla")
    _mid, gids = PAR.anadir_en_formato(raiz, PAR.SIN_PROYECTO, "", GUION)
    ruta = next(os.path.join(d, f) for d, _s, fs in os.walk(raiz) for f in fs
                if f.endswith(".json") and gids[0] in open(os.path.join(d, f), encoding="utf-8").read())

    def como_antes():
        with open(ruta, encoding="utf-8") as fh:
            datos = json.load(fh)
        for m in datos["matrices"]:
            for g in m["guiones"]:
                (g.get("leido") or {}).pop("estructura", None)
        with open(ruta, "w", encoding="utf-8") as fh:
            json.dump(datos, fh, ensure_ascii=False)

    como_antes()
    ok(PAR.leer(raiz, PAR.SIN_PROYECTO, gids[0])["encargo"][0].get("estructura") == "clase", "se relee al abrirlo")
    como_antes()
    ok(PAR.pasar_al_encargo(raiz, PAR.SIN_PROYECTO, gids[0]).get("estructura") == "clase",
       "y al pasarlo al Encargo (el camino del piloto)")
    for linea in ("Estructura del guion: clase", "Estructura: Clase: enseñar paso a paso", "Estructura: [clase]"):
        ok(PAR.leer_guion(GUION.replace("Estructura: clase", linea)).get("estructura") == "clase", f"vale «{linea}»")
    ok("estructura_aviso" not in PAR.leer_guion(GUION.replace("Estructura: clase", "Estructura: no")),
       "«Estructura: no» no da aviso")


class _Suelto:
    """Un objeto al que se le ponen atributos."""


def prueba_cartela_con_otro_corte():
    print("\n[3] un rótulo decidido sobre un corte aún sin guardar")
    import app as servidor  # noqa: PLC0415
    import prueba_pasos_visuales as V  # noqa: PLC0415
    P6 = servidor.PASOS_MODULOS.p6_assets
    V.CARPETA = os.path.join(CARPETA, "video")
    pr, est = V.preparar_proyecto()
    p = V.parametros(V.preparar_arte(pr, ["S001"]))
    p.update(unidades={}, min_s=3.0, max_s=6.0, imagenes="guion")
    p["guion_visual"] = P6.guion_visual.normalizar({
        "origen": "manual", "aprobado": True,
        "planos": [{"id": f"V{i + 1:03}", "bloque": b, "visual": "a port"}
                   for i, (b, _x) in enumerate(V.BLOQUES_LOCUCION)]})
    est.set_params("assets", p)
    plan = P6.planificar(pr, p)
    with open(os.path.join(pr.ruta_trabajo("assets"), "plan.json"), "w", encoding="utf-8") as fh:
        json.dump(plan, fh)
    est.completar("assets", {"plan": "plan.json"})
    est.actualizar_params("assets", {"imagenes": "voz"})
    viejo = {e["id"]: e["narracion"] for e in plan["escenas"]}
    nuevo = {e["id"]: e["narracion"] for e in P6.planificar(pr, est.params("assets"))["escenas"]}
    sid = "S005"
    ok(viejo.get(sid) != nuevo[sid], "el mismo número dice otra cosa en el corte nuevo")
    ctx = _Suelto()
    ctx.id, ctx.proyecto, ctx.estado, ctx.bitacora = "cierre", pr, est, _Suelto()
    ctx.bitacora.anotar = lambda *a, **k: None
    cartela = {"plantilla": "capitulo", "datos": {"texto": "Rotulo", "numero": "3"}}
    servidor._guardar_cartelas_por_unidad(ctx, servidor._cartelas(), {sid: cartela})  # noqa: SLF001
    sale = [e["narracion"] for e in P6.planificar(pr, est.params("assets"))["escenas"] if e.get("cartela")]
    ok(sale == [nuevo[sid]], f"sale en la frase para la que se decidió: {sale}")

    escenas = [{"id": "S001", "narracion": "La primera capa es la luz general de toda la sala."},
               {"id": "S002", "narracion": "Con un solo foco de luz en el techo no basta."}]

    f = {"plantilla": "tesis", "ancla": "Con un solo punto de luz en el techo no basta."}
    ok(P6._voz_corregida(f, escenas[1], escenas), "una palabra corregida: sigue en su plano")  # noqa: SLF001
    ok(not P6._voz_corregida(f, escenas[0], escenas), "otra frase, no")  # noqa: SLF001
    paralela = {"id": "S003", "narracion": "La segunda capa es la luz general de toda la sala."}
    ok(not P6._voz_corregida({"ancla": escenas[0]["narracion"]}, paralela,  # noqa: SLF001
                             escenas + [paralela]),
       "ni una frase paralela, si la suya sigue en el vídeo")
    corregida = {"id": "S001", "narracion": "La primera capa es la luz general de todo el salón."}
    ok(not P6._voz_corregida({"ancla": escenas[0]["narracion"]}, dict(paralela, narracion="La segunda capa es la "  # noqa: SLF001
                             "luz puntual de toda la sala."), [corregida, paralela]),
       "ni si otro plano se le parece más")


def prueba_solo_cortar():
    print("\n[4] «volver a cortar» no llama al revisor")
    import app as servidor  # noqa: PLC0415
    pedidos = []
    ctx = _Suelto()
    ctx.gestor = _Suelto()
    ctx.gestor.estado = lambda _tid: {}
    dobles = {"contexto": lambda _pid: ctx, "_plan_de_ejecucion": lambda *_a: [],
              "lanzar_paso": lambda *_a, **k: (pedidos.append(k), "t")[1]}
    de_antes = {n: getattr(servidor, n) for n in dobles}
    try:
        for n, doble in dobles.items():
            setattr(servidor, n, doble)
        servidor.ejecutar_paso("cierre", "assets", {"solo_cortar": True})
        servidor.ejecutar_paso("cierre", "assets", {"solo_assets": True})
    finally:
        for n, v in de_antes.items():
            setattr(servidor, n, v)
    ok(pedidos[0].get("nombre") == "solo_cortar", "va con nombre propio: sin el revisor detrás")
    ok("nombre" not in pedidos[1], "las imágenes desde su botón siguen con él")


def prueba_piloto_estilo():
    print("\n[5] el piloto y un «Estilo:» que no existe")
    import piloto_auto as A  # noqa: PLC0415
    r = A.razones_antes_de_gastar({"estilo_pedido_mal": "Noche", "estilo_existe": True, "estilo_del_proyecto": True})
    ok(len(r) == 1 and "Noche" in str(r[0]) and not r[0]["salta"], "se para antes de gastar y dice cuál")
    ok(not A.razones_antes_de_gastar({"estilo_existe": True, "estilo_del_proyecto": True}), "sin él, sigue")


def prueba_profundidad():
    print("\n[6] la 2.5D y las personas")
    import camara  # noqa: PLC0415

    def hay(texto, **mas):
        return camara.tiene_personas(dict({"prompt": texto}, **mas))

    ok(not hay("a sofa. no silhouette of a person", sin_personas=True), "un vídeo sin personas la conserva")
    ok(hay("close-up of hands") and hay("a hand on a lamp") and hay("a mother and her baby"), "manos, madres y bebés la quitan")
    ok(not hay("an empty family room") and not hay("a kids' room") and not hay("parents' bedroom")
       and not hay("a hands-free faucet, left-hand side"), "el nombre de una habitación, no")
    ok(not hay("a table, no hands, no people"), "ni lo que se prohíbe")


def main():
    try:
        prueba_estructura()
        prueba_guion_guardado_antes()
        prueba_clave_youtube()
        prueba_cartela_con_otro_corte()
        prueba_solo_cortar()
        prueba_piloto_estilo()
        prueba_profundidad()
    finally:
        shutil.rmtree(CARPETA, ignore_errors=True)
    print(f"\n{_cuenta[0]} comprobaciones, {len(_fallos)} fallos")
    sys.exit(1 if _fallos else 0)


if __name__ == "__main__":
    main()

"""Rama graves-22dic (22-12-2026): los 7 fallos graves de la revisión integral.
Sin pagar nada ni salir a la red:

  1] borrar un proyecto avisa de lo que guarda, y se devuelve entero desde la
     Papelera (estilos, vídeos, guiones de la Parrilla y ficha del negocio);
  2] escribir en el guion y dejarlo como estaba no deja obsoleta la voz ya
     grabada, y arregla los vídeos a los que ya les pasó;
  3] lo programado que saldría con un texto, una portada o un montaje viejos se
     dice, red por red;
  4] el corte por escenas aguanta aprobar el guion visual, añadir y quitar
     líneas y «Entra con», y no vuelve a pagar ninguna imagen;
  5] guardar el guion visual desde el editor no pierde la escena de cada línea;
  6] «Otro idioma»: los mismos planos que el original, comprobado ANTES de
     grabar la voz.

    python pasos/prueba_graves.py
"""
import copy
import json
import os
import sys
import tempfile
import traceback

CARPETA = tempfile.mkdtemp(prefix="estudio_graves_")
for clave, nombre in (("ESTUDIO_SECRETOS", "secretos"), ("ESTUDIO_PRESETS", "presets.json"),
                      ("ESTUDIO_BANCO_PRESETS", "banco"), ("ESTUDIO_AJUSTES", "ajustes.json"),
                      ("ESTUDIO_PROYECTOS", "proyectos"), ("ESTUDIO_BANCO", "banco_imagenes")):
    os.environ[clave] = os.path.join(CARPETA, nombre)
os.environ["ESTUDIO_SIMULAR"] = "1"
os.makedirs(os.environ["ESTUDIO_SECRETOS"], exist_ok=True)
os.makedirs(os.environ["ESTUDIO_PROYECTOS"], exist_ok=True)

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "pasos"))

from nucleo.estado import Estado  # noqa: E402
from nucleo.proyecto import Proyecto  # noqa: E402

import guion_visual as GV  # noqa: E402
import medios  # noqa: E402
import otro_idioma as OI  # noqa: E402
import p6_assets as P6  # noqa: E402
import prueba_corte_escenas as D6  # noqa: E402
import prueba_pasos_visuales as V  # noqa: E402
import publicar as PUB  # noqa: E402

V.CARPETA = os.path.join(CARPETA, "visual")
_cuenta, _fallos = [0], []


def ok(cond, texto):
    _cuenta[0] += 1
    print(f"  {'ok  ' if cond else 'FALLO'} {texto}")
    if not cond:
        _fallos.append(texto)


def igual(a, b, texto):
    ok(a == b, texto if a == b else f"{texto}\n        salió:    {a!r}\n        esperado: {b!r}")


# ------------------------------------------------------------- 1] la papelera
def prueba_borrar_y_recuperar(servidor, web):
    print("\n[1] borrar un proyecto avisa y se puede devolver")
    raiz = servidor.raiz_proyectos()
    cid = web.post("/api/clientes", json={"nombre": "Casa Clara"}).json()["cliente"]["id"]
    igual(web.get(f"/api/clientes/{cid}/contenido").json()["guarda"], [],
          "un proyecto sin nada guardado no avisa de nada")
    servidor.CLIENTES.asignar(raiz, "pr_uno", cid)
    servidor.CLIENTES.asignar(raiz, "pr_dos", cid)
    servidor.CLIENTES.asignar_video(raiz, "un_video", cid)
    servidor.PARRILLA.guardar_marca(raiz, cid, {"quien": "Interiorismo en Lima"})
    guarda = web.get(f"/api/clientes/{cid}/contenido").json()["guarda"]
    ok("la ficha de la marca" in guarda, f"dice lo que guarda antes de borrar ({guarda})")
    ok(web.delete(f"/api/clientes/{cid}").status_code == 200, "se borra")
    lista = web.get("/api/clientes").json()
    ok(cid not in [c["id"] for c in lista["clientes"]], "ya no está en la lista")
    igual([(a["id"], a["nombre"], a["estilos"], a["videos"]) for a in lista["apartados"]],
          [(cid, "Casa Clara", 2, 1)], "sale en los apartados, con lo que era suyo")
    # mientras estaba borrado, uno de sus estilos se fue a otro proyecto y su nombre se usó
    otro = web.post("/api/clientes", json={"nombre": "Casa Clara"}).json()["cliente"]["id"]
    servidor.CLIENTES.asignar(raiz, "pr_dos", otro)
    r = web.post(f"/api/clientes/{cid}/recuperar")
    ok(r.status_code == 200, f"se devuelve ({r.status_code} {r.text[:200]})")
    lista = web.get("/api/clientes").json()
    igual({c["id"]: c["nombre"] for c in lista["clientes"]}.get(cid), "Casa Clara (recuperado)",
          "vuelve, sin chocar con el que ya usa su nombre")
    igual((lista["estilos"].get("pr_uno"), lista["estilos"].get("pr_dos")), (cid, otro),
          "con su estilo; el que ya se movió a otro proyecto se queda allí")
    ok(servidor.PARRILLA.marca_de(raiz, cid).get("quien") == "Interiorismo en Lima",
       "y su marca vuelve a verse")
    igual(lista["apartados"], [], "la papelera queda vacía")
    ok(web.post(f"/api/clientes/{cid}/recuperar").status_code == 400, "no se devuelve dos veces")


# ------------------------------------------------- 2] escribir y dejarlo igual
def _estados(estado):
    return {f["id"]: f["estado"] for f in estado.resumen()["pasos"]} if isinstance(
        estado.resumen(), dict) else {f["id"]: f["estado"] for f in estado.resumen()}


def prueba_escribir_y_deshacer():
    print("\n[2] escribir en el guion y dejarlo como estaba no cuesta")
    _pr, es = V.preparar_proyecto()
    firma = es.firma("voz")
    es.actualizar_params("guion", {"bloques": {"B001": "otra cosa"}})
    ok(es.firma("voz") != firma, "un cambio de verdad sí deja la voz por rehacer")
    es.actualizar_params("guion", {"bloques": {}})
    igual(es.firma("voz"), firma, "al dejarlo como estaba, la voz ya grabada sigue valiendo")
    es.actualizar_params("guion", {"bloques": {"B001": "otra cosa"}})
    es.actualizar_params("guion", {"bloques": {"B001": ""}})
    igual(es.firma("voz"), firma, "y también si lo que queda es un bloque en blanco")

    # el vídeo que YA estaba así: guardado `{}` de antes, con la voz hecha sin la clave
    es._doc["pasos"]["guion"]["params"]["bloques"] = {}
    es._cache = {}
    ok(es.firma("voz") != firma, "(un vídeo de antes con el fallo: la voz sale por rehacer)")
    es.actualizar_params("guion", {"bloques": {"B001": "x"}})
    es.actualizar_params("guion", {"bloques": {}})
    igual(es.firma("voz"), firma, "al tocarlo, ese vídeo también se arregla")

    # y al revés: una voz grabada con `{}` guardado no se mueve
    _pr, es = V.preparar_proyecto()
    es._doc["pasos"]["guion"]["params"]["bloques"] = {}
    es._cache = {}
    es._doc["pasos"]["voz"]["firma"] = suya = es._firma("voz")
    es.actualizar_params("guion", {"bloques": {"B001": "x"}})
    es.actualizar_params("guion", {"bloques": {}})
    igual(es.firma("voz"), suya, "una voz grabada con la corrección vacía guardada tampoco se mueve")

    # un bloque añadido a mano en blanco NO se tira: sin él no estaría el bloque
    es.actualizar_params("guion", {"insertados": [{"id": "B900", "tras": "B001"}],
                                   "bloques": {"B900": ""}})
    ok("B900" in (es.params("guion").get("bloques") or {}), "un bloque añadido y aún en blanco se queda")


# ------------------------------------------------------------ 3] lo programado
def prueba_programado_cambiado():
    print("\n[3] lo programado que saldría con algo viejo, se dice")
    ajustes = PUB.ajustes_de(CARPETA, "_ninguno")
    info = {"pid": "v1", "nombre": "Reel", "mp4_huella": "h1"}
    datos = PUB._leer_video(CARPETA, "v1")
    datos["textos"] = {"instagram": {"descripcion": "Un baño más grande", "hashtags": ["bano"]},
                       "youtube": {"titulo": "Baño pequeño", "descripcion": "Tres trucos"}}

    def envio(red, lote):
        campos = PUB.campos_del_lote([red], datos, ajustes, info)
        return {"id": f"e_{red}", "red": red, "lote": lote, "estado": "programado",
                "cuando": "2099-12-24T19:00:00", "mp4_huella": "h1",
                "enviado": {k: v for k, v in PUB.textos_enviados(campos).items()
                            if PUB._campo_de_red(k, red)},
                "ajustes_mandados": PUB.ajustes_que_salen(red, datos, ajustes, info)}

    datos["envios"] = [envio("instagram", "l1"), envio("youtube", "l2")]

    def que(datos_, info_=info):
        return {x["red"]: x["que"] for x in PUB.programados_cambiados(datos_, ajustes, info_)}
    igual(que(datos), {}, "sin tocar nada, no avisa")
    otro = copy.deepcopy(datos)
    otro["textos"]["instagram"]["descripcion"] = "Un baño enorme"
    igual(que(otro), {"instagram": ["el texto"]}, "cambiar el texto de una red avisa solo de esa")
    otro = copy.deepcopy(datos)
    otro["textos"]["youtube"]["titulo"] = "Otro título"
    igual(que(otro), {"youtube": ["el título"]}, "y dice «el título» si es eso")
    igual(que(datos, dict(info, mp4_huella="h2")),
          {"instagram": ["el vídeo montado"], "youtube": ["el vídeo montado"]},
          "un montaje nuevo avisa en las dos")
    otro = copy.deepcopy(datos)
    otro["envios"][0]["estado"] = "publicado"
    otro["textos"]["instagram"]["descripcion"] = "Un baño enorme"
    igual(que(otro), {}, "lo ya publicado no avisa: no hay nada que volver a programar")
    # la portada: solo a quien le llega
    otro = copy.deepcopy(datos)
    otro["portada"] = {"ms": 1500, "youtube": True}
    igual(que(otro), {"instagram": ["la portada"], "youtube": ["la portada"]}, "elegir un fotograma avisa")
    otro["portada"] = {"ms": None, "youtube": True, "tiktok_imagen": True}
    igual(que(otro), {}, "marcar casillas de otra red, sin portada elegida, no avisa")
    base = copy.deepcopy(datos)
    base["portada"] = {"ms": 1500}
    for e in base["envios"]:
        e["ajustes_mandados"] = PUB.ajustes_que_salen(e["red"], base, ajustes, info)
    base["portada"]["youtube"] = True
    igual(que(base), {"youtube": ["la portada"]}, "la casilla de la miniatura de YouTube avisa solo de YouTube")
    # lo que se reintentó: puede haber salido lo del primer intento
    otro = copy.deepcopy(datos)
    mandado = {"enviado": otro["envios"][0]["enviado"], "ajustes_mandados": otro["envios"][0]["ajustes_mandados"]}
    otro["envios"][0]["intentos_antes"] = [
        mandado, {"enviado": {"instagram_title": "PRECIO 50"}, "ajustes_mandados": None}]
    r = PUB.programados_cambiados(otro, ajustes, info)
    ok(len(r) == 1 and r[0]["dudoso"] and r[0]["que"] == ["el texto"],
       "un reintento avisa si CUALQUIERA de los intentos anteriores llevaba otro texto")
    # la hora ya pasó: no se avisa, y solo se cancela si Upload-Post dice que sigue en cola
    otro = copy.deepcopy(datos)
    for e in otro["envios"]:
        e.update(cuando="2026-12-01T10:00:00", job_id="j1")
    igual(que(otro, dict(info, mp4_huella="h2")), {}, "si su hora ya pasó no invita a cancelarlo")
    prueba_cancelar_vencido(otro)
    viejo = copy.deepcopy(datos)
    for e in viejo["envios"]:
        e.pop("enviado"), e.pop("ajustes_mandados")
    igual(que(viejo), {}, "un envío de antes, que no apuntó lo que mandó, no se inventa nada")


class _UploadPost:
    """Contesta siempre lo mismo a «¿cómo va?» y apunta lo que se le cancela."""
    def __init__(self, general):
        self.general, self.cancelados = general, []

    def estado(self, **_quien):
        if isinstance(self.general, int):
            raise PUB.UP.ErrorUploadPost("no contesta", self.general)
        return {"estado": self.general, "redes": {}, "job_id": "j1"}

    def cancelar(self, job_id):
        self.cancelados.append(job_id)
        return {"ok": True}


def prueba_cancelar_vencido(datos):
    real = PUB.cliente

    def cancelar(general, cuando="2026-12-01T10:00:00"):
        """-> (¿se canceló?, estado en que queda, mensaje)"""
        for e in datos["envios"]:
            e.update(estado="programado", cuando=cuando)
        PUB._escribir(PUB._ruta_video(CARPETA, "v1"), datos)
        subida = _UploadPost(general)
        PUB.cliente = lambda *_a: subida
        mensaje = ""
        try:
            PUB.cancelar(CARPETA, "v1", "e_instagram")
        except PUB.ErrorPublicar as fallo:
            mensaje = str(fallo)
        finally:
            PUB.cliente = real
        quedo = next(e for e in PUB._leer_video(CARPETA, "v1")["envios"] if e["id"] == "e_instagram")
        return bool(subida.cancelados), quedo["estado"], mensaje

    igual(cancelar("scheduled")[:2], (True, "cancelado"), "pasada su hora, si sigue en cola se cancela")
    hecho, estado, mensaje = cancelar("completed")
    igual((hecho, estado), (False, "publicado"), "si ya salió, no se da por cancelado (se publicaría dos veces)")
    ok("ya pasó" in mensaje, "(y lo dice)")
    hecho, estado, mensaje = cancelar("in_progress")
    ok(not hecho and "publicando" in mensaje, "si se está publicando, lo dice y no lo cancela")
    igual(cancelar(500)[:2], (False, "programado"), "si Upload-Post no contesta, no se cambia nada")
    igual(cancelar(404)[:2], (False, "comprobar"), "si nadie sabe si salió, pasa a «comprobar»")
    PUB.cancelar(CARPETA, "v1", "e_instagram")
    igual(next(e["estado"] for e in PUB._leer_video(CARPETA, "v1")["envios"] if e["id"] == "e_instagram"),
          "cancelado", "(que se puede quitar de la lista: no se queda ahí para siempre)")
    hace_poco = (PUB.ahora_lima() - PUB.dt.timedelta(minutes=2)).isoformat()
    igual(cancelar(404, hace_poco)[:2], (False, "programado"), "recién pasada su hora, espera")


# ---------------------------------------------------- 4] la voz y la imagen a la par
BLOQUES_D6 = [(f"B{i + 1:03d}", t) for i, t in enumerate(D6.VOZ_D6)]
LO_QUE_DICEN = [e["voz"] for e in D6.VISUALES_D6[:4]] + [D6.VOZ_D6[4]]


def _video(gv, bloques=None):
    """Un vídeo con la voz de D6 y ese guion visual. -> (proyecto, estado, params)"""
    V.BLOQUES_LOCUCION = bloques or BLOQUES_D6
    pr, es = V.preparar_proyecto()
    p = V.parametros("/nada")
    # sin estilo de referencia: el motor es de mentira y lo que se mide es el corte
    p.update(unidades={}, motor_imagen="openai", imagenes_previas=[], imagenes="guion",
             guion_visual=gv, banco_imagenes=os.path.join(CARPETA, "banco_de_esta_prueba"))
    p["estilo"]["referencias"] = [V._lamina(os.path.join(CARPETA, "estilo.png"), 77)]
    return pr, es, p


def _gv(corte=2, visuales=None, **mas):
    return dict({"origen": "parrilla", "planos": [], "aprobado": False, "sin_sorteo": True,
                 "visuales": copy.deepcopy(visuales or _VISUALES), "corte_escenas": corte}, **mas)


_VISUALES = [{"voz": e["voz"], "visual": list(e["visual"])} for e in D6.VISUALES_D6]


def _dicho(pr, p):
    plan = P6.planificar(pr, p)
    return [((e.get("linea_gv") or {}).get("visual"), e["narracion"]) for e in plan["escenas"]], plan


def prueba_corte_aguanta():
    print("\n[4] cada escena con su voz, se toque lo que se toque")
    bloques = [{"id": b, "texto": t} for b, t in BLOQUES_D6]
    pr, es, p = _video(_gv())
    solo, _plan = _dicho(pr, p)
    igual([v for _l, v in solo], LO_QUE_DICEN, "recién creado: cada imagen con la voz de su escena")
    _pr1, _es1, p1 = _video(_gv(corte=True))
    igual(_dicho(_pr1, p1)[0], solo, "el mismo corte que la primera versión")

    aprobado = _gv(aprobado=True, planos=GV.casar(GV.normalizar_visuales(_VISUALES), bloques,
                                                  con_escena=True)[0])
    pr, es, p2 = _video(aprobado)
    igual(_dicho(pr, p2)[0], solo, "aprobarlo tal cual no mueve ni un plano (antes se descuadraba)")

    marca = copy.deepcopy(_VISUALES)
    marca[3]["visual"].append("Detalle de la textura")
    marca[3]["entra_con"] = ["", "acabados mate y"]
    pr, es, p3 = _video(_gv(visuales=marca))
    con_marca, plan = _dicho(pr, p3)
    igual([v for _l, v in con_marca[:3]], LO_QUE_DICEN[:3],
          "una marca «Entra con» en la escena 4 no descuadra las demás")
    igual(con_marca[4], ("Detalle de la textura", "acabados mate y con textura."),
          "y su imagen entra justo con esas palabras")
    ok(all("escena" not in (e.get("linea_gv") or {}) for e in plan["escenas"]),
       "la escena no viaja al plano (ni a su prompt ni a su firma)")

    menos = copy.deepcopy(aprobado)
    menos["planos"].pop(2)
    pr, es, p4 = _video(menos)
    dicho = _dicho(pr, p4)[0]
    igual([dicho[0][1], dicho[2][1], dicho[3][1]], [LO_QUE_DICEN[0], *LO_QUE_DICEN[3:]],
          "quitar la línea de una escena alarga la de antes; el resto, igual")

    sin_voz = copy.deepcopy(_VISUALES)
    sin_voz.insert(2, {"voz": "", "visual": ["Un plano sin voz"]})
    # (la Parrilla la deja sin aprobar y pide mirarla: aqui ya esta mirada)
    pr, es, p5 = _video(_gv(visuales=sin_voz, aprobado=True, planos=GV.casar(
        GV.normalizar_visuales(sin_voz), bloques, con_escena=True)[0]))
    dicho = _dicho(pr, p5)[0]
    igual([v for _l, v in dicho][0], LO_QUE_DICEN[0], "una escena sin voz no tumba el corte de las demás")
    igual([v for _l, v in dicho][-3:], LO_QUE_DICEN[2:], "(ni las de después)")

    cifras_v = [{"voz": "Mide bien tu sala antes de comprar nada para ella.", "visual": ["La sala"]},
                {"voz": "Medidas: 90, 120 y 45 cm.", "visual": ["Las medidas"]},
                {"voz": "El pasillo tiene que quedar siempre libre de muebles.", "visual": ["El pasillo"]}]
    cifras_b = [("B001", "Mide bien tu sala antes de comprar nada para ella. Medidas: noventa,"),
                ("B002", "ciento veinte y cuarenta y cinco centímetros. El pasillo tiene que quedar siempre "
                         "libre de muebles.")]
    casadas = GV.casar(GV.normalizar_visuales(cifras_v), [{"id": b, "texto": t} for b, t in cifras_b],
                       con_escena=True)[0]
    pr, es, p7 = _video(_gv(visuales=cifras_v, aprobado=True, planos=casadas), cifras_b)
    igual([v for _l, v in _dicho(pr, p7)[0]],
          [cifras_v[0]["voz"], "Medidas: noventa, ciento veinte y cuarenta y cinco centímetros.", cifras_v[2]["voz"]],
          "una escena con cifras, que la voz dice con letras, no descuadra las demás")

    igual(P6.planificar(pr, p7)["informe"]["guion_visual"].get("descuadre"), None,
          "(y sus cifras no frenan al piloto)")
    # un video de la primera version que por las cifras se corto por bloques: guardarlo no lo recorta
    pr, es, v1 = _video(_gv(corte=True, visuales=cifras_v, aprobado=True,
                            planos=[{k: v for k, v in pl.items() if k != "escena"} for pl in casadas]), cifras_b)
    guardado = _gv(visuales=cifras_v, aprobado=True, planos=casadas, corte_exacto=True)
    igual(_dicho(pr, dict(v1, guion_visual=guardado))[0], _dicho(pr, v1)[0],
          "un vídeo de antes con cifras no cambia de planos al guardar su guion visual")

    otra_escena = [BLOQUES_D6[0], ("B002", "Compra un sofá gris con patas altas de metal."), *BLOQUES_D6[2:]]
    distintas = copy.deepcopy(_VISUALES)
    pr, es, p8 = _video(dict(aprobado, visuales=distintas), otra_escena)
    informe = _dicho(pr, p8)[1]["informe"]["guion_visual"]
    ok(informe.get("descuadre") is True and informe["avisos"],
       "una sola escena con la voz reescrita también se avisa")

    voz_nueva = [(b, "Un texto que no tiene nada que ver con aquello.") for b, _t in BLOQUES_D6]
    pr, es, p6 = _video(dict(aprobado), voz_nueva)
    informe = _dicho(pr, p6)[1]["informe"]["guion_visual"]
    avisos = informe["avisos"]
    ok(informe.get("descuadre") is True, "(y queda marcado, para que el piloto no lo publique solo)")
    ok(any("no dice lo mismo que las escenas" in a for a in avisos),
       "si la voz ya no es la de la Parrilla, lo avisa en vez de callarse")


def prueba_no_repaga():
    print("\n[4b] aprobar el guion visual con las imágenes hechas no paga ninguna")
    bloques = [{"id": b, "texto": t} for b, t in BLOQUES_D6]
    llamadas = []
    motor = medios.motor("imagen_openai/imagen.py")
    antes = P6._producir_imagen, motor.generar
    P6._producir_imagen, motor.generar = V._motor_de_mentira(llamadas)
    try:
        pr, es, p = _video(_gv())

        def tanda(params):
            n = len(llamadas)
            es.set_params("assets", params)
            es.marcar_ejecutando("assets")
            r = P6.ejecutar(pr, params, lambda *a, **k: None)
            es.completar("assets", r["salidas"], r["unidades"])
            return llamadas[n:], r
        pagadas, r = tanda(p)
        ok(len([x for x in pagadas if x]) >= 5, f"la primera vez se dibujan ({len(pagadas)})")
        p = dict(p, guion_visual=_gv(aprobado=True, planos=GV.casar(
            GV.normalizar_visuales(_VISUALES), bloques, con_escena=True)[0]))
        pagadas, r = tanda(p)
        igual(pagadas, [], "aprobarlo después no vuelve a pagar ninguna")
        igual([e["narracion"] for e in r["plan"]["escenas"]], LO_QUE_DICEN, "y la voz sigue en su sitio")
        prueba_otro_idioma(pr, es)
    finally:
        P6._producir_imagen, motor.generar = antes


# --------------------------------------------------------------- 6] otro idioma
def prueba_otro_idioma(pr, es):
    print("\n[6] «Otro idioma»: los mismos planos, comprobado antes de grabar la voz")
    datos = OI.material(pr, es, P6)
    ok(datos["modo_guion"] and len(datos["lineas"]) == 5, "se lee la línea que cortó cada plano")
    frases = ["These three things give away an old kitchen for good. One: everything glossy, white and cold.",
              "Now matte wood rules, with walls painted in warm earth tones.",
              "Two: appliances on display. Much better hidden away, with a clear counter.",
              "Three: shiny tiles pretending to be marble. What is coming next: matte finishes with texture.",
              "Comment KITCHEN with how many yours has and get the guide."]

    def traducir(textos):
        trozos = {}
        for trozo, frase in zip(datos["trozos"], textos):
            palabras, n = frase.split(), len(trozo["partes"])
            # cada parte en su bloque, partida como caiga
            corte = [len(palabras) * i // n for i in range(n + 1)]
            trozos[trozo["id"]] = [" ".join(palabras[a:b]) for a, b in zip(corte, corte[1:])]
        return {"trozos": trozos, "sueltos": {}, "propios": {}, "cartelas": {}}

    traduccion = traducir(frases)
    copia = pr.duplicar(os.path.join(CARPETA, "proyectos"), "En ingles")
    est = Estado(copia)
    OI.preparar_copia(copia, est, datos, traduccion, "en", voz_id="v", origen=pr.id, p6=P6)
    gv = est.params("assets")["guion_visual"]
    igual([e["voz"] for e in gv["visuales"]], frases, "cada línea va atada a su frase traducida")
    # la voz «grabada» en inglés, y el corte de verdad con ella
    _bloques, esperadas, _t = OI.textos_traducidos(datos, traduccion)
    V.BLOQUES_LOCUCION = list(_bloques.items())
    meta, _s = V.locucion_falsa()
    ruta = medios.salida_de(copia, "voz", claves=("meta",), patrones=(r"audio_meta\.json",), estado=est)
    medios.escribir_json(ruta, meta)
    plan = P6.planificar(copia, est.params("assets"))
    igual([e["narracion"] for e in plan["escenas"]], frases, "y con la voz grabada salen esos mismos planos")
    igual(OI.comprobar_planos(copia, est, P6, datos, esperadas)["planos"], 5, "la comprobación final pasa")

    # y si no saliera igual, se sabe antes de grabar: la traducción pierde un plano
    otra = pr.duplicar(os.path.join(CARPETA, "proyectos"), "Mal")
    est = Estado(otra)
    real = P6._corte_por_escenas
    P6._corte_por_escenas = lambda *a, **k: None
    try:
        OI.preparar_copia(otra, est, datos, traduccion, "en", voz_id="v", origen=pr.id, p6=P6)
        ok(False, "un corte distinto tiene que parar antes de grabar la voz")
    except OI.ErrorOtroIdioma as fallo:
        ok("No se ha grabado la voz" in str(fallo), "un corte distinto para antes de grabar la voz")
    finally:
        P6._corte_por_escenas = real
    ok(OI._dice_lo_de_al_lado("cold. Now matte wood rules", "one: white and cold.", ["Now matte wood rules"])
       and not OI._dice_lo_de_al_lado("it costs 150 soles", "it costs one hundred and fifty soles",
                                      ["paint it all white"]),
       "con la voz hecha: la frase de al lado para, una cifra escrita de otra forma no")
    ok(not OI._dice_lo_suyo("Now matte wood rules", frases[0] + " Now matte wood rules"),
       "un plano con la frase de al lado pegada no pasa por bueno")
    ok(OI._dice_lo_suyo("Now matte wood rules with walls", "now matte woods rules, with walls"),
       "una palabra oída distinta, sí")


# -------------------------------------------------- 5] guardar desde el editor
def prueba_editor(servidor, web):
    print("\n[5] guardar el guion visual no pierde la escena de cada línea")
    bloques = [{"id": b, "texto": t} for b, t in BLOQUES_D6]
    real, servidor._bloques_del_guion = servidor._bloques_del_guion, lambda _ctx: bloques
    try:
        pid = Proyecto.crear(servidor.raiz_proyectos(), "editor escenas").id
        ctx = servidor.contexto(pid)
        servidor._opciones_al_crear(ctx, "", {"imagenes": "guion", "visuales": _VISUALES})
        gv = ctx.estado.params("assets")["guion_visual"]
        igual(gv["corte_escenas"], 2, "un vídeo nuevo corta por escenas")
        f = servidor._ficha_guion_visual(ctx)
        igual([p["escena"] for p in f["propuesta"]], [0, 1, 2, 3, 4], "la propuesta dice la escena de cada línea")
        igual(f["escenas"], [e["voz"] for e in _VISUALES], "y la ficha, la voz de cada una")
        planos = copy.deepcopy(f["propuesta"])
        planos.insert(1, {"bloque": "", "visual": "Detalle del brillo", "escena": 0})
        planos[4].update(entra_con="acabados mate y")
        r = web.put(f"/api/proyectos/{pid}/guion_visual", json={"planos": planos})
        ok(r.status_code == 200, f"se guarda ({r.status_code} {r.text[:200]})")
        gv = ctx.estado.params("assets")["guion_visual"]
        igual((gv["corte_escenas"], [p["escena"] for p in gv["planos"]]), (2, [0, 0, 1, 2, 3, 4]),
              "con su escena, también la línea nueva")
        ok(all(p["bloque"] for p in gv["planos"]), "y el bloque lo pone el Studio")
        igual(r.json()["entra_con_sin_casar"], [], "la marca que está en la voz de su escena no avisa")
        # una pestaña de antes de actualizar no manda la escena: sale de su línea
        sin = [{k: v for k, v in p.items() if k != "escena"} for p in gv["planos"]]
        web.put(f"/api/proyectos/{pid}/guion_visual", json={"planos": sin})
        despues = ctx.estado.params("assets")["guion_visual"]["planos"]
        igual([(p["escena"], p["bloque"]) for p in despues], [(p["escena"], p["bloque"]) for p in gv["planos"]],
              "guardar sin decir la escena no las junta todas en la primera")
        # y si en esa pestaña se corrigió una línea, sigue en su escena
        igual([p["escena"] for p in servidor._planos_en_su_escena(ctx, {
            "visuales": gv["visuales"], "planos": [dict(gv["planos"][0], escena=n) for n in (0, 1, 1)]},
            [{k: v for k, v in gv["planos"][0].items() if k != "escena"}] * 3)], [0, 1, 1],
              "ni juntar dos líneas iguales de dos escenas")
        sin[1]["visual"], sin[4]["visual"] = "Detalle del brillo, corregido", "Otra textura"
        web.put(f"/api/proyectos/{pid}/guion_visual", json={"planos": sin})
        despues = ctx.estado.params("assets")["guion_visual"]["planos"]
        igual([p["escena"] for p in despues], [0, 0, 1, 2, 3, 4], "ni corregir una línea la cambia de escena")
        ok("corte_exacto" not in ctx.estado.params("assets")["guion_visual"], "(un vídeo nuevo no lleva la marca de los viejos)")
        # el guion se rehízo con menos bloques: se puede guardar
        cortos = [dict(bloques[0], texto=" ".join(b["texto"] for b in bloques[:3])), *bloques[1:2]]
        servidor._bloques_del_guion = lambda _ctx: cortos
        r = web.put(f"/api/proyectos/{pid}/guion_visual", json={"planos": despues})
        ok(r.status_code == 200, f"con el guion rehecho también se guarda ({r.status_code} {r.text[:120]})")
        servidor._bloques_del_guion = lambda _ctx: bloques
        # la primera versión del corte, YA guardado a mano (o copiado a otro idioma):
        # abrirlo y guardarlo sin tocar nada no cambia por dónde corta
        pid = Proyecto.crear(servidor.raiz_proyectos(), "primera version").id
        ctx = servidor.contexto(pid)
        viejos = [{"bloque": b["id"], "visual": f"plano {b['id']}"} for b in bloques]
        ctx.estado.actualizar_params("assets", {"imagenes": "guion", "guion_visual": _gv(
            corte=True, aprobado=True, planos=viejos)})
        ok(servidor._ficha_guion_visual(ctx)["escenas"] == [], "un vídeo ya guardado de la primera versión elige bloque")
        web.put(f"/api/proyectos/{pid}/guion_visual", json={"planos": viejos})
        gv = ctx.estado.params("assets")["guion_visual"]
        igual(([p["bloque"] for p in gv["planos"]], gv["corte_escenas"], "escena" in gv["planos"][0]),
              ([b["id"] for b in bloques], True, False), "y guardarlo lo deja como estaba")
        # un vídeo de antes, sin escenas: igual que siempre
        pid = Proyecto.crear(servidor.raiz_proyectos(), "editor de antes").id
        ctx = servidor.contexto(pid)
        ctx.estado.actualizar_params("assets", {"imagenes": "guion", "guion_visual": {
            "origen": "parrilla", "planos": [], "aprobado": False, "visuales": _VISUALES}})
        f = servidor._ficha_guion_visual(ctx)
        ok(f["escenas"] == [] and all("escena" not in p for p in f["propuesta"]),
           "un vídeo de antes sigue eligiendo bloque")
        web.put(f"/api/proyectos/{pid}/guion_visual", json={"planos": f["propuesta"]})
        ok("corte_escenas" not in ctx.estado.params("assets")["guion_visual"],
           "y guardarlo no le añade nada (regla 1)")
    finally:
        servidor._bloques_del_guion = real


def _con_servidor():
    from fastapi.testclient import TestClient                     # noqa: PLC0415
    import app as servidor                                        # noqa: PLC0415
    base = os.environ["ESTUDIO_PROYECTOS"]
    servidor.fijar_raiz_proyectos(base)
    web = TestClient(servidor.app)
    prueba_borrar_y_recuperar(servidor, web)
    prueba_editor(servidor, web)


def main():
    print("LOS 7 GRAVES DEL 22-12-2026")
    for prueba in (prueba_escribir_y_deshacer, prueba_programado_cambiado, prueba_corte_aguanta,
                   prueba_no_repaga, _con_servidor):
        try:
            prueba()
        except Exception:                                    # noqa: BLE001
            _fallos.append(f"{prueba.__name__} lanzó un error")
            print(traceback.format_exc())
    print("\n" + "=" * 70)
    if _fallos:
        print(f"FALLAN {len(_fallos)} de {_cuenta[0]} comprobaciones:")
        for fallo in _fallos:
            print(f"  - {fallo.splitlines()[0]}")
        return 1
    print(f"GRAVES OK: {_cuenta[0]} comprobaciones pasan")
    return 0


if __name__ == "__main__":
    sys.exit(main())

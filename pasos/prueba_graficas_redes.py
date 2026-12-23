"""Las comprobaciones de las gráficas por red (rama graficas-6-redes, 22-12-2026).

    python pasos/prueba_graficas_redes.py              # todo
    python pasos/prueba_graficas_redes.py guardado api # solo esas partes

Las cuatro cosas que no se ven mirando una imagen: que lo de siempre no cambia
(los 8 tamaños y las piezas que nunca se adaptaron), que una versión sabe si su
original ha cambiado y nunca pisa un retoque, que «Tus plantillas» solo cambia lo
que se marcó, y que el ZIP trae cada imagen en su carpeta. Necesita el navegador
que pinta las gráficas (ESTUDIO_EDGE). No baja nada ni llama a ninguna IA."""
import copy
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import zipfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, AQUI)
os.environ["ESTUDIO_SIN_DESCARGAS"] = "1"

import graficas as G  # noqa: E402
import graficas_capas as C  # noqa: E402
import graficas_carrusel as K  # noqa: E402
import graficas_crear as CREAR  # noqa: E402
import graficas_mis_plantillas as M  # noqa: E402
import graficas_plantillas as PL  # noqa: E402
import graficas_redes as R  # noqa: E402

CUENTA = {"ok": 0, "mal": 0}
CID = "cafe"
OCHO = ["v45", "v34", "c11", "h916", "tt", "pin", "h19", "h169"]
TODOS = [s["id"] for s in R.SITIOS]


def ok(cond, que):
    CUENTA["ok" if cond else "mal"] += 1
    if not cond:
        print(f"  MAL: {que}")


def falla(que, fn, clase=G.ErrorGraficas, dice=""):
    try:
        fn()
    except clase as fallo:
        ok(dice in str(fallo), f"{que} (dice: {fallo})")
        return
    ok(False, que)


def _foto(raiz, color, lado=(1200, 900)):
    from PIL import Image, ImageDraw                        # noqa: PLC0415
    im = Image.new("RGB", lado, color)
    ImageDraw.Draw(im).ellipse((300, 200, 700, 600), fill=(240, 220, 180))
    salida = io.BytesIO()
    im.save(salida, "PNG")
    return G.guardar_imagen(raiz, CID, salida.getvalue())


def contexto(raiz):
    return {"kit": G.leer_kit(raiz, CID), "logo": None, "oscuro": None, "marca": "Casas con Luz",
            "imagen_de": lambda nombre: G.ruta_imagen(raiz, CID, nombre)}


def publicacion(raiz, foto, titulo="Que tu sala parezca de hotel", n=2):
    x = contexto(raiz)
    doc = G._con_turno(lambda p: CREAR.crear(p, "publicacion", n, "v45", [("portada", {"titulo": titulo})], foto, x["kit"],
                                             None, None, x["marca"], titulo, x["imagen_de"])[0])
    return C.guardar(raiz, CID, doc)["id"]


def carrusel(raiz, foto):
    x = contexto(raiz)
    laminas = [("portada", {"titulo": "3 luces para tu sala", "apoyo": "Y ninguna es la del techo"}),
               ("punto", {"numero": "01", "titulo": "Una de pie", "texto": "Junto al sillón, apuntando a la pared."}),
               ("cierre", {"titulo": "¿Empezamos?", "cta": "Escríbenos"})]
    doc = G._con_turno(lambda p: CREAR.crear(p, "carrusel", 4, "v45", laminas, foto, x["kit"], None, None, x["marca"],
                                             "3 luces", x["imagen_de"])[0])
    return C.guardar(raiz, CID, doc)["id"]


def _capa(doc, rol, i=0):
    return next(c for c in doc["laminas"][i]["capas"] if c["rol"] == rol)


def _cambiar(raiz, pid, fn):
    doc = C.leer(raiz, CID, pid)[1]
    fn(doc)
    return C.guardar(raiz, CID, doc, pid)


def _versiones(raiz, pid):
    redes = R.estado_de(raiz, CID, pid)["redes"]
    return {v["diseno"]: v for v in redes["versiones"] + redes["sin_usar"]}


def _foto_de_carpeta(ruta):
    salida = {}
    for base, _d, ficheros in os.walk(ruta):
        for f in ficheros:
            with open(os.path.join(base, f), "rb") as fh:
                salida[os.path.relpath(os.path.join(base, f), ruta)] = fh.read()
    return salida


# ================================================================ lo de siempre

def de_siempre(carpeta):
    print("los tamaños: los de siempre no cambian y los nuevos van aparte")
    ok([f["id"] for f in G.FORMATOS] == OCHO,
       "siguen los 8 tamaños de siempre")
    ok(not {f["id"] for f in G.FORMATOS} & {f["id"] for f in G.FORMATOS_RED}, "los nuevos no se mezclan con ellos")
    for d in G.DISENOS_RED:
        ok(G.formato(d)["id"] == d, f"el diseño {d} existe")
    ok({s["diseno"] for s in R.SITIOS} == set(G.DISENOS_RED), "cada diseño lo usa algún sitio, y al revés")
    ok(len({(s["red"], s["carpeta"]) for s in R.SITIOS}) == len(R.SITIOS), "ninguna carpeta del ZIP se repite")
    cat = G.catalogo()
    ok(len(cat["formatos"]) == 8 and [f["id"] for f in cat["formatos_red"]] == [f["id"] for f in G.FORMATOS_RED],
       "la pantalla los recibe por separado")
    for n in PL.PLANTILLAS:
        pieza = {"plantilla": n, "formato": "v45", "textos": {"titulo": "Hola"}}
        if "display: none" in G.html_de(pieza)[0]:
            ok(False, f"la plantilla {n} en su tamaño de siempre no oculta nada nuevo")
            break
    else:
        ok(True, "las plantillas en su tamaño de siempre no ocultan nada nuevo")


# ================================================================ guardar y estados

def guardado(carpeta):
    print("las versiones: se hacen, saben si la original cambió y no pisan retoques")
    raiz = os.path.join(carpeta, "guardado")
    os.makedirs(raiz)
    x = contexto(raiz)
    foto = _foto(raiz, (40, 60, 80))
    pid = publicacion(raiz, foto)
    otra = publicacion(raiz, foto, "Otra que no se adapta")
    antes, suelta = _foto_de_carpeta(G._carpeta_pieza(raiz, CID, pid)), _foto_de_carpeta(G._carpeta_pieza(raiz, CID, otra))
    ok("redes" not in next(p for p in R.agrupar(raiz, CID, G.listar_piezas(raiz, CID)) if p["id"] == pid),
       "una pieza sin adaptar no gana nada en la lista")

    vistos = []
    r = R.adaptar(raiz, CID, pid, TODOS, x, avisar=lambda h, t, n: vistos.append((h, t, n)))
    ok(sorted(r["hechas"]) == sorted(set(G.DISENOS_RED) - {"v45"}) and not r["fallos"], f"las 5 versiones, sin repetir la v45 ({r})")
    ok(vistos[0][:2] == (0, 5) and vistos[-1][:2] == (5, 5) and vistos[0][2], f"la barra avanza y dice cuál va ({vistos[:2]})")
    v = _versiones(raiz, pid)
    ok(set(v) == set(G.DISENOS_RED) - {"v45"} and all(q["estado"] in (R.AL_DIA, R.REVISA) for q in v.values()), f"todas al día ({v})")
    ahora = _foto_de_carpeta(G._carpeta_pieza(raiz, CID, pid))
    ok({k: b for k, b in ahora.items() if k != "redes.json"} == antes, "la original no cambia ni un byte: solo gana redes.json")
    ok(_foto_de_carpeta(G._carpeta_pieza(raiz, CID, otra)) == suelta, "la que no se adaptó, ni eso")
    piezas = R.agrupar(raiz, CID, G.listar_piezas(raiz, CID))
    ok(sum(1 for p in piezas if p.get("red")) == 5 and next(p for p in piezas if p["id"] == pid).get("redes"), "la lista las agrupa")
    ok(R.estado_de(raiz, CID, v["h916"]["id"])["id"] == pid, "preguntar por una versión contesta su original")
    for d, q in v.items():
        doc = C.leer(raiz, CID, q["id"])[1]
        ok(doc["formato"] == d and doc["origen"]["red"]["de"] == pid, f"{d}: guardada en su tamaño y unida a su original")
        with open(G.ruta_final(raiz, CID, q["id"], "png"), "rb") as fh:
            from PIL import Image                           # noqa: PLC0415
            f = G.formato(d)
            ok(Image.open(fh).size == (f["W"], f["H"]), f"{d}: con las medidas que pide la red")

    r = R.adaptar(raiz, CID, pid, TODOS, x)
    ok(not r["hechas"] and len(r["saltadas"]) == 5, "repetir sin cambios no pinta nada")

    print("  retocar una, cambiar la original")
    _cambiar(raiz, v["h916"]["id"], lambda d: _capa(d, "titulo").update(color="#FF0000"))
    ok(_versiones(raiz, pid)["h916"]["estado"] == R.RETOCADA, "retocada a mano se nota")
    _cambiar(raiz, pid, lambda d: d.update(nombre="Otro nombre"))
    ok(_versiones(raiz, pid)["red_tiktok"]["estado"] in (R.AL_DIA, R.REVISA), "cambiar solo el nombre no las deja viejas")
    _cambiar(raiz, pid, lambda d: _capa(d, "titulo").update(txt="Que tu sala abrace"))
    v = _versiones(raiz, pid)
    ok({q["estado"] for q in v.values()} == {R.CAMBIO} and v["h916"]["retocada"], "la original cambió: todas lo dicen")
    retocada = _foto_de_carpeta(G._carpeta_pieza(raiz, CID, v["h916"]["id"]))
    r = R.adaptar(raiz, CID, pid, TODOS, x)
    ok(sorted(r["hechas"]) == sorted(set(G.DISENOS_RED) - {"v45", "h916"}) and r["saltadas"] == ["h916"],
       f"«Actualizar» hace las que no se retocaron ({r})")
    ok(_foto_de_carpeta(G._carpeta_pieza(raiz, CID, v["h916"]["id"])) == retocada, "y la retocada queda byte a byte")
    ok(_versiones(raiz, pid)["red_tiktok"]["id"] == v["red_tiktok"]["id"], "la misma pieza, puesta al día (no una copia)")
    ok("abrace" in json.dumps(C.leer(raiz, CID, v["red_tiktok"]["id"])[1], ensure_ascii=False), "con el texto nuevo")
    falla("«Mantener la mía» sin haber visto la original de ahora no vale", lambda: R.aceptar(raiz, CID, v["h916"]["id"], x, "0" * 32),
          dice="vuelto a cambiar")
    R.aceptar(raiz, CID, v["h916"]["id"], x, R.estado_de(raiz, CID, pid)["redes"]["huella"])
    ok(_versiones(raiz, pid)["h916"]["estado"] == R.RETOCADA, "«Mantener la mía» quita el aviso")
    doc = C.leer(raiz, CID, v["h916"]["id"])[1]
    ok(_capa(doc, "titulo")["color"].upper() == "#FF0000", "sin tocar el dibujo")
    C.guardar(raiz, CID, doc, v["h916"]["id"])
    ok(_versiones(raiz, pid)["h916"]["estado"] == R.RETOCADA, "y guardarla otra vez no la suelta de su original")
    R.adaptar(raiz, CID, pid, TODOS, x, rehacer=["h916"])
    ok(_versiones(raiz, pid)["h916"]["estado"] in (R.AL_DIA, R.REVISA), "«Rehacerla» sí la vuelve a hacer")

    print("  el Kit, quitar redes, el tamaño y Duplicar")
    kit = G.leer_kit(raiz, CID) or {}
    kit["colores"] = dict(kit.get("colores") or {}, principal="#AA3300")
    G.guardar_kit(raiz, CID, kit)
    ok({q["estado"] for q in _versiones(raiz, pid).values()} == {R.CAMBIO}, "cambiar un color del Kit las deja por actualizar")
    x = contexto(raiz)
    R.adaptar(raiz, CID, pid, ["ig_publicacion", "tt_fotos"], x)
    redes = R.estado_de(raiz, CID, pid)["redes"]
    ok(len(redes["sin_usar"]) >= 3 and len(redes["versiones"]) + len(redes["sin_usar"]) == 5, "quitar una red no borra su versión: queda «Sin usar»")
    vid = v["h916"]["id"]
    falla("a una versión no se le cambia el tamaño", lambda: _cambiar(raiz, vid, lambda d: d.update(formato="v45")), dice="tamaño")
    doc = C.leer(raiz, CID, vid)[1]
    copia = C.guardar(raiz, CID, doc)["id"]
    ok(not next(p for p in R.agrupar(raiz, CID, G.listar_piezas(raiz, CID)) if p["id"] == copia).get("red"), "«Duplicar» nace suelta")
    falla("adaptar una versión no se puede", lambda: R.adaptar(raiz, CID, vid, TODOS, x), dice="original")
    falla("sin redes marcadas tampoco", lambda: R.adaptar(raiz, CID, pid, [], x), dice="al menos una")
    falla("ni una pieza que no existe", lambda: R.adaptar(raiz, CID, "a" * 12, TODOS, x), G.ErrorNoEsta)


def borrados(carpeta):
    print("cancelar, borrar y las carreras")
    raiz = os.path.join(carpeta, "borrados")
    os.makedirs(raiz)
    x = contexto(raiz)
    foto = _foto(raiz, (90, 60, 40))
    pid = publicacion(raiz, foto)
    cuenta = {"n": 0}

    def dos():
        cuenta["n"] += 1
        return cuenta["n"] <= 4
    try:
        R.adaptar(raiz, CID, pid, TODOS, x, sigue=dos)
        ok(False, "«Cancelar» para")
    except R.Cancelado:
        ok(len(_versiones(raiz, pid)) == 2, f"«Cancelar» para y lo hecho se queda ({len(_versiones(raiz, pid))})")
    ok(R.estado_de(raiz, CID, pid)["redes"]["faltan"], "y dice cuáles faltan")
    falla("sin acabar no hay ZIP a medias", lambda: R.zip_redes(raiz, CID, pid), dice="falta")
    R.adaptar(raiz, CID, pid, TODOS, x)
    v = _versiones(raiz, pid)
    R.borrar(raiz, CID, v["red_miniatura"]["id"])
    redes = R.estado_de(raiz, CID, pid)["redes"]
    ok("red_miniatura" not in _versiones(raiz, pid) and not redes["faltan"]
       and not any(R.POR_SITIO[s]["diseno"] == "red_miniatura" for s in redes["sitios"]), "borrar una versión la quita también de sus redes")
    R.borrar(raiz, CID, pid)
    piezas = R.agrupar(raiz, CID, G.listar_piezas(raiz, CID))
    ok(len(piezas) == 4 and not any(p.get("red") or p.get("redes") for p in piezas), "«Borrar solo esta»: las versiones se quedan sueltas")
    pid2 = publicacion(raiz, foto, "Con todo")
    R.adaptar(raiz, CID, pid2, TODOS, x)
    R.borrar(raiz, CID, pid2, "borrar")
    ok(len(G.listar_piezas(raiz, CID)) == 4, "«Borrar todo» se lleva sus versiones y nada más")

    # la original se borra mientras se hacen sus versiones: ninguna queda huérfana
    pid3 = publicacion(raiz, foto, "Se borra a medias")
    antes = {p["id"] for p in G.listar_piezas(raiz, CID)} - {pid3}

    def borra(h, _t, _n):
        if h == 1:
            hilo = threading.Thread(target=G.borrar_pieza, args=(raiz, CID, pid3))
            hilo.start()
            hilo.join()
    falla("si se borra la original a medias, se para", lambda: R.adaptar(raiz, CID, pid3, TODOS, x, avisar=borra), G.ErrorNoEsta)
    quedan = R.agrupar(raiz, CID, G.listar_piezas(raiz, CID))
    ok(not os.path.isdir(G._carpeta_pieza(raiz, CID, pid3)), "y su carpeta no vuelve a aparecer")
    ok(all(not p.get("red") for p in quedan if p["id"] not in antes), "lo que ya estaba hecho queda suelto, a la vista")

    # un redes.json roto no rompe la lista
    pid4 = publicacion(raiz, foto, "Rota")
    R.adaptar(raiz, CID, pid4, TODOS[:3], x)
    with open(R._ruta_redes(raiz, CID, pid4), "w", encoding="utf-8") as fh:
        fh.write("{roto")
    ok(any(p["id"] == pid4 and p.get("redes") for p in R.agrupar(raiz, CID, G.listar_piezas(raiz, CID))),
       "con redes.json ilegible, las versiones siguen saliendo con su original")


# ================================================================ una de siempre (sin capas)

def sin_capas(carpeta):
    print("una pieza del editor de antes, que nunca estuvo en capas")
    raiz = os.path.join(carpeta, "antes")
    os.makedirs(raiz)
    x = contexto(raiz)
    foto = _foto(raiz, (20, 80, 60))
    pieza = {"plantilla": 5, "formato": "v45", "textos": {"titulo": "Luz que abraza", "apoyo": "Tres ideas"}, "imagen": foto, "nombre": "De antes"}
    pid = G.guardar_pieza(raiz, CID, pieza)["id"]
    antes = _foto_de_carpeta(G._carpeta_pieza(raiz, CID, pid))
    r = R.adaptar(raiz, CID, pid, TODOS, x)
    ok(len(r["hechas"]) == 5 and not r["fallos"], f"se adapta igual ({r})")
    ahora = _foto_de_carpeta(G._carpeta_pieza(raiz, CID, pid))
    ok({k: b for k, b in ahora.items() if k != "redes.json"} == antes, "sin pasarla a capas ni tocar su imagen")
    ok({q["estado"] for q in _versiones(raiz, pid).values()} <= {R.AL_DIA, R.REVISA}, "queda al día")
    ok(not R.adaptar(raiz, CID, pid, TODOS, x)["hechas"], "y repetir no rehace nada")
    G.guardar_pieza(raiz, CID, dict(pieza, textos={"titulo": "Luz distinta", "apoyo": "Tres ideas"}), pid)
    ok({q["estado"] for q in _versiones(raiz, pid).values()} == {R.CAMBIO}, "si se cambia con el editor de antes, lo dicen")


# ================================================================ plantillas

def plantillas(carpeta):
    print("«Tus plantillas»: guardar, usar y sus versiones por red")
    raiz = os.path.join(carpeta, "plantillas")
    os.makedirs(raiz)
    x = contexto(raiz)
    foto, otra = _foto(raiz, (40, 60, 80)), _foto(raiz, (160, 60, 40), (900, 1200))
    pid = publicacion(raiz, foto)
    R.adaptar(raiz, CID, pid, TODOS, x)
    v = _versiones(raiz, pid)
    _cambiar(raiz, v["red_tiktok"]["id"], lambda d: _capa(d, "titulo").update(color="#00FF00"))
    antes = _foto_de_carpeta(G._carpeta_pieza(raiz, CID, pid))
    t = M.textos_de(raiz, CID, pid, x)
    ok(t["foto"] and any(q["titular"] for q in t["textos"]) and _foto_de_carpeta(G._carpeta_pieza(raiz, CID, pid)) == antes,
       "pregunta qué cambiará sin tocar la gráfica")
    titular = next(q["clave"] for q in t["textos"] if q["titular"])
    falla("sin nombre no", lambda: M.guardar(raiz, CID, pid, {"nombre": " ", "cambian": [titular]}, x), dice="nombre")
    falla("sin nada que cambie tampoco", lambda: M.guardar(raiz, CID, pid, {"nombre": "a"}, x), dice="marca")
    p = M.guardar(raiz, CID, pid, {"nombre": "Consejo de la semana", "cambian": [titular], "foto": True}, x)
    ok(p["redes"] == ["red_tiktok"], f"guarda la versión que se retocó ({p['redes']})")
    ok(len(M.listar(raiz, CID)) == 1 and os.path.isfile(M.miniatura(raiz, CID, p["id"])), "sale en la lista con su miniatura")
    ok(M.renombrar(raiz, CID, p["id"], "Consejo")["nombre"] == "Consejo", "se renombra")
    plantilla = M._leer(raiz, CID, p["id"])
    igual, avisos = G._con_turno(lambda q: M.usar(q, plantilla, {}, x))
    ok(not avisos, f"usarla sin cambiar nada no avisa ({avisos})")
    ok(M._huella_de_diseno(igual) == M._huella_de_diseno(plantilla["doc"]), "y el diseño es el mismo")
    nuevo, _a = G._con_turno(lambda q: M.usar(q, plantilla, {"textos": {titular: "Tu cocina también", "0:otra": "colado"}, "foto": otra,
                                                             "encuadre": {"x": 20, "y": 80, "zoom": 1.5}}, x))
    texto = json.dumps(nuevo, ensure_ascii=False)
    ok("Tu cocina también" in texto and "colado" not in texto and otra in texto and foto not in texto, "solo cambia lo que se marcó")
    falla("sin titular no se puede", lambda: G._con_turno(lambda q: M.usar(q, plantilla, {"textos": {titular: " "}}, x)), dice="titular")
    falla("ni con una foto que no es del proyecto", lambda: G._con_turno(lambda q: M.usar(q, plantilla, {"foto": "../x.png"}, x)), dice="foto")
    nid = C.guardar(raiz, CID, nuevo)["id"]
    R.adaptar(raiz, CID, nid, TODOS, x)
    tiktok = C.leer(raiz, CID, _versiones(raiz, nid)["red_tiktok"]["id"])[1]
    ok(_capa(tiktok, "titulo")["color"].upper() == "#00FF00" and "cocina" in _capa(tiktok, "titulo")["txt"],
       "en TikTok sale como se dejó en TikTok, con el texto nuevo")
    fotos = [c for c in tiktok["laminas"][0]["capas"] if c["tipo"] == "imagen" and c["src"] == otra]
    ok(fotos and fotos[0]["encuadre"]["zoom"] == 1.5, "y con la foto nueva y su encuadre")
    ok(_versiones(raiz, nid)["red_tiktok"]["estado"] in (R.AL_DIA, R.REVISA), "recién hecha está al día")
    M.borrar(raiz, CID, p["id"])
    ok(not M.listar(raiz, CID) and G._ficha(raiz, CID, nid), "borrar la plantilla deja sus gráficas")
    falla("y ya no se puede usar", lambda: M._leer(raiz, CID, p["id"]), G.ErrorNoEsta)
    falla("un id raro no sale de su carpeta", lambda: M._leer(raiz, CID, "../../kit"), G.ErrorNoEsta)


# ================================================================ el ZIP

def descarga(carpeta):
    print("el ZIP: una carpeta por red")
    raiz = os.path.join(carpeta, "zip")
    os.makedirs(raiz)
    x = contexto(raiz)
    pid = carrusel(raiz, _foto(raiz, (40, 60, 80)))
    falla("sin adaptar no hay nada que descargar", lambda: R.zip_redes(raiz, CID, pid), dice="todavía no")
    r = R.adaptar(raiz, CID, pid, TODOS, x)
    ok(not r["fallos"], f"el carrusel se adapta ({r['fallos']})")
    v = _versiones(raiz, pid)
    ok(all(v[d]["laminas"] == (1 if d in R.SOLO_PORTADA else 3) for d in v), "las portadas llevan una imagen; lo demás, todas")
    ruta, nombre = R.zip_redes(raiz, CID, pid)
    try:
        with zipfile.ZipFile(ruta) as z:
            nombres = z.namelist()
            ok(nombre == "3-luces-redes.zip" and z.testzip() is None, f"el ZIP se llama como la gráfica ({nombre})")
            for s in R.SITIOS:
                suyos = sorted(n for n in nombres if n.startswith(f"3-luces/{s['red']}/{s['carpeta']}/"))
                f = G.formato(s["diseno"])
                from PIL import Image                       # noqa: PLC0415
                ok(len(suyos) == (1 if s["diseno"] in R.SOLO_PORTADA else 3)
                   and all(Image.open(io.BytesIO(z.read(n))).size == (f["W"], f["H"]) for n in suyos),
                   f"{s['red']}/{s['carpeta']}: sus imágenes en su medida ({suyos})")
            ok("3-luces/LEEME.txt" in nombres and "3-luces/textos-alternativos.txt" in nombres, "con el LEEME y los textos alternativos")
            ok(z.read("3-luces/textos-alternativos.txt").decode("utf-8-sig").count("Imagen ") >= 3, "uno por imagen")
    finally:
        os.unlink(ruta)


# ================================================================ a la vez, y fallos a medias

def a_la_vez(carpeta):
    """Lo que encontró el árbitro el 22-12-2026: nada de esto puede volver."""
    print("a la vez: retocar, borrar o fallar mientras se pone al día")
    raiz = os.path.join(carpeta, "a_la_vez")
    os.makedirs(raiz)
    x = contexto(raiz)
    foto = _foto(raiz, (40, 60, 80))
    pid = publicacion(raiz, foto)
    sitios = ["ig_publicacion", "ig_historia", "tt_fotos"]
    R.adaptar(raiz, CID, pid, sitios, x)
    v = _versiones(raiz, pid)
    titular = lambda d: _capa(C.leer(raiz, CID, v[d]["id"])[1], "titulo")["txt"]     # noqa: E731
    otro = lambda t: _cambiar(raiz, pid, lambda d: _capa(d, "titulo").update(txt=t))  # noqa: E731

    otro("Nuevo titular")
    retoca = lambda h, _t, _n: h == 0 and _cambiar(raiz, v["red_tiktok"]["id"], lambda d: _capa(d, "titulo").update(txt="MI RETOQUE"))  # noqa: E731
    r = R.adaptar(raiz, CID, pid, sitios, x, avisar=retoca)
    ok(titular("red_tiktok") == "MI RETOQUE" and r["tocadas"] == ["TikTok"] and r["hechas"] == ["h916"],
       f"retocada mientras se actualiza: no se pisa y se dice ({r})")

    guardar, veces = C.guardar, []

    def entre_medias(*a, **k):
        # justo antes de escribir la versión, otra ventana la guarda
        if len(a) > 3 and a[3] == v["h916"]["id"] and k.get("red") and not veces:
            veces.append(1)
            _cambiar(raiz, v["h916"]["id"], lambda d: _capa(d, "titulo").update(txt="OTRA VENTANA"))
        return guardar(*a, **k)
    otro("Titular tres")
    C.guardar = entre_medias
    try:
        r = R.adaptar(raiz, CID, pid, sitios, x, rehacer=["h916"])
    finally:
        C.guardar = guardar
    ok(titular("h916") == "OTRA VENTANA" and r["tocadas"] == ["Historias"], f"ni guardada en el último momento ({r})")
    R.adaptar(raiz, CID, pid, sitios, x, rehacer=["h916", "red_tiktok"])
    ok(titular("h916") == "Titular tres", "pedir «Rehacerla» sí la rehace")

    vio = _versiones(raiz, pid)["h916"]["sello"]
    _cambiar(raiz, v["h916"]["id"], lambda d: _capa(d, "titulo").update(txt="DESPUÉS DE MIRAR"))
    r = R.adaptar(raiz, CID, pid, sitios, x, rehacer=["h916"], opciones={"h916": {"estilo": 3}}, vistos={"h916": vio})
    ok(titular("h916") == "DESPUÉS DE MIRAR" and r["tocadas"] == ["Historias"], f"rehacer desde una pantalla vieja no borra un retoque que no se vio ({r})")
    R.adaptar(raiz, CID, pid, sitios, x, rehacer=["h916"], vistos={"h916": _versiones(raiz, pid)["h916"]["sello"]})
    ok(titular("h916") == "Titular tres", "y habiéndolo visto, sí")

    otro("Titular cuatro")
    falla("«Está bien así» no da por buena una versión vieja", lambda: R.aceptar(raiz, CID, v["h916"]["id"], x), dice="actualiza")
    ok(_versiones(raiz, pid)["h916"]["estado"] == R.CAMBIO, "y sigue pidiendo ponerse al día")

    adaptar_doc = R.adaptar_doc

    def se_rompe(p, original, d, *a, **k):
        if d == "h916":
            raise RuntimeError("el navegador se ha cerrado")
        return adaptar_doc(p, original, d, *a, **k)
    R.adaptar_doc = se_rompe
    try:
        r = R.adaptar(raiz, CID, pid, sitios, x)
    finally:
        R.adaptar_doc = adaptar_doc
    ok(r["hechas"] == ["red_tiktok"] and [f["nombre"] for f in r["fallos"]] == ["Historias"] and "navegador" not in r["fallos"][0]["error"],
       f"si el navegador falla en una, las demás salen ({r})")

    borradas = []

    def se_borra(*a, **k):
        if len(a) > 3 and a[3] == v["h916"]["id"] and not borradas:
            borradas.append(R.borrar(raiz, CID, v["h916"]["id"]))
        return guardar(*a, **k)
    otro("Titular cinco")
    C.guardar = se_borra
    try:
        r = R.adaptar(raiz, CID, pid, sitios, x)
    finally:
        C.guardar = guardar
    ok(r["hechas"] == ["red_tiktok"] and not r["fallos"] and "h916" not in _versiones(raiz, pid), f"borrar una mientras se rehace no para las demás ({r})")

    print("  la original cambia de tamaño")
    p2 = publicacion(raiz, foto, "Formato")
    _cambiar(raiz, p2, lambda d: d.update(formato="c11"))
    R.adaptar(raiz, CID, p2, sitios, x)
    suya = _versiones(raiz, p2)["v45"]
    _cambiar(raiz, suya["id"], lambda d: _capa(d, "titulo").update(txt="RETOCADA"))
    _cambiar(raiz, p2, lambda d: d.update(formato="v45", nombre="Nombre nuevo"))
    redes = R.estado_de(raiz, CID, p2)["redes"]
    ok([(q["id"], q["igual_que_original"]) for q in redes["sin_usar"]] == [(suya["id"], True)], "su versión de ese tamaño queda en «Sin usar», no desaparece")
    p3 = publicacion(raiz, foto, "Sobra una")
    _cambiar(raiz, p3, lambda d: d.update(formato="c11"))
    R.adaptar(raiz, CID, p3, ["ig_publicacion", "fb_publicacion", "tt_fotos"], x)
    _cambiar(raiz, p3, lambda d: d.update(formato="v45"))
    R.borrar(raiz, CID, _versiones(raiz, p3)["v45"]["id"])
    redes = R.estado_de(raiz, CID, p3)["redes"]
    ok(redes["sitios"] == [s["id"] for s in R.SITIOS if s["id"] in ("ig_publicacion", "fb_publicacion", "tt_fotos")] and not redes["faltan"],
       f"borrar la que sobra no quita sus redes: las cubre la original ({redes['sitios']})")
    R.borrar(raiz, CID, p2)
    suelta = next(p for p in G.listar_piezas(raiz, CID) if p["id"] == suya["id"])
    ok(not suelta.get("red") and suelta["nombre"] == "Nombre nuevo · Publicación", f"y al borrar solo la original, lleva su nombre de hoy ({suelta['nombre']})")

    c = carrusel(raiz, foto)
    R.adaptar(raiz, CID, c, ["ig_reel", "tt_fotos"], x)
    ruta, _n = R.zip_redes(raiz, CID, c)
    try:
        with zipfile.ZipFile(ruta) as z:
            alt, leeme = (z.read(next(n for n in z.namelist() if q in n)).decode("utf-8-sig") for q in ("alternativos", "LEEME"))
    finally:
        os.unlink(ruta)
    ok(alt.count("Imagen ") == 3 and "3 imágenes" in leeme, f"los textos alternativos de las 3 imágenes, aunque la primera carpeta sea una portada ({alt})")


# ================================================================ la foto y la marca, donde estaban

def en_su_sitio(carpeta):
    print("la foto pequeña de un estilo se queda en su hueco, y la marca no se pierde")
    from PIL import Image                                   # noqa: PLC0415
    raiz = os.path.join(carpeta, "sitio")
    os.makedirs(raiz)
    x, foto = contexto(raiz), _foto(raiz, (40, 60, 80))
    logo = os.path.join(raiz, "logo.png")
    Image.new("RGB", (400, 200), (255, 0, 0)).save(logo)
    con = dict(x, logo=logo, oscuro=logo)

    def hacer(n, con_foto, xx):
        doc = G._con_turno(lambda p: CREAR.crear(p, "publicacion", n, "v45", [("portada", {"titulo": "Mi sala parece otra", "autor": "Ana, Lima"})], "",
                                                 xx["kit"], xx["logo"], xx["oscuro"], x["marca"], "Sitio", x["imagen_de"])[0])
        for c in doc["laminas"][0]["capas"]:
            if con_foto and c["tipo"] == "imagen" and c["rol"] == "foto":
                c.update(src=foto, oculto=False)
        return C.limpiar_doc(doc)

    def fotos(doc):
        return [(c["rol"], c["src"], c["oculto"]) for c in doc["laminas"][0]["capas"] if c["tipo"] == "imagen" and c["src"]]

    def marca(doc):
        return sorted("logo" if c["tipo"] == "logo" else c["txt"] for c in doc["laminas"][0]["capas"]
                      if not c["oculto"] and (c["tipo"] == "logo" or c["rol"] == "marca"))
    for n in (8, 9, 14, 15):
        original = hacer(n, True, x)
        for d in ("h916", "red_tiktok"):
            r = G._con_turno(lambda p, d=d: R.adaptar_doc(p, original, d, x))
            ok(fotos(r["doc"]) == [("foto", foto, False)] and not r["avisos"], f"estilo {n}, {d}: la foto sigue en su hueco ({r['avisos']})")
    otra = _foto(raiz, (180, 90, 20))
    for n in (2, 8, 9, 14, 15):
        oculta = hacer(n, True, x)
        for c in oculta["laminas"][0]["capas"]:
            if c["rol"] == "foto":
                c["oculto"] = True
        r = G._con_turno(lambda p: R.adaptar_doc(p, oculta, "h916", x))["doc"]
        ok(all(o for _r, _s, o in fotos(r)), f"estilo {n}: la foto que ocultaste no vuelve ({fotos(r)})")
        dos, _a = K.poner_foto_fondo(hacer(n, True, x), 0, otra, x["kit"], x["imagen_de"])
        r = G._con_turno(lambda p: R.adaptar_doc(p, dos, "h916", x))["doc"]
        ok(sorted(fotos(r)) == sorted(fotos(dos)), f"estilo {n}: con foto en su hueco y otra de fondo, cada una en su sitio ({fotos(r)})")
    for n in (1, 2, 9, 14):
        solo, _a = K.poner_foto_fondo(hacer(n, False, x), 0, otra, x["kit"], x["imagen_de"])
        for cambio in ({"oculto": True}, {"encuadre": {"x": 10, "y": 90, "zoom": 2}}):
            retocada = copy.deepcopy(solo)
            next(c for c in retocada["laminas"][0]["capas"] if c["rol"] == K.FOTO_FONDO).update(cambio)
            r = G._con_turno(lambda p: R.adaptar_doc(p, C.limpiar_doc(retocada), "h916", x))["doc"]
            fondo = next((c for c in r["laminas"][0]["capas"] if c["rol"] == K.FOTO_FONDO), {})
            ok(all(fondo.get(k) == v for k, v in cambio.items()), f"estilo {n}: la foto de fondo conserva lo tuyo ({cambio})")
    f = G.formato("red_miniatura")
    for n in (14, 15):
        largo = hacer(n, True, x)
        for c in largo["laminas"][0]["capas"]:
            if c["rol"] == "titulo":
                c["txt"] = "Los cinco errores más caros al reformar tu sala y cómo evitarlos todos"
        r = G._con_turno(lambda p: R.adaptar_doc(p, largo, "red_miniatura", x))
        por_rol = {c["rol"]: c for c in r["doc"]["laminas"][0]["capas"] if not c["oculto"]}
        img = por_rol["foto"]
        ok(img["y"] + img["h"] <= por_rol["titulo"]["y"] + 0.1 and not r["avisos"],
           f"estilo {n}, miniatura: el titular largo no pisa la foto ({r['avisos']})")
        ok(n != 15 or abs(img["w"] * f["W"] - img["h"] * f["H"]) < 100, f"estilo {n}: el retrato sigue redondo")
    for n, t in ((13, "Los cinco errores más caros al reformar tu sala y cómo evitarlos todos"),
                 (4, "Cómo elegir la iluminación perfecta para que tu sala pequeña parezca mucho más grande, cálida y elegante sin gastar de más")):
        largo = hacer(n, True, x)
        for c in largo["laminas"][0]["capas"]:
            if c["rol"] == "titulo":
                c["txt"] = t
        r = G._con_turno(lambda p: R.adaptar_doc(p, largo, "red_miniatura", x))
        por_rol = {c["rol"]: c for c in r["doc"]["laminas"][0]["capas"] if not c["oculto"]}
        tit, img = por_rol["titulo"], por_rol["foto"]
        ok(tit["y"] >= 4.9 and (img["w"] > 99 or tit["x"] >= img["x"] + img["w"]) and not r["avisos"],
           f"estilo {n}, miniatura: el titular larguísimo ni pisa la foto ni se pega arriba ({r['avisos']})")
    for n in (2, 8, 14, 15):
        escrita, dibujada = hacer(n, False, x), hacer(n, False, con)
        luego = G._con_turno(lambda p: R.adaptar_doc(p, escrita, "h916", con))["doc"]
        ok(marca(escrita) and marca(luego) == marca(escrita), f"estilo {n}: subir un logo después no borra la marca escrita ({marca(luego)})")
        sin = G._con_turno(lambda p: R.adaptar_doc(p, dibujada, "h916", x))["doc"]
        ok("logo" in marca(dibujada) and x["marca"] in marca(sin), f"estilo {n}: sin logo en el proyecto, la marca va escrita ({marca(sin)})")
        igual = G._con_turno(lambda p: R.adaptar_doc(p, dibujada, "h916", con))["doc"]
        ok(marca(igual) == marca(dibujada), f"estilo {n}: con logo, el logo")


# ================================================================ titulares larguísimos

def largos(carpeta):
    print("un titular larguísimo: lo que queda mal se dice")
    raiz = os.path.join(carpeta, "largos")
    os.makedirs(raiz)
    x, foto = contexto(raiz), _foto(raiz, (40, 60, 80))
    titular = "Los cinco errores más caros al reformar tu sala y cómo evitarlos todos"
    largo, corto = (C.leer(raiz, CID, publicacion(raiz, foto, t, 6))[1] for t in (titular, "Sala nueva"))
    avisos = [G._con_turno(lambda p, d=d: R.adaptar_doc(p, d, "red_portada", x))["avisos"] for d in (largo, corto)]
    ok(any("La foto casi no se ve" in a for a in avisos[0]) and not avisos[1], f"si el texto se come la foto, se avisa; con uno corto, no ({avisos})")
    cita = G._con_turno(lambda p: CREAR.crear(p, "publicacion", 9, "v45", [("portada", {"titulo": "Mi sala parece otra", "autor": "Ana, Lima"})], foto,
                                              x["kit"], None, None, x["marca"], "Cita", x["imagen_de"])[0])
    for c in cita["laminas"][0]["capas"]:
        if c["tipo"] == "texto" and c["txt"].startswith("Mi sala"):
            c["y"] += 6
    for d in ("h916", "red_tiktok", "red_portada"):
        r = G._con_turno(lambda p, d=d: R.adaptar_doc(p, C.limpiar_doc(cita), d, x, True))
        ok(not any("La foto casi" in a for a in r["avisos"]), f"el retrato pequeño de la Testimonio no da ese aviso en {d} ({r['avisos']})")
    doc = C.leer(raiz, CID, publicacion(raiz, foto, titular, 7))[1]
    _a, cruces = G._con_turno(lambda p: R.revisar(p, doc, x))
    pisa = lambda antes: any("pisa el borde" in a for a in G._con_turno(lambda p: R.revisar(p, doc, x, antes))[0])   # noqa: E731
    ok(cruces and not pisa(cruces), f"lo que ya pisaba igual en la original no se repite ({cruces})")
    ok(pisa({k: v - 0.2 for k, v in cruces.items()}), "si aquí pisa bastante más, sí")


# ================================================================ el Kit cambia

def _colores_en(jpg):
    from PIL import Image                                   # noqa: PLC0415
    import io                                               # noqa: PLC0415
    pixeles = list(Image.open(io.BytesIO(jpg)).convert("RGB").resize((270, 270)).getdata())
    return {"rojo": sum(r > 200 and g < 60 and b < 60 for r, g, b in pixeles), "verde": sum(g > 200 and r < 60 and b < 60 for r, g, b in pixeles)}


def _del_zip(raiz, pid):
    ruta, _n = R.zip_redes(raiz, CID, pid)
    try:
        with zipfile.ZipFile(ruta) as z:
            return {n.split("/", 1)[1].rsplit("/", 1)[0]: _colores_en(z.read(n)) for n in z.namelist() if n.endswith(".jpg")}
    finally:
        os.unlink(ruta)


def el_kit(carpeta):
    print("el Kit: un color o un logo nuevos llegan a todas, también a la original")
    from PIL import Image                                   # noqa: PLC0415
    raiz = os.path.join(carpeta, "kit")
    os.makedirs(raiz)
    foto = _foto(raiz, (40, 60, 80))
    sitios = ["ig_publicacion", "ig_historia", "tt_fotos"]
    logo = os.path.join(raiz, "logo.png")
    Image.new("RGB", (400, 200), (255, 0, 0)).save(logo)
    con_logo = lambda: dict(contexto(raiz), logo=logo, oscuro=logo)   # noqa: E731
    dos = (logo, logo)
    x = con_logo()
    doc = C.leer(raiz, CID, publicacion(raiz, foto, "Con logo"))[1]
    doc["origen"] = {}
    doc["laminas"][0]["capas"].append({"tipo": "logo", "id": "lg", "rol": "", "x": 5, "y": 5, "w": 30, "h": 12, "variante": "claro"})
    pid = C.guardar(raiz, CID, C.limpiar_doc(doc), None, logo, logo)["id"]
    R.adaptar(raiz, CID, pid, sitios, x)
    redes = R.estado_de(raiz, CID, pid, dos)["redes"]
    ok(not redes["original_antigua"] and all(v["estado"] in (R.AL_DIA, R.REVISA) for v in redes["versiones"]), "recién hechas, todas al día")
    ok(all(c["rojo"] and not c["verde"] for c in _del_zip(raiz, pid).values()), "y con el logo de hoy")

    Image.new("RGB", (400, 200), (0, 255, 0)).save(logo)
    redes = R.estado_de(raiz, CID, pid, dos)["redes"]
    ok(redes["original_antigua"] and {v["estado"] for v in redes["versiones"]} == {R.CAMBIO}, "con otro logo, la original y sus versiones lo dicen")
    antes = C.leer(raiz, CID, pid)[1]
    r = R.adaptar(raiz, CID, pid, sitios, x, original=True)
    redes = R.estado_de(raiz, CID, pid, dos)["redes"]
    ok(len(r["hechas"]) == 2 and not redes["original_antigua"] and all(v["estado"] in (R.AL_DIA, R.REVISA) for v in redes["versiones"]),
       f"«Actualizar» las pone todas al día ({r})")
    ok(C.huella_doc(C.leer(raiz, CID, pid)[1]) == C.huella_doc(antes), "sin cambiar el diseño de la original")
    en_zip = _del_zip(raiz, pid)
    ok(all(c["verde"] and not c["rojo"] for c in en_zip.values()), f"y el ZIP sale entero con el logo nuevo ({en_zip})")

    print("  sin logo en la gráfica, el logo no la deja vieja; los colores sí")
    p2 = publicacion(raiz, foto, "Sin logo")
    R.adaptar(raiz, CID, p2, sitios, x)
    Image.new("RGB", (400, 200), (0, 0, 255)).save(logo)
    redes = R.estado_de(raiz, CID, p2, dos)["redes"]
    ok(not redes["original_antigua"] and all(v["estado"] in (R.AL_DIA, R.REVISA) for v in redes["versiones"]), "un logo que no usa no cuenta")
    siempre = G.guardar_pieza(raiz, CID, {"plantilla": 2, "formato": "v45", "textos": {"titulo": "De siempre"}, "imagen": foto}, None, logo, logo)
    R.adaptar(raiz, CID, siempre["id"], sitios, con_logo())
    ok(not R.estado_de(raiz, CID, siempre["id"], dos)["redes"]["original_antigua"], "una del editor de siempre, recién hecha, está al día")
    G.guardar_kit(raiz, CID, {"colores": {"principal": "#00AA55", "oscuro": "#003311", "claro": "#FFF0AA", "acento": "#FF00FF"}})
    for quien, cual in (("en capas", p2), ("de siempre", siempre["id"])):
        redes = R.estado_de(raiz, CID, cual, dos)["redes"]
        ok(redes["original_antigua"] and {v["estado"] for v in redes["versiones"]} == {R.CAMBIO}, f"{quien}: con otros colores, lo dicen todas")
        R.adaptar(raiz, CID, cual, sitios, con_logo())
        ok(R.estado_de(raiz, CID, cual, dos)["redes"]["original_antigua"], f"{quien}: sin pedirlo, la original no se toca y se sigue diciendo")
        r = R.adaptar(raiz, CID, cual, sitios, con_logo(), original=True)
        redes = R.estado_de(raiz, CID, cual, dos)["redes"]
        ok(not r["hechas"] and not r["fallos"] and not redes["original_antigua"] and all(v["estado"] in (R.AL_DIA, R.REVISA) for v in redes["versiones"]),
           f"{quien}: pidiéndolo, se pinta con el Kit de hoy y sus versiones siguen al día ({r})")

    print("  con el logo oculto, cambiarlo no deja nada viejo")
    doc = C.leer(raiz, CID, pid)[1]
    next(c for c in doc["laminas"][0]["capas"] if c["tipo"] == "logo")["oculto"] = True
    C.guardar(raiz, CID, doc, pid, logo, logo)
    oculta = G.guardar_pieza(raiz, CID, {"plantilla": 2, "formato": "v45", "textos": {"titulo": "Oculto"}, "imagen": foto,
                                         "capas": {"marca": {"oculto": True}}}, None, logo, logo)["id"]
    for cual in (pid, oculta):
        R.adaptar(raiz, CID, cual, sitios, con_logo())
    Image.new("RGB", (400, 200), (255, 0, 255)).save(logo)
    for quien, cual in (("en capas", pid), ("de siempre", oculta)):
        redes = R.estado_de(raiz, CID, cual, dos)["redes"]
        ok(not redes["original_antigua"] and all(v["estado"] in (R.AL_DIA, R.REVISA) for v in redes["versiones"]), f"{quien}: sigue todo al día")

    print("  la original no lleva logo, pero su versión sí")
    Image.new("RGB", (400, 200), (255, 0, 0)).save(logo)
    capas = [{"tipo": "forma", "id": "f1", "x": 0, "y": 0, "w": 100, "h": 100, "relleno": {"color": "kit:oscuro"}},
             {"tipo": "texto", "id": "t1", "rol": "", "x": 10, "y": 20, "w": 80, "h": 20, "tam": 8, "txt": "Luz", "color": "kit:claro"}]
    p4 = C.guardar(raiz, CID, C.limpiar_doc({"version": 2, "formato": "v45", "nombre": "A mano", "laminas": [{"capas": capas}]}), None, logo, logo)["id"]
    R.adaptar(raiz, CID, p4, sitios, con_logo())
    R.adaptar(raiz, CID, p4, sitios, con_logo(), rehacer=["red_tiktok"], opciones={"red_tiktok": {"estilo": 2}})
    de = lambda d: next(v for v in R.estado_de(raiz, CID, p4, dos)["redes"]["versiones"] if v["diseno"] == d)   # noqa: E731
    ok(C.lleva_logo(C.leer(raiz, CID, de("red_tiktok")["id"])[1]) and de("red_tiktok")["estado"] in (R.AL_DIA, R.REVISA), "el estilo le pone el logo")
    Image.new("RGB", (400, 200), (0, 255, 0)).save(logo)
    ok(de("red_tiktok")["estado"] == R.CAMBIO and de("h916")["estado"] in (R.AL_DIA, R.REVISA), "con otro logo, solo ella pide ponerse al día")
    falla("y no se da por buena sin actualizar", lambda: R.aceptar(raiz, CID, de("red_tiktok")["id"], con_logo()), dice="actualiza")
    r = R.adaptar(raiz, CID, p4, sitios, con_logo())
    ok(r["hechas"] == ["red_tiktok"] and de("red_tiktok")["estado"] in (R.AL_DIA, R.REVISA) and _del_zip(raiz, p4)["TikTok/fotos"]["verde"],
       f"«Actualizar» la rehace con el logo nuevo ({r})")
    _cambiar_con = lambda vid, fn: (lambda d: (fn(d), C.guardar(raiz, CID, d, vid, logo, logo)))(C.leer(raiz, CID, vid)[1])   # noqa: E731
    _cambiar_con(de("red_tiktok")["id"], lambda d: _capa(d, "titulo").update(txt="Retocada"))
    vio = R.estado_de(raiz, CID, p4, dos)["redes"]["huella"]
    Image.new("RGB", (400, 200), (255, 0, 0)).save(logo)
    ok(de("red_tiktok")["estado"] == R.CAMBIO and de("red_tiktok")["retocada"], "retocada: también avisa")
    ok(R.adaptar(raiz, CID, p4, sitios, con_logo())["hechas"] == [], "y no se rehace sola")
    falla("«Mantener la mía» sin haber visto el logo nuevo no vale", lambda: R.aceptar(raiz, CID, de("red_tiktok")["id"], con_logo(), vio), dice="vuelto a cambiar")
    R.aceptar(raiz, CID, de("red_tiktok")["id"], con_logo(), R.estado_de(raiz, CID, p4, dos)["redes"]["huella"])
    ok(de("red_tiktok")["estado"] == R.RETOCADA, "habiéndolo visto, el aviso se va")
    Image.new("RGB", (400, 200), (0, 0, 255)).save(logo)
    ok(de("red_tiktok")["estado"] == R.CAMBIO, "hasta el próximo cambio")

    print("  las de siempre sin sitio para el logo, y guardadas a la vez que se repintan")
    sin_sitio = [n for n in PL.PLANTILLAS if not G.pone_logo({"plantilla": n})]
    ok(sin_sitio, f"hay diseños sin logo ({sin_sitio})")
    p3 = G.guardar_pieza(raiz, CID, {"plantilla": sin_sitio[0], "formato": "v45", "textos": {"titulo": "Hola"}, "imagen": foto}, None, logo, logo)["id"]
    R.adaptar(raiz, CID, p3, sitios, con_logo())
    Image.new("RGB", (400, 200), (255, 255, 0)).save(logo)
    redes = R.estado_de(raiz, CID, p3, dos)["redes"]
    ok(not redes["original_antigua"] and all(v["estado"] in (R.AL_DIA, R.REVISA) for v in redes["versiones"]), "un logo nuevo no las deja viejas")
    ok(R.estado_de(raiz, CID, siempre["id"], dos)["redes"]["original_antigua"], "a la que sí lo lleva, sí")
    a_jpg, veces = G.a_jpg, []

    def otra_ventana(png, *a, **k):
        if not veces:                                       # ya pintada, sin escribir: alguien guarda su cambio
            veces.append(1)
            G.guardar_pieza(raiz, CID, dict(G.leer_pieza(raiz, CID, siempre["id"]), textos={"titulo": "CORREGIDO"}), siempre["id"], logo, logo)
        return a_jpg(png, *a, **k)
    G.a_jpg = otra_ventana
    try:
        r = R.adaptar(raiz, CID, siempre["id"], sitios, con_logo(), original=True)
    finally:
        G.a_jpg = a_jpg
    ok(G.leer_pieza(raiz, CID, siempre["id"])["textos"]["titulo"] == "CORREGIDO" and "tu original" in r["tocadas"],
       f"repintar la original no pisa lo que otra ventana acaba de guardar ({r})")

    print("  guardada antes de que se apuntara el Kit: vale la fecha")
    ruta = C._rutas(raiz, CID, p2)["meta"]
    meta = G._leer_json(ruta)
    meta.pop("con")
    G._escribir_json(ruta, meta)
    os.utime(G._ruta_kit(raiz, CID), (1, 1))
    ok(not R.estado_de(raiz, CID, p2, dos)["redes"]["original_antigua"], "un Kit anterior a ella no avisa")
    luego = time.time() + 60
    os.utime(G._ruta_kit(raiz, CID), (luego, luego))
    ok(R.estado_de(raiz, CID, p2, dos)["redes"]["original_antigua"], "uno posterior, sí")


# ================================================================ por la API

def por_la_api(carpeta):
    print("por la API: el trabajo con barra, cancelar, descargar y las plantillas")
    import time                                             # noqa: PLC0415
    import requests                                         # noqa: PLC0415
    import prueba_graficas_carrusel as CARR                 # noqa: PLC0415
    carpeta = os.path.join(carpeta, "api")
    raiz = os.path.join(carpeta, "proyectos")
    os.makedirs(raiz)
    proceso, base = CARR._arrancar(carpeta)

    def esperar(tid):
        fin = time.time() + 90
        while time.time() < fin:
            e = requests.get(f"{url}/capas/trabajo/{tid}", timeout=30).json()
            if e.get("estado") != "pintando":
                return e
            time.sleep(0.2)
        return {}
    try:
        d = requests.post(base + "/api/clientes", json={"nombre": "Redes"}, timeout=30).json()
        cid = d.get("id") or (d.get("cliente") or {}).get("id")
        url = f"{base}/api/graficas/{cid}"
        cat = requests.get(base + "/api/graficas/redes/catalogo", timeout=30).json()
        ok([s["id"] for s in cat["sitios"]] == TODOS, "el catálogo de redes")
        una = {"version": 2, "formato": "v45", "nombre": "Sala", "laminas": [{"capas": [
            {"tipo": "forma", "id": "f1", "x": 0, "y": 0, "w": 100, "h": 100, "relleno": {"color": "kit:oscuro"}},
            {"tipo": "texto", "id": "t1", "rol": "", "x": 10, "y": 20, "w": 80, "h": 20, "tam": 8, "txt": "Luz cálida", "color": "kit:claro"},
            {"tipo": "texto", "id": "t2", "rol": "", "x": 10, "y": 50, "w": 80, "h": 10, "tam": 4, "txt": "Tres ideas para hoy", "color": "kit:claro"}]}]}
        pid = requests.post(url + "/capas", json={"doc": una}, timeout=60).json()["id"]
        ok(requests.post(f"{url}/piezas/{pid}/redes", json={"sitios": []}, timeout=30).status_code == 400, "sin redes: 400")
        ok(requests.post(f"{url}/piezas/{'a' * 12}/redes", json={"sitios": TODOS}, timeout=30).status_code == 404, "una que no existe: 404")
        r = requests.post(f"{url}/piezas/{pid}/redes", json={"sitios": TODOS}, timeout=30)
        ok(r.status_code == 202 and r.json()["trabajo"], f"adaptar devuelve un trabajo al momento ({r.status_code})")
        r2 = requests.post(f"{url}/piezas/{pid}/redes", json={"sitios": TODOS}, timeout=30)
        ok(r2.status_code == 409, f"dos a la vez sobre la misma, no ({r2.status_code})")
        e = esperar(r.json()["trabajo"])
        ok(e.get("estado") == "listo" and len(e["resultado"]["hechas"]) == 5, f"y acaba ({e})")
        recien = requests.get(f"{url}/piezas/{pid}/redes", timeout=30).json()
        ok(all(q["estado"] in ("al_dia", "revisala") for q in recien["redes"]["versiones"]) and recien["trabajo"] == "",
           f"recién hechas están al día, también si el documento llegó con huecos ({[q['estado'] for q in recien['redes']['versiones']]})")
        piezas = requests.get(url + "/piezas", timeout=30).json()["piezas"]
        ok(len(piezas) == 6 and sum(1 for p in piezas if p.get("red")) == 5, "la lista trae las versiones con su original")
        z = requests.get(f"{url}/piezas/{pid}/redes.zip", timeout=60)
        ok(z.status_code == 200 and "sala-redes.zip" in z.headers.get("content-disposition", "")
           and len(zipfile.ZipFile(io.BytesIO(z.content)).namelist()) >= len(TODOS) + 1, "el ZIP se descarga")
        estado = requests.get(f"{url}/piezas/{pid}/redes", timeout=30).json()
        v = next(q for q in estado["redes"]["versiones"] if q["diseno"] == "red_miniatura")
        ok(v["a_mano"], "la miniatura dice que está hecha a mano (ofrece «Ponerle un estilo»)")
        ok(requests.post(f"{url}/piezas/{pid}/redes", json={"sitios": TODOS, "opciones": {"red_miniatura": {"estilo": 99}}},
                         timeout=30).status_code == 400, "un estilo que no existe: 400")
        r = requests.post(f"{url}/piezas/{pid}/redes", json={"sitios": TODOS, "rehacer": ["red_miniatura"],
                                                             "opciones": {"red_miniatura": {"estilo": 2}}}, timeout=30)
        e = esperar(r.json()["trabajo"])
        ok(e["resultado"]["hechas"] == ["red_miniatura"], f"«Ponerle un estilo» rehace solo esa ({e})")
        r = requests.post(f"{url}/piezas/{v['id']}/redes/aceptar", timeout=30)
        ok(r.status_code == 200 and all(q["estado"] != "revisala" and q["aceptado"] for q in r.json()["redes"]["versiones"] if q["id"] == v["id"]), "«Está bien así»")
        r = requests.post(f"{url}/piezas/{pid}/redes", json={"sitios": TODOS, "rehacer": list(G.DISENOS_RED)}, timeout=30)
        c = requests.delete(f"{url}/redes/trabajo/{r.json()['trabajo']}", timeout=30)
        e = esperar(r.json()["trabajo"])
        ok(c.status_code == 200 and e.get("codigo") == 499, f"«Cancelar» para el trabajo ({e})")

        t = requests.get(f"{url}/piezas/{pid}/textos", timeout=30).json()
        clave = next(q["clave"] for q in t["textos"] if q["titular"])
        for malo in ({"cambian": 5, "nombre": "x"}, {"cambian": [clave], "nombre": ["x"]}):
            r = requests.post(url + "/plantillas", json=dict(malo, pieza=pid), timeout=30)
            ok(r.status_code == 400, f"una plantilla mal pedida es un 400 ({malo}: {r.status_code})")
        r = requests.post(url + "/plantillas", json={"pieza": pid, "nombre": "Consejo", "cambian": [clave]}, timeout=30)
        ok(r.status_code == 201, f"guardar como plantilla ({r.text[:200]})")
        tid = r.json()["id"]
        ok(requests.get(f"{url}/plantillas/{tid}/miniatura.jpg", timeout=30).headers.get("content-type") == "image/jpeg", "su miniatura")
        ok(requests.put(f"{url}/plantillas/{tid}", json={"nombre": "Otro"}, timeout=30).json()["nombre"] == "Otro", "renombrarla")
        for diseno in ("", "red_tiktok"):
            r = requests.post(f"{url}/plantillas/{tid}/vista", json={"textos": {clave: "Luz fría"}, "diseno": diseno}, timeout=60)
            ok(r.status_code == 200 and r.json()["img"].startswith("data:image/jpeg"), f"la vista previa {diseno or 'normal'} ({r.text[:100]})")
        ok(len(requests.get(url + "/piezas", timeout=30).json()["piezas"]) == 6, "que no guarda nada")
        r = requests.post(f"{url}/plantillas/{tid}/crear", json={"textos": {clave: "Luz fría"}, "sitios": ["tt_fotos", "ig_publicacion"]}, timeout=30)
        e = esperar(r.json()["trabajo"])
        ok(e.get("estado") == "listo" and e["resultado"]["hechas"] == ["red_tiktok"], f"crear con plantilla y adaptarla ({e})")
        r = requests.post(f"{url}/plantillas/{tid}/crear", json={"textos": {clave: " "}}, timeout=30)
        ok("titular" in esperar(r.json()["trabajo"]).get("error", ""), "sin titular lo dice")
        ok(requests.delete(f"{url}/plantillas/{tid}", timeout=30).status_code == 200
           and requests.get(url + "/plantillas", timeout=30).json()["plantillas"] == [], "borrarla")
        ok(requests.delete(f"{url}/piezas/{pid}?versiones=quizas", timeout=30).status_code == 400, "borrar pide decir qué pasa con las versiones")
        ok(requests.delete(f"{url}/piezas/{pid}?versiones=borrar", timeout=30).json()["versiones"] == 5, "«Borrar todo»")
        ok(len(requests.get(url + "/piezas", timeout=30).json()["piezas"]) == 2, "queda la de la plantilla y la suya")
    finally:
        proceso.terminate()
        proceso.wait(timeout=15)


PARTES = {"siempre": de_siempre, "guardado": guardado, "borrados": borrados, "sin_capas": sin_capas, "plantillas": plantillas,
          "descarga": descarga, "a_la_vez": a_la_vez, "el_kit": el_kit, "largos": largos, "en_su_sitio": en_su_sitio, "api": por_la_api}


def main():
    carpeta = tempfile.mkdtemp(prefix="graficas_redes_")
    try:
        for parte in sys.argv[1:] or PARTES:
            PARTES[parte](carpeta)
    finally:
        shutil.rmtree(carpeta, ignore_errors=True)
    print(f"\n{CUENTA['ok']} comprobaciones bien, {CUENTA['mal']} mal")
    return 1 if CUENTA["mal"] else 0


if __name__ == "__main__":
    sys.exit(main())

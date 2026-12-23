"""«Tus plantillas» (rama graficas-6-redes, 22-12-2026): una gráfica del
proyecto guardada para repetirla cambiando solo unos textos y la foto.

Cada una es un JSON (y su miniatura) en `<sistema>/graficas/<proyecto>/plantillas/`.
Es una COPIA: cambiar luego la gráfica no la cambia. Guarda además las versiones
de cada red que se retocaron, así al usarla en TikTok sale como se dejó en
TikTok. Los colores y la letra son los del Kit del día en que se usa. Gratis, sin
IA; leer y ver la vista previa no escriben nada."""
import copy
import os
import re
import secrets
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import graficas as G                                        # noqa: E402
import graficas_capas as C                                  # noqa: E402
import graficas_redes as R                                  # noqa: E402

ErrorGraficas = G.ErrorGraficas
MAX_PLANTILLAS = 40
MAX_NOMBRE = 60


def _carpeta(raiz, cid):
    return os.path.join(G.carpeta(raiz), G._cid(cid), "plantillas")


def _ruta(raiz, cid, tid, extension="json"):
    if not G._RE_PIEZA.match(str(tid or "")):
        raise G.ErrorNoEsta("esa plantilla no está")
    return os.path.join(_carpeta(raiz, cid), f"{tid}.{extension}")


def _nombre(valor):
    nombre = " ".join(valor[:400].split())[:MAX_NOMBRE] if isinstance(valor, str) else ""
    if not nombre:
        raise ErrorGraficas("ponle un nombre a la plantilla")
    return nombre


# ====================================================================== los textos y la foto

def _textos(doc):
    """[(clave «lámina:capa», capa, lámina)] de los textos que se ven, de arriba abajo."""
    salida = []
    for i, lam in enumerate(doc["laminas"]):
        de_aqui = [c for c in lam["capas"] if c["tipo"] == "texto" and not c["oculto"] and c["rol"] != "deco"
                   and re.search(r"\w", c["txt"]) and not c.get("enlace")]
        salida += [(f"{i}:{c['id']}", c, i) for c in sorted(de_aqui, key=lambda c: (round(c["y"]), c["x"]))]
    return salida


def _titulares(doc):
    """Las claves del texto principal de cada lámina: su titular o, a mano, la letra más grande."""
    salida = set()
    for i in range(len(doc["laminas"])):
        suyos = [(k, c) for k, c, n in _textos(doc) if n == i]
        con_rol = [k for k, c in suyos if c["rol"] in R.ROLES_TITULAR]
        if con_rol:
            salida.add(con_rol[0])
        elif suyos:
            salida.add(max(suyos, key=lambda t: t[1]["tam"])[0])
    return salida


def _foto_principal(doc):
    """La foto más grande que se ve (nunca un QR), o None."""
    fotos = [c for lam in doc["laminas"] for c in lam["capas"]
             if c["tipo"] == "imagen" and c["src"] and not C.es_qr(c) and not c["oculto"]]
    return max(fotos, key=lambda c: c["w"] * c["h"], default=None)


def _poner_foto(doc, vieja, src, encuadre):
    """Cambia la foto `vieja` por `src` allí donde salga, con su encuadre."""
    for lam in doc["laminas"]:
        for c in lam["capas"]:
            if c["tipo"] == "imagen" and c["src"] == vieja:
                c["src"] = src
                c["encuadre"] = dict(encuadre)


def _huella_de_diseno(doc):
    """La del diseño sin sus textos ni sus fotos: si la gráfica nueva sigue
    teniendo este diseño, valen las versiones retocadas de la plantilla."""
    doc = copy.deepcopy(doc)
    for lam in doc["laminas"]:
        lam.pop("alt", None)
        for c in lam["capas"]:
            if c["tipo"] == "texto":
                c["txt"] = ""
            elif c["tipo"] == "imagen" and not C.es_qr(c):
                c["src"], c["encuadre"], c["opac"] = "", {}, 0
    return C.huella_doc(doc)


# ====================================================================== guardar y leer

def textos_de(raiz, cid, pieza_id, x):
    """Lo que enseña «Guardar como plantilla»: los textos y si hay foto. No guarda nada."""
    ficha, doc = _doc_de(raiz, cid, pieza_id, x)
    titulares = _titulares(doc)
    return {"nombre": (doc["nombre"] or ficha.get("nombre") or "")[:MAX_NOMBRE], "foto": _foto_principal(doc) is not None,
            "laminas": len(doc["laminas"]),
            "textos": [{"clave": k, "txt": c["txt"], "lamina": i, "titular": k in titulares} for k, c, i in _textos(doc)]}


def _doc_de(raiz, cid, pieza_id, x):
    ficha, doc = C.leer(raiz, cid, pieza_id)
    if doc is None:
        doc = G._con_turno(lambda p: C.convertir(p, ficha, x["kit"], x["logo"], x["oscuro"]))
    return ficha, doc


def _limpiar(crudo):
    """La plantilla tal como se guarda y se lee: nada que no se conozca."""
    doc = C.limpiar_doc(crudo.get("doc"))
    doc["origen"] = {"plantilla": doc["origen"]["plantilla"], "sello": "", "guardado": "", "nacida": False}
    claves = {k for k, _c, _i in _textos(doc)}
    versiones = {}
    for d, v in (crudo.get("versiones") if isinstance(crudo.get("versiones"), dict) else {}).items():
        if d not in G.DISENOS_RED or not isinstance(v, dict):
            continue
        estilo = v.get("estilo")
        limpia = {"colocacion": v.get("colocacion") is True, "movida": v.get("movida") is True, "a_mano": v.get("a_mano") is True,
                  "estilo": estilo if type(estilo) is int and estilo in G._PL.PLANTILLAS else None}
        if v.get("doc"):
            limpia["doc"] = C.limpiar_doc(v["doc"])
            limpia["doc"]["origen"] = {"plantilla": limpia["doc"]["origen"]["plantilla"], "sello": "", "guardado": "", "nacida": False}
        versiones[d] = limpia
    return {"id": str(crudo.get("id") or ""), "nombre": _nombre(crudo.get("nombre")), "creada": str(crudo.get("creada") or "")[:25],
            "doc": doc, "cambian": [k for k in (crudo["cambian"] if isinstance(crudo.get("cambian"), list) else []) if k in claves],
            "foto": crudo.get("foto") is True and _foto_principal(doc) is not None, "versiones": versiones}


def _leer(raiz, cid, tid):
    try:
        plantilla = _limpiar(G._leer_json(_ruta(raiz, cid, tid)))
    except G.ErrorNoEsta:
        raise
    except Exception as fallo:                              # noqa: BLE001
        raise G.ErrorNoEsta("esa plantilla no está") from fallo
    plantilla["id"] = tid
    return plantilla


def _para_pantalla(p):
    titulares, textos = _titulares(p["doc"]), _textos(p["doc"])
    foto = _foto_principal(p["doc"])
    f = G.formato(p["doc"]["formato"])
    return {"id": p["id"], "nombre": p["nombre"], "creada": p["creada"], "formato": p["doc"]["formato"],
            "medida": f"{f['W']}×{f['H']}", "laminas": len(p["doc"]["laminas"]), "foto": p["foto"],
            "foto_src": foto["src"] if foto else "", "encuadre": foto["encuadre"] if foto else None,
            "cambian": [{"clave": k, "txt": c["txt"], "lamina": i, "titular": k in titulares} for k, c, i in textos if k in p["cambian"]],
            "fijos": [" ".join(c["txt"].split()) for k, c, _i in textos if k not in p["cambian"]],
            "redes": sorted(p["versiones"])}


def listar(raiz, cid):
    """Las plantillas del proyecto, la última primero. Solo lee; una ilegible no estorba."""
    carpeta = _carpeta(raiz, cid)
    salida = []
    for nombre in os.listdir(carpeta) if os.path.isdir(carpeta) else []:
        if nombre.endswith(".json") and G._RE_PIEZA.match(nombre[:-5]):
            try:
                salida.append(_para_pantalla(_leer(raiz, cid, nombre[:-5])))
            except ErrorGraficas:
                continue
    return sorted(salida, key=lambda p: p["creada"], reverse=True)


def guardar(raiz, cid, pieza_id, datos, x):
    """«Guardar como plantilla». La gráfica no cambia. `datos`: {nombre, cambian:
    [claves], foto}."""
    datos = datos if isinstance(datos, dict) else {}
    nombre = _nombre(datos.get("nombre"))
    if len(listar(raiz, cid)) >= MAX_PLANTILLAS:
        raise ErrorGraficas(f"caben {MAX_PLANTILLAS} plantillas: borra alguna que ya no uses")
    ficha, doc = _doc_de(raiz, cid, pieza_id, x)
    claves = {k for k, _c, _i in _textos(doc)}
    if not isinstance(datos.get("cambian") or [], list):
        raise ErrorGraficas("no se entiende qué textos cambian")
    cambian = [k for k in datos.get("cambian") or [] if isinstance(k, str)]
    if any(k not in claves for k in cambian):
        raise ErrorGraficas("esta gráfica ha cambiado: cierra y vuelve a pulsar «Guardar como plantilla»")
    foto = datos.get("foto") is True and _foto_principal(doc) is not None
    if not cambian and not foto:
        raise ErrorGraficas("marca al menos un texto o la foto: es lo que cambiarás cada vez")
    versiones = {}
    estado = R.estado_de(raiz, cid, pieza_id)
    if estado["id"] == pieza_id:                            # de una original: sus versiones con algo propio
        for v in estado["redes"]["versiones"] + estado["redes"]["sin_usar"]:
            if v["igual_que_original"] or not (v["retocada"] or v["colocacion"] or v["estilo"]):
                continue
            versiones[v["diseno"]] = {k: v[k] for k in ("colocacion", "movida", "a_mano", "estilo")}
            if v["retocada"]:
                _f, suyo = C.leer(raiz, cid, v["id"])
                if suyo:
                    versiones[v["diseno"]]["doc"] = suyo
    tid = secrets.token_hex(6)
    plantilla = _limpiar({"id": tid, "nombre": nombre, "creada": time.strftime("%Y-%m-%dT%H:%M:%S"), "doc": doc,
                          "cambian": cambian, "foto": foto, "versiones": versiones})
    os.makedirs(_carpeta(raiz, cid), exist_ok=True)
    try:
        shutil.copyfile(G.ruta_final(raiz, cid, pieza_id, "jpg"), _ruta(raiz, cid, tid, "jpg"))
    except (OSError, ErrorGraficas):
        pass                                                # sin miniatura, la plantilla vale igual
    G._escribir_json(_ruta(raiz, cid, tid), plantilla)
    return _para_pantalla(plantilla)


def renombrar(raiz, cid, tid, nombre):
    plantilla = _leer(raiz, cid, tid)
    plantilla["nombre"] = _nombre(nombre)
    G._escribir_json(_ruta(raiz, cid, tid), plantilla)
    return _para_pantalla(plantilla)


def borrar(raiz, cid, tid):
    """Las gráficas hechas con ella se quedan."""
    _leer(raiz, cid, tid)
    for extension in ("json", "jpg"):
        try:
            os.remove(_ruta(raiz, cid, tid, extension))
        except FileNotFoundError:
            pass


def miniatura(raiz, cid, tid):
    ruta = _ruta(raiz, cid, tid, "jpg")
    if not os.path.isfile(ruta):
        raise G.ErrorNoEsta("esa plantilla no tiene miniatura")
    return ruta


# ====================================================================== usar

def usar(pincel, plantilla, datos, x):
    """La gráfica nueva con esta plantilla, sin guardar. `datos`: {textos: {clave:
    texto}, foto, encuadre}. -> (documento, avisos). Un texto secundario vacío no
    sale; sin titular no se puede hacer, y se dice."""
    datos = datos if isinstance(datos, dict) else {}
    antes = plantilla["doc"]
    doc = copy.deepcopy(antes)
    textos = datos.get("textos") if isinstance(datos.get("textos"), dict) else {}
    titulares, tocadas, titulo = _titulares(antes), set(), ""
    por_clave = {k: (c, i) for k, c, i in _textos(doc)}
    for clave in plantilla["cambian"]:
        capa, i = por_clave[clave]
        if isinstance(textos.get(clave), str):
            nuevo = textos[clave].strip()[:C.MAX_TEXTO]
            if nuevo != capa["txt"].strip():
                capa["txt"] = nuevo
                tocadas.add(i)
        if clave in titulares and not capa["txt"].strip():
            raise ErrorGraficas("escribe el titular para poder crearla" + (f" (imagen {i + 1})" if len(doc["laminas"]) > 1 else ""))
    for clave, (capa, _i) in por_clave.items():
        if clave in titulares and not titulo:
            titulo = " ".join(capa["txt"].split())
    foto = _foto_principal(antes)
    if plantilla["foto"] and foto is not None:
        src = str(datos.get("foto") or "") or foto["src"]
        if not G._RE_IMAGEN.fullmatch(src) or not x["imagen_de"](src):
            raise ErrorGraficas("esa foto no está en este proyecto")
        encuadre = datos.get("encuadre") if isinstance(datos.get("encuadre"), dict) else None
        if src != foto["src"] or encuadre:
            _poner_foto(doc, foto["src"], src, encuadre or {"x": 50, "y": 50, "zoom": 1})
            tocadas |= {i for i, lam in enumerate(doc["laminas"]) if any(c.get("src") == src for c in lam["capas"])}
    avisos = []
    doc = C.limpiar_doc(doc)
    for i in sorted(tocadas):
        # el texto alternativo que se escribió era de los textos de antes
        doc["laminas"][i].pop("alt", None)
        doc = R.montar_igual(pincel, antes, doc, i, x, avisos)
    doc["nombre"] = (titulo or plantilla["nombre"])[:80]
    doc["origen"]["mia"] = {"id": plantilla["id"], "huella": _huella_de_diseno(doc)}
    doc = C.limpiar_doc(doc)
    _a, ya = R.revisar(pincel, antes, x)
    mas, _ya = R.revisar(pincel, doc, x, ya)
    return doc, avisos + mas


def vista(pincel, raiz, cid, plantilla, datos, d, x):
    """-> (PNG de la primera imagen, avisos) de la gráfica que saldría, en su tamaño
    o en el de la red `d`. No guarda nada."""
    doc, avisos = usar(pincel, plantilla, datos, x)
    if d and d != doc["formato"]:
        r, _colocacion = R.componer(pincel, raiz, cid, doc, d, x)
        doc, avisos = r["doc"], r["avisos"]
    png, _avisos, _ = C.pintar(pincel, doc, x["kit"], x["imagen_de"], x["logo"], x["oscuro"], 0)
    return png, avisos


def version_de_plantilla(raiz, cid, original, d):
    """Si `original` salió de una plantilla y conserva su diseño, lo que esa
    plantilla guardó para la red `d`: {colocacion, estilo, …} y, si se retocó, el
    documento con los textos y la foto de ahora. Si no, None."""
    mia = (original.get("origen") or {}).get("mia")
    if not mia:
        return None
    try:
        plantilla = _leer(raiz, cid, mia["id"])
    except ErrorGraficas:
        return None                                         # la plantilla se borró: se adapta como cualquiera
    v = plantilla["versiones"].get(d)
    if not v or _huella_de_diseno(original) != mia["huella"]:
        return None
    if not v.get("doc"):
        return v
    doc = copy.deepcopy(v["doc"])
    for i, lam in enumerate(doc["laminas"]):
        if i >= len(original["laminas"]):
            break
        viejas, nuevas = R._claves(plantilla["doc"]["laminas"][i]["capas"]), R._claves(original["laminas"][i]["capas"])
        cambios = {k: (c["txt"], (nuevas.get(k) or {"txt": ""})["txt"]) for k, c in viejas.items()
                   if c["tipo"] == "texto" and c["txt"] != (nuevas.get(k) or {"txt": ""})["txt"]}
        por_texto = {" ".join(a.split()): b for a, b in cambios.values()}
        for k, c in R._claves(lam["capas"]).items():
            if c["tipo"] != "texto":
                continue
            if k[0] == "t" and k in cambios:
                c["txt"] = cambios[k][1]
            elif " ".join(c["txt"].split()) in por_texto:
                c["txt"] = por_texto[" ".join(c["txt"].split())]
        if original["laminas"][i].get("alt") != plantilla["doc"]["laminas"][i].get("alt"):
            lam.pop("alt", None)
            if original["laminas"][i].get("alt"):
                lam["alt"] = original["laminas"][i]["alt"]
    vieja, nueva = _foto_principal(plantilla["doc"]), _foto_principal(original)
    if vieja and nueva and (vieja["src"] != nueva["src"] or vieja["encuadre"] != nueva["encuadre"]):
        _poner_foto(doc, vieja["src"], nueva["src"], nueva["encuadre"])      # el encuadre elegido vale para todas
    return dict(v, doc=C.limpiar_doc(doc))

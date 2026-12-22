"""QUE DIBUJAN LAS IMAGENES: lo que dice la voz o lo que dice el guion (rama guion-visual).

EL HUECO QUE TAPA (prueba real de la mampara, 21-10-2026)
---------------------------------------------------------
El «Guion» del Studio es la LOCUCION: lo que se oye. Que se ve lo inventaba el
catalogo (una `accion` por tramo) y cada plano se ataba a su frase
(`p6_assets._con_narracion`: «Show the specific moment that line describes»).
Asi, si la voz decia «una corrediza», se dibujaba una corrediza aunque el estado
aprobado del tipo de relato fuera la batiente. Y las lineas «Visual:» de la
Parrilla -- lo que el dueño escribe que se VE -- se leian y se tiraban.

Con «lo que dice el guion» manda un GUION VISUAL: una lista de planos, cada uno
atado a un bloque de la voz (que solo pone el reloj), con lo que se ve, la
camara y, si el video es «un espacio que cambia», el estado del objeto. Sale de
las lineas «Visual:» de la Parrilla o de un borrador que escribe Claude, y lo
aprueba una persona antes de pagar ninguna imagen.

REGLA 1
-------
«Lo que dice la voz» es el defecto y NO se guarda: sin `assets.imagenes` (ni
`estilo.imagenes`) igual a "guion", ningun plan, prompt ni firma cambia.

Aqui solo hay datos y funciones puras, mas las dos llamadas a Claude (proponer
y comprobar), que no escriben nada: devuelven y la ruta guarda.
"""
import hashlib
import os
import re
import sys
import time
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from . import cli_claude, comun, estadisticas, subtitulos
except ImportError:  # ejecutado con la carpeta pasos directamente en sys.path
    import cli_claude
    import comun
    import estadisticas
    import subtitulos

PASO = "catalogo_visual"            # mismo canal de Claude que el catalogo
MODELO_POR_DEFECTO = cli_claude.por_defecto_de(PASO)["modelo"]
ESFUERZO_POR_DEFECTO = cli_claude.por_defecto_de(PASO)["esfuerzo"]
TIEMPO_BASE_S = 420
SISTEMA = ("Responde exclusivamente con el objeto JSON pedido, sin texto "
           "alrededor y sin bloques de codigo.")
HERRAMIENTAS_VETADAS = ("Bash", "Read", "Write", "Edit", "NotebookEdit", "Glob",
                        "Grep", "WebFetch", "WebSearch", "Task")

#: Lo que se puede elegir. "voz" es el defecto y no se guarda nunca.
MODOS = {"voz": "Lo que dice la voz", "guion": "Lo que dice el guion"}
MAX_PLANOS = 400
MAX_VISUAL = 600
MAX_CAMARA = 160
ORIGENES = ("parrilla", "claude", "manual")


def _texto(valor, tope):
    return " ".join(str(valor or "").split())[:tope]


def _llano(texto):
    texto = unicodedata.normalize("NFKD", str(texto or "").lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


def _etiqueta(valor):
    return re.sub(r"[^a-z0-9_]", "", _llano(valor).replace(" ", "_"))[:30]


# ------------------------------------------------------------ modo

def normalizar_modo(valor):
    """"guion" o "" (= lo de siempre). Lanza ValueError si no es ninguno."""
    if valor is None:
        return ""
    llano = _llano(valor).strip()
    if llano in ("", "voz", "lo que dice la voz", "por defecto"):
        return ""
    if llano in ("guion", "lo que dice el guion"):
        return "guion"
    raise ValueError(f"«{valor}» no es un modo: «voz» o «guion»")


def modo_de(params):
    """El modo que rige: el del video, si no el del estilo, si no "voz"."""
    p = params or {}
    for crudo in (p.get("imagenes"), ((p.get("estilo") or {}) if isinstance(
            p.get("estilo"), dict) else {}).get("imagenes")):
        try:
            modo = normalizar_modo(crudo)
        except ValueError:
            modo = ""
        if modo:
            return modo
        if crudo not in (None, ""):
            return "voz"       # el video dijo «voz» explicitamente: manda
    return "voz"


# ------------------------------------------------------------ el guion visual

def _plano(crudo, bloques_validos=None):
    if not isinstance(crudo, dict):
        raise ValueError("cada plano del guion visual tiene que ser un objeto")
    visual = _texto(crudo.get("visual"), MAX_VISUAL)
    if not visual:
        raise ValueError("un plano del guion visual sin «visual»")
    bloque = _texto(crudo.get("bloque"), 20).upper()
    if bloques_validos is not None and bloque not in bloques_validos:
        raise ValueError(f"el plano «{visual[:40]}» apunta a un bloque que no existe ({bloque})")
    salida = {"bloque": bloque, "visual": visual}
    camara = _texto(crudo.get("camara"), MAX_CAMARA)
    if camara:
        salida["camara"] = camara
    estado = _etiqueta(crudo.get("estado"))
    if estado:
        salida["estado"] = estado
    if _marca(crudo.get("marca")):
        salida["marca"] = _marca(crudo.get("marca"))   # la cruz o el check (parrilla-marca)
    entra = normalizar_entra_con(crudo.get("entra_con"))
    if entra:
        salida["entra_con"] = entra                   # visual-anclado: desde qué palabras de la voz
    try:
        voz_ini = normalizar_entra_con(crudo.get("entra_voz"))
    except ValueError:
        voz_ini = ""
    if voz_ini:
        # visual-anclado (17-12): marca INTERNA, no la escribe el dueño: el
        # principio de la voz de su escena (ver `casar`). No cuenta como marca
        salida["entra_voz"] = voz_ini
    gente = crudo.get("personajes")
    if isinstance(gente, list):
        gente = [_texto(x, 60) for x in gente if _texto(x, 60)][:8]
        if gente:
            salida["personajes"] = gente
    return salida


def normalizar(crudo, bloques_validos=None):
    """`assets.guion_visual` tal como se guarda. -> {} o {origen, planos, aprobado, visuales?}

    `visuales` son las escenas de la Parrilla tal cual llegaron (voz + lineas
    «Visual:»), por si el guion aun no existe y hay que casarlas despues. Los
    planos llevan id V001… en orden. Lanza ValueError si llega mal formado."""
    if crudo in (None, "", {}):
        return {}
    if not isinstance(crudo, dict):
        raise ValueError("guion_visual tiene que ser un objeto")
    origen = str(crudo.get("origen") or "manual")
    if origen not in ORIGENES:
        raise ValueError(f"guion_visual.origen: «{origen}» no vale")
    planos = crudo.get("planos") or []
    if not isinstance(planos, list) or len(planos) > MAX_PLANOS:
        raise ValueError(f"guion_visual.planos: una lista de como mucho {MAX_PLANOS}")
    limpios = []
    for i, plano in enumerate(planos):
        limpio = _plano(plano, bloques_validos)
        limpio = {"id": f"V{i + 1:03d}", **limpio}
        limpios.append(limpio)
    if not any(pl.get("entra_con") for pl in limpios):
        # sin ninguna marca del dueño no queda ninguna interna (visual-anclado,
        # árbitro 17-12): quitar todas las marcas vuelve al corte de siempre
        limpios = [{k: v for k, v in pl.items() if k != "entra_voz"} for pl in limpios]
    salida = {"origen": origen, "planos": limpios,
              "aprobado": bool(crudo.get("aprobado")) and bool(limpios)}
    visuales = crudo.get("visuales")
    if visuales:
        salida["visuales"] = normalizar_visuales(visuales)
    # rama parrilla-estados (03-11): los ESTADOS DEL ESPACIO que trajo la
    # Parrilla y si sus lineas sin camara van sin encuadre sorteado. Solo
    # existen en los videos creados desde entonces (regla 1)
    estados = normalizar_estados(crudo.get("estados"))
    if estados:
        salida["estados"] = estados
    if crudo.get("sin_sorteo") is True:
        salida["sin_sorteo"] = True
    # rama corte-por-escenas (21-12): cada escena de la Parrilla corta su propio
    # tramo de voz. Solo en los videos creados desde entonces (regla 1)
    if crudo.get("corte_escenas") is True:
        salida["corte_escenas"] = True
    elif crudo.get("corte_escenas") == 2:
        # rama graves-22dic: ademas, cada linea dice de que escena es, y el corte
        # por escenas sigue al aprobarlo a mano y con «Entra con»
        salida["corte_escenas"] = 2
        if crudo.get("corte_exacto") is True:
            salida["corte_exacto"] = True
        _poner_escenas(limpios, planos, len(salida.get("visuales") or []))
    return salida


def _poner_escenas(limpios, crudos, cuantas):
    """`escena` en cada plano: la suya o, si no la trae o ya no existe (una linea
    añadida en el editor), la del plano de delante."""
    actual = 0
    for limpio, crudo in zip(limpios, crudos):
        suya = crudo.get("escena")
        if isinstance(suya, int) and not isinstance(suya, bool) and 0 <= suya < cuantas:
            actual = suya
        if cuantas:
            limpio["escena"] = actual


def corta_por_escena(gv):
    """Si las lineas de este guion visual llevan (o pueden llevar) su escena.

    Los videos de la primera version (`true`) con «Entra con», o con el guion
    visual ya guardado, cortan hoy por bloques, y puede que ya esten dibujados
    asi: se quedan como estan."""
    if (gv or {}).get("corte_escenas") == 2:
        return True
    return (gv or {}).get("corte_escenas") is True and not gv.get("planos") and not any(
        any(e.get("entra_con") or []) for e in gv.get("visuales") or [])


def corte_al_guardar(gv):
    """La clave `corte_escenas` que lleva lo que se guarda a mano sobre `gv`."""
    return 2 if corta_por_escena(gv) else gv.get("corte_escenas")


def exacto_al_guardar(gv):
    """`corte_exacto`: el video viene de la primera version y se reconoce como
    entonces, sin llenar los huecos de las cifras. Uno que por ellas se corto por
    bloques (y puede que ya este dibujado) no cambia de planos al guardarlo."""
    return gv.get("corte_escenas") is True or gv.get("corte_exacto") is True


#: Lo que en «ESTADOS DEL ESPACIO» quiere decir «sin cambio» (la base tal cual):
#: la frase ENTERA, en español o en inglés (Claude escribe los estados en
#: inglés), o esa frase seguida de «:» y una explicación («vacío: es la base»).
#: Un cambio de verdad que empiece por «nada…» no se vacía (revisión 03-11).
_RE_SIN_CAMBIO = re.compile(
    r"^(?:-+|—|…|\.\.\.|vacio|vacia|ninguno|ninguna|nada|sin cambios?|igual|igual que la base|"
    r"la base(?: tal cual)?|base|la imagen base(?: tal cual)?|tal cual|"
    r"none|nothing|empty|n/?a|no changes?|unchanged|same|same as (?:the )?base(?: image)?|"
    r"(?:the )?base image|as is)\s*(?:[:—–-].*)?$")
MAX_ESTADOS = 12
#: Lo que cabe en el cambio de un estado (el mismo tope que `tipo_relato.MAX_CAMBIO`).
MAX_CAMBIO = 1200


def sin_cambio(texto):
    """¿Este cambio de un estado es «la base tal cual»?"""
    llano = _llano(re.sub(r"^[\[(«\"']+|[\])»\"'.]+$", "", str(texto or "").strip())).strip(" .")
    return not llano or bool(_RE_SIN_CAMBIO.match(llano))


def normalizar_estados(crudo):
    """Los estados del espacio de la Parrilla: {etiqueta: cambio en ingles}.

    Una etiqueta corta y sin espacios («antes», «despues», «paleta_1»). Un
    cambio vacio (o «ninguno», «la base»…) es el sitio tal cual la base."""
    if not isinstance(crudo, dict):
        return {}
    salida = {}
    for clave, valor in list(crudo.items())[:MAX_ESTADOS]:
        etiqueta = _etiqueta(clave)
        if not etiqueta:
            continue
        # 1.200 como `tipo_relato.MAX_CAMBIO` (rama relato-sin-cortes): con 400
        # el «despues» de un guion largo llegaba a la imagen cortado a media palabra
        cambio = "" if sin_cambio(valor) else _texto(valor, MAX_CAMBIO)
        salida[etiqueta] = cambio
    return salida


#: «Marca:» de una escena de la Parrilla (rama parrilla-marca, 05-11): "no" (✗,
#: lo que no se hace) o "si" (✓). Viaja con sus lineas «Visual:» y la lee el
#: montaje (`elementos_video.de_marca`); NUNCA entra en el prompt de una imagen.
MARCAS = ("no", "si")


def _marca(valor):
    return valor if valor in MARCAS else ""


def normalizar_visuales(crudo):
    """Las escenas de la Parrilla: [{voz, visual: [lineas]}]."""
    if not isinstance(crudo, list):
        return []
    salida = []
    for escena in crudo[:MAX_PLANOS]:
        if not isinstance(escena, dict):
            continue
        crudas = list(escena.get("visual") or [])
        entras = escena.get("entra_con") if isinstance(escena.get("entra_con"), list) else []
        lineas, anclas = [], []
        for i, x in enumerate(crudas):
            if _texto(x, MAX_VISUAL):
                lineas.append(_texto(x, MAX_VISUAL))
                try:
                    anclas.append(normalizar_entra_con(entras[i] if i < len(entras) else ""))
                except ValueError:
                    anclas.append("")       # la Parrilla ya lo avisa al leer el guion
        if lineas:
            limpia = {"voz": _texto(escena.get("voz"), 3000), "visual": lineas}
            if any(anclas):
                # visual-anclado: paralela a «visual», "" en las lineas sin marca
                limpia["entra_con"] = anclas
            estado = _etiqueta(escena.get("estado"))
            if estado:
                limpia["estado"] = estado          # «Estado:» de la escena (parrilla-estados)
            if _marca(escena.get("marca")):
                limpia["marca"] = _marca(escena.get("marca"))   # «Marca:» (parrilla-marca)
            salida.append(limpia)
    return salida


def visuales_de_parrilla(escenas):
    """Las escenas de un guion de la Parrilla que traen «Visual:». -> [{voz, visual}]"""
    return normalizar_visuales([{"voz": e.get("voz"), "visual": e.get("visual"), "estado": e.get("estado"),
                                 "marca": e.get("marca"), "entra_con": e.get("entra_con")}
                                for e in (escenas or []) if isinstance(e, dict)])


def activo(params):
    """Los planos del guion visual que mandan, o None.

    Solo en modo «guion» y con el guion visual APROBADO: sin aprobar no se usa
    nada (y `faltan` lo dice antes de pagar)."""
    if modo_de(params) != "guion":
        return None
    try:
        gv = normalizar((params or {}).get("guion_visual"))
    except ValueError:
        return None
    if not gv.get("aprobado"):
        return None
    return gv["planos"] or None


def efectivo(params, bloques):
    """Los planos que mandan y de donde salen. -> (planos, "aprobado"|"parrilla") o (None, "").

    Como `activo`, y ademas (rama guion-visual-2, decision B del dueño, 24-10):
    las lineas «Visual:» que trajo la Parrilla se dan por APROBADAS solas si
    casan limpias con el guion de ahora -- todas con su bloque, sin avisos y en
    el orden del guion --. Asi un lote de la Parrilla no se para a esperar en
    cada video. Si casan mal, o si las inventa Claude, se espera al dueño como
    siempre. Nada se escribe: en cuanto alguien guarda el guion visual a mano,
    manda lo guardado."""
    if modo_de(params) != "guion":
        return None, ""
    try:
        gv = normalizar((params or {}).get("guion_visual"))
    except ValueError:
        return None, ""
    if gv.get("aprobado") and gv.get("planos"):
        return gv["planos"], "aprobado"
    if gv.get("planos") or gv.get("origen") != "parrilla" or not gv.get("visuales"):
        return None, ""
    planos, avisos = casar(gv["visuales"], bloques, con_escena=gv.get("corte_escenas") == 2)
    orden = [str(b.get("id") or "").upper() for b in (bloques or [])]
    indices = [orden.index(pl["bloque"]) for pl in planos if pl["bloque"] in orden]
    if not planos or avisos or len(indices) != len(planos) or indices != sorted(indices):
        return None, ""
    return [{"id": f"V{i + 1:03d}", **pl} for i, pl in enumerate(planos)], "parrilla"


def parrilla_sin_anclas_malas(params, bloques):
    """Las líneas de la Parrilla sin las marcas «entra con» que ya no están en
    la voz. -> (planos, [marcas quitadas]) o (None, []).

    PARA EL PILOTO (visual-anclado, 17-12). Con «Uso: exacto» Claude aún
    escribe las cifras con letras y ajusta la horquilla de palabras, así que
    una marca puede no estar ya en la voz de su bloque. `efectivo` no da por
    buenas esas líneas (las ve el dueño en el editor), y el piloto, en vez de
    pararse, le pedía a Claude un guion visual NUEVO: se perdían TODAS las
    líneas de la Parrilla por una marca. Con esto se queda con ellas y esa
    imagen entra repartida como siempre. Solo si, sin esas marcas, casan
    limpias como pide `efectivo`; si no, (None, []) y todo como antes."""
    if modo_de(params) != "guion":
        return None, []
    try:
        gv = normalizar((params or {}).get("guion_visual"))
    except ValueError:
        return None, []
    if gv.get("planos") or gv.get("origen") != "parrilla" or not gv.get("visuales"):
        return None, []
    planos, otros, de_marcas = _casar(gv["visuales"], bloques,
                                      con_escena=gv.get("corte_escenas") == 2)
    if not de_marcas:
        return None, []
    limpios, quitadas = [], []
    for pl in planos:
        if pl.get("entra_con") and anclas_sin_casar([pl], bloques):
            quitadas.append(pl["entra_con"])
            pl = {k: v for k, v in pl.items() if k != "entra_con"}
        limpios.append(pl)
    orden = [str(b.get("id") or "").upper() for b in (bloques or [])]
    indices = [orden.index(pl["bloque"]) for pl in limpios if pl["bloque"] in orden]
    if otros or len(indices) != len(limpios) or indices != sorted(indices) or len(limpios) > MAX_PLANOS:
        return None, []
    return [{"id": f"V{i + 1:03d}", **pl} for i, pl in enumerate(limpios)], quitadas


# ------------------------------------------------------------ casar con el guion

def _palabras(texto):
    # sin las marcas de la voz (<break time=.../>, <spell>…): sus palabras
    # («break», «time») casarian bloques que no tienen nada que ver, y el texto
    # del guion (la pantalla) y el de la voz (p6) tienen que casar IGUAL
    sin_marcas = re.sub(r"<[^>]*>", " ", str(texto or ""))
    return [w for w in re.findall(r"[a-z0-9ñ]+", _llano(sin_marcas)) if len(w) > 2]


# ------------------------------------------------------------ «entra con» (visual-anclado)

#: Cuántas palabras puede tener un «entra con»: menos de 2 casa en cualquier
#: sitio («el», «y»); más de 8 ya no es un momento, es una frase.
MIN_ENTRA = 2
MAX_ENTRA = 8
#: Un plano que dura menos que esto no se ve: un «entra con» que lo dejaría así
#: se ignora (el mismo mínimo que `insertar_planos.MIN_TROZO_S`).
MIN_TROZO_S = 1.0
#: Las cifras que la voz puede decir en letra («paso 3» = «paso tres»).
_CIFRAS = ("cero", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve",
           "diez", "once", "doce", "trece", "catorce", "quince", "dieciseis", "diecisiete",
           "dieciocho", "diecinueve", "veinte")
_EN_CIFRA = {**{w: str(i) for i, w in enumerate(_CIFRAS)}, "un": "1", "una": "1"}
_COMILLAS = "«»\"“”'‘’"


def normalizar_entra_con(valor):
    """Las palabras de la voz desde las que entra una imagen. -> "" o el texto.

    Lanza ValueError si tiene menos de 2 o más de 8 palabras: un «entra con»
    tiene que ser un momento reconocible de la voz, no una palabra suelta ni
    una frase entera."""
    texto = " ".join(str(valor or "").strip().strip(_COMILLAS).split())
    if not texto:
        return ""
    n = len(subtitulos._palabras_llanas(texto))
    if n < MIN_ENTRA or n > MAX_ENTRA:
        raise ValueError(f"«entra con» tiene que ser de {MIN_ENTRA} a {MAX_ENTRA} palabras "
                         f"de la voz (llegó «{texto[:60]}», {n})")
    if len(texto) > 120:
        raise ValueError(f"«entra con» es demasiado largo (más de 120 letras): «{texto[:60]}…»")
    return texto


def _igual(a, b):
    """La misma palabra, o la misma cifra en letra o en número («3» y «tres»)."""
    return a == b or _EN_CIFRA.get(a, a) == _EN_CIFRA.get(b, b)


def _fichas(textos):
    """Las palabras llanas de una lista de palabras de la voz, con su indice. -> [(llana, i)]"""
    salida = []
    for i, t in enumerate(textos):
        for w in subtitulos._palabras_llanas(t):
            salida.append((w, i))
    return salida


def buscar_ancla(textos, entra, desde=0, hasta=None):
    """Dónde empieza `entra` entre las palabras `textos[desde:hasta]`. -> indice o -1.

    Palabras enteras, sin tildes ni mayúsculas, y las cifras valen en letra o
    en número. La primera vez que sale después de `desde`."""
    buscadas = subtitulos._palabras_llanas(entra)
    if not buscadas:
        return -1
    hasta = len(textos) if hasta is None else hasta
    desde = max(0, desde)
    # solo el tramo pedido: con cientos de marcas en un vídeo largo, recorrer
    # todas las palabras cada vez era cuadrático (árbitro, 2.ª vuelta)
    fichas = [(w, i + desde) for w, i in _fichas(textos[desde:hasta])]
    n = len(buscadas)
    for k in range(len(fichas) - n + 1):
        if all(_igual(fichas[k + j][0], buscadas[j]) for j in range(n)):
            return fichas[k][1]
    return -1


def anclas_sin_casar(planos, bloques):
    """Las líneas cuyo «entra con» no está en la voz de su bloque. -> [{id, bloque, entra_con}]

    Sin ninguna marca, [] (y todo como siempre). Se mira el texto del guion del
    bloque, que es lo que la voz va a decir."""
    textos = {str(b.get("id") or "").upper(): str(b.get("texto") or "") for b in bloques or []}
    malas = []
    for pl in planos or []:
        entra = pl.get("entra_con")
        if not entra:
            continue
        bloque = str(pl.get("bloque") or "").upper()
        palabras = re.sub(r"<[^>]*>", " ", textos.get(bloque, "")).split()
        if buscar_ancla(palabras, entra) < 0:
            malas.append({"id": pl.get("id") or "", "bloque": bloque, "entra_con": entra})
    return malas


def _bloque_unico(entras, bolsas_texto):
    """El único bloque donde sale alguno de estos «entra con». -> id o None."""
    for entra in entras:
        if not entra:
            continue
        donde = [bid for bid, palabras in bolsas_texto if buscar_ancla(palabras, entra) >= 0]
        if len(donde) == 1:
            return donde[0]
    return None


def casar(visuales, bloques, con_escena=False):
    """Ata cada escena de la Parrilla a su bloque del guion, sin llamar a nadie.

    -> (planos, avisos). Cada linea «Visual:» es un plano del bloque cuya voz
    mas se parece a la de su escena (por palabras compartidas). Una escena sin
    voz va al bloque de la escena anterior. Si no hay guion todavia, nada.
    Con `con_escena`, cada plano dice ademas de que escena es (su indice)."""
    planos, avisos, de_marcas = _casar(visuales, bloques, con_escena)
    return planos, avisos + de_marcas


def _ultima(palabras, frase, desde=0, hasta=None):
    """La ÚLTIMA vez que empieza `frase` en palabras[desde:hasta]. -> indice o -1.

    Para la marca interna: dos escenas de un mismo bloque pueden empezar igual,
    y la de la segunda no debe engancharse en la primera (árbitro, 3.ª vuelta)."""
    hasta = len(palabras) if hasta is None else hasta
    i, ultima = desde, -1
    while True:
        i = buscar_ancla(palabras, frase, i, hasta)
        if i < 0:
            return ultima
        ultima, i = i, i + 1


def _bloque_de_inicio(escena, entras, bolsas_texto, orden, asignado):
    """El bloque donde empieza la voz de una escena con marca: el de su primera
    marca o uno ANTERIOR. -> (bloque, palabras de entrada) o (None, "").

    Visual-anclado, vídeo largo (17-12, árbitro): la escena empieza en un
    bloque y su marca está en el siguiente. Se busca hacia atrás desde el
    bloque de la marca (la escena empieza poco antes que ella) y nunca antes
    de la última línea puesta. Solo si ese bloque tiene palabras para las
    líneas que recibe (unas 3 por línea). Las líneas de antes de la marca van
    ahí, y la primera lleva la marca interna con esas palabras."""
    if entras[0]:
        return None, ""
    llanas = subtitulos._palabras_llanas(escena.get("voz") or "")
    primera = next((e for e in entras if e), "")
    de_marca = _bloque_unico([primera], bolsas_texto)
    if len(llanas) < MIN_ENTRA or not de_marca:
        return None, ""

    def unica(pal, hasta=None):
        """Las primeras 4 a 8 palabras de la escena, las justas para salir UNA
        sola vez en pal[:hasta] (dos escenas pueden empezar igual). Si ni con
        8 es única, la ÚLTIMA vez que sale (la escena va detrás de las otras),
        que es la que buscará el corte. -> (frase, i); i = -1 si no sale"""
        anterior = ("", -1)
        for n in range(4, min(MAX_ENTRA, len(llanas)) + 1):
            frase = " ".join(llanas[:n])
            i = buscar_ancla(pal, frase, 0, hasta)
            if i < 0:
                return anterior
            ultima = _ultima(pal, frase, 0, hasta)
            if ultima == i:
                return frase, i
            anterior = (frase, ultima)
        return anterior

    def cortada(k):
        """La escena empieza con menos de 4 palabras al FINAL del bloque k y
        sigue al principio del k+1 (árbitro, 4.ª vuelta). -> (frase, i) o ("", -1)"""
        pal = bolsas_texto[k][1]
        if k + 1 >= len(bolsas_texto):
            return "", -1
        sigue = [w for t in bolsas_texto[k + 1][1][:4] for w in subtitulos._palabras_llanas(t)]
        cola = [w for t in pal[-4:] for w in subtitulos._palabras_llanas(t)]
        for n in (3, MIN_ENTRA):
            if len(llanas) > n + 1 and cola[-n:] == llanas[:n] and sigue[:2] == llanas[n:n + 2]:
                frase = " ".join(llanas[:n])
                i = _ultima(pal, frase)
                if i >= 0 and i + n >= len(pal) - 1:
                    return frase, i
        return "", -1

    resto = {w for w in llanas[4:] if len(w) > 3}

    def es_suya(k, p, n):
        """Detrás de la apertura, en el bloque, hay palabras de la escena (o el
        bloque se acaba ahí): no es otra escena que empieza igual."""
        detras = [w for t in bolsas_texto[k][1][p + n:] for w in subtitulos._palabras_llanas(t)]
        return not detras or bool(resto & set(detras))

    lineas = entras.index(primera)                 # las que van antes de la marca
    tope = orden.get(asignado, 0)
    pal_marca = bolsas_texto[orden[de_marca]][1]
    # la marca puede salir también antes, en la voz de la escena anterior: la
    # apertura se busca antes de su ÚLTIMA aparición y la marca, DESPUÉS de ella
    # (la apertura puede pisar la marca: «vamos ya abre el» con «abre el horno»)
    ultima_marca = max(0, _ultima(pal_marca, primera))
    abre, p = unica(pal_marca, min(len(pal_marca), ultima_marca + MAX_ENTRA))
    if p >= ultima_marca:
        abre, p = "", -1
    if p >= 0:
        # EMPIEZA EN EL BLOQUE DE LA MARCA: ahí van, y la primera entra cuando
        # empieza su voz (no al principio del bloque, con la escena de antes)
        en_marca = buscar_ancla(pal_marca, primera, p + 1)
        # AUNQUE NO QUEPA (la escena empieza muy poco antes de su marca), la
        # interna va igual: el corte busca la marca DESDE ella, así que una
        # marca que también sale en la escena de antes no se engancha allí; y si
        # la imagen quedara de menos de 1 s, el corte quita antes la interna que
        # la marca del dueño (árbitro, 5.ª vuelta)
        if orden[de_marca] >= tope and en_marca >= 0:
            return de_marca, abre
        return None, ""
    for k in range(orden[de_marca] - 1, tope - 1, -1):
        bid, pal = bolsas_texto[k]
        abre, p = unica(pal)
        if p < 0:
            abre, p = cortada(k)
        if p < 0:
            continue
        if len(pal) - p < 3 * lineas or not es_suya(k, p, len(abre.split())):
            return None, ""
        return bid, abre
    return None, ""


def _casar(visuales, bloques, con_escena=False):
    """`casar`, con los avisos de las marcas aparte. -> (planos, avisos, avisos de marcas)"""
    bloques = [b for b in (bloques or []) if str(b.get("id") or "").strip()]
    if not bloques or not visuales:
        return [], [], []
    bolsas = [(str(b["id"]).upper(), set(_palabras(b.get("texto")))) for b in bloques]
    # visual-anclado: las palabras de cada bloque, para buscar los «entra con»
    bolsas_texto = [(str(b["id"]).upper(), re.sub(r"<[^>]*>", " ", str(b.get("texto") or "")).split())
                    for b in bloques]
    planos, avisos = [], []
    ultimo = bolsas[0][0]
    orden = {bid: i for i, (bid, _p) in enumerate(bolsas)}
    asignado = bolsas[0][0]        # el bloque de la última línea puesta (no se vuelve atrás)
    for n, escena in enumerate(visuales, 1):
        voz = set(_palabras(escena.get("voz")))
        entras = list(escena.get("entra_con") or [])
        elegido = None
        if elegido is None and voz:
            mejor = max(bolsas, key=lambda par: (len(voz & par[1]) / max(1, len(voz)), -bolsas.index(par)))
            if voz & mejor[1]:
                elegido = mejor[0]
        if elegido is None:
            elegido = ultimo
            avisos.append(f"la escena {n} de la Parrilla no casa con ningún bloque del guion: "
                          f"va con {elegido}; revísalo")
        ultimo = elegido
        estado = _etiqueta(escena.get("estado"))
        marca = _marca(escena.get("marca"))
        actual = elegido
        voz_ini = ""
        if any(entras):
            # LA ESCENA EMPIEZA EN UN BLOQUE Y SU MARCA ESTÁ EN EL SIGUIENTE
            # (vídeo largo, 17-12): las líneas de ANTES de la marca van con el
            # bloque donde empieza su voz, y la primera lleva una marca INTERNA
            # (`entra_voz`) con las palabras con las que empieza: entra justo
            # ahí, ni antes (repartido, entraba hasta 7 s antes, árbitro) ni
            # apretada delante de la marca (<1 s, y la marca se perdía). Solo
            # con marcas: sin ellas, todo como siempre
            inicio, voz_ini = _bloque_de_inicio(escena, entras, bolsas_texto, orden, asignado)
            if inicio:
                actual = inicio
        for i, linea in enumerate(escena.get("visual") or []):
            entra = entras[i] if i < len(entras) else ""
            if entra:
                # SI EL «ENTRA CON» SALE EN UN SOLO BLOQUE, ESA LÍNEA (y las que la
                # siguen en la escena) VAN CON ÉL: la voz de una escena puede
                # repartirse en varios bloques, y la marca dice cuál. Nunca hacia
                # atrás, para que el guion visual siga en orden.
                unico = _bloque_unico([entra], bolsas_texto)
                if unico and orden[unico] >= orden.get(asignado, 0):
                    actual = unico
            plano = {"bloque": actual, "visual": linea}
            asignado = actual
            if entra:
                plano["entra_con"] = entra         # visual-anclado
            elif i == 0 and voz_ini:
                plano["entra_voz"] = voz_ini       # la marca interna (no la escribe el dueño)
            if estado:
                plano["estado"] = estado           # el estado de su escena (parrilla-estados)
            if marca:
                plano["marca"] = marca             # la cruz o el check de su escena (parrilla-marca)
            if con_escena:
                plano["escena"] = n - 1            # su tramo de voz (corte_escenas)
            planos.append(plano)
        if escena.get("visual"):
            ultimo = asignado                      # sin marcas, es `elegido` (como siempre)
    # un «entra con» que no está en la voz de su bloque no se aprueba solo
    de_marcas = [f"«entra con «{mala['entra_con']}»» no está en la voz de {mala['bloque']}: "
                 f"esa imagen entraría en otro momento; corrígelo"
                 for mala in anclas_sin_casar(planos, bloques)]
    return planos, avisos, de_marcas


# ------------------------------------------------------------ el corte

def segmentos(palabras, bloque_de, planos):
    """El corte en planos del modo guion: uno por linea visual.

    `palabras` son las marcas de la voz en orden y `bloque_de[i]` el id del
    bloque de la palabra i. Las lineas de un mismo bloque se reparten sus
    palabras a partes iguales (en cortes de palabra). Un bloque sin lineas se
    queda con la linea anterior (continua lo que se estaba viendo).

    -> (segmentos [(inicio, fin, palabras)], lineas [plano], avisos)."""
    if not palabras:
        return [], [], []
    planos = internas_validas(planos)
    # UNA PALABRA SIN BLOQUE (el redondeo del t_in deja la primera fuera, o un
    # hueco entre dos bloques) va con su vecino: si no, partiria un bloque en
    # dos y sus lineas saldrian repetidas (revision del 22-10)
    bloque_de = list(bloque_de)
    primero = next((b for b in bloque_de if b), "")
    for i, bid in enumerate(bloque_de):
        if not bid:
            bloque_de[i] = bloque_de[i - 1] if i else primero
    por_bloque = {}
    for plano in planos or []:
        por_bloque.setdefault(plano["bloque"], []).append(plano)
    # tramos de palabras por bloque, en orden
    tramos = []
    for i, bid in enumerate(bloque_de):
        if tramos and tramos[-1][0] == bid:
            tramos[-1][2] = i + 1
        else:
            tramos.append([bid, i, i + 1])
    avisos = []
    usados = set()
    cortes, lineas = [], []
    pendiente = None          # palabras de bloques sin lineas ANTES de la primera
    for bid, ini, fin in tramos:
        suyas = por_bloque.get(bid) or []
        if not suyas:
            if lineas:
                cortes[-1][1] = fin            # se alarga el plano que se veia
            elif pendiente is None:
                pendiente = ini                # van con el primer plano que haya
            continue
        usados.add(bid)
        if not any(pl.get("entra_con") or pl.get("entra_voz") for pl in suyas):
            # SIN NINGUN «ENTRA CON», EL CORTE DE SIEMPRE, cifra a cifra (regla 1)
            n = min(len(suyas), fin - ini)
            if n < len(suyas):
                avisos.append(f"el bloque {bid} tiene {len(suyas)} planos y solo "
                              f"{fin - ini} palabra(s): se quedan {n}")
            for k in range(n):
                a = ini + (fin - ini) * k // n
                b = ini + (fin - ini) * (k + 1) // n
                if pendiente is not None:
                    a, pendiente = pendiente, None
                cortes.append([a, b])
                lineas.append(suyas[k])
            continue
        suyas = _las_que_caben(suyas, fin - ini, bid, avisos)
        trozos, inicio = _corte_anclado(palabras, ini, fin, suyas, bool(lineas), avisos)
        if inicio is not None and cortes:
            cortes[-1][1] = inicio     # lo que se veia sigue hasta que la voz dice el «entra con»
        for k, (a, b) in enumerate(trozos):
            if pendiente is not None:
                a, pendiente = pendiente, None
            cortes.append([a, b])
            lineas.append(suyas[k])
    for bid in por_bloque:
        if bid not in usados and bid not in {t[0] for t in tramos}:
            avisos.append(f"el bloque {bid} del guion visual no está en la voz: "
                          f"sus planos no salen")
    if not cortes:
        # ninguna linea casa con la voz de ahora (el guion se rehizo con otros
        # bloques): no hay corte que valga y quien llama tiene que pararse
        return [], [], avisos + ["ningún plano del guion visual casa con la voz de "
                                 "ahora: vuelve a revisarlo y aprobarlo"]
    segs = [(palabras[a]["s"], palabras[b - 1]["e"], palabras[a:b]) for a, b in cortes]
    return segs, lineas, avisos


def internas_validas(planos):
    """Los planos con solo las marcas internas (`entra_voz`) que valen. -> lista

    Una interna es el principio de la voz de una escena con marca (`casar`).
    Vale solo si hay alguna marca del dueño y la siguiente marca de la lista
    es una del dueño. Si no, se quita: sin marcas del dueño, el corte de
    siempre pase lo que pase con lo guardado (árbitro, 17-12). OJO: si el
    dueño quita la marca de su escena pero la siguiente marca del dueño es de
    OTRA escena, la interna se mantiene: su imagen sigue entrando justo con su
    voz, que es lo que se quiere (no puede adelantarse a nada).
    Sin ninguna interna, la MISMA lista (regla 1)."""
    planos = list(planos or [])
    if not any(pl.get("entra_voz") for pl in planos):
        return planos
    salida = []
    for i, pl in enumerate(planos):
        if pl.get("entra_voz") and not pl.get("entra_con"):
            siguiente = next((x for x in planos[i + 1:] if x.get("entra_con") or x.get("entra_voz")), None)
            if not siguiente or not siguiente.get("entra_con"):
                pl = {k: v for k, v in pl.items() if k != "entra_voz"}
        salida.append(pl)
    return salida


def internas_que_siguen(antes, despues):
    """Al guardar a mano: las internas que siguen en su sitio. -> lista

    Una interna solo se queda si su plano está en el MISMO SITIO: el mismo
    bloque, la misma posición dentro de él y el mismo bloque en el plano de
    delante. NO mira el texto: retocar la descripción de esa línea o de la de
    antes no la quita (árbitro, 3.ª vuelta: se perdía y daba un 409 sin haber
    tocado ninguna marca). Si el dueño lo mueve de bloque, lo reordena, borra
    o mete uno delante en su bloque, o la escribe de su mano, se quita
    (entraría con la voz de otra escena)."""
    def sitios_de(planos):
        salida, cuenta = [], {}
        for j, pl in enumerate(planos):
            bid = str((pl or {}).get("bloque") or "").upper()
            previo = str((planos[j - 1] or {}).get("bloque") or "").upper() if j else None
            salida.append((bid, cuenta.get(bid, 0), previo))
            cuenta[bid] = cuenta.get(bid, 0) + 1
        return salida
    antes, despues = list(antes or []), list(despues or [])
    validas = {(sitio, pl["entra_voz"]) for sitio, pl in zip(sitios_de(antes), antes) if pl.get("entra_voz")}
    salida = []
    for sitio, pl in zip(sitios_de(despues), despues):
        if pl.get("entra_voz") and (sitio, pl["entra_voz"]) not in validas:
            pl = {k: v for k, v in pl.items() if k != "entra_voz"}
        salida.append(pl)
    return salida


def _las_que_caben(suyas, n_palabras, bid, avisos):
    """Si un bloque tiene más líneas que palabras, caen primero las que no
    tienen «entra con» (y de las últimas a las primeras)."""
    if len(suyas) <= n_palabras:
        return suyas
    quedan = list(suyas)
    for quitar_ancladas in (False, True):
        for k in range(len(quedan) - 1, -1, -1):
            if len(quedan) <= n_palabras:
                break
            if bool(quedan[k].get("entra_con") or quedan[k].get("entra_voz")) == quitar_ancladas:
                del quedan[k]
    avisos.append(f"el bloque {bid} tiene {len(suyas)} planos y solo "
                  f"{n_palabras} palabra(s): se quedan {len(quedan)}")
    return quedan


def _es_interna(plano):
    """Si el plano solo trae la marca interna (`entra_voz`), no una del dueño."""
    return not plano.get("entra_con") and bool(plano.get("entra_voz"))


def _duracion(palabras, a, b):
    return float(palabras[b - 1].get("e") or 0.0) - float(palabras[a].get("s") or 0.0)


def _corte_anclado(palabras, ini, fin, suyas, hay_anterior, avisos):
    """El corte de un bloque cuyas líneas traen «entra con» (visual-anclado).

    Una línea con «entra con» empieza justo en esas palabras; las que no lo
    traen se reparten a partes iguales el tramo entre dos marcas. La primera
    línea del bloque con «entra con» alarga lo que se veía antes hasta esas
    palabras (si no hay nada antes, se ignora). Una marca que no está en la
    voz, que va hacia atrás o que dejaría un plano de menos de un segundo se
    ignora con aviso: el plano sale, pero repartido como siempre.

    -> ([(a, b)] por línea, inicio de la primera o None)."""
    textos = [str(w.get("w") or "") for w in palabras]
    n = len(suyas)
    pos = [None] * n
    desde = ini
    for k, pl in enumerate(suyas):
        entra = pl.get("entra_con")
        interna = not entra and bool(pl.get("entra_voz"))
        entra = entra or pl.get("entra_voz")
        if not entra:
            continue
        if interna:
            # la ÚLTIMA aparición antes de la ÚLTIMA de la siguiente marca del
            # dueño del bloque (esa marca puede salir también en la voz de la
            # escena de antes); la marca se busca después, desde la interna
            sig = next((x.get("entra_con") for x in suyas[k + 1:] if x.get("entra_con")), "")
            tope = _ultima(textos, sig, desde, fin) if sig else -1
            if tope >= 0:
                # la apertura puede pisar la marca («vamos ya abre el» / «abre el horno»)
                i = _ultima(textos, entra, desde, min(fin, tope + len(entra.split())))
                i = i if i < tope else -1
            else:
                i = _ultima(textos, entra, desde, fin)
        else:
            i = buscar_ancla(textos, entra, desde, fin)
        if i < 0:
            if not interna:                        # la interna no la escribió nadie: sin aviso
                avisos.append(f"«{entra}» no está en la voz de {pl.get('bloque') or ''} "
                              f"(o va antes que la imagen anterior): esa imagen entra repartida como siempre")
            continue
        if k == 0 and not hay_anterior:
            if i != ini and not interna:
                avisos.append(f"«{entra}» es de la primera imagen del vídeo: empieza al principio "
                              f"y no espera a esas palabras")
            continue
        pos[k] = i
        desde = i + 1
    while True:
        fijos = [(0, pos[0] if pos[0] is not None else ini)] + \
            [(k, pos[k]) for k in range(1, n) if pos[k] is not None] + [(n, fin)]
        trozos, grupo, malo = [], [], None
        for (ka, ia), (kb, ib) in zip(fijos, fijos[1:]):
            m = kb - ka
            if ib - ia < m:
                culpables = [x for x in (ka, kb) if x < n and pos[x] is not None]
                malo = next((x for x in culpables if _es_interna(suyas[x])),
                            kb if kb < n else ka)
                break
            for j in range(m):
                trozos.append((ia + (ib - ia) * j // m, ia + (ib - ia) * (j + 1) // m))
                grupo.append((ka, kb))
        if malo is None:
            # UN PLANO DE MENOS DE 1 S POR CULPA DE UNA MARCA: la que abre o la
            # que cierra su tramo (un tramo sin marcas se reparte como siempre)
            for k, (a, b) in enumerate(trozos):
                if _duracion(palabras, a, b) >= MIN_TROZO_S:
                    continue
                ka, kb = grupo[k]
                culpables = [x for x in (ka, kb) if x < n and pos[x] is not None]
                if culpables:
                    # antes la marca interna que la del dueño
                    malo = next((x for x in culpables if _es_interna(suyas[x])), culpables[0])
                    break
        if malo is None:
            break
        if pos[malo] is None:
            # no hay una marca a la que culpar: todas fuera, y el reparto de siempre
            avisos.append(f"las marcas «entra con» de {suyas[0].get('bloque') or ''} no caben: "
                          f"sus imágenes entran repartidas como siempre")
            pos = [None] * n
            continue
        if not _es_interna(suyas[malo]):
            avisos.append(f"«{suyas[malo].get('entra_con')}» dejaría una imagen de menos de "
                          f"{MIN_TROZO_S:g} s (o sin palabras): esa imagen entra repartida como siempre")
        pos[malo] = None
    inicio = pos[0] if (pos[0] is not None and hay_anterior) else None
    return trozos, inicio


def fuera_de_la_voz(planos, bloques):
    """Los bloques del guion visual que ya no estan en el guion de ahora."""
    validos = {str(b).upper() for b in bloques or []}
    return sorted({p["bloque"] for p in planos or [] if p.get("bloque") not in validos})


#: Palabras que cambian el sentido de un estado: si son lo que sobra entre el
#: nombre de la linea y el del espacio, no es el mismo estado («muebles» no es
#: «sin_muebles», «pintar» no es «antes_de_pintar»). Revision del 12-11.
#: Raíces de palabras que cambian el sentido de un estado: si una de las palabras
#: que sobran entre el nombre de la linea y el del espacio empieza asi, no es el
#: mismo estado («muebles» no es «sin_muebles» ni «muebles_retirados»; «en_obra»
#: no es «obra_terminada»). Revisiones del 12-11: mejor parar y preguntar que
#: pagar el estado contrario.
_NO_CASAN = ("sin", "no", "non", "not", "without", "antes", "before", "pre", "ex", "casi", "medi", "semi",
             "quit", "retir", "sac", "apag", "fuera", "nada", "falt", "vaci", "empty", "remov", "less",
             "termin", "acab", "final", "complet", "rot", "sucio", "nuev", "viej", "off", "on",
             "restaur", "reform", "renov", "repar", "arregl")
#: Palabras que no dicen nada del estado: se quitan de los dos lados antes de comparar
#: («con_muebles» es «muebles», «despues_de_pintar» contiene «despues»).
_RELLENO = {"de", "del", "la", "el", "los", "las", "y", "o", "of", "the", "and", "or", "con", "with", "un", "una"}


def _cambia_sentido(palabras):
    return any(p == r or (len(r) >= 3 and p.startswith(r)) for p in palabras for r in _NO_CASAN)


#: Lo que en una linea quiere decir «la base» aunque no sea un estado del espacio.
_PALABRAS_BASE = {"antes", "inicial", "inicio", "original", "before", "initial", "start"}
#: La etiqueta que `tipo_relato.estado_de` saca de un cambio sin nombre.
_RE_ETIQUETA_SACADA = re.compile(r"^c[0-9a-f]{8}$")


def _trozos(etiqueta):
    return [t for t in re.split(r"[_\s-]+", _llano(etiqueta)) if t]


def casar_estado(nombre, todos):
    """El estado del espacio que nombra una linea. -> la etiqueta de `todos`, o ""

    Rama piloto-al-dia (12-11-2026, Y05): las lineas de la Parrilla traian
    «frio» y «calido» y los estados del espacio se llamaban «blanco_frio» y
    «blanco_calido»; sin casar, el plano editaba la base sin cambio y salia
    igual que otro (el guardian `_planos_repetidos` tumbo la tanda). Casa:
      1. igual (sin mayusculas, tildes ni separadores);
      2. si no, el UNICO estado cuyas palabras contienen todas las de la linea
         (o al reves): con dos candidatos no se adivina."""
    nombre = str(nombre or "").strip()
    todos = [str(t) for t in (todos or []) if str(t).strip()]
    if not nombre or not todos:
        return ""
    if nombre in todos:
        return nombre
    llano = "_".join(_trozos(nombre))
    iguales = [t for t in todos if "_".join(_trozos(t)) == llano]
    if len(iguales) == 1:
        return iguales[0]
    mios = set(_trozos(nombre)) - _RELLENO
    if not mios:
        return ""
    candidatos = []
    for t in todos:
        suyos = set(_trozos(t)) - _RELLENO
        if suyos and (mios <= suyos or suyos <= mios) and not _cambia_sentido(mios ^ suyos):
            candidatos.append(t)
    return candidatos[0] if len(candidatos) == 1 else ""


def estados_casados(planos, todos):
    """Las lineas cuyo estado se ha casado con OTRO nombre del espacio («frio» →
    «blanco_frio»). -> [{plano, estado, casa_con}]. La pantalla lo enseña antes de
    pagar, para que una casacion mala se vea."""
    todos = [str(t) for t in (todos or []) if str(t).strip()]
    salida = []
    for i, p in enumerate(planos or []):
        estado = str((p or {}).get("estado") or "").strip()
        if not estado or estado in todos or sin_cambio(estado.replace("_", " ")):
            continue
        casado = casar_estado(estado, todos)
        if casado:
            salida.append({"plano": (p or {}).get("id") or f"V{i + 1:03d}", "estado": estado, "casa_con": casado})
    return salida


def estado_de_linea(plano, estados, todos=None):
    """{cambio, estado} con que se edita el plano: el de su linea, o la base.

    `estados` son los que llevan cambio ({estado: cambio}); `todos`, TODAS las
    etiquetas del espacio, tambien las que son la base tal cual («antes»).
    Solo con `todos` se casa un nombre abreviado (`casar_estado`): sin saber
    cuales son la base, «antes» podria casar con «antes_de_pintar». Una linea
    que ya casaba exacta da lo mismo que antes (mismo prompt, misma firma)."""
    estado = (plano or {}).get("estado") or ""
    estados = estados or {}
    if estado and estado in estados:
        return {"cambio": estados[estado], "estado": estado}
    if estado and todos:
        casado = casar_estado(estado, todos)
        if casado and casado in estados:
            return {"cambio": estados[casado], "estado": casado}
    return {"cambio": "", "estado": ""}


def estados_sin_casar(planos, todos):
    """Las lineas cuyo estado no es ninguno del espacio. -> [{plano, estado, opciones}]

    Solo si se saben TODAS las etiquetas (los ESTADOS DEL ESPACIO de la
    Parrilla): sin ellas no hay con que comparar. Un estado vacio o que dice
    «la base» no cuenta. Es lo que para la tanda ANTES de pagar."""
    todos = [str(t) for t in (todos or []) if str(t).strip()]
    if not todos:
        return []
    salida = []
    for i, p in enumerate(planos or []):
        estado = str((p or {}).get("estado") or "").strip()
        if not estado:
            continue
        if casar_estado(estado, todos):
            continue
        # palabras que solo dicen «la base» o niegan no cuentan como parecido («sin_cambios» no se parece a «sin_muebles»)
        neutras = _RELLENO | {"sin", "base", "imagen", "igual", "que", "cambio", "cambios", "tal", "cual", "no", "nada"}
        parecidos = [t for t in todos if (set(_trozos(estado)) - neutras) & (set(_trozos(t)) - neutras)]
        if sin_cambio(estado.replace("_", " ")) and not parecidos:
            continue
        # «antes», «inicial», «original»: la base, aunque ningun tramo se llame
        # asi (sin los estados de la Parrilla las etiquetas las pone Claude, y la
        # base puede no salir entre ellas: revision del 12-11)
        propias = set(_trozos(estado)) - neutras
        if propias and propias <= _PALABRAS_BASE and not parecidos:
            continue
        salida.append({"plano": (p or {}).get("id") or f"V{i + 1:03d}", "estado": estado,
                       "opciones": opciones_legibles(todos)})
    return salida


def opciones_legibles(todos):
    """Las etiquetas que se le pueden ofrecer a una persona: sin las sacadas del
    propio cambio («c1a2b3c4d»), que nadie puede escribir a mano."""
    return sorted(t for t in (todos or []) if not _RE_ETIQUETA_SACADA.match(str(t)))


# ------------------------------------------------------------ Claude: proponer

INSTRUCCION_PROPONER = """Eres el director de un video. El texto de abajo es la
LOCUCION (lo que se oye), partida en bloques con su id. Escribe el GUION VISUAL:
la lista de planos que se VEN, en orden.

COMO
  - Cada plano es una imagen fija: quien sale, donde, que hace, que se ve. Una
    frase concreta y visual, en INGLES (la lee un generador de imagenes).
  - Cada plano va atado al bloque de la voz durante el que se ve ("bloque").
    Un bloque puede tener uno, dos o tres planos; todos los bloques al menos uno.
  - "camara": el encuadre, en ingles y corto ("wide shot from the doorway, eye
    level", "close-up of the hinge").
  - NO ilustres palabra por palabra lo que dice la voz: cuenta con imagenes lo
    que el video quiere contar. Si la voz menciona una alternativa o un «no
    hagas esto», decide tu que se ve para que se entienda.
  - "entra_con" (opcional): cuando un bloque tiene varios planos y uno tiene que
    verse justo cuando la voz nombra algo (un paso, un boton, un objeto), copia
    de 2 a 8 palabras SEGUIDAS de la locucion de ese bloque, tal cual, en su
    idioma: ese plano empieza ahi. El primer plano de cada bloque no lo lleva.
    Si no hace falta, dejalo vacio.
  - Nada que contradiga lo fijo de abajo: el sitio es ese y solo ese (o, si
    hay OTROS AMBIENTES DEL MISMO LUGAR, uno de ellos), y los objetos que
    cambian solo pueden estar en uno de sus ESTADOS.
{estados_txt}
LO FIJO
<<<
{fijo}
>>>

LA LOCUCION, BLOQUE A BLOQUE
<<<
{guion}
>>>

DEVUELVE EXACTAMENTE ESTE JSON, sin nada alrededor:

{{
  "planos": [
    {{"bloque": "<id>", "visual": "<en ingles>", "camara": "<en ingles>",
      "estado": "<uno de los estados, o vacio>", "personajes": ["<id del reparto>"],
      "entra_con": "<palabras de la locucion, o vacio>"}}
  ]
}}
"""


def _fijo_legible(espacio, reparto, estados):
    partes = []
    if espacio:
        partes.append(f"SITIO: {espacio.get('descripcion') or ''} "
                      f"(luz: {espacio.get('luz') or '-'})")
        for otro in espacio.get("secundarios") or []:
            if isinstance(otro, dict) and otro.get("descripcion"):
                partes.append(f"OTRO AMBIENTE DEL MISMO LUGAR ({otro.get('nombre') or ''}): "
                              f"{otro['descripcion']}")
    for pid, ficha in (reparto or {}).items():
        partes.append(f"PERSONAJE {pid}: {(ficha or {}).get('descripcion') or ''}")
    for est, cambio in (estados or {}).items():
        partes.append(f"ESTADO {est}: {cambio}")
    return "\n".join(partes) or "(nada fijo: elige tu el sitio de cada plano)"


def proponer(bloques, espacio=None, reparto=None, estados=None, ajuste=None,
             avisar=None, proyecto_id=None, cwd=None):
    """El borrador del guion visual que escribe Claude. NO guarda nada.

    -> (planos, avisos)."""
    bloques = [b for b in (bloques or []) if str(b.get("id") or "").strip()]
    if not bloques:
        raise RuntimeError("no hay guion que leer: genera el guion antes")
    ajuste = ajuste or {}
    modelo = ajuste.get("modelo") or MODELO_POR_DEFECTO
    esfuerzo = ajuste.get("esfuerzo") or ESFUERZO_POR_DEFECTO
    guion = "\n".join(f"[{str(b['id']).upper()}] {_texto(b.get('texto'), 4000)}" for b in bloques)
    estados_txt = ("  - Los estados que existen son SOLO estos: "
                   + ", ".join(estados) + ".\n") if estados else ""
    instruccion = INSTRUCCION_PROPONER.format(
        estados_txt=estados_txt, fijo=_fijo_legible(espacio, reparto, estados), guion=guion)
    avance = None
    if avisar is not None:
        avance = estadisticas.Avance(
            avisar, 0.05, 0.9, estadisticas.estimar(PASO, tamano=len(guion) // 6,
                                                    ajuste={"modelo": modelo,
                                                            "esfuerzo": esfuerzo}),
            f"escribiendo el guion visual plano a plano, con {modelo}")
        avance.arrancar()
    arranque = time.time()
    try:
        texto, _sobre = _llamar_claude(instruccion, modelo, esfuerzo, cwd, avance,
                                       "el guion visual")
    finally:
        if avance is not None:
            avance.parar()
    estadisticas.anotar(PASO, time.time() - arranque, ajuste={"modelo": modelo,
                                                              "esfuerzo": esfuerzo},
                        proyecto=proyecto_id, unidades=len(bloques),
                        detalle={"que": "guion_visual"})
    crudo = comun.extraer_json(texto, "el guion visual")
    validos = {str(b["id"]).upper() for b in bloques}
    planos, avisos = [], []
    for item in (crudo or {}).get("planos") or []:
        if isinstance(item, dict) and item.get("entra_con"):
            # visual-anclado: un «entra con» que no vale se quita, el plano se queda
            try:
                normalizar_entra_con(item.get("entra_con"))
                malo = bool(anclas_sin_casar([item], bloques))
            except ValueError:
                malo = True
            if malo:
                avisos.append(f"«{_texto(item.get('entra_con'), 60)}» no está en la voz de su bloque: "
                              f"ese plano entra repartido como siempre")
                item = {k: v for k, v in item.items() if k != "entra_con"}
        try:
            plano = _plano(item, validos)
        except ValueError as fallo:
            avisos.append(f"un plano propuesto no vale y se quita: {fallo}")
            continue
        if plano.get("estado") and estados is not None and plano["estado"] not in estados:
            avisos.append(f"«{plano['visual'][:50]}» pedía el estado «{plano['estado']}», "
                          f"que no existe: va con la base")
            plano.pop("estado")
        planos.append(plano)
    sin = [b for b in validos if b not in {p["bloque"] for p in planos}]
    if sin:
        avisos.append("bloques sin plano propio (siguen viendo el anterior): "
                      + ", ".join(sorted(sin)))
    if not planos:
        raise RuntimeError("Claude no ha propuesto ningún plano que valga")
    return planos, avisos


def _llamar_claude(instruccion, modelo, esfuerzo, cwd, avance=None, para="el guion visual"):
    return cli_claude.ejecutar(
        instruccion, modelo=modelo, esfuerzo=esfuerzo, cwd=cwd,
        tiempo_max_s=0, base_tiempo_s=TIEMPO_BASE_S,
        sistema=SISTEMA, herramientas_vetadas=HERRAMIENTAS_VETADAS,
        extra=["--no-session-persistence"], avance=avance, para=para)


# ------------------------------------------------------------ Claude: comprobar

INSTRUCCION_COMPROBAR = """Eres el script supervisor de un video. Abajo esta LO
FIJO (el sitio, el reparto y los estados aprobados del objeto que cambia) y el
GUION VISUAL, plano a plano. Di que planos piden algo que CONTRADICE lo fijo: un
mueble o una pieza que el sitio no tiene, otro sitio, un estado que no existe,
un personaje que no esta en el reparto (un OTRO AMBIENTE DEL MISMO LUGAR de lo fijo
no es otro sitio). Lo fijo manda: si un plano lo
contradice, se dibujara lo fijo. No juzgues el estilo ni el gusto: solo
contradicciones.

LO FIJO
<<<
{fijo}
>>>

EL GUION VISUAL
<<<
{planos}
>>>

DEVUELVE EXACTAMENTE ESTE JSON, sin nada alrededor (lista vacia si no hay nada):

{{"avisos": [{{"plano": "V001", "que": "<en castellano: que pide y que se dibujara>"}}]}}
"""


def comprobar(planos, espacio=None, reparto=None, estados=None, ajuste=None,
              cwd=None, proyecto_id=None):
    """Las contradicciones del guion visual con lo fijo. -> [{plano, que}]. Solo texto."""
    if not planos:
        return []
    ajuste = ajuste or {}
    modelo = ajuste.get("modelo") or "sonnet"
    esfuerzo = ajuste.get("esfuerzo") or "low"
    lista = "\n".join(f"{p.get('id') or ''} [{p.get('bloque')}] {p.get('visual')}"
                      + (f" · estado: {p['estado']}" if p.get("estado") else "")
                      + (f" · personajes: {', '.join(p['personajes'])}" if p.get("personajes") else "")
                      for p in planos)
    instruccion = INSTRUCCION_COMPROBAR.format(
        fijo=_fijo_legible(espacio, reparto, estados), planos=lista)
    arranque = time.time()
    texto, _sobre = _llamar_claude(instruccion, modelo, esfuerzo, cwd, None,
                                   "comprobar el guion visual")
    estadisticas.anotar(PASO, time.time() - arranque, ajuste={"modelo": modelo,
                                                              "esfuerzo": esfuerzo},
                        proyecto=proyecto_id, unidades=len(planos),
                        detalle={"que": "guion_visual_comprobar"})
    crudo = comun.extraer_json(texto, "la comprobación del guion visual")
    ids = {p.get("id") for p in planos}
    salida = []
    for item in (crudo or {}).get("avisos") or []:
        if isinstance(item, dict) and item.get("plano") in ids and _texto(item.get("que"), 300):
            salida.append({"plano": item["plano"], "que": _texto(item["que"], 300)})
    return salida


def huella(planos):
    """Para saber si la comprobacion guardada es de ESTE guion visual."""
    return hashlib.sha256(repr([(p.get("bloque"), p.get("visual"), p.get("estado"),
                                 tuple(p.get("personajes") or ()))
                                for p in planos or []]).encode("utf-8")).hexdigest()[:16]

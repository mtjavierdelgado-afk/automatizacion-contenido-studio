"""LA FOTO EXPLICADA (rama `foto-explicada`, 22-12-2026; F2 de los diagramas).

En un video de FOTO, los planos cuya voz dice una medida («el pasillo pide
ochenta centimetros») pueden llevar encima de su foto, dibujado por codigo y
gratis, una COTA (linea de medida con su cifra), un ARCO (por donde abre una
puerta), una ZONA (un rectangulo marcado) o una FLECHA. Claude mira la foto y
dice donde va cada trazo; la foto no se rehace ni se paga.

    ids = foto_explicada.candidatos(escenas, no_aplica, idioma)
    rect = foto_explicada.ventana(escena, dir_sets, lienzo, aspecto)
    trazos = foto_explicada.leer(respuesta, escenas, huellas, idioma)
    dibujables, avisos = foto_explicada.al_cuadro(elementos, mov, lienzo,
                                                  aspecto, png, quieto, banda)

Lo que no se ve leyendo el codigo
---------------------------------
- SOLO A MANO (v1). Nada de esto corre solo: ni la tanda ni el piloto lo
  llaman. Sin pulsar «Aplicar» no se escribe nada (regla 1).
- LAS COORDENADAS SON DE LA FOTO (`en: "foto"`), no del cuadro. Los elementos
  del video van en la capa FIJA, fuera del zoom, en pixeles de la salida; la
  foto en cambio es el lienzo de generacion y el video ensena un recorte. Por
  eso se guardan en la foto y se pasan al cuadro AL MONTAR (`al_cuadro`), con
  la ventana real del plano. La vista previa usa la MISMA cuenta (`ventana_de_mov`).
- SOLO EN UN PLANO QUIETO. Con zoom o 2,5D la imagen se mueve debajo de la
  capa fija y la cota resbalaria. Al aplicar se pone el plano «quieto» (con
  `quieto_por: "explica"` en su unidad, para quitarlo con el ultimo trazo), y
  si al montar el plano se mueve, el trazo NO se dibuja y la ficha lo dice.
- CADA TRAZO LLEVA LA HUELLA DE SU FOTO, tomada al PROPONER. Si la foto cambia
  (una nota, «Rehacer», el revisor), el trazo deja de dibujarse: sus
  coordenadas eran de la foto de antes.
- LAS CIFRAS DE UNA COTA SALEN DE LA VOZ: «<numero> <unidad>», con el numero y
  la unidad dichos en ese plano o en su vecino. Una cota con una cifra que la
  voz no dice se descarta: es peor que no tener cota.
- En planos fusionados (las marcas de palabra no cuadran) el trazo sale al
  principio del plano, como el resto de elementos (`elementos_video.momento`).
"""
import hashlib
import math
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

#: Donde se dejan las copias con rejilla que mira Claude, dentro del proyecto
#: (Read no sale de su cwd) y FUERA de `pasos/*/v<N>/` (sembrar_trabajo las
#: arrastraria a la version siguiente).
CARPETA = "foto_explicada"

#: El lado mayor de la copia que ve Claude.
LADO = 900

ROL = "explica"
EN_FOTO = "foto"

#: Los trazos propios (la flecha ya existia y tambien se usa).
TIPOS = ("cota", "arco", "zona")
TIPOS_TRAZO = TIPOS + ("flecha",)

#: Cuantos planos como mucho en una propuesta, y trazos por plano.
MAX_PLANOS = 8
MAX_POR_PLANO = 3

#: La longitud minima de una cota o un arco, en fraccion del lado corto del
#: cuadro: una cota de un dedo no se lee.
LARGO_MINIMO = 0.08

#: Las unidades, cerradas. Clave: como se escribe/dice; valor: la normal.
UNIDADES = {
    "mm": "mm", "milimetro": "mm", "milimetros": "mm",
    "cm": "cm", "centimetro": "cm", "centimetros": "cm",
    "m": "m", "metro": "m", "metros": "m", "mts": "m", "mt": "m",
    "m2": "m²", "m²": "m²",
    "pulgada": "pulgadas", "pulgadas": "pulgadas", "in": "pulgadas",
}
#: Dos palabras: «metros cuadrados».
UNIDADES_DOBLES = {("metros", "cuadrados"): "m²", ("metro", "cuadrado"): "m²"}

#: Como se escribe cada unidad en la cota.
ROTULO_UNIDAD = {"mm": "mm", "cm": "cm", "m": "m", "m²": "m²", "pulgadas": "in"}


# ---------------------------------------------------------------- utilidades
def _llano(texto):
    texto = unicodedata.normalize("NFKD", str(texto or ""))
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return texto.lower()


def _palabra(token):
    """Un token sin puntuacion alrededor, en llano (² se conserva)."""
    return re.sub(r"^[^\w²]+|[^\w²]+$", "", _llano(token))


def _numero(texto):
    """'1,20' / '1.20' / '80' -> float, o None."""
    try:
        return float(str(texto).replace(" ", "").replace(",", "."))
    except (TypeError, ValueError):
        return None


def huella(ruta):
    """sha1 del fichero (16), o "" si no se puede leer. La misma cuenta que
    `revisor_imagenes.huella`, sin su cache: aqui se mira un plano a la vez."""
    try:
        with open(ruta, "rb") as fh:
            return hashlib.sha1(fh.read()).hexdigest()[:16]
    except OSError:
        return ""


# ---------------------------------------------------------------- las medidas
def medidas_de(narracion, idioma=None):
    """[(valor, unidad)] que DICE una narracion, con el numero en cifra o en
    letra («ochenta centimetros» -> (80.0, 'cm')). Solo con unidad detras."""
    tokens = str(narracion or "").split()
    if not tokens:
        return []
    try:
        import medios                                       # noqa: PLC0415
        cifras = medios.cifras_en(tokens, idioma or "es")
    except Exception:                                       # noqa: BLE001
        cifras = []
    salida = []
    usados = set()
    for inicio, cuantos, texto in cifras:
        valor = _numero(texto)
        if valor is None:
            continue
        unidad = _unidad_tras(tokens, inicio + cuantos)
        if unidad:
            salida.append((valor, unidad))
            usados.update(range(inicio, inicio + cuantos))
    # en cifra con decimales o pegada a su unidad («1,20 m», «80cm»): medios
    # solo convierte enteros y numeros dichos en letra
    for i, token in enumerate(tokens):
        if i in usados:
            continue
        palabra = _palabra(token)
        m = re.match(r"^(\d[\d.,]*)(mm|cm|m2|m²|m)?$", palabra)
        if not m:
            continue
        valor = _numero_escrito(m.group(1))
        unidad = UNIDADES[m.group(2)] if m.group(2) else _unidad_tras(tokens, i + 1)
        if valor is not None and unidad:
            salida.append((valor, unidad))
    return salida


def _numero_escrito(texto):
    """'1,20' -> 1.2 · '2.5' -> 2.5 · '1.200' -> 1200 (miles) · '80' -> 80."""
    texto = str(texto or "").rstrip(".,")
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", texto):
        return float(texto.replace(".", ""))
    if re.fullmatch(r"\d+(?:[.,]\d+)?", texto):
        return float(texto.replace(",", "."))
    return None


def _unidad_tras(tokens, i):
    if i >= len(tokens):
        return ""
    una = _palabra(tokens[i])
    if i + 1 < len(tokens) and (una, _palabra(tokens[i + 1])) in UNIDADES_DOBLES:
        return UNIDADES_DOBLES[(una, _palabra(tokens[i + 1]))]
    return UNIDADES.get(una, "")


def candidatos(escenas, no_aplica=(), idioma=None, maximo=MAX_PLANOS, pedidos=None,
               excluir=(), validos=None):
    """Los planos a los que se les puede poner medidas: los que se dibujan
    (sin cartela, ni segunda mitad, ni componente, ni cabecera) y cuya voz dice
    una medida. Con `pedidos`, solo esos (y siguen teniendo que decirla).
    `excluir` (los que ya llevan medidas) se salta salvo que se pidan; con
    `validos`, solo esos (los que tienen foto), y ANTES del tope: si no, un
    plano sin foto se comeria un hueco y los siguientes no llegarian nunca."""
    no = {str(x) for x in (no_aplica or ())}
    pedidos = {str(x) for x in pedidos} if pedidos else None
    excluir = {str(x) for x in (excluir or ())}
    salida = []
    for escena in escenas or []:
        sid = str(escena.get("id") or "")
        if not sid or sid in no or (pedidos is not None and sid not in pedidos):
            continue
        if (pedidos is None and sid in excluir) or (validos is not None and sid not in validos):
            continue
        if escena.get("cartela") or escena.get("sigue_a") or escena.get("componente") \
                or escena.get("capitulo_svg"):
            continue
        if medidas_de(escena.get("narracion"), idioma):
            salida.append(sid)
        if len(salida) >= maximo:
            break
    return salida


# ---------------------------------------------------------------- la ventana
def ventana_de_mov(mov, lienzo, aspecto):
    """(x0, y0, x1, y1) en px del lienzo: lo que se VE del plano a mitad de su
    duracion. La misma cuenta que `p7_callouts.ventana_en` con trayecto (la de
    la pagina del render). En un plano quieto es la misma de principio a fin."""
    import camara                                           # noqa: PLC0415
    if (mov or {}).get("trayecto"):
        return tuple(camara.ventana_en_t(mov, 0.5 * camara.duracion_de(mov), lienzo, aspecto))
    caja = (mov or {}).get("ventana_ini") or [0.0, 0.0, 1.0, 1.0]
    return tuple(camara.recorte(caja, lienzo, aspecto))


def mov_quieto(escena, dir_sets=""):
    """El movimiento que tendra ESTE plano cuando este quieto: el centro de
    `movimiento.centro_de` (ancla, centro del plan o 0,5), como en p7, y el
    trayecto quieto de `camara`. Sin leer la imagen."""
    import camara                                           # noqa: PLC0415
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, os.path.join(raiz, "motores", "render_video"))
    import movimiento                                       # noqa: PLC0415
    anclas = {}
    if dir_sets:
        try:
            anclas = movimiento.cargar_anclas(dir_sets, escena.get("set"), escena.get("camara"))
        except Exception:                                   # noqa: BLE001
            anclas = {}
    centro, _fuente = movimiento.centro_de(escena, anclas)
    centro = [round(float(c), 4) for c in centro]            # como `movimiento.calcular`
    try:
        t_in, t_out = float(escena.get("t_in")), float(escena.get("t_out"))
    except (TypeError, ValueError):
        t_in, t_out = 0.0, 4.0
    if t_out - t_in <= 0:
        t_out = t_in + 4.0
    return {"t_in": t_in, "t_out": t_out, "centro": centro,
            "trayecto": camara._trayecto_quieto(t_out - t_in, {"centro": centro})}  # noqa: SLF001


def ventana(escena, dir_sets, lienzo, aspecto):
    """La ventana quieta de un plano, en px del lienzo."""
    return ventana_de_mov(mov_quieto(escena, dir_sets), lienzo, aspecto)


# ---------------------------------------------------------------- foto <-> cuadro
def a_cuadro(x, y, caja, lienzo):
    """Punto de la foto (0..1) -> punto del cuadro (0..1). Inversa de
    `p7_callouts.punto_en_plano`."""
    x0, y0, x1, y1 = caja
    return ((float(x) * lienzo[0] - x0) / max(1e-6, x1 - x0),
            (float(y) * lienzo[1] - y0) / max(1e-6, y1 - y0))


def a_foto(x, y, caja, lienzo):
    """Punto del cuadro (0..1) -> punto de la foto (0..1)."""
    x0, y0, x1, y1 = caja
    return ((x0 + float(x) * (x1 - x0)) / lienzo[0],
            (y0 + float(y) * (y1 - y0)) / lienzo[1])


def es_trazo(el):
    return isinstance(el, dict) and el.get("rol") == ROL


def es_de_foto(el):
    return isinstance(el, dict) and el.get("en") == EN_FOTO


def tiene_trazos(elementos):
    return any(es_trazo(e) for e in elementos or [])


def _largo(el, salida):
    """La longitud de un trazo de dos puntos, en fraccion del lado corto."""
    W, H = float(salida[0]), float(salida[1])
    return math.hypot((el["x2"] - el["x"]) * W, (el["y2"] - el["y"]) * H) / min(W, H)


def al_cuadro(elementos, mov, lienzo, aspecto, png, quieto, banda=None, salida=None):
    """Los elementos de un plano listos para dibujar: los `en: "foto"` pasados
    al cuadro con la ventana real del plano. -> (elementos, avisos)

    Un trazo de foto NO se dibuja (y se dice) si el plano se mueve (`quieto`
    falso), si su foto cambio (huella), si se sale de lo que se ve, si queda
    demasiado corto o si cae en la banda del subtitulo (`banda` = (y0, y1) en
    fraccion del cuadro). Los demas elementos pasan tal cual."""
    salida_wh = salida or (lienzo[0], lienzo[1])
    de_foto = [e for e in elementos or [] if es_de_foto(e)]
    if not de_foto:
        return list(elementos or []), []
    avisos = []
    caja = ventana_de_mov(mov, lienzo, aspecto) if quieto else None
    actual = huella(png) if png else ""
    listos = []
    for el in elementos:
        if not es_de_foto(el):
            listos.append(el)
            continue
        if not quieto:
            avisos.append("medida sin dibujar: el plano se mueve (ponlo «quieto»)")
            continue
        if el.get("huella") and actual and el["huella"] != actual:
            avisos.append("medida sin dibujar: la foto cambió, vuelve a proponer las medidas")
            continue
        nuevo = {k: v for k, v in el.items() if k not in ("en", "huella")}
        puntos = [("x", "y")] + ([("x2", "y2")] if "x2" in el else [])
        fuera = False
        for cx, cy in puntos:
            fx, fy = a_cuadro(el.get(cx, 0.5), el.get(cy, 0.5), caja, lienzo)
            if not (-0.01 <= fx <= 1.01 and -0.01 <= fy <= 1.01):
                fuera = True
            nuevo[cx], nuevo[cy] = round(min(1.0, max(0.0, fx)), 4), round(min(1.0, max(0.0, fy)), 4)
        if fuera:
            avisos.append("medida sin dibujar: cae fuera de lo que se ve del plano")
            continue
        if nuevo.get("tipo") in ("cota", "arco", "flecha") and "x2" in nuevo \
                and _largo(nuevo, salida_wh) < LARGO_MINIMO:
            avisos.append("medida sin dibujar: queda demasiado corta para leerse")
            continue
        if banda and nuevo.get("tipo") in ("cota", "zona"):
            # la cifra de una cota va en su centro; el rotulo de una zona, en
            # su borde de arriba (una zona sin rotulo puede pasar por debajo)
            if nuevo["tipo"] == "cota":
                sitio = (nuevo["y"] + nuevo.get("y2", nuevo["y"])) / 2
            else:
                sitio = min(nuevo["y"], nuevo.get("y2", nuevo["y"])) + 0.03 if nuevo.get("texto") else -1
            if banda[0] <= sitio <= banda[1]:
                avisos.append("medida sin dibujar: caería encima del subtítulo")
                continue
        listos.append(nuevo)
    return listos, sorted(set(avisos))


def banda_de(banda_subtitulo, salida):
    """(y0, y1) en fraccion del cuadro que ocupa el subtitulo, aprox.: dos
    renglones por encima de su suelo."""
    try:
        suelo = float((banda_subtitulo or {}).get("suelo")) / float(salida[1])
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    return (max(0.0, suelo - 0.15), min(1.0, suelo + 0.03))


# ---------------------------------------------------------------- lo que ve Claude
def copia_con_rejilla(proyecto_raiz, sid, ruta_png, caja, lienzo, banda=None):
    """Una copia JPEG con una rejilla 10x10 rotulada, el rectangulo de lo que
    se vera en el video y, con `banda` ((y0, y1) del cuadro), la franja del
    subtitulo tachada en rojo. -> ruta relativa al proyecto."""
    from PIL import Image, ImageDraw                        # noqa: PLC0415
    carpeta = os.path.join(proyecto_raiz, CARPETA)
    os.makedirs(carpeta, exist_ok=True)
    destino = os.path.join(carpeta, f"{sid}.jpg")
    with Image.open(ruta_png) as imagen:
        imagen = imagen.convert("RGB")
        imagen.thumbnail((LADO, LADO))
        w, h = imagen.size
        dibujo = ImageDraw.Draw(imagen, "RGBA")
        for i in range(1, 10):
            x, y = round(w * i / 10), round(h * i / 10)
            dibujo.line([(x, 0), (x, h)], fill=(255, 255, 255, 110), width=1)
            dibujo.line([(0, y), (w, y)], fill=(255, 255, 255, 110), width=1)
            dibujo.text((x + 2, 2), f"{i / 10:.1f}", fill=(255, 255, 0, 230))
            dibujo.text((2, y + 2), f"{i / 10:.1f}", fill=(255, 255, 0, 230))
        if caja:
            x0, y0, x1, y1 = caja
            sx, sy = w / float(lienzo[0]), h / float(lienzo[1])
            dibujo.rectangle([x0 * sx, y0 * sy, x1 * sx - 1, y1 * sy - 1],
                             outline=(255, 200, 0, 255), width=3)
            if banda:
                # la franja del subtitulo, en px de la copia (y del cuadro -> foto)
                ya = (y0 + banda[0] * (y1 - y0)) * sy
                yb = (y0 + banda[1] * (y1 - y0)) * sy
                dibujo.rectangle([x0 * sx, ya, x1 * sx - 1, yb], fill=(255, 40, 40, 70),
                                 outline=(255, 40, 40, 220), width=2)
        imagen.save(destino, "JPEG", quality=88)
    return os.path.relpath(destino, proyecto_raiz).replace(os.sep, "/")


SISTEMA = ("Eres el delineante que marca medidas sobre fotos de interiores para un "
           "video narrado. Abre con Read TODAS las imagenes listadas antes de "
           "contestar. Responde despues exclusivamente con el objeto JSON pedido, "
           "sin texto alrededor y sin vallas de markdown.")

INSTRUCCION = """Vas a marcar medidas ENCIMA de {n} fotos de un video narrado. Las
marcas las dibuja un programa exactamente donde digas, asi que las coordenadas
tienen que caer justo sobre los bordes de lo que se mide.

Cada foto lleva una REJILLA rotulada: las lineas van cada 0.1, de 0 (izquierda /
arriba) a 1 (derecha / abajo) de la foto ENTERA. El RECTANGULO AMARILLO es lo
que se vera en el video: pon todo DENTRO de el. La FRANJA ROJA (si la hay) es
donde va el subtitulo, y lo que importa es la CIFRA: el PUNTO MEDIO de una cota
(donde se escribe su numero) y el BORDE DE ARRIBA de una zona con texto no
pueden caer dentro. La LINEA de una cota SI puede cruzar la franja (una altura
del suelo a una encimera casi siempre la cruza en un video vertical): no dejes
una medida por eso.

Trazos que puedes poner (como mucho {maximo} por foto):
  - cota: una linea de medida de (x,y) a (x2,y2) con su cifra. Los extremos,
    EXACTAMENTE en los dos bordes de lo que mide (las dos paredes de un pasillo,
    los dos lados de un mueble). "texto": la medida tal como la dice la voz de
    ese plano, en la forma «<numero> <unidad>» (p. ej. «80 cm», «1,20 m»).
  - arco: por donde abre una puerta o ventana. (x,y) = la bisagra; (x2,y2) = la
    punta de la hoja cerrada; "sentido": "horario" o "antihorario" (hacia donde
    abre, visto en la foto).
  - zona: un rectangulo de (x,y) a (x2,y2) que marca un espacio (la zona de
    paso, el hueco libre). "texto" opcional, 1 a 3 palabras.
  - flecha: de (x,y) a (x2,y2), la punta en (x2,y2), para senalar algo.
Y "palabra": el NUMERO de la palabra de la voz del plano en la que aparece.

REGLAS:
  - Solo lo que se VE claramente en la foto. Si lo que dice la voz no se ve, o
    no sabes donde estan sus bordes, deja ese plano con una lista vacia: una
    medida mal puesta es peor que ninguna.
  - Ninguna cifra que no diga la voz de ese plano. No conviertas unidades.
  - Coordenadas con dos o tres decimales, siempre de la foto ENTERA.

LOS PLANOS (abre cada imagen con Read):
{planos}

Contesta SOLO con este JSON ("por_que": una frase corta SOLO por cada plano que
dejes vacio, diciendo que te lo impidio):
{{"planos": {{"<id>": [{{"tipo": "cota|arco|zona|flecha", "texto": "...",
  "x": 0.0, "y": 0.0, "x2": 0.0, "y2": 0.0, "sentido": "horario",
  "palabra": 0}}]}},
 "por_que": {{"<id de un plano vacio>": "..."}}}}"""


def instruccion(fichas):
    """fichas: [{id, imagen (ruta relativa), narracion, medidas}]"""
    lineas = []
    for f in fichas:
        palabras = str(f.get("narracion") or "").split()
        numeradas = " ".join(f"{i}:{p}" for i, p in enumerate(palabras[:80]))
        medidas = ", ".join(f"{_rotulo_valor(v)} {ROTULO_UNIDAD.get(u, u)}"
                            for v, u in f.get("medidas") or [])
        lineas.append(f'<plano id="{f["id"]}" imagen="{f["imagen"]}" '
                      f'medidas="{medidas}">{numeradas}</plano>')
    return INSTRUCCION.format(n=len(fichas), maximo=MAX_POR_PLANO, planos="\n".join(lineas))


def _rotulo_valor(valor):
    if float(valor).is_integer():
        return str(int(valor))
    return f"{valor:.2f}".rstrip("0").rstrip(".").replace(".", ",")


# ---------------------------------------------------------------- leer y validar
_COTA = re.compile(r"^\s*(\d[\d.,]*)\s*([a-zA-Z²2]+(?:\s+cuadrados?)?)\s*$")


def _cota_valida(texto, medidas):
    """El rotulo normalizado si «<numero> <unidad>» esta entre las medidas
    dichas; si no, ""."""
    m = _COTA.match(_llano(texto))
    if not m:
        return ""
    valor = _numero_escrito(m.group(1))
    trozos = m.group(2).split()
    unidad = UNIDADES_DOBLES.get(tuple(trozos)) if len(trozos) == 2 else UNIDADES.get(trozos[0])
    if valor is None or not unidad:
        return ""
    for v, u in medidas:
        if u == unidad and math.isclose(v, valor, abs_tol=1e-6):
            return f"{_rotulo_valor(valor)} {ROTULO_UNIDAD.get(unidad, unidad)}"
    return ""


def _demasiado_pequeno(el):
    """Por que un trazo es demasiado pequeno para leerse en la foto, o ""."""
    if el.get("tipo") == "zona":
        if abs(el["x2"] - el["x"]) < 0.03 or abs(el["y2"] - el["y"]) < 0.03:
            return "zona: demasiado pequeña"
    elif math.hypot(el["x2"] - el["x"], el["y2"] - el["y"]) < 0.04:
        return f"{el.get('tipo')}: demasiado corto"
    return ""


def _cifras_de(texto, idioma=None):
    """Cuantos numeros lleva un texto, en cifra o en letra."""
    tokens = str(texto or "").split()
    try:
        import medios                                       # noqa: PLC0415
        en_letra = len(medios.cifras_en(tokens, idioma or "es"))
    except Exception:                                       # noqa: BLE001
        en_letra = 0
    return max(en_letra, len(re.findall(r"\d+(?:[.,]\d+)*", str(texto or ""))))


def rotulo_de_zona_valido(texto, medidas, idioma=None):
    """Un rotulo de zona sin numeros vale; con numeros, cada uno tiene que ser
    una medida que dice la voz («noventa cm» con la voz diciendo ochenta, no)."""
    n = _cifras_de(texto, idioma)
    if not n:
        return True
    dichas = medidas_de(texto, idioma)
    return len(dichas) >= n and all(
        any(u == uu and math.isclose(v, vv, abs_tol=1e-6) for vv, uu in medidas) for v, u in dichas)


def validar_guardados(trazos, escenas, sid, idioma=None):
    """Vuelve a mirar unos trazos que llegan para guardarse (de la pantalla):
    tipo, coordenadas en la foto y cifras dichas por la voz, como `leer`.
    -> (validos, descartes)"""
    orden = [e for e in escenas or [] if e.get("id")]
    indice = {str(e["id"]): i for i, e in enumerate(orden)}
    if str(sid) not in indice:
        return [], [{"plano": sid, "por_que": "ese plano no existe"}]
    medidas = _medidas_cerca(orden, indice[str(sid)], idioma)
    validos, descartes = [], []
    for t in trazos or []:
        if not (es_trazo(t) and es_de_foto(t)) or t.get("tipo") not in TIPOS_TRAZO:
            descartes.append({"plano": sid, "por_que": f"{t.get('tipo') if isinstance(t, dict) else '?'}: "
                                                       "no es una medida sobre la foto"})
            continue
        if any(_coord(t.get(k)) is None for k in ("x", "y", "x2", "y2")):
            descartes.append({"plano": sid, "por_que": f"{t.get('tipo')}: coordenadas fuera de la foto"})
            continue
        pequeno = _demasiado_pequeno(t)
        if pequeno:
            descartes.append({"plano": sid, "por_que": pequeno})
            continue
        if t["tipo"] == "cota" and not _cota_valida(t.get("texto") or "", medidas):
            descartes.append({"plano": sid, "por_que": f"cota «{str(t.get('texto') or '')[:30]}»: esa medida no la dice la voz"})
            continue
        if t["tipo"] == "zona" and t.get("texto") and (len(str(t["texto"])) > 24
                                                       or not rotulo_de_zona_valido(t["texto"], medidas, idioma)):
            descartes.append({"plano": sid, "por_que": f"zona «{str(t['texto'])[:30]}»: rótulo no válido"})
            continue
        if t["tipo"] in ("arco", "flecha") and t.get("texto"):
            t = {k: v for k, v in t.items() if k != "texto"}
        validos.append(t)
    return validos[:MAX_POR_PLANO], descartes


def _medidas_cerca(escenas, i, idioma):
    """Las medidas del plano i y de sus vecinos inmediatos."""
    salida = []
    for j in (i - 1, i, i + 1):
        if 0 <= j < len(escenas):
            salida.extend(medidas_de(escenas[j].get("narracion"), idioma))
    return salida


def _coord(valor):
    try:
        x = float(valor)
    except (TypeError, ValueError):
        return None
    if x != x or not -0.001 <= x <= 1.001:
        return None
    return round(min(1.0, max(0.0, x)), 4)


def razones(datos, planos):
    """{sid: frase} de por que Claude dejo vacios esos planos (cortas, sin
    marcado), solo de los planos pedidos."""
    crudo = (datos or {}).get("por_que") if isinstance(datos, dict) else None
    if not isinstance(crudo, dict):
        return {}
    pedidos = {str(s) for s in planos or ()}
    return {str(k): re.sub(r"\s+", " ", str(v)).strip()[:240]
            for k, v in crudo.items() if str(k) in pedidos and str(v or "").strip()}


def leer(datos, escenas, huellas, idioma=None, pedidos=None):
    """{sid: [trazos]} validados. Cada trazo: tipo, coordenadas de la foto,
    `rol: "explica"`, `en: "foto"`, `huella` de la foto sobre la que se
    propuso y la palabra en la que sale. Lo que no pasa, fuera.

    -> (propuesta, descartes) con descartes = [{plano, por_que}]"""
    orden = [e for e in escenas or [] if e.get("id")]
    indice = {str(e["id"]): i for i, e in enumerate(orden)}
    pedidos = {str(x) for x in pedidos} if pedidos else None
    propuesta, descartes = {}, []
    for sid, lista in ((datos or {}).get("planos") or {}).items():
        sid = str(sid)
        if sid not in indice or (pedidos is not None and sid not in pedidos) \
                or not huellas.get(sid) or not isinstance(lista, list):
            continue
        i = indice[sid]
        escena = orden[i]
        medidas = _medidas_cerca(orden, i, idioma)
        n_palabras = len(str(escena.get("narracion") or "").split())
        trazos = []
        for crudo in lista:
            if len(trazos) >= MAX_POR_PLANO:
                break
            if not isinstance(crudo, dict) or crudo.get("tipo") not in TIPOS_TRAZO:
                continue
            tipo = crudo["tipo"]
            puntos = [_coord(crudo.get(k)) for k in ("x", "y", "x2", "y2")]
            if any(p is None for p in puntos):
                descartes.append({"plano": sid, "por_que": f"{tipo}: coordenadas fuera de la foto"})
                continue
            el = {"tipo": tipo, "x": puntos[0], "y": puntos[1], "x2": puntos[2], "y2": puntos[3],
                  "rol": ROL, "en": EN_FOTO, "huella": huellas[sid], "dura": 30.0}
            texto = " ".join(str(crudo.get("texto") or "").split())
            if tipo == "cota":
                rotulo = _cota_valida(texto, medidas)
                if not rotulo:
                    descartes.append({"plano": sid, "por_que": f"cota «{texto[:30]}»: esa medida no la dice la voz"})
                    continue
                el["texto"] = rotulo
            elif tipo == "zona" and texto:
                texto = texto[:24]
                if not rotulo_de_zona_valido(texto, medidas, idioma):
                    descartes.append({"plano": sid, "por_que": f"zona «{texto}»: lleva una cifra que no dice la voz"})
                    continue
                el["texto"] = texto
            if tipo == "arco":
                el["curva"] = -1.0 if str(crudo.get("sentido") or "").lower().startswith("anti") else 1.0
            pequeno = _demasiado_pequeno(el)
            if pequeno:
                descartes.append({"plano": sid, "por_que": pequeno})
                continue
            if tipo == "zona":
                x0, x1 = sorted((el["x"], el["x2"]))
                y0, y1 = sorted((el["y"], el["y2"]))
                el.update(x=x0, y=y0, x2=x1, y2=y1)
            try:
                palabra = int(crudo.get("palabra"))
                if 0 <= palabra < max(1, n_palabras):
                    el["palabra"] = palabra
            except (TypeError, ValueError):
                pass
            el["color"] = "acento"
            trazos.append(el)
        if trazos:
            propuesta[sid] = trazos
    return propuesta, descartes


def proponer(proyecto_raiz, fichas, cwd=None):
    """Claude mira las copias y propone los trazos. -> dict crudo (sin validar)."""
    import cli_claude                                       # noqa: PLC0415
    import comun                                            # noqa: PLC0415
    texto, _sobre = cli_claude.ejecutar(
        instruccion(fichas), modelo="sonnet", esfuerzo="medium", cwd=cwd or proyecto_raiz,
        base_tiempo_s=300, sistema=SISTEMA,
        herramientas_vetadas=("Bash", "Write", "Edit", "NotebookEdit", "Grep", "Glob",
                              "WebFetch", "WebSearch", "Task", "TodoWrite"),
        herramientas_permitidas=("Read",),
        extra=["--no-session-persistence"], para="las medidas sobre las fotos")
    return comun.extraer_json(texto, "las medidas sobre las fotos")


# ---------------------------------------------------------------- guardar
def juntar(actuales, trazos, maximo):
    """Los elementos de un plano con los trazos nuevos: se quitan los `explica`
    de antes y se conserva lo demas (a mano, la Marca). -> (lista, cabian)"""
    ajenos = [e for e in actuales or [] if not es_trazo(e)]
    hueco = max(0, maximo - len(ajenos))
    return ajenos + list(trazos)[:hueco], len(trazos) <= hueco

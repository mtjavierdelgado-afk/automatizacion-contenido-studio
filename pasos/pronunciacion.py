"""COMO SE PRONUNCIA: las palabras que la voz lee mal, escritas como suenan.

El video se graba entero con `language=es`, asi que Cartesia lee las palabras
en ingles con fonetica castellana: «Just Dance» sale «just dánse», «Logitech»
sale «lo-gi-tech». Cartesia tiene diccionarios de pronunciacion, pero son un
buscar y reemplazar ANTES del modelo, y eso se puede hacer aqui igual, con una
lista que el dueño ve y edita en Configuracion, sin depender de un id guardado
en la cuenta de Cartesia (15-10-2026).

Lo delicado no es reemplazar: es que TODO lo de despues --el reparto de marcas
entre bloques, los cortes de plano, los subtitulos-- empareja palabra a palabra
lo que dice el guion con lo que devuelve Cartesia. «PlayStation» (una palabra
escrita) dicho «Pléi Estéishon» (dos habladas) desplazaria cada corte siguiente.
Por eso hay dos mitades:

    aplicar(texto, lista)       lo que se MANDA a Cartesia: la palabra escrita
                                cambiada por como suena (fuera de las etiquetas)
    devolver(palabras, lista)   lo que VUELVE: las marcas de la forma dicha se
                                juntan otra vez en la escrita, con sus tiempos

El guion, los subtitulos y la revision siguen viendo «PlayStation». Solo cambia
lo que se oye. La lista vive FUERA del codigo (junto a ajustes.json), para que
`asvs actualizar` no se la lleve.
"""
import json
import os
import re
import unicodedata

RAIZ_ESTUDIO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def ruta():
    """Donde se guarda la lista: al lado de los ajustes del servidor."""
    propia = os.environ.get("ESTUDIO_PRONUNCIACIONES")
    if propia:
        return propia
    ajustes = os.environ.get("ESTUDIO_AJUSTES") or os.path.join(RAIZ_ESTUDIO, "ajustes.json")
    return os.path.join(os.path.dirname(os.path.abspath(ajustes)), "pronunciaciones.json")


#: La lista de partida, mientras no se guarde otra. Son las marcas que salen en
#: los videos de EstadoPlay y que la voz leia mal (el bloque de los extras:
#: «simrace con volante Logitech, lentes Meta Quest tres S, Just Dance»). Se
#: escriben con la ortografia castellana del sonido ingles; la tilde marca el
#: golpe de voz. Se cambian en Configuracion: es una propuesta, no una regla.
INICIAL = [
    {"escrito": "PlayStation", "dicho": "Pléi Estéishon"},
    {"escrito": "Xbox", "dicho": "Équis Box"},
    {"escrito": "Nintendo Switch", "dicho": "Nintendo Suích"},
    {"escrito": "Switch", "dicho": "Suích"},
    {"escrito": "Meta Quest", "dicho": "Meta Cuést"},
    {"escrito": "Quest", "dicho": "Cuést"},
    {"escrito": "Just Dance", "dicho": "Yast Dans"},
    {"escrito": "Logitech", "dicho": "Lóyitec"},
    {"escrito": "simrace", "dicho": "sim réis"},
    {"escrito": "sim racing", "dicho": "sim réising"},
    {"escrito": "gaming", "dicho": "guéiming"},
    {"escrito": "gamer", "dicho": "guéimer"},
    {"escrito": "gamers", "dicho": "guéimers"},
    {"escrito": "Mario Kart", "dicho": "Mario Cart"},
    {"escrito": "Fortnite", "dicho": "Fórtnait"},
    {"escrito": "Minecraft", "dicho": "Máincraft"},
    {"escrito": "streaming", "dicho": "estríming"},
]

#: Topes, para que la lista siga siendo una lista y no un segundo guion.
MAXIMO = 300
LARGO_MAXIMO = 60


def validar(lista):
    """La lista tal y como se puede guardar, o ValueError con el motivo."""
    if not isinstance(lista, list):
        raise ValueError("la lista de pronunciaciones es una lista")
    if len(lista) > MAXIMO:
        raise ValueError(f"como mucho {MAXIMO} palabras")
    limpia, vistas = [], set()
    for fila in lista:
        if not isinstance(fila, dict):
            raise ValueError("cada fila lleva «escrito» y «dicho»")
        escrito = " ".join(str(fila.get("escrito") or "").split())
        dicho = " ".join(str(fila.get("dicho") or "").split())
        if not escrito and not dicho:
            continue
        if not escrito or not dicho:
            raise ValueError(f"«{escrito or dicho}»: falta cómo se escribe o cómo suena")
        if len(escrito) > LARGO_MAXIMO or len(dicho) > LARGO_MAXIMO:
            raise ValueError(f"«{escrito}»: como mucho {LARGO_MAXIMO} letras")
        # una etiqueta dentro se mandaria a Cartesia, y lo que no reconoce lo LEE
        if re.search(r"[<>]", escrito + dicho):
            raise ValueError(f"«{escrito}»: sin «<» ni «>»")
        if not _tokens(escrito) or not _tokens(dicho):
            raise ValueError(f"«{escrito}»: tiene que llevar letras")
        clave = escrito.lower()
        if clave in vistas:
            raise ValueError(f"«{escrito}» está dos veces")
        vistas.add(clave)
        limpia.append({"escrito": escrito, "dicho": dicho})
    return limpia


def cargar(idioma=None):
    """La lista guardada, o la de partida si nunca se guardo ninguna.

    SOLO PARA UNA VOZ EN ESPAÑOL (rama otro-idioma, 11-11-2026): la lista
    escribe el sonido con ortografia castellana («Pléi Estéishon»), y a una voz
    en ingles o en portugues eso le haria leer castellano donde ponia
    «PlayStation». Con otro `idioma` no hay lista; sin `idioma`, la de siempre.
    """
    if idioma and str(idioma).strip().lower() not in ("es",):
        return []
    try:
        with open(ruta(), "r", encoding="utf-8") as fh:
            datos = json.load(fh)
        return validar(datos.get("lista") if isinstance(datos, dict) else datos)
    except FileNotFoundError:
        return [dict(fila) for fila in INICIAL]
    except (OSError, ValueError):
        # un fichero roto no puede dejar sin voz al video: se graba sin lista
        return []


def guardar(lista):
    """Guarda la lista (validada) y la devuelve."""
    limpia = validar(lista)
    destino = ruta()
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    temporal = destino + ".tmp"
    with open(temporal, "w", encoding="utf-8") as fh:
        json.dump({"lista": limpia}, fh, ensure_ascii=False, indent=1)
    os.replace(temporal, destino)
    return limpia


# ------------------------------------------------------------------ aplicar

def _sin_tildes(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto)
                   if unicodedata.category(c) != "Mn")


def _norma(palabra):
    """Como se comparan las palabras: sin puntuacion, sin tildes, en minuscula.
    Sin tildes porque Cartesia puede devolver la palabra dicha sin la tilde que
    le pusimos para marcar el golpe de voz."""
    return re.sub(r"[^\w]", "", _sin_tildes(str(palabra or "")).lower())


def _tokens(texto):
    return [t for t in (_norma(x) for x in str(texto or "").split()) if t]


def _patron(escrito):
    """La palabra (o frase) escrita, entera y sin distinguir mayusculas.

    Cada palabra puede venir ya envuelta en `<spell>`: `marcas_tts.sanear`
    manda a deletrear las consonantes sueltas antes de que llegue aqui, y sin
    esto «Xbox Series X» no casaba nunca con «Xbox Series <spell>X</spell>»
    (revision independiente del 15-10-2026).
    """
    partes = [r"(?:<spell>\s*)?" + re.escape(p) + r"(?:\s*</spell>)?" for p in escrito.split()]
    return re.compile(r"(?<![\w])" + r"\s+".join(partes) + r"(?![\w])", re.IGNORECASE)


#: Las etiquetas que NO son <spell> se apartan mientras se busca: dentro de
#: `<break time="500ms"/>` no hay palabras del guion.
_OTRA_ETIQUETA = re.compile(r"<(?!/?spell>)[^<>]*>", re.IGNORECASE)


def aplicar(texto, lista):
    """El texto que se MANDA a Cartesia: cada palabra de la lista, como suena.

    Las mas largas primero («Nintendo Switch» antes que «Switch»), y nunca dentro
    de una etiqueta: ni en `<break time=...>` ni en lo que va a deletrearse con
    `<spell>`.
    """
    texto = str(texto or "")
    if not lista or not texto.strip():
        return texto
    orden = sorted(lista, key=lambda f: -len(f["escrito"]))
    apartadas = []

    def apartar(m):
        apartadas.append(m.group(0))
        return f"\x01{len(apartadas) - 1}\x01"
    trozo = _OTRA_ETIQUETA.sub(apartar, texto)
    # se marca lo ya cambiado para que una palabra mas corta no lo vuelva a tocar
    marcas = []
    for fila in orden:
        def poner(m, fila=fila):
            marcas.append(fila["dicho"])
            return f"\x00{len(marcas) - 1}\x00"
        trozo = (fila.get("patron") or _patron(fila["escrito"])).sub(poner, trozo)
    trozo = re.sub(r"\x00(\d+)\x00", lambda m: marcas[int(m.group(1))], trozo)
    return re.sub(r"\x01(\d+)\x01", lambda m: apartadas[int(m.group(1))], trozo)


#: LOS SIMBOLOS QUE LA VOZ NO SABE LEER (23-12-2026). «S/ 1,200» escrito a mano
#: llegaba como `<spell>S</spell>/ 1,200` (la S deletreada y una barra suelta) y
#: «°C» igual. Se cambian AQUI, al mandar, y no en `marcas_tts.sanear`: el
#: texto saneado es el que se guarda y se compara con lo grabado, y tocarlo
#: ofreceria regrabar voces ya pagadas.
_NUMERO = r"(\d+(?:[.,]\d+)*(?: \d{3}\b)*)"
_CUANTIA = r"(?:\s+(mil|mill[oó]n(?:es)?)\b)?"
_SIMBOLOS = (
    (r"(?<![\w>])(?:<spell>S</spell>|S)/\.?(\s*)" + _NUMERO + _CUANTIA, "S/", "sol", "soles"),
    (r"(?<![\w>])US\$(\s*)" + _NUMERO + _CUANTIA, "US$", "dólar", "dólares"),
    (_NUMERO + r"(\s*)°\s?(?:<spell>C</spell>|C\b)", "°C", "grado", "grados"),
)


def con_simbolos(lista, textos, idioma=None):
    """La lista, mas una fila por cada «S/ 1,200», «US$ 350» o «5 °C» que haya en
    `textos` (YA saneados). Sirve igual para `aplicar` y para `devolver`: el
    guion y los subtitulos siguen viendo «S/ 1,200». Solo con voz en español."""
    lista = list(lista or [])
    if idioma and str(idioma).strip().lower() != "es":
        return lista
    vistas = set()
    for texto in textos or []:
        texto = str(texto or "")
        for regla, simbolo, uno, varios in _SIMBOLOS:
            for m in re.finditer(regla, texto):
                if m.group(0) in vistas:
                    continue
                vistas.add(m.group(0))
                if simbolo == "°C":
                    numero, cuantia = m.group(1), None
                else:
                    numero, cuantia = m.group(2), m.group(3)
                unidad = uno if numero == "1" and not cuantia else varios
                dicho = " ".join(x for x in (
                    numero, cuantia, "de" if (cuantia or "").startswith("mill") else "", unidad) if x)
                lista.append({"escrito": re.sub(r"</?spell>", "", m.group(0)), "dicho": dicho,
                              "patron": re.compile(re.escape(m.group(0)) + r"(?!\w|[.,]\d)")})
    return lista


# ------------------------------------------------------------------ devolver

def _puntuacion(palabra):
    """(lo de delante, lo de detras) que no son letras: «¡Hola,» -> («¡», «,»)."""
    texto = str(palabra or "")
    delante = re.match(r"^[^\w]*", texto).group(0)
    detras = re.search(r"[^\w]*$", texto[len(delante):]).group(0)
    return delante, detras


def devolver(palabras, lista):
    """Las marcas de Cartesia con la palabra ESCRITA donde se dijo otra cosa.

    Donde vuelve la forma dicha («Pléi», «Estéishon») se pone la escrita
    («PlayStation»), con el tiempo de principio de la primera y el de final de
    la ultima; si la escrita tiene varias palabras, el tramo se reparte a partes
    iguales. La puntuacion pegada se conserva. Lo demas, tal cual.
    """
    if not lista or not palabras:
        return palabras
    formas = []
    for fila in lista:
        dichas, escritas = _tokens(fila["dicho"]), fila["escrito"].split()
        if dichas and escritas:
            formas.append((dichas, escritas))
    formas.sort(key=lambda f: -len(f[0]))
    salida, i = [], 0
    while i < len(palabras):
        encontrada = None
        for dichas, escritas in formas:
            m = len(dichas)
            if i + m <= len(palabras) and all(
                    _norma(palabras[i + k].get("w")) == dichas[k] for k in range(m)):
                encontrada = (m, escritas)
                break
        if not encontrada:
            salida.append(palabras[i])
            i += 1
            continue
        m, escritas = encontrada
        if m == len(escritas):
            # palabra por palabra: cada una con SU tiempo y SU puntuacion
            # («Nintendo, Suích» vuelve como «Nintendo, Switch», con la coma)
            for k, escrita in enumerate(escritas):
                dicha = palabras[i + k]
                delante, detras = _puntuacion(dicha.get("w"))
                salida.append(dict(dicha, w=delante + escrita + detras))
            i += m
            continue
        primera, ultima = palabras[i], palabras[i + m - 1]
        delante, _ = _puntuacion(primera.get("w"))
        _, detras = _puntuacion(ultima.get("w"))
        inicio, fin = float(primera.get("s") or 0.0), float(ultima.get("e") or 0.0)
        paso = (fin - inicio) / len(escritas)
        for k, escrita in enumerate(escritas):
            ficha = dict(primera)
            ficha["w"] = (delante if k == 0 else "") + escrita + (detras if k == len(escritas) - 1 else "")
            ficha["s"] = round(inicio + paso * k, 3)
            ficha["e"] = round(inicio + paso * (k + 1), 3) if k < len(escritas) - 1 else ultima.get("e")
            salida.append(ficha)
        i += m
    return salida

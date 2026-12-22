"""EL CORTE POR ESCENAS DE LA PARRILLA (rama corte-por-escenas, 21-12-2026).

EL FALLO QUE TAPA (Serie D de «Realista diseño», 15-21 de diciembre)
--------------------------------------------------------------------
Con «Imágenes: guion» cada linea «Visual:» de la Parrilla se ata a un BLOQUE
del guion (`guion_visual.casar`) y el corte reparte las palabras de cada bloque
entre sus lineas (`guion_visual.segmentos`). Pero los bloques los parte el paso
del guion, no la Parrilla: aun con «Uso: exacto» el texto es el mismo y las
fronteras no. En D6 la escena 1 era «Estas tres cosas delatan una cocina vieja.
Uno: todo blanco brillante y frío.» y el guion la partio en dos bloques:
«Uno: todo blanco brillante y frío» cayo en el bloque de la escena 2, y se oia
encima de la cocina de madera ya renovada. Lo mismo en D4, D10 y D12: la voz
decia una cosa y la imagen ensenaba la de al lado.

Aqui cada escena de la Parrilla manda su propio tramo de voz: se busca donde
empieza y acaba su texto dentro de las marcas de palabra de la voz y sus lineas
se reparten SU tramo, no el del bloque. Si el texto de las escenas no se
reconoce en la voz (otro idioma, una voz reescrita), no se toca nada y el corte
es el de siempre.

REGLA 1
-------
Solo en los videos creados desde la Parrilla a partir de esta rama, que llevan
`guion_visual.corte_escenas: true`. Sin esa clave el corte sale byte a byte
igual que antes, asi que ningun video hecho cambia de planos ni de firmas.

Solo funciones puras: no llama a nadie ni escribe nada.
"""
import difflib
import re
import unicodedata

#: Cuanto del texto de las escenas tiene que reconocerse en la voz para fiarse.
#: Por debajo, la voz no es la de la Parrilla (se reescribio, otro idioma) y se
#: corta como siempre.
MINIMO_RECONOCIDO = 0.8


def _llano(texto):
    texto = unicodedata.normalize("NFKD", str(texto or "").lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


def _fichas(texto):
    """Las palabras de un texto, sin tildes ni signos («Whats App» -> whats, app)."""
    return re.findall(r"[a-z0-9ñ]+", _llano(re.sub(r"<[^>]*>", " ", str(texto or ""))))


def _pegado(fichas):
    """Las mismas fichas sin separar: «whatsapp» y «whats app» son lo mismo."""
    return "".join(fichas)


def lineas_por_escena(visuales):
    """Cuantas lineas «Visual:» trae cada escena, en orden. -> [n, ...]"""
    return [len(e.get("visual") or []) for e in (visuales or []) if isinstance(e, dict)]


def escena_de_palabras(palabras, visuales):
    """A que escena de la Parrilla pertenece cada palabra de la voz.

    `palabras` son las marcas de la voz ({"w", "s", "e"}) en orden y `visuales`
    las escenas de la Parrilla con «Visual:» ({voz, visual}). -> lista con el
    indice de escena de cada palabra, o None si no se puede fiar (el texto de
    alguna escena no esta en la voz, o sale desordenado).

    Se alinea letra a letra sobre el texto pegado (sin espacios ni signos), asi
    que «WhatsApp» casa con «Whats App» y «tres» con «tres» aunque la voz parta
    o junte palabras de otra manera."""
    escenas = [e for e in (visuales or []) if isinstance(e, dict)]
    if not palabras or not escenas:
        return None
    # el texto de la voz pegado, con la palabra a la que pertenece cada letra
    voz, duena = [], []
    for i, palabra in enumerate(palabras):
        for letra in _pegado(_fichas(palabra.get("w"))):
            voz.append(letra)
            duena.append(i)
    # el de las escenas, con la escena de cada letra
    guion, escena = [], []
    for k, e in enumerate(escenas):
        texto = _pegado(_fichas(e.get("voz")))
        if not texto:
            return None                      # una escena sin voz: no hay donde atarla
        guion.extend(texto)
        escena.extend([k] * len(texto))
    if not voz:
        return None
    emparejado = difflib.SequenceMatcher(None, voz, guion, autojunk=False)
    asignada = [None] * len(palabras)
    reconocidas = [0] * len(escenas)
    for a, b, n in emparejado.get_matching_blocks():
        for d in range(n):
            reconocidas[escena[b + d]] += 1
            i = duena[a + d]
            if asignada[i] is None:
                asignada[i] = escena[b + d]  # la escena de su primera letra reconocida
    totales = [0] * len(escenas)
    for k in escena:
        totales[k] += 1
    if any(r < MINIMO_RECONOCIDO * t for r, t in zip(reconocidas, totales)):
        return None
    # las palabras sin letra reconocida van con la escena de antes (o la primera)
    actual = next((x for x in asignada if x is not None), None)
    if actual is None:
        return None
    salida = []
    for x in asignada:
        if x is not None and x >= actual:
            actual = x                       # nunca hacia atras: una palabra suelta repetida no desordena
        salida.append(actual)
    if sorted(set(salida)) != list(range(len(escenas))):
        return None                          # alguna escena se queda sin voz
    return salida


def segmentos(palabras, escena_de, planos, visuales):
    """El corte en planos por escenas: el mismo formato que `guion_visual.segmentos`.

    `planos` son los que da `guion_visual.efectivo` con origen «parrilla», en el
    orden de las escenas (todas las lineas de la escena 1, luego las de la 2…);
    cada uno sale tal cual, sin una clave mas (sus prompts y firmas no cambian).
    Las lineas de una escena se reparten a partes iguales las palabras de SU
    tramo. -> (segmentos [(inicio, fin, palabras)], lineas [plano], avisos), o
    None si las cuentas no cuadran (y entonces se corta como siempre)."""
    cuantas = lineas_por_escena(visuales)
    if not palabras or not escena_de or len(escena_de) != len(palabras) or sum(cuantas) != len(planos or []):
        return None
    tramos = {}
    for i, k in enumerate(escena_de):
        ini, _fin = tramos.get(k, (i, i))
        tramos[k] = (ini, i + 1)
    if len(tramos) != len(cuantas):
        return None
    cortes, lineas, avisos = [], [], []
    siguiente = 0
    for k, n in enumerate(cuantas):
        ini, fin = tramos[k]
        suyas = planos[siguiente:siguiente + n]
        siguiente += n
        quedan = min(n, fin - ini)
        if quedan < n:
            avisos.append(f"la escena {k + 1} de la Parrilla tiene {n} imágenes y solo "
                          f"{fin - ini} palabra(s): se quedan {quedan}")
        for j in range(quedan):
            a = ini + (fin - ini) * j // quedan
            b = ini + (fin - ini) * (j + 1) // quedan
            cortes.append((a, b))
            lineas.append(suyas[j])
    if not cortes:
        return None
    segs = [(palabras[a]["s"], palabras[b - 1]["e"], palabras[a:b]) for a, b in cortes]
    return segs, lineas, avisos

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

LA ESCENA VIAJA CON CADA LINEA (rama graves-22dic, 22-12-2026)
--------------------------------------------------------------
Aquella primera version (`corte_escenas: true`) contaba las lineas de cada
escena, asi que solo valia con las lineas de la Parrilla tal cual: abrir el
guion visual y aprobarlo sin tocar nada, o una sola marca «Entra con», devolvia
TODO el video al corte por bloques y la voz se desplazaba otra vez, sin aviso.

En los videos nuevos (`corte_escenas: 2`) cada linea dice de que escena es
(`escena`, el indice en `visuales`), y con eso se corta igual aprobado a mano,
con lineas anadidas o quitadas y con «Entra con», que se busca DENTRO del tramo
de su escena. Los de `true` siguen cortando como cortaban hasta que alguien
guarde su guion visual.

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


def escena_de_palabras(palabras, visuales, con_huecos=False, dudas=None):
    """A que escena de la Parrilla pertenece cada palabra de la voz.

    `palabras` son las marcas de la voz ({"w", "s", "e"}) en orden y `visuales`
    las escenas de la Parrilla con «Visual:» ({voz, visual}). -> lista con el
    indice de escena de cada palabra, o None si no se puede fiar (el texto de
    alguna escena no esta en la voz, o sale desordenado).

    Se alinea letra a letra sobre el texto pegado (sin espacios ni signos), asi
    que «WhatsApp» casa con «Whats App» y «tres» con «tres» aunque la voz parta
    o junte palabras de otra manera.

    `con_huecos` (los videos nuevos): una escena que no se reconoce --cifras que la
    voz dice con letras, «90, 120 y 45 cm»-- se queda con lo que hay ENTRE sus dos
    vecinas, si las vecinas si se reconocen. Sin esto, una sola frase con numeros
    devolvia el video entero al corte por bloques. En `dudas` (una lista) se apuntan
    las que se llenaron asi sin que las cifras lo expliquen: su voz es otra."""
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
    flojas = [k for k, (r, t) in enumerate(zip(reconocidas, totales)) if r < MINIMO_RECONOCIDO * t]
    if flojas and not (con_huecos and _llenar_huecos(asignada, flojas, len(escenas))):
        return None
    if dudas is not None:
        for k in flojas:
            dicho = [f for i, x in enumerate(asignada) if x == k for f in _fichas(palabras[i].get("w"))]
            if not _son_las_cifras(_fichas(escenas[k].get("voz")), dicho):
                dudas.append(k)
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


def _son_las_cifras(guion, dicho):
    """¿Lo que no casa entre el guion y la voz de una escena son sus cifras?

    «90, 120 y 45 cm» y «noventa, ciento veinte y cuarenta y cinco centimetros»
    son lo mismo; «pinta la pared de verde» y «compra un sofa gris», no. Cada
    cifra del guion disculpa una palabra que falte (su unidad), y cada cifra de la
    voz, las cuatro con que el guion pudo escribirla."""
    def cifras(fichas):
        return sum(1 for f in fichas if any(c.isdigit() for c in f))
    disculpa = cifras(guion) + 4 * cifras(dicho)
    dichas = set(dicho)
    faltan = sum(1 for f in guion if f not in dichas and not any(c.isdigit() for c in f))
    return bool(disculpa) and faltan <= disculpa


def _llenar_huecos(asignada, flojas, cuantas):
    """Da a cada escena no reconocida las palabras entre sus vecinas. -> bool

    Solo si son pocas (una de cada tres, y siempre una) y ninguna toca a otra: con
    dos seguidas no se sabe donde acaba la primera, y con muchas la voz es otra."""
    if len(flojas) > max(1, cuantas // 3) or cuantas < 2 or \
            any(b - a == 1 for a, b in zip(flojas, flojas[1:])):
        return False
    for k in flojas:
        antes = [i for i, x in enumerate(asignada) if x is not None and x < k]
        despues = [i for i, x in enumerate(asignada) if x is not None and x > k]
        ini, fin = (antes[-1] + 1 if antes else 0), (despues[0] if despues else len(asignada))
        if fin <= ini:
            return False
        asignada[ini:fin] = [k] * (fin - ini)
    return True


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


def _escenas_con_voz(visuales):
    """(las escenas que tienen voz, a cual de ellas va cada una). -> (lista, {i: k})

    Una escena sin voz no tiene donde atarse: sus lineas se ven con la de antes
    (o con la siguiente, si es la primera). Una sola no puede tumbar el corte de
    todas las demas."""
    con_voz, sitio, sueltas = [], {}, []
    for i, escena in enumerate(visuales or []):
        if isinstance(escena, dict) and _fichas(escena.get("voz")):
            con_voz.append(escena)
            sitio[i] = len(con_voz) - 1
            for otra in sueltas:
                sitio[otra] = sitio[i]
            sueltas = []
        elif con_voz:
            sitio[i] = len(con_voz) - 1
        else:
            sueltas.append(i)
    return con_voz, sitio


def segmentos_por_linea(palabras, planos, visuales, anclar, caben, exacto=False, dudas=None):
    """El corte por escenas de los videos nuevos: cada plano trae su `escena`.

    Las lineas de una escena se reparten a partes iguales SU tramo de voz; si
    alguna trae «Entra con», manda la marca dentro de ese tramo. Una escena que
    se quedo sin lineas alarga lo que se veia (o, si es la primera, la cubre la
    linea que venga). `anclar` y `caben` son `guion_visual._corte_anclado` y
    `_las_que_caben` (se pasan para no importarlo aqui). -> (segmentos, lineas,
    avisos), o None si la voz no es la de esas escenas.

    `exacto`: sin llenar huecos (ver `guion_visual.exacto_al_guardar`). En `dudas`
    salen las escenas cuya voz ya no dice lo que decia la Parrilla."""
    dudosas = []
    con_voz, sitio = _escenas_con_voz(visuales)
    if not planos or any(not isinstance(pl.get("escena"), int) or pl["escena"] not in sitio
                         for pl in planos):
        return None
    escena_de = escena_de_palabras(palabras, con_voz, con_huecos=not exacto, dudas=dudosas)
    if not escena_de:
        return None
    suyas_de = {}
    for pl in planos:
        # la marca interna (`entra_voz`) dice donde empieza la voz de la escena
        # dentro de un bloque: aqui el tramo ya empieza ahi
        suyas_de.setdefault(sitio[pl["escena"]], []).append(
            {k: v for k, v in pl.items() if k != "entra_voz"})
    tramos = {}
    for i, k in enumerate(escena_de):
        tramos[k] = (tramos.get(k, (i, i))[0], i + 1)
    cortes, lineas, avisos = [], [], []
    # el numero que ve el dueño cuenta tambien las escenas sin voz
    numero = {k: i for i, k in sitio.items() if visuales[i] is con_voz[k]}
    for k in dudosas:
        real = numero[k]
        avisos.append(f"la voz de la escena {real + 1} ya no dice lo que decía la Parrilla: "
                      "mira si sus imágenes casan con lo que se oye")
        if dudas is not None:
            dudas.append(real)
    pendiente = None               # voz de escenas sin lineas antes de la primera
    for k in sorted(tramos):
        ini, fin = tramos[k]
        suyas = suyas_de.get(k) or []
        if not suyas:
            if cortes:
                cortes[-1][1] = fin
            elif pendiente is None:
                pendiente = ini
            continue
        total = len(suyas)
        suyas = caben(suyas, fin - ini, f"de la escena {numero[k] + 1}", [])
        if len(suyas) < total:
            avisos.append(f"la escena {numero[k] + 1} de la Parrilla tiene {total} imágenes y solo "
                          f"{fin - ini} palabra(s): se quedan {len(suyas)}")
        if any(pl.get("entra_con") for pl in suyas):
            trozos, inicio = anclar(palabras, ini, fin, suyas, bool(cortes), avisos)
            if inicio is not None and cortes:
                cortes[-1][1] = inicio   # lo de antes sigue hasta que se dice la marca
        else:
            n = len(suyas)
            trozos = [(ini + (fin - ini) * j // n, ini + (fin - ini) * (j + 1) // n)
                      for j in range(n)]
        for (a, b), linea in zip(trozos, suyas):
            if pendiente is not None:
                a, pendiente = pendiente, None
            cortes.append([a, b])
            lineas.append(linea)
    if not cortes:
        return None
    segs = [(palabras[a]["s"], palabras[b - 1]["e"], palabras[a:b]) for a, b in cortes]
    return segs, lineas, avisos

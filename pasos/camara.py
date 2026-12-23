"""La CAMARA de cada plano y el MONTAJE del video: cuanto se mueve, como corta.

    trayecto = camara.trayecto_de(escena, indice, montaje, ...)   # p7, al hacer la capa
    caja = camara.ventana_en_t(mov, t, tamano, aspecto)            # p7 y quien mapee capturas

POR QUE EXISTE (18-10-2026)
---------------------------
Hasta hoy cada plano tenia UN movimiento: acercarse o alejarse un 5 %, despacio
y al centro (`segmentar.alternar_zoom`, ajustado el 20-08 para documentales
largos: «empujar el plano sin que se vea empujar»). En un Reel de 30-60 s eso
no se percibe y el video se ve plano. El dueno pidio que los videos, sobre todo
los cortos, se movieran: niveles de movimiento, reencuadres dentro de un plano
largo, un golpe de zoom en la palabra clave y un gancho en el primer segundo.

LO DE SIEMPRE NO SE TOCA. Sin `montaje` (o con movimiento «sobrio») no sale
ningun trayecto, el movimiento.json de cada plano es el de antes y la pagina
del render pinta exactamente lo mismo, pixel a pixel. Todo lo nuevo vive en
`trayecto`, una clave que antes no existia.

COMO SE DESCRIBE UN MOVIMIENTO
------------------------------
Igual que la ventana de siempre --[x, y, ancho, alto] normalizados sobre el
hyperframe, cuadrada (ancho = alto = 1/escala) y recortada despues al aspecto de
salida--, pero por TRAMOS:

    {"tramos": [{"t0": 0.0, "t1": 2.4, "ini": [...], "fin": [...], "curva": "suave"},
                {"t0": 2.4, "t1": 5.1, "ini": [...], "fin": [...], "curva": "suave"}],
     "golpes": [{"t": 3.2, "escala": 1.08, "sube": 0.08, "baja": 0.7}]}

Entre dos tramos hay un SALTO (un corte dentro del plano, que es el reencuadre):
el segundo empieza donde quiere. Un golpe es un empujon de zoom de un instante
sobre lo que este haciendo el tramo, centrado en el mismo sitio.

Los tiempos van en segundos DEL PLANO (0 = su t_in), que es el reloj de la
pagina del render (`pintar(t)`). La MISMA cuenta vive en tres sitios --aqui, la
pagina del render (`p8_render.PAGINA`) y `p7_callouts.ventana_en`--, y por eso
esta escrita con las mismas operaciones en el mismo orden: si se separan, una
captura tomada en el segundo 2,2 deja de caer donde el video ensena el 2,2.
"""
import math
import re

# ---------------------------------------------------------------- el montaje

#: Los niveles de movimiento. «sobrio» es lo de siempre y por eso no tiene
#: parametros: con el no se calcula ningun trayecto.
NIVELES = ("sobrio", "vivo", "dinamico")

#: Lo que hace cada nivel. Los numeros estan pensados para leerse en un movil:
#:
#:   zoom        cuanto cierra el plano en el recorrido (0,12 = del 100 al 89 %).
#:               El de siempre son 0,05 (`segmentar.CIERRE`).
#:   paneo       fraccion del ancho que se desplaza la camara en un paneo.
#:   reencuadre  a partir de cuantos segundos un plano se parte en dos
#:               encuadres de la misma imagen (un corte dentro del plano).
#:   cierre      cuanto MAS cerrado va el segundo encuadre que el primero.
#:   golpe       si lleva el empujon de zoom en la palabra clave.
#:   curva       como acelera: «suave» (lo de siempre) o «salida» (arranca
#:               rapido y se posa, que es lo que se lee como energico).
#:   cortes      si los cambios de plano van en seco (las transiciones quedan
#:               solo en los acentos).
AJUSTES_NIVEL = {
    "vivo": {"zoom": 0.12, "paneo": 0.16, "reencuadre": 4.2, "cierre": 0.16,
             "golpe": False, "curva": "suave", "cortes": False},
    "dinamico": {"zoom": 0.18, "paneo": 0.20, "reencuadre": 2.8, "cierre": 0.22,
                 "golpe": True, "curva": "salida", "cortes": True},
}

#: QUE ALGO CAMBIE CADA POCOS SEGUNDOS (23-12-2026, rama cambio-en-pantalla).
#: Cuando las imagenes siguen el guion, una imagen dura lo que dura su frase: con
#: diez segundos de voz, diez segundos de la misma foto. El reencuadre de arriba
#: parte un plano en DOS como mucho, y en «sobrio» en ninguno. Con
#: `montaje.reencuadres` el plano se parte en los encuadres que hagan falta para
#: que ninguno pase de `tope` segundos: abierto, un detalle, otra zona… Es la
#: misma imagen, asi que no cuesta nada.
#:
#:   tope      lo maximo que dura un encuadre
#:   minimo    lo minimo: menos es un parpadeo
#:   zoom      lo que se mueve cada encuadre por dentro
#:   detalle   cuanto MAS cerrado va el detalle que el plano abierto. Tiene que
#:             notarse bien: dos encuadres casi iguales se leen como un fallo
#:   viaje     segundos que tarda la camara en ir de una zona a otra; 0 es un
#:             corte. En «sobrio» viaja: un corte seco no seria sobrio.
AJUSTES_REENCUADRES = {
    "sobrio": {"tope": 4.0, "minimo": 1.8, "zoom": 0.04, "detalle": 0.20,
               "viaje": 0.8, "curva": "suave"},
    "vivo": {"tope": 4.0, "minimo": 1.6, "zoom": 0.08, "detalle": 0.28,
             "viaje": 0.0, "curva": "suave"},
    "dinamico": {"tope": 2.8, "minimo": 1.3, "zoom": 0.10, "detalle": 0.34,
                 "viaje": 0.0, "curva": "salida"},
}

#: En una imagen con texto dibujado (un mapa, un grafico, un diagrama) acercarse a
#: un detalle cortaria sus rotulos: solo respira un poco, entera siempre.
#: Tampoco lleva golpe de zoom ni la entrada cercana del gancho.
DETALLE_CON_TEXTO = 0.06

#: Los golpes de zoom (dinamico) solo caen en un encuadre mas abierto que esto:
#: encima de un detalle, la imagen se acercaria tanto que perderia nitidez.
ESCALA_MAX_CON_GOLPE = 1.2

#: Los dos estilos de subtitulo. «clasicos» son los de siempre.
SUBTITULOS = ("clasicos", "redes")

#: Lo que se escribe por defecto en un video NUEVO de hasta 2 minutos
#: (decision del dueno, 18-10-2026). Solo al crearlo: un video que ya existe
#: no cambia si nadie lo pide (regla 1 de CLAUDE.md).
MONTAJE_CORTOS = {"movimiento": "vivo", "subtitulos": "redes", "gancho": True,
                  "cifras": True, "barra": True, "reencuadres": True}

#: Lo que se escribe en un video NUEVO largo (23-12-2026): el montaje de siempre
#: --o el de su estilo--, pero sin una imagen quieta mas de cuatro segundos.
MONTAJE_LARGOS = {"reencuadres": True}

#: EL MONTAJE DE UNA CLASE (rama formato-clase, 17-12-2026): lo que se escribe
#: en un video NUEVO largo con «Estructura del guion: clase», si el encargo no
#: pide otro montaje. La idea es la misma que la de los cortos --que el video
#: se mueva-- pero pensada para 5 a 25 minutos, y SIN UNA IMAGEN MAS:
#:
#:   movimiento «vivo»  el reencuadre parte en dos encuadres de la misma imagen
#:                      cada plano de mas de 4,2 s: un corte nuevo cada pocos
#:                      segundos sin pagar ninguna imagen. No «dinamico»: sus
#:                      golpes de zoom y cortes secos cansan en veinte minutos.
#:   cifras             la cifra que dice la voz salta en pantalla: en una clase
#:                      es justo lo que hay que recordar.
#:   barra              la barra de progreso: en un video largo, saber cuanto
#:                      queda es lo que hace que no se abandone a la mitad.
#:   subtitulos         NO se tocan: los de siempre (o los que traiga el
#:                      estilo). Los de «redes» --palabra a palabra, grandes--
#:                      son para un movil en vertical; en una clase de quince
#:                      minutos tapan lo que se explica y cansan la vista (el
#:                      principio de redundancia de Mayer: el mismo texto en
#:                      pantalla y en la voz compite consigo mismo).
#:   gancho             NO: el empujon del primer segundo es de los cortos.
MONTAJE_CLASE = {"movimiento": "vivo", "cifras": True, "barra": True,
                 "reencuadres": True}


def montaje_de_largo(montaje_actual):
    """El montaje de un video nuevo largo, ENCIMA del que traiga su estilo."""
    return dict(normalizar_montaje(montaje_actual), **MONTAJE_LARGOS)


def montaje_de_clase(montaje_actual):
    """El montaje de un video nuevo de clase, ENCIMA del que ya tenga (el del
    estilo, si trae uno). -> dict completo

    Solo SUBE: un estilo que ya mueve en «dinamico» se queda en dinamico, y
    los subtitulos, el gancho y la profundidad son los que ya hubiera."""
    salida = normalizar_montaje(montaje_actual)
    if salida["movimiento"] == "sobrio":
        salida["movimiento"] = MONTAJE_CLASE["movimiento"]
    salida["cifras"] = True
    salida["barra"] = True
    salida["reencuadres"] = True
    return salida


#: Hasta aqui un video es corto (la misma cifra que `p3_guion.DURACION_CORTA_S`).
DURACION_CORTA_S = 120

#: El montaje de siempre, completo. Es lo que vale cualquier clave que falte.
MONTAJE_DE_SIEMPRE = {"movimiento": "sobrio", "subtitulos": "clasicos",
                      "gancho": False, "cifras": False, "barra": False,
                      "profundidad": False, "reencuadres": False}

#: LA PROFUNDIDAD 2.5D (18-10-2026, rama profundidad-25d): con ella cada plano
#: lleva el mapa de profundidad de su imagen (`pasos/profundidad.py`) y la
#: pagina del render mueve lo cercano mas que el fondo. Apagada por defecto,
#: tambien en los cortos: en una ilustracion los bordes de lo que va delante
#: pueden «derretirse» un poco, y eso lo decide quien la enciende. Las cifras se
#: probaron en una foto y en una ilustracion plana (muestras del 18-10):
#:
#:   lateral   fraccion del ancho que se desplaza lo MAS cercano respecto al
#:             fondo a lo largo del plano (de -lateral/2 a +lateral/2)
#:   empuje    cuanto MAS se acerca lo cercano que el fondo al final del plano
#:
#: Son mas bajas que las de la muestra (4,5 % y 10 %) para que el borde de lo
#: cercano se note menos; en dinamico, algo mas.
AJUSTES_PROFUNDIDAD = {"sobrio": {"lateral": 0.025, "empuje": 0.06},
                       "vivo": {"lateral": 0.03, "empuje": 0.07},
                       "dinamico": {"lateral": 0.04, "empuje": 0.09}}


def normalizar_montaje(crudo, estricto=False):
    """El montaje pedido, validado y completo. -> dict

    Lo que falta vale lo de siempre. Con `estricto` un valor que no existe es un
    ValueError (para la API); sin el, se ignora (para leer lo guardado).
    """
    salida = dict(MONTAJE_DE_SIEMPRE)
    if not isinstance(crudo, dict):
        if crudo not in (None, "") and estricto:
            raise ValueError("el montaje tiene que ser un objeto")
        return salida
    nivel = str(crudo.get("movimiento") or "").strip().lower()
    nivel = {"dinámico": "dinamico"}.get(nivel, nivel)
    if nivel in NIVELES:
        salida["movimiento"] = nivel
    elif nivel and estricto:
        raise ValueError("movimiento: " + ", ".join(NIVELES))
    sub = str(crudo.get("subtitulos") or "").strip().lower()
    sub = {"clásicos": "clasicos"}.get(sub, sub)
    if sub in SUBTITULOS:
        salida["subtitulos"] = sub
    elif sub and estricto:
        raise ValueError("subtitulos: " + ", ".join(SUBTITULOS))
    for clave in ("gancho", "cifras", "barra", "profundidad", "reencuadres"):
        if clave in crudo:
            valor = crudo[clave]
            if not isinstance(valor, bool) and estricto:
                raise ValueError(f"{clave}: true o false")
            salida[clave] = bool(valor)
    return salida


def es_de_siempre(montaje):
    """Si este montaje es exactamente el de siempre (no hay nada que guardar)."""
    return normalizar_montaje(montaje) == MONTAJE_DE_SIEMPRE


def para_guardar(montaje):
    """Lo que se escribe en los params: SOLO lo que difiere de lo de siempre.

    Un montaje entero de siempre devuelve None, y quien guarda QUITA la clave:
    escribir «sobrio» en un video que nunca eligio moveria la firma de callouts
    sin cambiar un pixel (regla 1 de CLAUDE.md).
    """
    completo = normalizar_montaje(montaje)
    distinto = {k: v for k, v in completo.items() if MONTAJE_DE_SIEMPRE[k] != v}
    return distinto or None


def profundidad_de(montaje, indice=0):
    """Lo que la pagina del render necesita para la 2.5D de un plano, o None.

    El sentido del desplazamiento alterna de un plano al siguiente: siempre
    hacia el mismo lado se lee como un tic, no como camara.
    """
    completo = normalizar_montaje(montaje)
    if not completo["profundidad"]:
        return None
    ajustes = AJUSTES_PROFUNDIDAD[completo["movimiento"]]
    sentido = 1 if int(indice) % 2 == 0 else -1
    return {"lateral": round(ajustes["lateral"] * sentido, 4),
            "empuje": ajustes["empuje"]}


#: LA 2.5D DEFORMA LAS CARAS (21-12-2026, rama direccion-al-dia). El mapa de
#: profundidad separa la cara del fondo y la desplaza, y una cara se nota
#: torcida enseguida: el dueno lo vio en la clase de la sala («tres amigos
#: charlando»). Un plano con personas no lleva 2.5D aunque el video la tenga;
#: solo si se pidio en ESE plano (su diapositiva). Se mira el reparto del plano
#: y las palabras de su prompt; las negaciones («no people», «nobody») se
#: quitan antes, porque los prompts las llevan a menudo.
_NEGACION_DE_PERSONAS = re.compile(
    r"\b(?:no|without|nor|zero)\s+(?:\w+\s+){0,2}?"
    r"(?:people|persons?|humans?|figures?|faces?|hands?|one|guests?|visitors?)\b"
    r"|\bnobody\b|\bno-one\b|\bsin\s+(?:gente|personas?)\b"
    r"|\b(?:people|person)[- ]free\b", re.I)
_PALABRAS_DE_PERSONA = re.compile(
    r"\b(?:people|persons?|humans?|man|men|woman|women|girl|boys?|girls|child|"
    r"children|kids?|friends?|couple|family|human faces?|portrait of a|"
    r"teachers?|students?|crowd|customers?|workers?|audience|"
    r"mothers?|fathers?|parents?|bab(?:y|ies)|toddlers?|baristas?|chefs?|hands?|"
    r"personas?|gente|hombres?|mujer(?:es)?|ni[nñ][oa]s?|amig[oa]s?|familia|"
    r"madres?|padres?|beb[eé]s?|manos?|"
    # las que faltaban (23-12-2026): con ellas la 2.5D seguia torciendo caras.
    # «cara», «face» y «designer» solo acompanadas: sueltas son «la mas cara»,
    # «clock faces» o «a designer chair»
    r"parejas?(?!\s+de\b)|client[ea]s?|arquitect[oa]s?|cociner[oa]s?|abuel[oa]s?|"
    r"vecin[oa]s?|se[nñ]or(?:as?|es)?|j[oó]ven(?:es)?|estudiantes?|profesor(?:as?|es)?|"
    r"dise[nñ]ador(?:as?|es)?|rostros?|caras?\s+(?:sonrientes?|felices|preocupadas?|de\s+sorpresa)|"
    r"architects?(?!['’])|interior\s+designers?|"
    r"designers?\s+(?:holding|standing|pointing|sitting|working|looking|smiling)|"
    r"lady|ladies|gentlem[ae]n|grand(?:mothers?|fathers?|parents?)|"
    r"teenagers?|neighbou?rs?|elderly|"
    r"(?:her|his|their|smiling|happy|worried|tired|surprised)\s+faces?)\b", re.I)
#: «family room», «kids' room»: el nombre de un sitio, no gente.
_SITIO_CON_NOMBRE = re.compile(
    r"\b(?:family|kids?|children|baby|boys?|girls?|parents?|chefs?)(?:['’]s?)?\s+"
    r"(?:room|bedroom|bathroom|playroom|kitchen|area|corner|crib)s?\b"
    r"|\bhands?-free\b"
    # para quien es el sitio, no quien sale en el
    r"|\bpara\s+(?:toda\s+)?(?:la|tu|su|una)\s+familia\b"
    r"|\bfor\s+(?:the|your|a)\s+(?:whole\s+|entire\s+)?family\b"
    r"|\b(?:clock|minute|hour)\s+hands?\b|\bsecond[- ]hand\b|\b(?:left|right)[- ]hand\s+(?:side|corner|wall)\b", re.I)
#: La frase narrada viaja DENTRO del prompt (`p6_assets._con_narracion`) y en
#: espanol dice «personas», «familia»... sin que salga nadie: se quita antes.
_FRASE_NARRADA = re.compile(r'This shot accompanies the narration line:\s*".*?"\.?', re.S)
# Fuera a proposito «guests», «someone» o «reader»: en estos prompts casi siempre
# nombran a alguien que NO sale («ready for guests, nobody there», «as if
# someone just left»), y la 2.5D se quitaria de un plano vacio.


def tiene_personas(escena):
    """Si en este plano sale gente: reparto declarado o personas en su prompt."""
    escena = escena or {}
    if escena.get("sin_personas"):
        # el video entero va sin gente, y la prohibicion de su prompt («no
        # silhouette of a person») se leia como una persona (cierre-studio)
        return False
    if escena.get("personajes"):
        return True
    texto = " ".join(str(escena.get(k) or "") for k in ("prompt", "direccion", "redactado"))
    texto = _FRASE_NARRADA.sub(" ", texto)
    texto = _NEGACION_DE_PERSONAS.sub(" ", texto)
    texto = _SITIO_CON_NOMBRE.sub(" ", texto)
    return bool(_PALABRAS_DE_PERSONA.search(texto))


def profundidad_con_personas(montaje_video, propio, escena):
    """El montaje del plano, sin 2.5D si salen personas y el plano no la pidio."""
    del_plano = montaje_del_plano(montaje_video, propio)
    if (del_plano.get("profundidad") and "profundidad" not in (propio or {})
            and tiene_personas(escena)):
        del_plano = dict(del_plano, profundidad=False)
    return del_plano


def ajustes_de(montaje):
    """Los parametros del nivel de movimiento, o None si es «sobrio»."""
    return AJUSTES_NIVEL.get(normalizar_montaje(montaje)["movimiento"])


# ------------------------------------------------------- el montaje de un plano
#
# EL MOVIMIENTO Y LA 2.5D DE CADA PLANO (19-10-2026, rama montaje-por-plano).
# El video elige su montaje; un plano puede llevar el suyo, elegido en su
# diapositiva de Imagenes. Vive en la UNIDAD de callouts
# (`unidades["escena:S013"]["montaje"]`), fuera de la firma global: cambiar el de
# un plano deja obsoleto ESE plano y ninguno mas, y no toca ni una imagen.
#
# Solo las claves que alguien eligio: un plano sin bloque --o con uno vacio--
# sigue al video y sale IDENTICO (regla 1 de CLAUDE.md). El gancho, las cifras,
# la barra y los subtitulos son del video entero y aqui no se tocan; las
# transiciones (los cortes secos de «dinamico») tambien siguen al video.

#: Lo que se puede elegir para un plano. «quieto» solo existe aqui: un video
#: entero quieto se lee como una presentacion, pero una imagen quieta entre
#: otras que se mueven es un respiro (un primer plano, un texto dibujado).
NIVELES_PLANO = ("quieto",) + NIVELES

#: Cuanto cierra el encuadre de un plano quieto respecto a la imagen entera. El
#: movimiento de siempre va del 100 % al 95 %: quieto se queda en medio, para
#: que el plano no salte de tamano respecto a sus vecinos.
ZOOM_QUIETO = 1.025


def montaje_propio(crudo, estricto=False):
    """Lo que ESE plano eligio, validado: solo las claves elegidas. -> dict

    `crudo` es el `montaje` de la unidad de callouts. Con `estricto`, un valor
    que no existe es ValueError (la API); sin el, se ignora (lo guardado). Un
    dict vacio quiere decir «como el video».
    """
    if not isinstance(crudo, dict):
        if crudo not in (None, "") and estricto:
            raise ValueError("el montaje del plano tiene que ser un objeto")
        return {}
    salida = {}
    if crudo.get("movimiento") not in (None, ""):
        nivel = str(crudo["movimiento"]).strip().lower()
        nivel = {"dinámico": "dinamico", "quieta": "quieto"}.get(nivel, nivel)
        if nivel in NIVELES_PLANO:
            salida["movimiento"] = nivel
        elif estricto:
            raise ValueError("movimiento: " + ", ".join(NIVELES_PLANO))
    if crudo.get("profundidad") is not None:
        valor = crudo["profundidad"]
        if isinstance(valor, bool):
            salida["profundidad"] = valor
        elif estricto:
            raise ValueError("profundidad: true, false o null")
    return salida


def montaje_del_plano(montaje_video, propio):
    """El montaje con el que se mueve ESE plano: el del video con lo suyo encima.

    Sin nada propio devuelve el del video tal cual (el mismo dict normalizado),
    asi que un plano que nadie toco sale exactamente como antes.
    """
    completo = normalizar_montaje(montaje_video)
    if not propio:
        return completo
    salida = dict(completo, **{k: v for k, v in propio.items()
                               if k in ("movimiento", "profundidad")})
    # QUIETA ES QUIETA (revision 19-10): la 2.5D tambien desplaza la imagen, asi
    # que en un video con 2.5D una imagen «quieta» seguiria moviendose. Solo la
    # lleva si se pidio en ESE plano.
    if propio.get("movimiento") == "quieto" and "profundidad" not in propio:
        salida["profundidad"] = False
    return salida


def mueve_distinto(montaje):
    """Si este montaje (de plano) pide calcular un trayecto propio."""
    return (str((montaje or {}).get("movimiento")) == "quieto"
            or not es_de_siempre(montaje))


def _trayecto_quieto(duracion, base):
    """Un plano QUIETO: el mismo encuadre de principio a fin, sin golpes.

    Se queda donde el movimiento de siempre encuadraria la mitad de su
    recorrido (su centro, su ancla), para que el sujeto siga en cuadro.
    """
    centro = (0.5, 0.5)
    propio = (base or {}).get("centro")
    if propio and len(propio) == 2 and all(es_finito(v) for v in propio):
        centro = (float(propio[0]), float(propio[1]))
    caja = _caja(centro, ZOOM_QUIETO)
    return {"tramos": [{"t0": 0.0, "t1": round(duracion, 3), "ini": caja,
                        "fin": list(caja), "curva": "suave"}],
            "golpes": []}


# --------------------------------------------------------------- la ventana

def _caja(centro, escala):
    """[x, y, ancho, alto] normalizados para ese centro y esa escala.

    La misma cuenta que `motores/render_video/movimiento.ventana`: cuadrada en
    normalizado y metida dentro del lienzo. Sin clamp de aspecto: eso lo hace
    quien la pinta, con el aspecto de salida delante.
    """
    escala = max(1.0, float(escala))
    lado = 1.0 / escala
    x = min(max(float(centro[0]) - lado / 2, 0.0), 1.0 - lado)
    y = min(max(float(centro[1]) - lado / 2, 0.0), 1.0 - lado)
    return [round(x, 5), round(y, 5), round(lado, 5), round(lado, 5)]


def curva(nombre, u):
    """La aceleracion de un tramo. -> 0..1

    «suave» es la de siempre (`p8_render.suavizar`). «salida» arranca rapido y
    se posa (cubica de salida). «lineal» para lo que tiene que ir constante.
    """
    u = min(max(float(u), 0.0), 1.0)
    if nombre == "salida":
        return 1 - (1 - u) ** 3
    if nombre == "lineal":
        return u
    return u * u * (3 - 2 * u)


def _golpe_en(golpe, t):
    """Cuanto empuja un golpe en el instante t. -> factor >= 1"""
    try:
        inicio = float(golpe["t"])
        escala = float(golpe.get("escala") or 1.0)
        sube = max(0.01, float(golpe.get("sube") or 0.08))
        baja = max(0.01, float(golpe.get("baja") or 0.6))
    except (KeyError, TypeError, ValueError):
        return 1.0
    if t < inicio or escala <= 1.0:
        return 1.0
    if t < inicio + sube:
        e = curva("salida", (t - inicio) / sube)
    elif t < inicio + sube + baja:
        e = 1 - curva("suave", (t - inicio - sube) / baja)
    else:
        return 1.0
    return 1 + (escala - 1) * e


def ventana_cruda_en(trayecto, t):
    """La ventana cuadrada [x, y, w, h] del trayecto en el instante t (s del plano).

    Busca el tramo, interpola con su curva y aplica los golpes encogiendo la
    ventana sobre su propio centro. La pagina del render hace exactamente esto.
    """
    tramos = (trayecto or {}).get("tramos") or []
    if not tramos:
        return None
    tramo = tramos[-1]
    for candidato in tramos:
        if float(candidato["t0"]) <= t < float(candidato["t1"]):
            tramo = candidato
            break
    if t < float(tramos[0]["t0"]):
        tramo = tramos[0]
    largo = max(1e-6, float(tramo["t1"]) - float(tramo["t0"]))
    e = curva(tramo.get("curva") or "suave", (t - float(tramo["t0"])) / largo)
    a, b = tramo["ini"], tramo["fin"]
    x = a[0] + (b[0] - a[0]) * e
    y = a[1] + (b[1] - a[1]) * e
    w = a[2] + (b[2] - a[2]) * e
    h = a[3] + (b[3] - a[3]) * e
    factor = 1.0
    for golpe in (trayecto or {}).get("golpes") or []:
        factor *= _golpe_en(golpe, t)
    if factor > 1.0:
        cx, cy = x + w / 2, y + h / 2
        w, h = w / factor, h / factor
        x, y = cx - w / 2, cy - h / 2
    return [x, y, w, h]


def recorte(caja, tamano, aspecto):
    """La ventana cuadrada recortada al aspecto de salida, en px. -> (x0, y0, x1, y1)

    La regla de siempre (`p7_callouts.ventana_en`, `p8_render.ventana`): manda
    el lado que limita y la ventana nunca se sale del lienzo.
    """
    ancho, alto = tamano
    x, y, w, h = caja
    if aspecto >= float(ancho) / float(alto):
        px_ancho = w * ancho
        px_alto = px_ancho / aspecto
        if px_alto > alto:
            px_alto, px_ancho = alto, alto * aspecto
    else:
        px_alto = h * alto
        px_ancho = px_alto * aspecto
        if px_ancho > ancho:
            px_ancho, px_alto = ancho, ancho / aspecto
    cx, cy = (x + w / 2) * ancho, (y + h / 2) * alto
    x0 = min(max(cx - px_ancho / 2, 0), ancho - px_ancho)
    y0 = min(max(cy - px_alto / 2, 0), alto - px_alto)
    return (x0, y0, x0 + px_ancho, y0 + px_alto)


# ------------------------------------------------------------ el trayecto

#: Las palabras que nunca son «la palabra clave» de un golpe.
_VACIAS = set("""
a al algo algun alguna algunas alguno algunos ante antes aqui asi aun bajo bien
cada casi como con contra cual cuando de del desde donde dos durante el ella
ellas ellos en entre era eres es esa esas ese eso esos esta estas este esto
estos fue fueron ha hace hacia han hasta hay la las le les lo los mas me mi
mientras mucho muy nada ni no nos nosotros o os otra otras otro otros para pero
poco por porque pues que quien se sea ser si sin sino sobre solo son su sus
tambien tan tanto te tiene tienen todo todos tu tus un una unas uno unos usted
ya yo the and that this with from have will your about which there their what
when would could should because these those
""".split())


def _llana(palabra):
    texto = str(palabra or "").lower()
    texto = (texto.replace("á", "a").replace("é", "e").replace("í", "i")
             .replace("ó", "o").replace("ú", "u").replace("ü", "u").replace("ñ", "n"))
    return re.sub(r"[^a-z0-9]", "", texto)


def _palabras_con_tiempo(escena):
    """[(palabra, inicio, fin)] en segundos DEL PLANO, o [] si no cuadran."""
    palabras = str(escena.get("narracion") or "").split()
    marcas = escena.get("marcas") or []
    if not palabras or len(palabras) != len(marcas):
        return []
    t_in = float(escena.get("t_in") or 0.0)
    salida = []
    for palabra, marca in zip(palabras, marcas):
        try:
            salida.append((palabra, float(marca[0]) - t_in, float(marca[1]) - t_in))
        except (TypeError, ValueError, IndexError):
            return []
    return salida


def _corte_interior(palabras, duracion, minimo=1.3):
    """Donde partir un plano en dos encuadres: en una pausa, cerca del medio. -> t | None

    Candidatos: el hueco entre dos palabras, puntuando mas una frase que acaba
    («.», «?») que una coma y una coma que nada. Los dos lados tienen que durar
    al menos `minimo` segundos: un encuadre de medio segundo es un parpadeo.
    """
    mejor, nota = None, None
    for (palabra, _ini, fin), (_sig, ini_sig, _fin_sig) in zip(palabras, palabras[1:]):
        corte = (fin + ini_sig) / 2.0
        if corte < minimo or duracion - corte < minimo:
            continue
        hueco = max(0.0, ini_sig - fin)
        if re.search(r"[.!?…]$", palabra):
            peso = 0.0
        elif re.search(r"[,;:]$", palabra):
            peso = 0.25
        elif hueco >= 0.12:
            peso = 0.45
        else:
            peso = 0.9
        distancia = abs(corte - duracion / 2.0) / max(0.1, duracion)
        valor = peso + distancia
        if nota is None or valor < nota:
            mejor, nota = round(corte, 3), valor
    return mejor


def _palabra_clave(palabras, cifras=()):
    """El instante de la palabra que se lleva el golpe. -> t | None

    Una cifra si la hay (es lo que el espectador tiene que retener); si no, la
    palabra con mas contenido: la mas larga que no sea vacia.
    """
    for indice in cifras:
        if 0 <= indice < len(palabras):
            return palabras[indice][1]
    elegida = None
    for palabra, inicio, _fin in palabras:
        llana = _llana(palabra)
        if len(llana) < 7 or llana in _VACIAS:
            continue
        if elegida is None or len(llana) > len(_llana(elegida[0])):
            elegida = (palabra, inicio)
    return elegida[1] if elegida else None


def _cortes_interiores(palabras, duracion, tope, minimo):
    """Donde partir un plano para que ningun encuadre pase de `tope`. -> [t, ...]

    Se corta entre dos palabras, y mejor donde la frase respira (punto, coma,
    pausa), con el mismo criterio que `_corte_interior`. Donde no hay palabras
    --un silencio largo, o una voz sin marcas-- se corta por reloj. De todos los
    repartos posibles sale el que mas pausas aprovecha con trozos parecidos.
    """
    if duracion <= tope or duracion < 2 * minimo:
        return []
    candidatos = {}
    for (palabra, _ini, fin), (_sig, ini_sig, _fin_sig) in zip(palabras, palabras[1:]):
        hueco = max(0.0, ini_sig - fin)
        if re.search(r"[.!?…]$", palabra):
            peso = 0.0
        elif re.search(r"[,;:]$", palabra):
            peso = 0.25
        elif hueco >= 0.12:
            peso = 0.45
        else:
            peso = 0.9
        candidatos[round((fin + ini_sig) / 2.0, 3)] = peso
    # el reloj, solo donde haga falta: cuesta mas que cortar entre dos palabras
    for k in range(1, int(duracion / 0.5) + 1):
        candidatos.setdefault(round(k * 0.5, 3), 2.0)
    puntos = [0.0] + sorted(t for t in candidatos
                            if minimo <= t <= duracion - minimo) + [duracion]
    ideal = duracion / math.ceil(duracion / tope - 1e-9)
    mejor = {0: (0.0, None)}
    for j in range(1, len(puntos)):
        peso = candidatos.get(puntos[j], 0.0) if j < len(puntos) - 1 else 0.0
        for i in range(j):
            largo = puntos[j] - puntos[i]
            if i not in mejor or largo > tope + 1e-6 or largo < minimo - 1e-6:
                continue
            nota = mejor[i][0] + peso + ((largo - ideal) / ideal) ** 2 + 0.3
            if j not in mejor or nota < mejor[j][0]:
                mejor[j] = (nota, i)
    ultimo = len(puntos) - 1
    if ultimo not in mejor:
        return []
    cortes = []
    while mejor[ultimo][1] is not None:
        ultimo = mejor[ultimo][1]
        if ultimo:
            cortes.append(puntos[ultimo])
    return cortes[::-1]


_TEXTO_EN_LA_IMAGEN = re.compile(
    r"\b(?:mapas?|infograf[ií]as?|diagramas?|gr[aá]fic[oa]s?|esquemas?|r[oó]tulos?|"
    r"letreros?|cartel(?:es|itos?)?|p[oó]sters?|pizarras?|croquis|calendarios?|recibos?|facturas?|"
    r"men[uú]s?|hojas?\s+de\s+c[aá]lculo|chats?\s+de|cintas?\s+m[eé]tricas?|se[nñ]al(?:es)?|etiquetas?|cotas?|medidas|textos?|"
    r"palabras?|escrit[oa]s?|frases?|que\s+(?:dice|pone)|"
    r"tablas?\s+(?:de\s+(?:datos|precios|medidas|horarios)|comparativas?|con)|"
    r"planos?\s+(?:de\s+(?:planta|la\s+casa|obra)|arquitect[oó]nicos?|acotados?)|"
    r"capturas?(?:\s+de\s+pantalla)?|post\s+de|"
    r"maps?|infographics?|diagrams?|charts?|labels?|labell?ed|captions?|text|"
    r"signs?|billboards?|price\s+tags?|graphs?|written|words?|reads|screenshots?|whiteboards?|blackboards?|floor\s?plans?|"
    r"blueprints?)\b|[«“\"][^»”\"]*\w[^»”\"]*[»”\"]", re.I)
_ROTULOS = (r"(?:textos?|r[oó]tulos?|letreros?|cartel(?:es|itos?)?|etiquetas?|palabras?|text|labels?|"
            r"captions?|words?|signs?)")
_SIN_TEXTO = re.compile(
    r"\b(?:sin|ning[uú]n|no|without)\s+(?:(?!(?:con|with|y|and)\b)\w+\s+){0,2}?" + _ROTULOS
    + r"(?:\s*(?:,|\b(?:ni|nor|or|y|and|o)\b)\s*(?:no\s+|sin\s+)?" + _ROTULOS + r")*\b", re.I)


def tiene_texto_dibujado(escena):
    """Si la imagen lleva rotulos dentro que un detalle cortaria: un mapa o un
    grafico, la carta «diagrama», o lo que se pidio dibujar (la linea del guion o
    la direccion del plano) nombra un texto. Ante la duda se ve entera: perder un
    acercamiento no se nota, un texto cortado si.

    El `prompt` NO se mira: todos llevan clausulas sobre el texto, y la frase
    narrada, sin que haya ninguno en la imagen."""
    escena = escena or {}
    if escena.get("componente") or escena.get("carta") == "diagrama":
        return True
    pedido = " ".join(str(x or "") for x in ((escena.get("linea_gv") or {}).get("visual"),
                                             escena.get("direccion")))
    return bool(_TEXTO_EN_LA_IMAGEN.search(_SIN_TEXTO.sub(" ", pedido)))


def _tramos_enteros(cortes, duracion, giro):
    """La camara de una imagen con texto: se acerca y se aleja muy poco, sin parar
    y sin ningun corte, siempre con la imagen entera a la vista."""
    lejos, cerca = _caja((0.5, 0.5), 1.0), _caja((0.5, 0.5), 1.0 + DETALLE_CON_TEXTO)
    bordes = [0.0] + list(cortes) + [duracion]
    return [{"t0": round(t0, 3), "t1": round(t1, 3), "curva": "suave",
             "ini": list(lejos if (giro + k) % 2 == 0 else cerca),
             "fin": list(cerca if (giro + k) % 2 == 0 else lejos)}
            for k, (t0, t1) in enumerate(zip(bordes, bordes[1:]))]


def _tramos_reencuadrados(escena, indice, semilla, nivel, duracion, cortes, base):
    """Los encuadres de un plano largo: abierto, detalle, abierto, otro detalle…

    Alternar la escala es lo que hace que cada cambio se lea como un plano nuevo.
    Con un centro propio (un ancla: el sujeto) los detalles se quedan alrededor de
    el; sin el, pasean por `_CENTROS`.
    """
    ajustes = AJUSTES_REENCUADRES[nivel]
    zoom, detalle = float(ajustes["zoom"]), float(ajustes["detalle"])
    viaje = float(ajustes["viaje"])
    giro = int(indice) + int(semilla or 0)
    propio = (base or {}).get("centro")
    anclado = (propio and (base or {}).get("origen_centro") not in (None, "por_defecto")
               and len(propio) == 2 and all(es_finito(v) for v in propio))

    def centro_de(k):
        if anclado:
            dx, dy = ((0.0, 0.0), (0.05, -0.03), (0.0, 0.0), (-0.05, 0.03))[k % 4]
            return (float(propio[0]) + dx, float(propio[1]) + dy)
        return _CENTROS[(giro * 5 + k * 3 + k // 2) % len(_CENTROS)]

    bordes = [0.0] + list(cortes) + [duracion]
    tramos = []
    for k, (t0, t1) in enumerate(zip(bordes, bordes[1:])):
        cerca = k % 2 == 1
        escala = 1.0 + (detalle if cerca else 0.0)
        c = centro_de(k)
        entra = (giro + k // 2) % 2 == 0      # unos detalles se acercan y otros se abren
        ini = _caja(c, escala if entra else escala + zoom)
        fin = _caja(c, escala + zoom if entra else escala)
        if viaje and tramos:
            llega = round(min(t0 + viaje, t1 - 0.2), 3)
            tramos.append({"t0": round(t0, 3), "t1": llega, "ini": list(tramos[-1]["fin"]),
                           "fin": ini, "curva": "suave"})
            t0 = llega
        tramos.append({"t0": round(t0, 3), "t1": round(t1, 3), "ini": ini, "fin": fin,
                       "curva": ajustes["curva"]})
    return tramos


#: Centros por los que pasea la camara: el centro y los tercios, sin irse a
#: los bordes (el sujeto casi siempre esta en el medio de la imagen).
_CENTROS = ((0.5, 0.46), (0.40, 0.42), (0.60, 0.44), (0.5, 0.56),
            (0.42, 0.52), (0.58, 0.50))

#: Los cuatro movimientos que se alternan plano a plano. Alternar no es un
#: capricho: dos acercamientos seguidos se leen como uno solo y el corte entre
#: ellos desaparece (lo mismo que `segmentar.alternar_zoom`).
_PATRONES = ("acercar", "paneo", "alejar", "paneo_inverso")


def _con_entrada(tramos):
    """EL GANCHO: el primer plano entra desde muy cerca y se abre de golpe hasta
    su movimiento (medio segundo, arrancando rapido). Es lo que en un movil
    hace que el primer segundo no parezca una foto. -> tramos
    """
    entrada = min(0.55, float(tramos[0]["t1"]) * 0.5)
    if entrada < 0.2:
        return tramos
    primero = tramos[0]
    llegada = list(primero["ini"])
    cx = llegada[0] + llegada[2] / 2
    cy = llegada[1] + llegada[3] / 2
    cerca = _caja((cx, cy), 1.0 / max(1e-6, llegada[2]) + 0.3)
    return ([{"t0": 0.0, "t1": round(entrada, 3), "ini": cerca, "fin": llegada,
              "curva": "salida"},
             dict(primero, t0=round(entrada, 3))] + list(tramos[1:]))


def _escala_en(tramos, t):
    """La mayor escala del tramo que suena en ese instante."""
    for tramo in tramos:
        if tramo["t0"] <= t < tramo["t1"]:
            return 1.0 / max(1e-6, min(tramo["ini"][2], tramo["fin"][2]))
    return 1.0


def trayecto_de(escena, indice, montaje, semilla=0, cifras=None, gancho=False,
                base=None, entera=False):
    """El trayecto de camara de un plano, o None si va el movimiento de siempre.

    `indice` es su posicion en el video (decide el patron, alternando).
    `cifras` son los indices de palabra donde empieza una cifra dicha (las
    pone p7, que ya las calcula para pintarlas). `gancho` marca el primer plano
    de un video con gancho: entra con un zoom rapido desde muy cerca.
    `base` es el movimiento de siempre del plano (`movimiento.calcular`): sus
    ventanas y su centro, que puede venir de un ancla o del plan. Con el
    gancho en sobrio se usan TAL CUAL, y en vivo y dinamico un centro que no
    sea el de por defecto manda sobre el de la alternancia: el plano sigue
    encuadrando a su sujeto.

    `entera` (solo con `reencuadres`): este plano no se puede ir a otra zona
    aunque dure mucho, porque lleva algo senalado a mano
    (`elementos_video.senala`). Es lo mismo que una imagen con texto dibujado.

    Devuelve None con el montaje de siempre, y tambien en los planos donde el
    movimiento no se puede tocar sin romper algo (cartelas y cabeceras, cuyo
    texto viaja dentro del zoom): ahi va lo de siempre.
    """
    ajustes = ajustes_de(montaje)
    try:
        duracion = float(escena["t_out"]) - float(escena["t_in"])
    except (KeyError, TypeError, ValueError):
        return None
    if duracion <= 0.05:
        return None
    if str((montaje or {}).get("movimiento")) == "quieto":
        # un plano QUIETO (elegido en su diapositiva): ni recorrido ni gancho
        return _trayecto_quieto(duracion, base)
    # QUE ALGO CAMBIE CADA POCOS SEGUNDOS: un plano mas largo que el tope se parte
    # en varios encuadres. Uno que ya cabe sigue exactamente como sin ello.
    muchos = []
    if (montaje or {}).get("reencuadres"):
        nivel = normalizar_montaje(montaje)["movimiento"]
        regla = AJUSTES_REENCUADRES[nivel]
        cortes = _cortes_interiores(_palabras_con_tiempo(escena), duracion,
                                    float(regla["tope"]), float(regla["minimo"]))
        if entera or tiene_texto_dibujado(escena):
            # entera siempre, dure lo que dure: ni detalles, ni golpe, ni gancho
            return {"tramos": _tramos_enteros(cortes, duracion, int(indice) + int(semilla or 0)),
                    "golpes": []}
        if cortes:
            muchos = _tramos_reencuadrados(escena, indice, semilla, nivel, duracion,
                                           cortes, base)
    if not ajustes and muchos:
        if gancho and int(indice) == 0:
            muchos = _con_entrada(muchos)
        return {"tramos": muchos, "golpes": []}
    if not ajustes:
        # MOVIMIENTO DE SIEMPRE, PERO CON GANCHO: el primer plano lleva su zoom
        # de siempre (el del plan) y delante la entrada rapida. Los demas
        # planos no llevan trayecto y salen exactamente como antes.
        if not (gancho and int(indice) == 0):
            return None
        if base and base.get("ventana_ini") and base.get("ventana_fin"):
            ini, fin = list(base["ventana_ini"]), list(base["ventana_fin"])
        else:
            zoom = escena.get("zoom") or {}
            try:
                de, a = float(zoom.get("de", 1.0)), float(zoom.get("a", 1.0))
            except (TypeError, ValueError):
                de, a = 1.0, 1.0
            ini, fin = _caja((0.5, 0.5), de), _caja((0.5, 0.5), a)
        tramos = [{"t0": 0.0, "t1": round(duracion, 3), "ini": ini,
                   "fin": fin, "curva": "suave"}]
        return {"tramos": _con_entrada(tramos), "golpes": []}
    paso = (int(indice) + int(semilla or 0)) % len(_PATRONES)
    patron = _PATRONES[paso]
    centro = _CENTROS[(int(indice) * 5 + int(semilla or 0)) % len(_CENTROS)]
    propio = (base or {}).get("centro")
    if (propio and (base or {}).get("origen_centro") not in (None, "por_defecto")
            and len(propio) == 2 and all(es_finito(v) for v in propio)):
        centro = (float(propio[0]), float(propio[1]))
    zoom = float(ajustes["zoom"])
    curva_nombre = ajustes["curva"]

    def movimiento(c, t0, t1, extra=0.0, quieto=False):
        """El tramo de un patron entre t0 y t1, con un cierre extra encima."""
        base = 1.0 + extra
        if quieto:
            ini = fin = _caja(c, base + zoom * 0.4)
        elif patron == "acercar":
            ini, fin = _caja(c, base), _caja(c, base + zoom)
        elif patron == "alejar":
            ini, fin = _caja(c, base + zoom), _caja(c, base)
        else:
            mitad = float(ajustes["paneo"]) / 2.0
            signo = 1 if patron == "paneo" else -1
            escala = base + zoom * 0.5
            ini = _caja((c[0] - signo * mitad, c[1]), escala)
            fin = _caja((c[0] + signo * mitad, c[1]), escala)
        return {"t0": round(t0, 3), "t1": round(t1, 3), "ini": ini, "fin": fin,
                "curva": curva_nombre}

    palabras = _palabras_con_tiempo(escena)
    tramos = []
    corte = None
    if muchos:
        tramos = muchos
    elif duracion >= float(ajustes["reencuadre"]) and palabras:
        corte = _corte_interior(palabras, duracion)
    if corte:
        tramos.append(movimiento(centro, 0.0, corte))
        # EL SEGUNDO ENCUADRE: mas cerrado y en OTRO sitio de la imagen. Si
        # fuera el mismo centro con un poco mas de zoom, el corte se leeria
        # como un salto de montaje mal hecho y no como un cambio de plano.
        otro = _CENTROS[(int(indice) * 5 + int(semilla or 0) + 3) % len(_CENTROS)]
        tramos.append(movimiento(otro, corte, duracion, extra=float(ajustes["cierre"])))
    elif not muchos:
        tramos.append(movimiento(centro, 0.0, duracion))

    if gancho and int(indice) == 0:
        tramos = _con_entrada(tramos)

    golpes = []
    if ajustes["golpe"] and palabras:
        fronteras = [float(t["t0"]) for t in tramos[1:]]

        def cabe(t):
            return (t is not None and 0.35 <= t <= duracion - 0.5
                    and all(abs(t - f) >= 0.35 for f in fronteras)
                    and not (muchos and _escala_en(tramos, t) > ESCALA_MAX_CON_GOLPE))

        cuando = _palabra_clave(palabras, cifras or ())
        if muchos and not cabe(cuando):
            # con varios encuadres la palabra clave puede caer en un detalle: el
            # golpe va en la mejor de las que caen en uno abierto
            cuando = _palabra_clave([x for x in palabras if cabe(x[1])])
        if cabe(cuando):
            golpes.append({"t": round(max(0.0, cuando - 0.03), 3), "escala": 1.08,
                           "sube": 0.08, "baja": 0.7})
    return {"tramos": tramos, "golpes": golpes}


def ventana_en_t(mov, t, tamano, aspecto):
    """El recorte en px del plano en el instante t (s del plano), con o sin trayecto.

    Sin trayecto es la cuenta de siempre (ventana_ini -> ventana_fin con la
    curva suave). Con trayecto, la de los tramos y los golpes.
    """
    trayecto = (mov or {}).get("trayecto")
    if trayecto and trayecto.get("tramos"):
        caja = ventana_cruda_en(trayecto, float(t))
    else:
        try:
            duracion = float(mov.get("t_out")) - float(mov.get("t_in"))
        except (TypeError, ValueError):
            duracion = 0.0
        u = (float(t) / duracion) if duracion > 0 else 0.0
        e = curva("suave", u)
        a, b = mov["ventana_ini"], mov["ventana_fin"]
        caja = [a[k] + (b[k] - a[k]) * e for k in range(4)]
    return recorte(caja, tamano, aspecto)


def duracion_de(mov):
    """Lo que dura el plano de este movimiento, o 0."""
    try:
        return max(0.0, float(mov.get("t_out")) - float(mov.get("t_in")))
    except (TypeError, ValueError, AttributeError):
        return 0.0


def es_finito(valor):
    try:
        return math.isfinite(float(valor))
    except (TypeError, ValueError):
        return False

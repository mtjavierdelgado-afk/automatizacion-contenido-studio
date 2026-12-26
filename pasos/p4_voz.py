"""
Paso 4 del Estudio: VOZ.

Sintetiza el guion COMPLETO en una sola toma con Cartesia y devuelve la pista
mas las marcas de palabra.

Por que una sola toma
---------------------
Sintetizar frase a frase suena a robot leyendo una lista: cada frase arranca en
frio, sin memoria de la anterior, y en el montaje se oyen los empalmes. Con una
toma unica la entonacion fluye de un bloque al siguiente y los cortes de escena
se deducen despues de las marcas de palabra, que son exactas. El aire entre
bloques se consigue insertando silencio en la pista ya grabada (motor.espaciar),
nunca troceando la sintesis.

Controles de estilo
-------------------
OJO: cada modelo quiere una forma distinta y la que no toca se ignora SIN dar
error. sonic-3 y sonic-3.5 quieren `generation_config`; sonic-2 y sonic-turbo,
`__experimental_controls`. Ver el bloque de mediciones junto a MODELOS_NUEVOS.

Para los modelos viejos se replica la llamada SSE de voz.py anadiendo
__experimental_controls dentro del objeto voice:

    "voice": {"mode": "id", "id": "...", "__experimental_controls": {
        "speed": "slow",                       # o un numero -1.0 .. 1.0
        "emotion": ["curiosity:high", "sadness:low"]}}

Verificado contra la API real: cualquier emocion o nivel fuera del vocabulario
devuelve HTTP 400 ("invalid emotion" / "invalid emotion level"), asi que se
valida antes de gastar creditos. voz.py NO se toca: se importa y se reutilizan
cargar_api_key, wav_desde_pcm, espaciar y el reparto tolerante de palabras.

Modo simulado
-------------
Con ESTUDIO_SIMULAR=1 no se llama a Cartesia: se devuelve un wav de silencio con
marcas de palabra estimadas. Sirve para probar el paso, la UI y todo lo que va
aguas abajo sin gastar un credito.

API publica
-----------
    ejecutar(proyecto, params, avisar) -> salidas
    previsualizar(proyecto, params, segundos=20) -> ruta wav
    listar_voces(idioma=None, refrescar=False, solo_nativas=False) -> [ficha]

Params del paso
---------------
    preset          id de presets_voz; rellena lo que no se fije a mano
    voz_id          id de voz de Cartesia (por defecto, la del preset)
    modelo          sonic-3.6 | sonic-3.5 | sonic-3 | sonic-turbo | sonic-2
    velocidad       slowest..fastest, energica o un numero -1.0 .. 1.0
    emociones       ["curiosity:high", "sadness:low", ...]
    idioma          es | en | ...
    hueco_minimo    segundos de silencio minimo entre bloques
    bloques         guion inline; si falta, se lee del paso guion

Salidas
-------
    pista       ruta del wav (en trabajo/ hasta que se llame a completar; despues,
                ruta_paso("voz") + salidas["archivo"], que resuelve ruta_pista)
    duracion    segundos
    palabras    [{"w","s","e"}] de toda la toma, ya con los silencios aplicados
    controles   configuracion resuelta, incluido el bloque enviado a Cartesia
    bloques     [{"id","texto","t_in","t_out","palabras"}]
"""
import base64
import copy
import hashlib
import json
import os
import re
import sys
import time

import numpy as np
import requests

try:
    from . import (cadencia, cli_claude, comun, estadisticas, estructura_guion,
                   marcas_tts, presets_voz, pronunciacion, ritmo_voz)
except ImportError:  # ejecutado con la carpeta pasos directamente en sys.path
    import pronunciacion
    import ritmo_voz
    import cli_claude
    import estructura_guion
    import comun
    import cadencia
    import estadisticas
    import marcas_tts
    import presets_voz

PASO = "voz"
RAIZ_ESTUDIO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUTA_CACHE = os.path.join(RAIZ_ESTUDIO, "cache")
RUTA_CACHE_VOCES = os.path.join(RUTA_CACHE, "voces_cartesia.json")
DIAS_CACHE_VOCES = 7

API_VOCES = "https://api.cartesia.ai/voices/"

EMOCIONES = ("anger", "curiosity", "positivity", "sadness", "surprise")
NIVELES = ("lowest", "low", "high", "highest")
VELOCIDADES = ("slowest", "slow", "normal", "fast", "fastest")
#: LAS QUE SE ELIGEN A MANO, aparte para que «describir la voz» no las proponga:
#: son la muestra que aprobo el dueño el 23-12-2026 (ver `ritmo_voz`).
#: «energica» es speed 1.25 mas el ritmo igualado; «determination» solo existe en
#: sonic-3 y siguientes.
VELOCIDADES_A_MANO = (ritmo_voz.VELOCIDAD,)
EMOCIONES_A_MANO = ("determination",)
MODELOS = ("sonic-3.6", "sonic-3.5", "sonic-3", "sonic-turbo", "sonic-2")

MODELO_POR_DEFECTO = "sonic-3.5"
IDIOMA_POR_DEFECTO = "es"
HUECO_POR_DEFECTO = 1.0
NOMBRE_PISTA = "narracion.wav"
NOMBRE_META = "audio_meta.json"

# CUANTO DURA LO ESCRITO: vive en `cadencia` y aqui solo se re-exporta.
#
# Estas cuatro cifras y el estimador que las usa estuvieron aqui, y solo servian
# para el modo simulado. El 24-08 hizo falta la misma cuenta ANTES de escribir
# nada -- para decir cuantas palabras caben en la duracion pedida-- y copiarla al
# brief habria dado dos tablas de lo mismo. Se mudo entera, y de paso se calibro
# contra la unica toma real medida: daba un 27,6 % de mas, o sea que el simulado
# ensayaba sobre una linea de tiempo un cuarto mas larga que la de verdad.
PAUSA_FRASE = cadencia.PAUSA_FRASE
PAUSA_COMA = cadencia.PAUSA_COMA
FACTOR_BREAK = cadencia.FACTOR_BREAK
FACTOR_VELOCIDAD = cadencia.FACTOR_VELOCIDAD

CLAVES_LISTA_BLOQUES = ("bloques", "escenas", "segmentos", "partes", "guion")
CLAVES_TEXTO = ("texto", "narracion", "texto_narracion", "contenido", "text")
FICHEROS_GUION = ("guion.json", "bloques.json", "guion_revisado.json",
                  "plan.json", "salidas.json")


class _MotorVoz:
    """El motor de voz, pedido de nuevo en CADA acceso a un atributo.

    Guardarlo en una variable de modulo -- que es lo que habia aqui -- deja este
    fichero con la copia que se cargo al arrancar el servicio, y entonces la
    recarga por mtime de `comun.cargar_motor` no llega: se arregla voz.py, comun
    lo recarga, y p4_voz sigue llamando a la copia vieja durante todo el dia. Con
    esto el atributo se resuelve contra el modulo que este cargado AHORA, y las
    llamadas de mas abajo (motor.espaciar, motor.VOCES, motor.wav_desde_pcm) se
    quedan escritas igual que estaban.
    """

    def __getattr__(self, nombre):
        return getattr(comun.cargar_motor("voz_cartesia", "voz.py"), nombre)


motor = _MotorVoz()
#: La frecuencia de muestreo de la API. Se resuelve UNA vez a proposito: no
#: cambia entre versiones del motor y se usa en aritmetica en todo el fichero.
SR = motor.SR


# --------------------------------------------------------------------- utiles

def simulado():
    """True si hay que trabajar sin llamar a Cartesia (ESTUDIO_SIMULAR=1)."""
    valor = str(os.environ.get("ESTUDIO_SIMULAR", "")).strip().lower()
    return valor not in ("", "0", "false", "no")


def _avisador(avisar):
    """Normaliza el callback de progreso para poder llamarlo siempre."""
    if callable(avisar):
        return avisar

    def sordo(valor, mensaje=""):
        return valor
    return sordo


def _texto_de(registro):
    for clave in CLAVES_TEXTO:
        valor = registro.get(clave)
        if isinstance(valor, str) and valor.strip():
            return valor.strip()
    return ""


# ------------------------------------------------------------------ controles

def normalizar_emociones(emociones):
    """Valida y ordena las etiquetas de emocion que acepta Cartesia."""
    if emociones is None:
        return []
    if isinstance(emociones, str):
        emociones = [emociones]
    limpias = []
    for cruda in emociones:
        etiqueta = str(cruda).strip().lower()
        if not etiqueta:
            continue
        nombre, _, nivel = etiqueta.partition(":")
        if nombre not in EMOCIONES + EMOCIONES_A_MANO:
            raise ValueError(
                f"emoción no soportada por Cartesia: {nombre!r}. "
                f"Válidas: {', '.join(EMOCIONES + EMOCIONES_A_MANO)}")
        if nivel and nivel not in NIVELES:
            raise ValueError(
                f"nivel de emoción no soportado: {nivel!r} (en {etiqueta!r}). "
                f"Válidos: {', '.join(NIVELES)} o sin nivel")
        etiqueta = nombre if not nivel else f"{nombre}:{nivel}"
        if etiqueta not in limpias:
            limpias.append(etiqueta)
    return limpias


def normalizar_velocidad(velocidad):
    """Devuelve un preset valido, un numero en -1..1, o None si no se toca."""
    if velocidad is None or velocidad == "":
        return None
    if isinstance(velocidad, bool):
        raise ValueError("velocidad no puede ser un booleano")
    if isinstance(velocidad, (int, float)):
        numero = float(velocidad)
        if not -1.0 <= numero <= 1.0:
            raise ValueError(f"velocidad numerica fuera de rango: {numero} "
                             f"(el rango de Cartesia es -1.0 .. 1.0)")
        return numero
    texto = str(velocidad).strip().lower()
    if texto in VELOCIDADES + VELOCIDADES_A_MANO:
        return texto
    try:
        return normalizar_velocidad(float(texto))
    except ValueError:
        pass
    raise ValueError(f"velocidad no soportada: {velocidad!r}. "
                     f"Válidas: {', '.join(VELOCIDADES + VELOCIDADES_A_MANO)} o un número -1.0 .. 1.0")


def construir_controles(velocidad=None, emociones=None):
    """Bloque __experimental_controls listo para meter dentro de voice."""
    controles = {}
    limpia = normalizar_velocidad(velocidad)
    if limpia is not None:
        controles["speed"] = "fast" if limpia in VELOCIDADES_A_MANO else limpia
    # las de a mano no existen en sonic-2: alli serian un HTTP 400
    etiquetas = [e for e in normalizar_emociones(emociones)
                 if e.partition(":")[0] not in EMOCIONES_A_MANO]
    if etiquetas:
        controles["emotion"] = etiquetas
    return controles


# --------------------------------------------- controles en sonic-3 y sonic-3.5
#
# LOS CONTROLES VIEJOS NO HACEN NADA EN SONIC-3.5, Y NO DAN ERROR.
#
# `__experimental_controls` es de la era sonic-2. En sonic-3.5 -- que es el
# modelo por defecto del Estudio -- se ignora EN SILENCIO: ni HTTP 400 ni aviso.
# Medido con el mismo texto y la misma voz:
#
#     sonic-3.5   sin controles                     6,32 s
#                 __experimental_controls slowest   6,56 s   (nada)
#                 __experimental_controls fastest   6,72 s   (nada)
#                 generation_config speed 0.7       7,84 s   (SI)
#
#     sonic-2     __experimental_controls fastest   5,62 s   (SI)
#
# O sea que todos los estilos de locucion han sido decorado durante todo este
# tiempo: elegir «susurrada, lentisima» sonaba exactamente igual que «urgente,
# rapida». Cada modelo recibe ahora la forma que entiende.

#: Modelos que quieren generation_config en vez de __experimental_controls.
MODELOS_NUEVOS = ("sonic-3", "sonic-3.5", "sonic-3.6")

#: Rango de velocidad de sonic-3/3.5. Fuera de el se ignora, otra vez en silencio.
SPEED_MIN, SPEED_MAX = 0.6, 1.5

#: Los presets de siempre, traducidos al multiplicador que entiende sonic-3.
#: VIENE DE `cadencia`, que es donde vive la unica tabla de velocidad: aqui
#: estaba escrita a mano y alli habia otra --el factor de TIEMPO-- que decia lo
#: mismo del reves y no coincidia (0,72 de tiempo son 1,39x de velocidad, no
#: 1,30x). O sea que lo que se le pedia a Cartesia y lo que se estimaba que iba
#: a durar no eran el mismo mando.
SPEED_DE_PRESET = dict(cadencia.VELOCIDAD_API)

#: Nuestro vocabulario de emociones -> el de sonic-3. Los niveles (`:high`) no
#: existen alli, asi que se pierden: lo que viaja es QUE emocion, no cuanta.
EMOCION_A_SONIC3 = {"anger": "angry", "curiosity": "curious",
                    "positivity": "happy", "sadness": "sad",
                    "surprise": "surprised",
                    "determination": "determined"}


def _speed_sonic3(velocidad):
    """Velocidad nuestra -> multiplicador 0.6..1.5, o None si no se toca."""
    limpia = normalizar_velocidad(velocidad)
    if limpia is None:
        return None
    if isinstance(limpia, str):
        return SPEED_DE_PRESET.get(limpia)
    # el mando numerico va de -1 (lento) a +1 (rapido); aqui 1.0 es lo normal
    return round(max(SPEED_MIN, min(SPEED_MAX, 1.0 + 0.35 * float(limpia))), 3)


def construir_generation_config(velocidad=None, emociones=None):
    """Bloque generation_config para sonic-3 y sonic-3.5."""
    cfg = {}
    speed = _speed_sonic3(velocidad)
    if speed is not None and abs(speed - 1.0) > 1e-9:
        cfg["speed"] = speed
    nombres = []
    for etiqueta in normalizar_emociones(emociones):
        nombre = EMOCION_A_SONIC3.get(etiqueta.partition(":")[0])
        if nombre and nombre not in nombres:
            nombres.append(nombre)
    if nombres:
        # UNA cadena, no una lista. La documentacion dice «un valor o una lista»
        # y la API contesta: «cannot unmarshal array into GenerationConfig.
        # Emotion of type string». Asi que sonic-3 admite una sola emocion: se
        # manda la primera y las demas se pierden, que es mejor que un HTTP 400
        # a mitad de una toma de dos minutos ya pagada.
        cfg["emotion"] = nombres[0]
    return cfg


def usa_generation_config(modelo):
    return str(modelo or "").strip() in MODELOS_NUEVOS


def resolver_params(params):
    """Params del paso -> configuracion completa y validada.

    Un preset rellena lo que el usuario no haya fijado a mano, nunca al reves:
    tocar la velocidad en la UI con un preset puesto tiene que ganar.
    """
    crudos = dict(params or {})
    nombre_preset = crudos.get("preset") or ""
    base = {}
    if nombre_preset:
        base = presets_voz.preset(nombre_preset)

    def elegir(clave, por_defecto):
        valor = crudos.get(clave)
        if valor is None or valor == "":
            valor = base.get(clave)
        if valor is None or valor == "":
            return por_defecto
        return valor

    modelo = str(elegir("modelo", MODELO_POR_DEFECTO)).strip()
    if modelo not in MODELOS:
        raise ValueError(f"modelo de voz desconocido: {modelo!r}. "
                         f"Válidos: {', '.join(MODELOS)}")
    idioma = str(elegir("idioma", IDIOMA_POR_DEFECTO)).strip().lower()

    emociones_crudas = crudos.get("emociones")
    if emociones_crudas is None:
        emociones_crudas = base.get("emociones", [])
    emociones = normalizar_emociones(emociones_crudas)
    velocidad = normalizar_velocidad(elegir("velocidad", None))

    voz_id = str(elegir("voz_id", "")).strip()
    if not voz_id:
        sugeridas = base.get("voces_sugeridas") or []
        if sugeridas:
            voz_id = str(sugeridas[0])
        else:
            voz_id = motor.VOCES.get(idioma, motor.VOCES["es"])["id"]

    try:
        hueco = float(elegir("hueco_minimo", HUECO_POR_DEFECTO))
    except (TypeError, ValueError):
        raise ValueError(f"hueco_minimo debe ser un número de segundos, "
                         f"llegó {crudos.get('hueco_minimo')!r}")
    if hueco < 0:
        raise ValueError("hueco_minimo no puede ser negativo")

    return {
        "preset": nombre_preset or None,
        "modelo": modelo,
        "voz_id": voz_id,
        "idioma": idioma,
        "velocidad": velocidad,
        "emociones": emociones,
        "hueco_minimo": round(hueco, 3),
        "experimental_controls": construir_controles(velocidad, emociones),
        "generation_config": construir_generation_config(velocidad, emociones),
        "controles_por": ("generation_config" if usa_generation_config(modelo)
                          else "experimental_controls"),
    }


def _factor_velocidad(velocidad):
    return cadencia.factor_velocidad(velocidad)


# ---------------------------------------------------------------------- guion

_ID_UNIDAD = re.compile(r"^[A-Za-z]{1,3}\d{1,4}$")


def _es_mapa_de_unidades(crudo):
    """True si el dict es {id_unidad: bloque} y no un documento cualquiera.

    Sin esta comprobacion, un json con {"titulo": "..."} se colaria como un
    guion de un bloque llamado "titulo".
    """
    if not all(isinstance(clave, str) and _ID_UNIDAD.match(clave) for clave in crudo):
        return False
    return all(isinstance(valor, str) and valor.strip()
               or isinstance(valor, dict) and _texto_de(valor)
               for valor in crudo.values())


def normalizar_bloques(crudo):
    """Cualquier forma razonable de guion -> [{"id","texto"}] en orden."""
    lista = None
    if isinstance(crudo, dict):
        for clave in CLAVES_LISTA_BLOQUES:
            valor = crudo.get(clave)
            if isinstance(valor, list):
                lista = valor
                break
        if lista is None and crudo and _es_mapa_de_unidades(crudo):
            # {"S01": {...}} o {"S01": "texto"}: mapa de unidades del paso guion
            lista = []
            for clave in sorted(crudo):
                valor = crudo[clave]
                if isinstance(valor, dict):
                    lista.append(dict(valor, id=valor.get("id", clave)))
                else:
                    lista.append({"id": clave, "texto": valor})
    elif isinstance(crudo, list):
        lista = crudo
    elif isinstance(crudo, str):
        trozos = [t.strip() for t in re.split(r"\n\s*\n", crudo) if t.strip()]
        lista = [{"id": f"B{i:02d}", "texto": t} for i, t in enumerate(trozos, 1)]

    if not isinstance(lista, list):
        return []

    bloques = []
    for posicion, elemento in enumerate(lista, 1):
        if isinstance(elemento, str):
            texto = elemento.strip()
            identificador = f"B{posicion:02d}"
        elif isinstance(elemento, dict):
            texto = _texto_de(elemento)
            identificador = str(elemento.get("id") or elemento.get("bloque_id")
                                or f"B{posicion:02d}")
        else:
            continue
        if not texto:
            continue
        bloques.append({"id": identificador, "texto": texto})
    return bloques


def _estado_de(proyecto):
    """Estado del proyecto, o None si el nucleo no esta disponible."""
    if RAIZ_ESTUDIO not in sys.path:
        sys.path.insert(0, RAIZ_ESTUDIO)
    try:
        from nucleo.estado import Estado
    except ImportError:
        return None
    try:
        return Estado(proyecto)
    except Exception:
        return None


def ediciones_a_mano(proyecto, bloques):
    """Los bloques con las correcciones escritas a mano puestas encima.

    LO QUE ARREGLA. `params.guion.bloques` es el cajon donde la pantalla guarda
    lo que una persona reescribe de un bloque -- y donde escribe tambien
    `regrabar_seccion` cuando el microcambio le toca el texto. Ese cajon lo
    aplicaba SOLO `p3_guion`, al redactar; o sea que corregir una frase a mano y
    darle a grabar locutaba la frase VIEJA, y la unica forma de que llegara al
    audio era volver a pedirle el guion entero al modelo: una llamada completa,
    y encima reescribiendo los otros cuarenta bloques que estaban bien.

    Se aplica aqui, que es el otro sitio que lee el guion. Los dos ponen lo
    mismo encima de lo mismo, asi que no hay dos versiones de nada: si despues
    se vuelve a redactar, `p3_guion` deja exactamente este texto.

    Un id que ya no existe se ignora en silencio: es una edicion de un guion
    anterior, no un error de nadie.

    Y LOS BLOQUES AÑADIDOS O PARTIDOS desde la pantalla, en su sitio: viven en
    el mismo `params.guion` y los coloca `estructura_guion.aplicar`, que es el
    unico que sabe hacerlo. Sin ellos aqui, añadir un bloque se veia en la
    pantalla y la voz no lo decia nunca.
    """
    estado = _estado_de(proyecto)
    if estado is None:
        return bloques
    try:
        params = estado.params("guion") or {}
    except Exception:                                        # noqa: BLE001
        return bloques
    if not isinstance(params, dict):
        return bloques
    return [{k: v for k, v in b.items() if k != "insertado"}
            for b in estructura_guion.aplicar(bloques, params)]


def cargar_guion(proyecto, params=None):
    """Bloques de guion sobre los que hay que sintetizar.

    Se busca en tres sitios, de mas concreto a mas general: lo que venga en los
    params (util para pruebas y para reescrituras del paso 5), la salida en
    disco de la version activa del paso guion, y por ultimo los params del paso
    guion en estado.json, donde viven las unidades editadas desde la UI.

    Y sobre lo que salga se aplican las EDICIONES A MANO (ver
    `ediciones_a_mano`). Menos sobre lo que llegue por `params`: ahi lo que hay
    es un guion explicito -- una prueba, o la reescritura del paso 5 -- y
    pisarlo con una edicion guardada seria contestar otra cosa a lo que se pide.
    """
    crudos = dict(params or {})
    for clave in ("bloques", "guion"):
        bloques = normalizar_bloques(crudos.get(clave))
        if bloques:
            return bloques

    ruta_suelta = crudos.get("guion_ruta")
    if ruta_suelta and os.path.exists(ruta_suelta):
        with open(ruta_suelta, "r", encoding="utf-8") as fh:
            bloques = normalizar_bloques(json.load(fh))
        if bloques:
            return bloques

    # camino normal: guion.json de la version activa del paso 3
    documento = comun.leer_salida(proyecto, "guion", "guion.json", obligatorio=False)
    bloques = normalizar_bloques(documento)
    if bloques:
        return ediciones_a_mano(proyecto, bloques)

    carpeta = proyecto.ruta_paso("guion")
    if os.path.isdir(carpeta):
        candidatos = [os.path.join(carpeta, n) for n in FICHEROS_GUION]
        candidatos += sorted(os.path.join(carpeta, n) for n in os.listdir(carpeta)
                             if n.lower().endswith(".json"))
        for ruta in candidatos:
            if not os.path.isfile(ruta):
                continue
            try:
                with open(ruta, "r", encoding="utf-8") as fh:
                    bloques = normalizar_bloques(json.load(fh))
            except (ValueError, OSError):
                continue
            if bloques:
                return ediciones_a_mano(proyecto, bloques)

    estado = _estado_de(proyecto)
    if estado is not None:
        bloques = normalizar_bloques(estado.params("guion").get("unidades"))
        if bloques:
            return bloques

    raise RuntimeError(
        "no encuentro el guion: ni en los params, ni en "
        f"{proyecto.ruta_paso('guion')}, ni en las unidades del paso guion. "
        "Ejecuta el paso guion antes que el de voz.")


def idioma_de_salida(proyecto):
    """Idioma principal del brief: aquel en el que esta escrito el guion.

    Se lee del brief ya ejecutado y, si todavia no ha corrido, de sus params.
    Devuelve "" si no hay nada que preguntar.
    """
    brief = comun.leer_salida(proyecto, "brief", "brief.json", obligatorio=False) or {}
    codigo = str(brief.get("idioma_salida") or "").strip().lower()
    if codigo:
        return codigo

    estado = _estado_de(proyecto)
    if estado is None:
        return ""
    params = estado.params("brief") or {}
    codigo = str(params.get("idioma_salida") or "").strip().lower()
    if codigo:
        return codigo
    # la clave vieja del eje de idiomas: se lee, no se escribe
    lista = params.get("idiomas_salida")
    if isinstance(lista, list) and lista:
        return str(lista[0] or "").strip().lower()
    return ""


def formato_de_salida(proyecto):
    """El formato del video (horizontal | vertical), por el mismo camino que el
    idioma: del brief ya ejecutado y, si no ha corrido, de sus params. Un
    proyecto de antes de que existiera es horizontal."""
    brief = comun.leer_salida(proyecto, "brief", "brief.json", obligatorio=False) or {}
    if brief.get("formato"):
        return comun.normalizar_formato(brief.get("formato"))
    estado = _estado_de(proyecto)
    if estado is None:
        return comun.FORMATO_POR_DEFECTO
    return comun.normalizar_formato((estado.params("brief") or {}).get("formato"))


def params_con_idioma(proyecto, params):
    """Params del paso con el idioma resuelto cuando no se ha fijado a mano.

    El mando del paso manda: una voz inglesa leyendo espanol es una decision
    legitima y se respeta. Vacio significa "el del video", y ahi hay que ir a
    buscarlo en vez de caer en IDIOMA_POR_DEFECTO, porque ese 'es' de fabrica
    sobre un guion en ingles NO falla: lo locuta con acento espanol y no lo dice
    nadie. Y de paso, el catalogo de voces se pedia en el idioma equivocado.
    """
    crudos = dict(params or {})
    if str(crudos.get("idioma") or "").strip():
        return crudos
    heredado = idioma_de_salida(proyecto)
    if heredado:
        crudos["idioma"] = heredado
    return crudos


# ------------------------------------------------------------------- sintesis

def _duracion_palabra(palabra, factor=1.0):
    """Cuanto tarda en leerse una palabra, estimado por su longitud."""
    return cadencia.duracion_palabra(palabra, factor)


def _estimar_marcas(texto, factor=1.0, desde=0.0):
    """Marcas de palabra plausibles sin sintetizar nada (modo simulado)."""
    return cadencia.marcas_de(texto, factor, desde)


def _toma_simulada(texto, cfg):
    """Silencio del largo estimado, con marcas de palabra coherentes."""
    factor = _factor_velocidad(cfg.get("velocidad"))
    palabras, duracion = _estimar_marcas(texto, factor)
    duracion = max(duracion + 0.4, 0.5)
    muestras = int(duracion * SR) * 2
    return motor.wav_desde_pcm(b"\x00" * muestras), duracion, palabras


# ------------------------------------------------------- secciones de la toma
#
# POR QUE SE PARTE, Y POR QUE NO SE OYE
#
# La voz se graba en UNA toma continua a proposito: frase a
# frase, cada linea arranca en frio y el empalme se oye. Pero una toma unica
# tiene un problema: si el TTS tartamudea en el minuto ocho, hay que volver a
# pagar y regrabar los quince minutos enteros.
#
# Cartesia tiene la respuesta y no hace falta apano: los CONTEXTOS. Se manda el
# guion en varias entradas con el mismo context_id y `continue: true`, y la
# prosodia se mantiene entre ellas -- «puedes mandar un transcript en varias
# partes y recibir voz sin costuras», dice su documentacion--. Medido ademas:
#
#   - las marcas de palabra siguen llegando enteras (12 de 12 en la prueba), y
#   - sus tiempos son CONTINUOS entre secciones, no se reinician.
#
# Eso ultimo es lo que hace que esto no toque nada aguas abajo: la salida es
# identica en forma a la de siempre -- una lista de palabras con tiempos
# absolutos -- asi que assets, callouts y el montaje reciben exactamente lo
# mismo que recibian. Las secciones son una propiedad de COMO se graba, no del
# dato.
#
# DONDE SE CORTA
#
# El contexto expira un segundo despues del ultimo audio, asi que no se puede
# volver a el para regrabar la seccion 4: hay que abrir uno nuevo con esa
# seccion sola, y ahi SI hay dos costuras. Por eso se corta donde el relato ya
# cambia de tema y hay una pausa larga escrita: es donde un cambio de entonacion
# se lee como intencionado y no como un empalme.

#: Silencio a partir del cual un bloque abre seccion. Es el <break> que el
#: redactor pone en un cambio de capitulo o de tema, no el de suspense.
UMBRAL_SECCION_MS = 700

#: Tope de secciones. Mas cortes es mas sitios donde se puede oir un empalme el
#: dia que se regrabe uno, y menos contexto para la prosodia dentro de cada uno.
MAX_SECCIONES = 10

#: Bloques a partir de los cuales una seccion se subdivide sola. La seccion es
#: la unidad de REGRABADO: una que se trague medio video obliga a pagar medio
#: video por un tartamudeo, que es justo lo que las secciones vienen a evitar.
#: Paso un guion de 12 bloques con una sola seccion declarada, y regrabar una
#: frase costaba la toma entera.
MAX_BLOQUES_SECCION = 6


def _subdividir_largas(vivos, cortes, umbral_ms, tope=MAX_BLOQUES_SECCION):
    """Corta por dentro las secciones que salen demasiado largas.

    Preferencia por las fronteras con pausa escrita (la costura de un regrabado
    cae donde el propio guion ya paraba); sin pausas, la frontera de bloque mas
    centrada -- los bloques acaban en fin de frase, asi que el sitio es digno.
    """
    por_id = {b["id"]: i for i, b in enumerate(vivos)}
    resultado = set(cortes)
    inicios = sorted({0} | {por_id[c] for c in cortes if c in por_id})
    for desde, hasta in zip(inicios, inicios[1:] + [len(vivos)]):
        largo = hasta - desde
        if largo <= tope:
            continue
        trozos = -(-largo // tope)          # techo: trozos minimos para caber
        internos = list(range(desde + 1, hasta))
        con_pausa = [i for i in internos
                     if marcas_tts.silencio_final(vivos[i - 1]["texto"]) >= umbral_ms]
        candidatos = con_pausa or internos
        for k in range(1, trozos):
            ideal = desde + round(k * largo / trozos)
            resultado.add(vivos[min(candidatos, key=lambda i: abs(i - ideal))]["id"])
    return resultado


def agrupar_secciones(bloques, umbral_ms=UMBRAL_SECCION_MS, maximo=MAX_SECCIONES):
    """Reparte los bloques en secciones, cortando tras una pausa larga.

    Devuelve [{"id": "SB001", "bloques": [ids]}]. Un guion corto sin cambios de
    tema sale en una o dos secciones; uno largo nunca deja una seccion que no
    se pueda regrabar sin pagar medio video.
    """
    vivos = [b for b in bloques if str(b.get("texto") or "").strip()]
    if not vivos:
        return []

    # Manda lo que DECLARA el guion. Las secciones se cortan por TEMA, y el tema
    # solo lo sabe quien escribio el texto: en un guion real los cambios de
    # asunto no llevan pausa escrita -- se pasa de quien robo los datos a que se
    # llevaron sin ningun silencio de por medio-- asi que deducirlas de los
    # <break> daba dos secciones para doce bloques: la primera sola y el resto
    # en bruto. La pausa larga se queda solo como respaldo para un guion antiguo
    # que todavia no traiga las marcas.
    declarados = {b["id"] for b in vivos if b.get("abre_seccion")}
    if declarados:
        cortes = set(declarados)
    else:
        cortes = set()
        for anterior, siguiente in zip(vivos, vivos[1:]):
            if marcas_tts.silencio_final(anterior["texto"]) >= umbral_ms:
                cortes.add(siguiente["id"])

    # Red de seguridad: si el guion declaro pocas secciones (o ninguna), las
    # que salgan kilometricas se parten solas. La declaracion sigue mandando en
    # DONDE cortar; esto solo garantiza que la unidad de regrabado exista.
    cortes = _subdividir_largas(vivos, cortes, umbral_ms)

    # Con demasiados cortes se conservan primero los DECLARADOS (cambio de tema
    # de verdad) y despues los de la pausa mas larga: son los sitios donde menos
    # se nota un empalme.
    if len(cortes) + 1 > maximo:
        orden = sorted(
            ((1 if b["id"] in declarados else 0,
              marcas_tts.silencio_final(a["texto"]), b["id"])
             for a, b in zip(vivos, vivos[1:]) if b["id"] in cortes),
            reverse=True)
        cortes = {bid for _d, _ms, bid in orden[:max(0, maximo - 1)]}

    secciones, actual = [], None
    for bloque in vivos:
        if actual is None or bloque["id"] in cortes:
            actual = {"id": f"SB{len(secciones) + 1:03d}", "bloques": []}
            secciones.append(actual)
        actual["bloques"].append(bloque["id"])
    return secciones


class TomaCortada(RuntimeError):
    """La toma por contexto se ha roto DESPUES de que llegara audio.

    Lo que llego ya lo ha cobrado Cartesia, asi que quien la llamo no puede
    tratarla como un fallo gratis: ni volver a grabarlo todo por otro camino
    sin decir nada (se pagaria dos veces), ni dejar el intento sin apuntar en
    el gasto. `cobrado` es la marca que lee el medidor (`nucleo/coste.py`).
    """

    cobrado = True

    def __init__(self, mensaje, caracteres=0, secciones=0, audio_s=0.0,
                 palabras=0):
        super().__init__(mensaje)
        self.caracteres = int(caracteres or 0)
        self.secciones = int(secciones or 0)
        self.audio_s = float(audio_s or 0.0)
        self.palabras = int(palabras or 0)


def _toma_por_contexto(trozos, cfg, progreso):
    """Una toma en varias entradas del MISMO contexto. (wav, dur, palabras).

    Suena como la toma unica porque la prosodia se mantiene entre entradas; lo
    que se gana es saber donde empieza y acaba cada seccion dentro del audio.

    SI SE ROMPE CON AUDIO YA RECIBIDO lanza `TomaCortada` (D4 del informe de
    arreglos v2b): Cartesia ya ha cobrado lo que genero, y la toma de una vez
    que hacia de respaldo lo volvia a pagar entero, sin secciones y sin que el
    primer gasto quedara apuntado. Si se rompe SIN haber recibido nada
    (conexion rechazada, un error de Cartesia de entrada) lanza lo de siempre
    y el respaldo sigue valiendo: no se ha cobrado nada.
    """
    import websocket  # websocket-client; solo hace falta por este camino

    api_key = comun.llamar_motor(motor.cargar_api_key)
    url = (f"wss://api.cartesia.ai/tts/websocket?api_key={api_key}"
           f"&cartesia_version={motor.API_VERSION}")
    voz = {"mode": "id", "id": cfg["voz_id"]}
    if not usa_generation_config(cfg["modelo"]) and cfg.get("experimental_controls"):
        voz["__experimental_controls"] = copy.deepcopy(cfg["experimental_controls"])
    base = {"model_id": cfg["modelo"], "voice": voz,
            "output_format": {"container": "raw", "encoding": "pcm_s16le",
                              "sample_rate": SR},
            "language": cfg["idioma"], "add_timestamps": True}
    if usa_generation_config(cfg["modelo"]) and cfg.get("generation_config"):
        base["generation_config"] = copy.deepcopy(cfg["generation_config"])

    contexto = f"estudio_{hashlib.sha256(str(trozos).encode()).hexdigest()[:12]}"
    previstas = max(1, sum(len(t.split()) for t in trozos))
    conexion = websocket.create_connection(url, timeout=600)
    pcm, palabras, enviados = [], [], []
    try:
        for indice, texto in enumerate(trozos):
            sigue = indice < len(trozos) - 1
            # CON UN ESPACIO DETRAS si viene otra entrada (16-10-2026): Cartesia
            # junta las entradas de un contexto TAL CUAL («Transcripts are
            # concatenated verbatim»), y sin el le llegaba «...remata.Primera...»
            # en cada cambio de seccion: la primera palabra pegada a la ultima y
            # la marca de palabra pegada, que corria la pausa de seccion a
            # DESPUES de la primera palabra del bloque siguiente.
            enviado = texto.rstrip() + " " if sigue else texto
            conexion.send(json.dumps({**base, "context_id": contexto,
                                      "transcript": enviado,
                                      "continue": sigue}))
            enviados.append(enviado)
        ultimo_aviso = 0.0
        while True:
            # Un solo 'done' para TODO el contexto, no uno por entrada: esperar
            # uno por seccion cuelga la conexion hasta el timeout.
            evento = json.loads(conexion.recv())
            if evento.get("error"):
                raise RuntimeError(f"Cartesia WS: {evento['error']}")
            if evento.get("data"):
                pcm.append(base64.b64decode(evento["data"]))
            marcas = evento.get("word_timestamps") or {}
            for palabra, ini, fin in zip(marcas.get("words") or [],
                                         marcas.get("start") or [],
                                         marcas.get("end") or []):
                hablada = marcas_tts.texto_de_marca(palabra)
                if hablada is None:
                    continue
                palabras.append({"w": hablada, "s": round(ini, 3),
                                 "e": round(fin, 3)})
            if time.time() - ultimo_aviso > 0.5:
                ultimo_aviso = time.time()
                progreso(min(0.99, len(palabras) / previstas),
                         f"{len(palabras)} de ~{previstas} palabras")
            if evento.get("type") == "done":
                break
    except Exception as fallo:  # noqa: BLE001
        if not any(pcm):
            raise
        raise _cortada(fallo, enviados, pcm, palabras) from fallo
    finally:
        try:
            conexion.close()
        except Exception:  # noqa: BLE001
            pass

    crudo = b"".join(pcm)
    if not crudo:
        raise RuntimeError("Cartesia devolvió la toma sin audio")
    if not palabras:
        # el audio ha llegado entero, asi que esta cobrado: tampoco es gratis
        raise _cortada(RuntimeError("Cartesia devolvió audio sin marcas de "
                                    "palabra: sin marcas no se puede "
                                    "sincronizar el montaje"),
                       enviados, pcm, palabras)
    return ritmo_voz.aplicar((motor.wav_desde_pcm(crudo), len(crudo) / (SR * 2), palabras),
                             "".join(enviados), cfg, motor, progreso)


def _cortada(fallo, enviados, pcm, palabras):
    """La `TomaCortada` de una toma por contexto que se rompio con audio dentro.

    Los caracteres son los de las entradas que llegaron a ENVIARSE: es lo que
    Cartesia pudo generar y cobrar. Puede que no las terminara todas, pero
    apuntar de mas un intento roto es un aviso; apuntar de menos es el hueco
    que habia.
    """
    segundos = len(b"".join(pcm)) / (SR * 2)
    # se cuentan como en una toma entera: cada pausa, un caracter (costes-menores)
    try:
        from nucleo.coste import caracteres_cobrados    # noqa: PLC0415
    except Exception:                                    # noqa: BLE001
        caracteres_cobrados = len
    return TomaCortada(
        f"la conexión con Cartesia se ha cortado con la toma a medias "
        f"({segundos:.1f} s de audio recibidos): {fallo}",
        caracteres=sum(caracteres_cobrados(t) for t in enviados), secciones=len(enviados),
        audio_s=segundos, palabras=len(palabras))


def _toma_real(texto, cfg, progreso):
    """Llamada SSE a Cartesia con __experimental_controls."""
    # cargar_api_key aborta con SystemExit, que dentro de un hilo del gestor de
    # trabajos no lo recoge nadie
    api_key = comun.llamar_motor(motor.cargar_api_key)
    cabeceras = {
        "X-API-Key": api_key,
        "Cartesia-Version": motor.API_VERSION,
        "Content-Type": "application/json",
    }
    voz = {"mode": "id", "id": cfg["voz_id"]}
    nuevo = usa_generation_config(cfg["modelo"])
    if not nuevo and cfg.get("experimental_controls"):
        voz["__experimental_controls"] = copy.deepcopy(cfg["experimental_controls"])
    cuerpo = {
        "model_id": cfg["modelo"],
        "transcript": texto,
        "voice": voz,
        "output_format": {"container": "raw", "encoding": "pcm_s16le",
                          "sample_rate": SR},
        "language": cfg["idioma"],
        "add_timestamps": True,
    }
    # sonic-3/3.5 ignoran __experimental_controls sin decir nada; ver el bloque
    # de arriba con las mediciones
    if nuevo and cfg.get("generation_config"):
        cuerpo["generation_config"] = copy.deepcopy(cfg["generation_config"])

    previstas = max(1, len(texto.split()))
    respuesta = requests.post(motor.API_SSE, headers=cabeceras, json=cuerpo,
                              stream=True, timeout=(30, 600))
    try:
        if respuesta.status_code != 200:
            raise RuntimeError(f"Cartesia SSE HTTP {respuesta.status_code}: "
                               f"{respuesta.text[:300]}")
        trozos, palabras = [], []
        ultimo_aviso = 0.0
        # EN UTF-8 A PROPOSITO: el SSE llega como text/event-stream sin charset y
        # requests lo lee entonces como Latin-1: «tú» llegaba «tÃº» a las marcas,
        # a la narracion de cada plano y a los subtitulos (10-10-2026)
        respuesta.encoding = "utf-8"
        for linea in respuesta.iter_lines(decode_unicode=True):
            if not linea or not linea.startswith("data:"):
                continue
            try:
                evento = json.loads(linea[5:].strip())
            except json.JSONDecodeError:
                continue
            if evento.get("error"):
                raise RuntimeError(f"Cartesia SSE: {evento['error']}")
            if evento.get("data"):
                trozos.append(base64.b64decode(evento["data"]))
            marcas = evento.get("word_timestamps") or {}
            if marcas.get("words"):
                for palabra, ini, fin in zip(marcas["words"], marcas["start"],
                                             marcas["end"]):
                    # Cartesia deja fuera de las marcas casi todas las
                    # etiquetas, pero NO <spell>: vuelve como el token entero
                    # '<spell>ABC</spell>'. Se le quita la etiqueta y se queda
                    # la palabra, porque el reparto la espera (limpiar() ya la
                    # dejo como 'ABC'). Tirarla correria una palabra todos los
                    # cortes de plano del resto del video.
                    hablada = marcas_tts.texto_de_marca(palabra)
                    if hablada is None:
                        continue
                    palabras.append({"w": hablada, "s": round(ini, 3),
                                     "e": round(fin, 3)})
            # avisar en cada evento saturaria al gestor de trabajos: la toma de
            # un guion largo son miles de eventos
            if time.time() - ultimo_aviso > 0.5:
                ultimo_aviso = time.time()
                progreso(min(0.99, len(palabras) / previstas),
                         f"{len(palabras)} de ~{previstas} palabras")
    finally:
        respuesta.close()

    pcm = b"".join(trozos)
    if not pcm:
        raise RuntimeError("Cartesia devolvió la toma sin audio")
    if not palabras:
        raise RuntimeError("Cartesia devolvió audio sin marcas de palabra: "
                           "sin marcas no se puede sincronizar el montaje")
    return ritmo_voz.aplicar((motor.wav_desde_pcm(pcm), len(pcm) / (SR * 2), palabras),
                             texto, cfg, motor, progreso)


def sintetizar_toma(texto, cfg, progreso=None):
    """Una toma continua de un texto -> (wav, duracion, palabras)."""
    if not texto.strip():
        raise ValueError("no hay texto que sintetizar")
    avisa = _avisador(progreso)
    if simulado():
        avisa(0.5, "simulando toma")
        return _toma_simulada(texto, cfg)
    return _toma_real(texto, cfg, avisa)


def pausas_de_final(bloques):
    """({id: segundos de pausa al final}, bloques sin esa pausa en el texto)."""
    pausa_de, para_voz = {}, []
    for bloque in bloques:
        limpio, ms = marcas_tts.separar_pausa_final(bloque["texto"])
        pausa_de[bloque["id"]] = ms / 1000.0
        para_voz.append(dict(bloque, texto=limpio))
    return pausa_de, para_voz


def _reparto(bloques, palabras):
    """Reparte las palabras de la toma entre los bloques.

    Se reutiliza el emparejador tolerante del motor: compara normalizado y con
    ventana, porque el modelo puede unir o partir un token y un desajuste de uno
    desplazaria todos los cortes siguientes.

    Y por eso mismo el texto que se le da va SIN anotaciones de voz. El
    emparejador compara lo que el guion dice con lo que Cartesia devolvio, y
    Cartesia devuelve solo palabras habladas: las etiquetas no salen en las
    marcas (medido). Dejarlas aqui meteria tokens que no existen en la respuesta
    y cada uno se comeria una palabra real, desplazando de ahi en adelante todos
    los cortes de plano del video.
    """
    escenas = [{"id": b["id"], "narracion": marcas_tts.limpiar(b["texto"])}
               for b in bloques]
    return escenas, motor._repartir_palabras(escenas, palabras or [])


def sintetizar_bloques(bloques, destino, cfg, avisar=None,
                       nombre=NOMBRE_PISTA, extra_meta=None, proyecto_id=None):
    """Sintetiza los bloques en una toma unica y deja pista y meta en destino.

    Devuelve el dict de salidas del paso (pista, duracion, palabras, controles,
    bloques con t_in/t_out).
    """
    arranque = time.time()
    avisa = _avisador(avisar)
    bloques = [b for b in bloques if b.get("texto", "").strip()]
    if not bloques:
        raise RuntimeError("el guion no tiene ni un bloque con texto")
    os.makedirs(destino, exist_ok=True)

    # El transcript se manda ANOTADO: las etiquetas SSML son lo unico que le
    # dice a Cartesia donde para el relato y donde cambia de marcha. Se sanea
    # antes porque una etiqueta que Cartesia no reconoce la LOCUTA en voz alta
    # (medido), y eso no se arregla en el montaje.
    avisos_marcas = []
    anotados = [dict(b, texto=marcas_tts.sanear(b["texto"], avisos_marcas))
                for b in bloques]
    anotados = [b for b in anotados if b["texto"].strip()]
    if not anotados:
        raise RuntimeError("el guion no tiene ni un bloque con texto que locutar")
    # LA PAUSA DEL FINAL DE CADA BLOQUE SALE DE LA TOMA y se hace al montar
    # (ver `marcas_tts.separar_pausa_final`): un <break> parte la generacion, y
    # uno por bloque devolvia el sonido de lista leida. El texto ANOTADO se
    # guarda entero en la meta -- la revision compara contra el --; lo que se
    # le manda a la voz va sin la cola de silencio.
    pausa_de, para_voz = pausas_de_final(anotados)
    # COMO SE PRONUNCIA (Configuracion): lo que se MANDA lleva cada palabra de
    # la lista escrita como suena; las marcas que vuelven se devuelven a la
    # palabra escrita antes de repartirlas (ver pasos/pronunciacion.py).
    lista_pron = pronunciacion.con_simbolos(pronunciacion.cargar(cfg.get("idioma")),
                                            [b["texto"] for b in para_voz], cfg.get("idioma"))
    para_voz = [dict(b, texto=pronunciacion.aplicar(b["texto"], lista_pron)) for b in para_voz]
    texto = " ".join(b["texto"].strip() for b in para_voz)

    # Y todo lo demas trabaja sobre lo que se OYE. La cuenta de palabras, la
    # revision de tildes y el reparto de marcas cuentan la narracion, no el
    # marcado: '<break time="900ms"/>' no es una palabra ni le falta una tilde.
    hablado = " ".join(marcas_tts.limpiar(b["texto"]) for b in anotados)
    avisa(0.05, f"toma unica: {len(anotados)} bloques, {len(hablado.split())} palabras"
                + (f", {sum(marcas_tts.resumen(anotados).values())} anotaciones de voz"
                   if marcas_tts.hay_marcas(texto) else ""))
    for problema in dict.fromkeys(avisos_marcas):
        avisa(0.05, f"anotacion corregida: {problema}")

    # Antes de pagar el TTS: si el guion viene sin tildes, la toma entera se
    # pronuncia mal y no hay montaje que lo arregle. No se aborta -- puede ser
    # un idioma sin tildes o un texto corto -- pero se dice ANTES, que es
    # cuando todavia se puede parar y corregir el guion.
    # Lo mismo que con las tildes y por lo mismo: una cifra la pronuncia el
    # sintetizador como el decida, y eso no se arregla en el montaje.
    cifras = comun.revisar_cifras(hablado)
    if cifras["hay_cifras"]:
        avisa(0.06, "AVISO: el guion trae cifras o simbolos sin escribir con "
                    "letras y esto se locuta; " + ", ".join(cifras["ejemplos"]))

    ortografia = comun.revisar_tildes(hablado, cfg.get("idioma") or "es")
    if ortografia["sin_tildes"]:
        avisa(0.06, "AVISO: el guion viene sin tildes y esto se locuta; "
                    + (", ".join(ortografia["ejemplos"])
                       or f"solo el {ortografia['proporcion'] * 100:.1f} % de "
                          f"las palabras lleva diacritico"))

    def progreso(fraccion, mensaje=""):
        return avisa(0.05 + 0.8 * max(0.0, min(1.0, fraccion)), mensaje)

    # La toma va en SECCIONES dentro de un mismo contexto: suena igual que de
    # una vez -- la prosodia se mantiene entre entradas y los tiempos siguen
    # siendo continuos -- y ademas queda escrito donde empieza y acaba cada una,
    # que es lo que permite regrabar solo la que salga mal.
    secciones = agrupar_secciones(anotados)
    por_bloque = {b["id"]: b["texto"].strip() for b in para_voz}
    trozos = [" ".join(por_bloque[bid] for bid in sec["bloques"])
              for sec in secciones]
    wav = duracion = palabras = None
    if len(trozos) > 1 and not simulado():
        avisa(0.05, f"{len(trozos)} secciones en un solo contexto")
        try:
            wav, duracion, palabras = _toma_por_contexto(trozos, cfg, progreso)
        except TomaCortada as fallo:
            # LO PARASTE TÚ: no se ha cortado nada (A11 del 22-12-2026). El
            # gasto de lo que llegó ya lo ha apuntado el medidor
            if type(fallo.__cause__).__name__ == "Cancelado":
                raise fallo.__cause__ from None
            # CON AUDIO YA RECIBIDO NO HAY RESPALDO (D4): Cartesia ha cobrado
            # lo que genero, y grabar el texto entero otra vez de una sola
            # tirada lo pagaba dos veces -- y ademas sin secciones, asi que
            # regrabar por tramos dejaba de funcionar en ese video --. Se para
            # aqui y se dice; el gasto del intento ya lo ha apuntado el medidor.
            raise RuntimeError(
                f"La conexión con Cartesia se ha cortado a mitad de la voz "
                f"(habían llegado {fallo.audio_s:.1f} s de audio). Lo que "
                f"llegó ya lo ha cobrado Cartesia y queda apuntado en el "
                f"gasto; no se vuelve a grabar sola para no pagarla dos veces. "
                f"Vuelve a generar la voz cuando quieras reintentarlo. "
                f"({fallo})") from fallo
        except Exception as fallo:  # noqa: BLE001
            if type(fallo).__name__ == "Cancelado":
                raise
            # Que el camino nuevo falle SIN haber recibido nada (no se ha
            # cobrado) no puede dejar sin voz al video: se cae al de siempre,
            # que es el mismo texto de una sola vez.
            avisa(0.06, f"el contexto no ha ido ({fallo}); se graba de una vez")
            wav = None
    if wav is None:
        wav, duracion, palabras = sintetizar_toma(texto, cfg, progreso)
        secciones = [{"id": "SB001", "bloques": [b["id"] for b in anotados]}]
    avisa(0.88, "repartiendo palabras entre bloques")
    palabras = pronunciacion.devolver(palabras, lista_pron)
    escenas, reparto = _reparto(anotados, palabras)

    hueco = float(cfg.get("hueco_minimo") or 0.0)
    silencio_anadido = 0.0
    for escena in escenas:
        # se SUMA al hueco de la frontera, en la proporcion de la cadencia
        escena["pausa_despues"] = (pausa_de.get(escena["id"], 0.0)
                                   * cadencia.PARTE_DE_LA_PAUSA)
    if (hueco > 0 or any(pausa_de.values())) and len(anotados) > 1:
        wav, desplazamientos = motor.espaciar(wav, palabras, reparto, escenas, hueco)
        if desplazamientos:
            for tramo in reparto.values():
                for palabra in tramo:
                    palabra["s"] = motor.aplicar_desplazamiento(palabra["s"], desplazamientos)
                    palabra["e"] = motor.aplicar_desplazamiento(palabra["e"], desplazamientos)
            silencio_anadido = desplazamientos[-1]["retardo"]
            duracion += silencio_anadido
            avisa(0.9, f"+{silencio_anadido:.2f}s de aire entre bloques")

    destino_wav = os.path.join(destino, nombre)
    with open(destino_wav, "wb") as fh:
        fh.write(wav)

    fichas, ordenadas = [], []
    for bloque in anotados:
        tramo = reparto.get(bloque["id"], [])
        ordenadas.extend(tramo)
        fichas.append({
            "id": bloque["id"],
            # el texto tal y como se MANDO, anotaciones incluidas: es lo que
            # permite que la revision de audio compruebe si esta toma sigue
            # valiendo sin volver a grabarla
            "texto": bloque["texto"],
            "narracion": marcas_tts.limpiar(bloque["texto"]),
            "t_in": round(tramo[0]["s"], 3) if tramo else None,
            "t_out": round(tramo[-1]["e"], 3) if tramo else None,
            "palabras": len(tramo),
        })

    salidas = {
        "pista": destino_wav,
        "archivo": nombre,
        "duracion": round(duracion, 3),
        "palabras": ordenadas,
        "controles": copy.deepcopy(cfg),
        "bloques": fichas,
        "simulado": simulado(),
        "silencio_anadido": round(silencio_anadido, 3),
        "meta": NOMBRE_META,
        "secciones": _fichas_de_seccion(secciones, fichas),
        "marcas_tts": marcas_tts.resumen(anotados),
        "avisos_marcas": list(dict.fromkeys(avisos_marcas)),
        "resumen": (f"{len(anotados)} bloques, {round(duracion, 1)}s, "
                    f"{cfg['modelo']} {cfg.get('preset') or 'sin preset'}"),
    }
    if extra_meta:
        salidas.update(extra_meta)

    meta = dict(salidas)
    meta["transcript"] = texto
    comun.escribir_json(os.path.join(destino, NOMBRE_META), meta)

    # LA CADENCIA QUE HA SALIDO DE VERDAD, al historico. Es lo que hace que la
    # proxima estimacion de duracion deje de ser una tabla escrita: `cadencia`
    # solo la usa cuando hay tomas suficientes de la misma voz y velocidad, y no
    # cuenta las simuladas -- que salen del propio estimador, asi que meterlas
    # seria medirse a uno mismo. Este paso no anotaba NADA hasta el 24-08.
    medida = cadencia.medida_de_toma(len(ordenadas), duracion, silencio_anadido)
    estadisticas.anotar(
        PASO, max(0.01, time.time() - arranque), tamano=len(ordenadas),
        proyecto=proyecto_id, idioma=cfg.get("idioma"),
        detalle={"cadencia_palabras_s": medida,
                 "velocidad": cadencia.nombre_velocidad(cfg.get("velocidad")),
                 "hueco_minimo": cfg.get("hueco_minimo"),
                 "modelo_voz": cfg.get("modelo"), "voz_id": cfg.get("voz_id"),
                 "bloques": len(anotados), "duracion_s": round(duracion, 2),
                 "silencio_anadido_s": round(silencio_anadido, 3),
                 "simulado": simulado()})

    avisa(0.98, f"toma de {duracion:.1f}s lista")
    return salidas


# ------------------------------------------------------------------ paso 4

def ejecutar(proyecto, params, avisar=None):
    """Sintetiza el guion entero y deja la pista en la carpeta de trabajo.

    La pista se escribe en pasos/voz/trabajo/; al llamar a estado.completar la
    carpeta entera pasa a ser pasos/voz/v<N>/, asi que la ruta definitiva es
    ruta_paso("voz") + salidas["archivo"].
    """
    avisa = _avisador(avisar)
    avisa(0.01, "leyendo guion")
    bloques = cargar_guion(proyecto, params)
    cfg = resolver_params(params_con_idioma(proyecto, params))
    destino = comun.preparar_trabajo(proyecto, PASO)

    salidas = sintetizar_bloques(bloques, destino, cfg, avisar=avisa,
                                 proyecto_id=getattr(proyecto, "id", None))
    comun.escribir_json(os.path.join(destino, "guion_locutado.json"),
                        {"bloques": bloques})
    avisa(1.0, salidas["resumen"])
    return salidas


def _fichas_de_seccion(secciones, fichas):
    """Cada seccion con el tramo de audio que ocupa, sacado de sus bloques.

    Son datos DE MAS: nada aguas abajo los mira. El montaje sigue leyendo la
    lista de palabras y los bloques, que no cambian. Esto es para la revision:
    poder oir una seccion y pedir que se regrabe solo ella.
    """
    por_id = {f["id"]: f for f in fichas}
    salida = []
    for seccion in secciones or []:
        dentro = [por_id[b] for b in seccion["bloques"] if b in por_id]
        tiempos = [f for f in dentro if f.get("t_in") is not None]
        salida.append({
            "id": seccion["id"],
            "bloques": list(seccion["bloques"]),
            "t_in": tiempos[0]["t_in"] if tiempos else None,
            "t_out": tiempos[-1]["t_out"] if tiempos else None,
        })
    return salida


def ruta_pista(proyecto, salidas, paso_id="voz"):
    """Ruta real del wav, este el paso en trabajo/ o ya versionado."""
    nombre = (salidas or {}).get("archivo") or NOMBRE_PISTA
    candidatas = [
        (salidas or {}).get("pista"),
        os.path.join(proyecto.ruta_paso(paso_id), nombre),
        os.path.join(proyecto.ruta_trabajo(paso_id, crear=False), nombre),
    ]
    for ruta in candidatas:
        if ruta and os.path.exists(ruta):
            return ruta
    raise FileNotFoundError(f"no encuentro la pista de {paso_id}")


# ----------------------------------------------------------- previsualizacion

def recortar_texto(bloques, segundos, velocidad=None):
    """Trozo inicial del guion que dura aproximadamente 'segundos' al leerlo.

    Se corta en final de frase si hay uno cerca: una previsualizacion que acaba
    a media palabra no sirve para juzgar la voz.
    """
    factor = _factor_velocidad(velocidad)
    tope = max(2.0, float(segundos))
    tomadas, reloj = [], 0.0
    for bloque in bloques:
        # Sin anotaciones: una previsualizacion cortada por la mitad puede
        # dejar abierto un <speed> y el resto sonaria lento sin motivo. Lo que
        # se juzga aqui es la VOZ, no el marcado.
        for palabra in marcas_tts.limpiar(bloque["texto"]).split():
            duracion = _duracion_palabra(palabra, factor)
            if reloj + duracion > tope and tomadas:
                break
            tomadas.append(palabra)
            reloj += duracion
        if reloj >= tope:
            break
    if not tomadas:
        return ""
    for posicion in range(len(tomadas) - 1, max(0, len(tomadas) - 12) - 1, -1):
        if tomadas[posicion].endswith((".", "!", "?")):
            return " ".join(tomadas[:posicion + 1])
    texto = " ".join(tomadas)
    return texto if texto.endswith((".", "!", "?")) else texto + "."


def texto_para_voz(texto, lista_pron=None, idioma=None):
    """Lo que se MANDA a la voz para un texto ya limpio, igual que en el video.

    Saneado (las letras sueltas van a <spell>) y con la lista «Como se
    pronuncia» aplicada. Lo usan las ESCUCHAS: si la muestra se mandara a pelo,
    lo que se oye en «Escuchar» no seria lo que luego dice el video (16-10-2026).
    """
    if lista_pron is None:
        lista_pron = pronunciacion.cargar(idioma)
    saneado = marcas_tts.sanear(texto)
    lista_pron = pronunciacion.con_simbolos(lista_pron, [saneado], idioma)
    return pronunciacion.aplicar(saneado, lista_pron)


def previsualizar(proyecto, params, segundos=20):
    """Sintetiza solo los primeros ~N segundos del guion para escuchar la voz.

    El resultado se cachea por configuracion: volver a pulsar 'escuchar' con los
    mismos mandos no vuelve a pagar la sintesis.
    """
    bloques = cargar_guion(proyecto, params)
    cfg = resolver_params(params_con_idioma(proyecto, params))
    texto = recortar_texto(bloques, segundos, cfg.get("velocidad"))
    if not texto:
        raise RuntimeError("el guion no tiene texto que previsualizar")

    # La firma va sobre lo que se MANDA, no sobre lo escrito: cambiar la lista
    # «Como se pronuncia» tiene que dar otra escucha, o seguiria sonando la vieja.
    # Si no cambia nada, la firma es la de siempre y las escuchas ya pagadas valen.
    lista_pron = pronunciacion.con_simbolos(pronunciacion.cargar(cfg.get("idioma")),
                                            [marcas_tts.sanear(texto)], cfg.get("idioma"))
    para_voz = texto_para_voz(texto, lista_pron, idioma=cfg.get("idioma"))
    firma = hashlib.sha256(json.dumps(
        [texto, cfg["modelo"], cfg["voz_id"], cfg["idioma"],
         cfg["experimental_controls"], simulado()]
        + ([para_voz] if para_voz != texto else [])
        # lo que `experimental_controls` no dice. Solo con los mandos nuevos: las
        # escuchas ya pagadas conservan su firma
        + ([cfg["velocidad"], cfg["generation_config"]]
           if cfg["velocidad"] in VELOCIDADES_A_MANO
           or cfg["generation_config"].get("emotion") == "determined" else []),
        sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:12]
    carpeta = proyecto.ruta("previsualizaciones")
    os.makedirs(carpeta, exist_ok=True)
    ruta = os.path.join(carpeta, f"voz_{firma}.wav")
    if os.path.exists(ruta):
        return ruta

    wav, duracion, palabras = sintetizar_toma(para_voz, cfg)
    palabras = pronunciacion.devolver(palabras, lista_pron)
    with open(ruta, "wb") as fh:
        fh.write(wav)
    with open(ruta[:-4] + ".json", "w", encoding="utf-8") as fh:
        json.dump({"texto": texto, "mandado": para_voz,
                   "duracion": round(duracion, 3),
                   "palabras": palabras, "controles": cfg,
                   "simulado": simulado()},
                  fh, ensure_ascii=False, indent=2)
    return ruta


# ------------------------------------------------------------ catalogo de voces

VOCES_BASE = [
    {"id": presets_voz.VOZ_HECTOR, "nombre": "Hector - Tour Leader", "idioma": "es"},
    {"id": presets_voz.VOZ_LUIS, "nombre": "Luis - News Caster", "idioma": "es"},
    {"id": presets_voz.VOZ_GONZALO, "nombre": "Gonzalo - Grounded Storyteller",
     "idioma": "es"},
    {"id": motor.VOCES["en"]["id"], "nombre": motor.VOCES["en"]["nombre"],
     "idioma": "en"},
]


def _ficha_voz(cruda):
    locales, nativos = [], []
    for entrada in (cruda.get("locales") or []):
        if not isinstance(entrada, dict) or not entrada.get("locale"):
            continue
        locales.append(entrada["locale"])
        if entrada.get("is_native"):
            nativos.append(entrada["locale"])
    return {
        "id": cruda.get("id"),
        "nombre": cruda.get("name") or cruda.get("id"),
        "descripcion": (cruda.get("description") or "").strip(),
        "idioma": cruda.get("language") or "",
        "genero": cruda.get("gender") or "",
        "pais": cruda.get("country") or "",
        "locales": locales,
        "locales_nativos": nativos,
        "pro": bool(cruda.get("is_pro")),
        "publica": bool(cruda.get("is_public", True)),
    }


def _descargar_voces():
    api_key = motor.cargar_api_key()
    cabeceras = {"X-API-Key": api_key, "Cartesia-Version": motor.API_VERSION}
    fichas, cursor = [], None
    vistas = set()
    # el endpoint pagina de 100 en 100; el catalogo publico pasa de 600 voces
    for _ in range(40):
        url = f"{API_VOCES}?limit=100"
        if cursor:
            url += f"&starting_after={cursor}"
        respuesta = requests.get(url, headers=cabeceras, timeout=60)
        if respuesta.status_code != 200:
            raise RuntimeError(f"Cartesia /voices HTTP {respuesta.status_code}: "
                               f"{respuesta.text[:200]}")
        datos = respuesta.json()
        for cruda in datos.get("data", []):
            ficha = _ficha_voz(cruda)
            if ficha["id"] and ficha["id"] not in vistas:
                vistas.add(ficha["id"])
                fichas.append(ficha)
        if not datos.get("has_more"):
            break
        cursor = datos.get("next_page")
        if not cursor:
            break
    return fichas


def _nativa_en(ficha, clave):
    if (ficha.get("idioma") or "").lower() == clave:
        return True
    return any(str(l).lower().startswith(clave + "-")
               for l in ficha.get("locales_nativos", []))


def _filtrar_idioma(fichas, idioma, solo_nativas=False):
    """Voces que pueden narrar en ese idioma, las nativas primero.

    Sonic es multilingue: una voz etiquetada en ingles puede leer espanol, pero
    con acento. Se marcan con "nativa" y se ordenan detras en vez de esconderlas,
    que a veces ese acento es justo lo que se busca.
    """
    if not idioma:
        for ficha in fichas:
            ficha["nativa"] = True
        return fichas
    clave = str(idioma).strip().lower()
    elegidas = []
    for ficha in fichas:
        # UNA VOZ PROPIA (clonada en la cuenta) SIEMPRE ENTRA. Llega sin
        # `locales`, asi que el filtro de nativas la tiraba: la voz que el
        # canal se ha clonado era justo la que no salia en la lista
        # (02-09-2026). Cuenta como nativa de su idioma, o de cualquiera si
        # no declara ninguno.
        propia = not ficha.get("publica", True)
        if propia:
            declarado = (ficha.get("idioma") or "").lower()
            if declarado and declarado != clave:
                continue
            ficha["nativa"] = True
            elegidas.append(ficha)
            continue
        nativa = _nativa_en(ficha, clave)
        habla = nativa or any(str(l).lower().startswith(clave + "-")
                              for l in ficha.get("locales", []))
        if not habla or (solo_nativas and not nativa):
            continue
        ficha["nativa"] = nativa
        elegidas.append(ficha)
    # las propias delante: son pocas y son las que se buscan
    elegidas.sort(key=lambda f: (f.get("publica", True), not f["nativa"], f["nombre"]))
    return elegidas


def _huella_clave():
    """Una huella de la clave de Cartesia en uso, o "" si no hay. -> str

    LA HUELLA, NUNCA LA CLAVE: esto acaba escrito en un fichero de cache que no
    es un secreto. Doce caracteres de un sha256 bastan para saber si la clave es
    OTRA, que es lo unico que hay que saber.
    """
    try:
        clave = motor.cargar_api_key()
    except BaseException:                                       # noqa: BLE001
        # cargar_api_key levanta SystemExit cuando no hay clave configurada, y
        # aqui eso no es un fallo: es "no se puede saber", y entonces la huella
        # simplemente no opina sobre el cache.
        return ""
    return hashlib.sha256(str(clave).encode("utf-8")).hexdigest()[:12]


def _hay_clave():
    """Si esta maquina puede hablar con Cartesia. -> bool

    Se pregunta al MOTOR, que es quien sabe de donde puede salir la clave (el
    entorno, el almacen que escribe Configuracion, un .env), y se traga su
    SystemExit: esta escrito como CLI y aborta cuando no la encuentra.
    """
    try:
        return bool(comun.cargar_motor("voz_cartesia", "voz.py").cargar_api_key())
    except BaseException:                                     # noqa: BLE001
        return False


def listar_voces(idioma=None, refrescar=False, solo_nativas=False):
    """Catalogo de voces de Cartesia, cacheado en disco.

    El catalogo cambia poco y son varias paginas de red: se guarda en
    cache/voces_cartesia.json y se refresca solo si caduca o si se pide.

    EL CACHE SABE CON QUE CLAVE SE BAJO (06-09-2026), y sin eso el dia que se
    cambia de cuenta de Cartesia la pantalla miente durante una semana: se puso
    la clave de la cuenta donde vive la voz clonada del canal, y el desplegable
    siguio diciendo «no hay voces clonadas en esta cuenta» porque el catalogo
    cacheado --934 voces bajadas con la clave anterior-- todavia estaba dentro
    de sus siete dias. No fallaba nada y no habia nada que mirar: por eso se
    tarda en encontrarlo.

    Se guarda la HUELLA de la clave, no la clave. Un cache de antes de esta
    fecha no la lleva, asi que se refresca una vez y ya la tiene.
    """
    cache = None
    if os.path.exists(RUTA_CACHE_VOCES):
        try:
            with open(RUTA_CACHE_VOCES, "r", encoding="utf-8") as fh:
                cache = json.load(fh)
        except ValueError:
            cache = None

    huella = _huella_clave()
    fresca = False
    if isinstance(cache, dict) and cache.get("voces"):
        edad = time.time() - float(cache.get("epoch", 0))
        fresca = edad < DIAS_CACHE_VOCES * 86400
        # Si no se puede saber que clave hay (no hay ninguna configurada), la
        # huella no opina: lo cacheado es mejor que nada.
        if huella and cache.get("clave") != huella:
            fresca = False

    if not refrescar and fresca:
        return _filtrar_idioma(copy.deepcopy(cache["voces"]), idioma, solo_nativas)

    if simulado():
        # sin red en modo simulado: lo que haya cacheado, y si no el minimo util
        fichas = cache["voces"] if isinstance(cache, dict) and cache.get("voces") \
            else copy.deepcopy(VOCES_BASE)
        return _filtrar_idioma(copy.deepcopy(fichas), idioma)

    # SIN CLAVE NO SE PIDE NADA, y se devuelve el minimo util en vez de fallar.
    # Es el estado de una instalacion recien puesta: nadie ha entrado todavia en
    # Configuracion. `voz.cargar_api_key` esta escrito como CLI y aborta con
    # SystemExit, que NO es un `Exception`, asi que se colaba por debajo del
    # try de abajo, subia entera por la ruta de la API y salia como un 500 sin
    # texto -- con la pantalla diciendo «cargando tus voces...» para siempre.
    if not _hay_clave():
        fichas = (cache["voces"] if isinstance(cache, dict) and cache.get("voces")
                  else copy.deepcopy(VOCES_BASE))
        return _filtrar_idioma(copy.deepcopy(fichas), idioma)

    try:
        fichas = _descargar_voces()
    except BaseException:                                     # noqa: BLE001
        if isinstance(cache, dict) and cache.get("voces"):
            return _filtrar_idioma(copy.deepcopy(cache["voces"]), idioma, solo_nativas)
        raise

    os.makedirs(RUTA_CACHE, exist_ok=True)
    with open(RUTA_CACHE_VOCES, "w", encoding="utf-8") as fh:
        json.dump({"epoch": time.time(), "fecha": time.strftime("%Y-%m-%dT%H:%M:%S"),
                   "clave": huella, "voces": fichas}, fh, ensure_ascii=False,
                  indent=2)
    return _filtrar_idioma(copy.deepcopy(fichas), idioma, solo_nativas)


if __name__ == "__main__":
    import argparse

    sys.path.insert(0, RAIZ_ESTUDIO)
    from nucleo.proyecto import Proyecto  # noqa: E402

    parser = argparse.ArgumentParser(description="Paso 4: voz")
    parser.add_argument("--proyecto", help="carpeta del proyecto")
    parser.add_argument("--preset", default=presets_voz.POR_DEFECTO)
    parser.add_argument("--voz")
    parser.add_argument("--previsualizar", type=float, default=0.0,
                        help="sintetiza solo N segundos")
    parser.add_argument("--voces", action="store_true",
                        help="lista el catalogo de voces y sale")
    parser.add_argument("--idioma", default="es")
    parser.add_argument("--refrescar", action="store_true")
    args = parser.parse_args()

    if args.voces:
        for ficha in listar_voces(args.idioma, args.refrescar):
            print(f"{ficha['id']}  {ficha['nombre']}  [{ficha['idioma']}] "
                  f"{ficha['descripcion'][:60]}")
        raise SystemExit(0)

    if not args.proyecto:
        raise SystemExit("hace falta --proyecto (o --voces)")
    proyecto_cli = Proyecto(args.proyecto)
    params_cli = {"preset": args.preset, "idioma": args.idioma}
    if args.voz:
        params_cli["voz_id"] = args.voz

    def traza(valor, mensaje=""):
        if mensaje:
            print(f"[{valor * 100:5.1f}%] {mensaje}")
        return valor

    if args.previsualizar:
        print(previsualizar(proyecto_cli, params_cli, args.previsualizar))
    else:
        print(json.dumps({k: v for k, v in ejecutar(proyecto_cli, params_cli, traza).items()
                          if k != "palabras"}, ensure_ascii=False, indent=2))


# ------------------------------------------------------ regrabar una seccion
#
# El problema que resuelve: el TTS tartamudea en un sitio y hoy la unica salida
# es volver a pagar y regrabar el video entero. Con las secciones se regraba
# solo la que falla.
#
# Y va con MICROCAMBIO, que es la mitad que no da ninguna API: repetir la misma
# entrada palabra por palabra puede volver a tartamudear, porque es la misma
# entrada. Reescribir una frase diciendo lo mismo cambia la entrada y esquiva el
# fallo. Lo que se reescriba viaja al guion, que es gratis: es la misma
# informacion.

#: POR QUE se reescribe, que no siempre es lo mismo y cambia lo que hay que
#: hacer. Con la toma ya grabada, el motivo es que la voz se traba y hay que
#: DECIR LO MISMO con otras palabras; sin toma, el motivo es que quien escribe
#: quiere otra cosa, y ahi cambiar lo que dice es justo lo que se pide.
MOTIVO_TTS = ("El motivo no es que esten mal: es que el sintetizador de voz ha "
              "fallado al locutarlos (se traba, repite una silaba) y repetir la "
              "misma entrada palabra por palabra volveria a fallar. Lo que hace "
              "falta es que el texto DIGA LO MISMO con otras palabras en la zona "
              "del problema. Mismo significado, longitud parecida.")
MOTIVO_EDITOR = ("El motivo es que quien escribe el video quiere otra cosa en "
                 "esa parte. Haz lo que pide y nada mas: los demas bloques del "
                 "guion no los ves, asi que lo que este bloque dice tiene que "
                 "seguir encajando con lo que va antes y despues.")

INSTRUCCION_MICROCAMBIO = """\
Eres el guionista de un documental narrado en off.

Reescribe estos bloques del guion CAMBIANDO LO MINIMO. {motivo}

BLOQUES (id y texto):
{bloques}

LO QUE PIDE QUIEN REVISA:
{peticion}

Reglas:
- Devuelve los MISMOS ids, todos, en el mismo orden.
- Cambia solo lo que haga falta para lo que se pide, y solo donde haga falta.
  El resto, palabra por palabra igual.
- Mismos hechos, mismas cifras y mismos nombres propios.
- Conserva las anotaciones de voz (<break/>, <speed/>, <spell>) y su sitio.
- TODO CON LETRAS: ni un digito ni un simbolo.
- Responde SOLO con este JSON: {{"bloques": [{{"id": "B00X", "texto": "..."}}]}}
"""


def _pcm_de(wav):
    return wav[44:]


def reescribir_bloques(bloques, ids, peticion, ajuste=None, cwd=None,
                       motivo=None):
    """Reescribe esos bloques por prompt, cambiando lo minimo. -> [bloques]

    ESTA APARTE DE `regrabar_seccion` porque se pide en DOS momentos distintos y
    solo uno de ellos tiene audio: antes de grabar, «cambia esta frase» es
    reescribir y ya; con la toma hecha, es reescribir Y regrabar. Un solo
    cuerpo y dos llamadas -- con dos cuerpos, el prompt de uno se queda viejo.
    """
    dentro = set(ids or [])
    objetivo = [b for b in bloques if b.get("id") in dentro]
    if not objetivo or not str(peticion or "").strip():
        return list(bloques)
    instruccion = INSTRUCCION_MICROCAMBIO.format(
        motivo=motivo or MOTIVO_TTS,
        bloques="\n".join(f'{b["id"]}: {b["texto"]}' for b in objetivo),
        peticion=" ".join(str(peticion).split()))
    por_fase = cli_claude.por_defecto_de("revision_audio")
    ajuste = ajuste or {"modelo": por_fase["modelo"],
                        "esfuerzo": por_fase["esfuerzo"]}
    texto, _sobre = cli_claude.ejecutar(
        instruccion, modelo=ajuste["modelo"], esfuerzo=ajuste["esfuerzo"],
        cwd=cwd, base_tiempo_s=300,
        sistema="Responde solo con el objeto JSON pedido.",
        herramientas_vetadas=("Bash", "Read", "Write", "Edit", "Glob",
                              "Grep", "WebFetch", "WebSearch", "Task"),
        extra=["--no-session-persistence"], para="el microcambio")
    crudo = comun.extraer_json(texto, "el microcambio")
    por_id = {str(b.get("id") or "").upper():
              marcas_tts.sanear(" ".join(str(b.get("texto") or "").split()))
              for b in (crudo.get("bloques") or []) if b.get("texto")}
    salida = []
    for bloque in bloques:
        ficha = dict(bloque)
        if ficha.get("id") in dentro and por_id.get(ficha.get("id")):
            ficha["texto"] = por_id[ficha["id"]]
        salida.append(ficha)
    return salida


def _igual_que_grabado(texto, grabado):
    """Si un texto dice lo mismo que lo que se grabo, contado como se MANDA."""
    def forma(t):
        return " ".join(marcas_tts.sanear(" ".join(str(t or "").split())).split())
    return forma(texto) == forma(grabado)


def plan_regrabado(meta, efectivos, seccion_pedida=None):
    """Que secciones hay que regrabar para que la toma diga el guion de ahora.

    `meta` es el audio_meta de la toma activa; `efectivos`, el guion como esta
    AHORA (`cargar_guion`: version activa + lo escrito a mano + lo añadido).

    Devuelve:
      secciones   [{"id","bloques"}] con los bloques de AHORA: un añadido entra
                  en la seccion del bloque grabado que tiene delante (o en la
                  primera, si va al principio); uno quitado sale de la suya.
      cambiados   {seccion: [bloques que no dicen lo grabado, nuevos o quitados]}
      pendientes  las secciones con algo en `cambiados`, en orden de toma
      orden       la pedida primero y despues el resto de pendientes
      quitados    bloques grabados que el guion ya no tiene
      grabados    {bloque: texto grabado}

    POR QUE TODAS LAS PENDIENTES Y NO SOLO LA PEDIDA. Regrabar una sola deja a
    la voz al dia con el guion de ahora -- su firma lo incluye entero --
    mientras otra seccion sigue sonando a lo de antes: la etiqueta diria
    «listo» y la frase editada no llegaria nunca al video. Grabar lo pendiente
    de una vez es la unica forma de que «listo» sea verdad.
    """
    grabados = {str(b.get("id")): b.get("texto") or ""
                for b in (meta.get("bloques") or []) if b.get("id")}
    secciones = [{"id": s["id"], "bloques": list(s.get("bloques") or [])}
                 for s in (meta.get("secciones") or []) if s.get("id")]
    if not secciones:
        raise RuntimeError("la toma no está partida en secciones: hay que "
                           "volver a generar el audio entero")
    if seccion_pedida and seccion_pedida not in {s["id"] for s in secciones}:
        raise RuntimeError(f"la toma no tiene ninguna sección {seccion_pedida!r}")
    ids = [b["id"] for b in efectivos]
    if not ids:
        raise RuntimeError("el guion no tiene bloques")
    seccion_de = {bid: s["id"] for s in secciones for bid in s["bloques"]}
    # LO QUE NO ESTA GRABADO Y NO SE SABE DONDE VA: un guion vuelto a redactar
    # entero. Ahi no hay tramo que coser, hay que grabar la toma de nuevo.
    comunes = [bid for bid in ids if bid in seccion_de]
    if not comunes:
        raise RuntimeError("el guion de ahora no comparte ningún bloque con la "
                           "toma: hay que volver a generar el audio entero")
    for indice, bid in enumerate(ids):
        if bid in seccion_de:
            continue
        previos = [x for x in ids[:indice] if x in seccion_de]
        siguientes = [x for x in ids[indice + 1:] if x in seccion_de]
        seccion_de[bid] = seccion_de[(previos or siguientes)[-1 if previos else 0]]
    quitados = [bid for bid in grabados if bid not in set(ids)]
    textos = {b["id"]: b["texto"] for b in efectivos}
    cambiados = {}
    for bid in ids:
        if bid not in grabados or not _igual_que_grabado(textos[bid], grabados[bid]):
            cambiados.setdefault(seccion_de[bid], []).append(bid)
    for bid in quitados:
        cambiados.setdefault(seccion_de[bid], []).append(bid)
    ahora = [{"id": s["id"],
              "bloques": [bid for bid in ids if seccion_de.get(bid) == s["id"]]}
             for s in secciones]
    pendientes = [s["id"] for s in secciones if s["id"] in cambiados]
    orden = ([seccion_pedida] if seccion_pedida else []) + \
        [sid for sid in pendientes if sid != seccion_pedida]
    return {"secciones": ahora, "cambiados": cambiados, "pendientes": pendientes,
            "orden": orden, "quitados": quitados, "grabados": grabados,
            "seccion_de": seccion_de}


#: Milisegundos de fundido a cada lado de una costura de «regrabar».
FUNDIDO_COSTURA_MS = 10
#: Segundos, a cada lado de la seccion, donde se busca el punto del corte. Basta
#: para recoger el arranque tardio de las marcas (~40 ms) y NO llega a la pausa:
#: buscando en todo el hueco, el corte caia a veces en el otro extremo de una
#: pausa alargada por `espaciar` y la seccion nueva salia pegada a la anterior.
VENTANA_COSTURA_S = 0.12


def _cortes_de_seccion(pcm, seccion, palabras):
    """(desde, hasta) en segundos: DONDE se corta la toma vieja para coser la nueva.

    El ruido que oyo el dueño en el «Torneo de 8» (19-10-2026): se cortaba en el
    `t_in`/`t_out` de la seccion, que son las MARCAS de sus palabras, y las
    marcas de Cartesia empiezan un poco tarde. La toma vieja conservaba asi los
    primeros 30 ms de la palabra de la seccion, y detras venia el silencio con
    el que arranca la toma nueva: un golpe de voz cortado en seco, un chasquido.
    Ahora se corta en el punto MAS TRANQUILO de la pausa de cada lado (la misma
    regla que `motor.espaciar`): entre el final de la palabra anterior y el
    principio de la seccion, y entre el final de la seccion y la siguiente.
    """
    muestras = np.frombuffer(pcm[:len(pcm) & ~1], dtype="<i2")
    t_in, t_out = float(seccion["t_in"]), float(seccion["t_out"])
    antes = [p["e"] for p in palabras if p.get("e") is not None and p["e"] <= t_in + 1e-6]
    despues = [p["s"] for p in palabras if p.get("s") is not None and p["s"] >= t_out - 1e-6]
    # hasta 0,6 s de margen a cada lado si no hay palabra vecina (principio/fin)
    fin_previo = max(antes) if antes else max(0.0, t_in - 0.6)
    inicio_siguiente = min(despues) if despues else min(len(muestras) / SR, t_out + 0.6)
    desde = t_in
    ini_ventana = max(fin_previo, t_in - VENTANA_COSTURA_S)
    if t_in - ini_ventana > 0.02:
        desde, _nivel = motor._punto_tranquilo(muestras, ini_ventana, t_in)
    hasta = t_out
    fin_ventana = min(inicio_siguiente, t_out + VENTANA_COSTURA_S)
    if fin_ventana - t_out > 0.02:
        hasta, _nivel = motor._punto_tranquilo(muestras, t_out, fin_ventana)
    return round(desde, 4), round(max(hasta, desde), 4)


def _coser_seccion(pcm, corte_ini, corte_fin, pcm_nuevo):
    """lo de antes + lo nuevo + lo de despues, con un fundido corto en cada costura.

    Sin fundido, cualquier cosa que no fuera silencio exacto en un corte (una
    respiracion, el final de una consonante) saltaba a cero de una muestra a la
    siguiente: un chasquido. Coseno de FUNDIDO_COSTURA_MS a los dos lados.
    """
    rampa = max(1, int(FUNDIDO_COSTURA_MS * SR / 1000))

    def fundir(trozo, salida, entrada):
        a = np.frombuffer(trozo[:len(trozo) & ~1], dtype="<i2").astype(np.float64)
        if not len(a):
            return trozo
        n = min(rampa, len(a))
        curva = 0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, n))
        if entrada:
            a[:n] *= curva
        if salida:
            a[-n:] *= curva[::-1]
        return np.clip(np.round(a), -32768, 32767).astype("<i2").tobytes()

    previo = fundir(pcm[:corte_ini], salida=True, entrada=False)
    nuevo = fundir(pcm_nuevo, salida=True, entrada=True) if pcm_nuevo else b""
    siguiente = fundir(pcm[corte_fin:], salida=False, entrada=True)
    return previo + nuevo + siguiente


def regrabar_seccion(bloques, seccion_id, cfg, meta, destino, peticion="",
                     ajuste=None, avisar=None, cwd=None, secciones=None):
    """Vuelve a grabar UNA seccion y la cose en la toma que ya existe.

    Devuelve (salidas, bloques_nuevos). Las salidas tienen la misma forma de
    siempre -- lista de palabras con tiempos absolutos -- porque lo que hay
    aguas abajo no puede enterarse de que esto existe.

    `secciones` ([{"id","bloques"}]) manda sobre las de la toma cuando el guion
    ha ganado o perdido bloques: los TIEMPOS de cada seccion siguen saliendo de
    la toma, que es donde esta el audio que se sustituye.
    """
    avisa = _avisador(avisar)
    grabadas = {s["id"]: s for s in (meta.get("secciones") or [])}
    if seccion_id not in grabadas:
        raise RuntimeError(f"la toma no tiene ninguna sección {seccion_id!r}")
    lista = ([{"id": s["id"], "bloques": list(s["bloques"])} for s in secciones]
             if secciones is not None else
             [{"id": s["id"], "bloques": s["bloques"]} for s in grabadas.values()])
    seccion = dict(grabadas[seccion_id])
    seccion["bloques"] = next((s["bloques"] for s in lista if s["id"] == seccion_id),
                              seccion["bloques"])
    dentro = set(seccion["bloques"])
    if seccion.get("t_in") is None:
        raise RuntimeError(f"la sección {seccion_id} no tiene audio que sustituir")

    nuevos = [dict(b) for b in bloques]
    # 1. el microcambio, si se ha pedido
    if str(peticion or "").strip():
        avisa(0.05, "reescribiendo el texto de la seccion")
        nuevos = reescribir_bloques(nuevos, dentro, peticion, ajuste=ajuste,
                                    cwd=cwd, motivo=MOTIVO_TTS)

    # 2. se graba SOLO esa seccion, en su propio contexto. Saneado como al
    # grabar la toma entera: una etiqueta mal escrita a mano Cartesia la LEE.
    nuevos = [dict(b, texto=marcas_tts.sanear(b["texto"])) if b["id"] in dentro
              else b for b in nuevos]
    # la pausa del final de cada bloque, al montaje, como en la toma entera
    pausa_de, para_voz = pausas_de_final([b for b in nuevos if b["id"] in dentro])
    # como en la toma entera: lo que se manda, como suena (pasos/pronunciacion.py)
    lista_pron = pronunciacion.con_simbolos(pronunciacion.cargar(cfg.get("idioma")),
                                            [b["texto"] for b in para_voz], cfg.get("idioma"))
    para_voz = [dict(b, texto=pronunciacion.aplicar(b["texto"], lista_pron)) for b in para_voz]
    trozo = " ".join(b["texto"].strip() for b in para_voz)

    def progreso(fraccion, mensaje=""):
        return avisa(0.35 + 0.4 * max(0.0, min(1.0, fraccion)), mensaje)

    if not trozo.strip():
        # una seccion que se ha quedado sin bloques (se quitaron todos los que
        # tenia): no se graba nada, se corta su tramo y ya
        avisa(0.35, f"{seccion_id} se queda sin texto: se quita su tramo")
        wav_nuevo, marcas_nuevas = None, []
    elif simulado():
        avisa(0.35, f"grabando {seccion_id} ({len(trozo.split())} palabras)")
        wav_nuevo, _dur, marcas_nuevas = _toma_simulada(trozo, cfg)
    else:
        avisa(0.35, f"grabando {seccion_id} ({len(trozo.split())} palabras)")
        try:
            wav_nuevo, _dur, marcas_nuevas = _toma_por_contexto(
                [trozo], cfg, progreso)
        except TomaCortada as fallo:
            if type(fallo.__cause__).__name__ == "Cancelado":
                raise fallo.__cause__ from None           # lo paraste tú (A11)
            raise
    marcas_nuevas = pronunciacion.devolver(marcas_nuevas, lista_pron)

    # 2b. EL AIRE ENTRE LOS BLOQUES DE LA SECCION. La toma entera lo recibe de
    # `motor.espaciar`; la seccion regrabada no lo recibia, y sus bloques
    # quedaban pegados entre si en mitad de un video que respira. Se estira
    # aqui, sobre el trozo nuevo y antes de coserlo.
    hueco = float(cfg.get("hueco_minimo") or 0.0)
    if wav_nuevo and len(para_voz) > 1 and (hueco > 0 or any(pausa_de.values())):
        escenas_s, reparto_s = _reparto(
            [b for b in nuevos if b["id"] in dentro], marcas_nuevas)
        for escena in escenas_s:
            escena["pausa_despues"] = (pausa_de.get(escena["id"], 0.0)
                                       * cadencia.PARTE_DE_LA_PAUSA)
        wav_nuevo, desplazamientos = motor.espaciar(
            wav_nuevo, marcas_nuevas, reparto_s, escenas_s, hueco)
        if desplazamientos:
            marcas_nuevas = [
                dict(p, s=motor.aplicar_desplazamiento(p["s"], desplazamientos),
                     e=motor.aplicar_desplazamiento(p["e"], desplazamientos))
                for p in marcas_nuevas]

    # 3. se cose: lo de antes + lo nuevo + lo de despues
    avisa(0.8, "cosiendo la toma")
    origen = os.path.join(destino, meta.get("archivo") or NOMBRE_PISTA)
    with open(origen, "rb") as fh:
        pcm = _pcm_de(fh.read())
    bytes_seg = SR * 2
    pcm_nuevo = _pcm_de(wav_nuevo) if wav_nuevo else b""
    desde, hasta = _cortes_de_seccion(pcm, seccion, meta.get("palabras") or [])
    wav = motor.wav_desde_pcm(_coser_seccion(pcm, int(round(desde * SR)) * 2,
                                             int(round(hasta * SR)) * 2, pcm_nuevo))

    # 4. las marcas: las de antes, las nuevas desplazadas, y las de despues
    #    corridas por la diferencia de duracion. Tiempos ABSOLUTOS, como siempre.
    #    `desde`/`hasta` son los cortes DE VERDAD (en la pausa), no los de las
    #    marcas: lo que queda antes y despues se mide desde ahi.
    delta = (len(pcm_nuevo) / bytes_seg) - (hasta - desde)
    palabras = []
    for p in meta.get("palabras") or []:
        if p["e"] <= desde + 1e-6:
            palabras.append(dict(p))
    for p in marcas_nuevas:
        palabras.append({"w": p["w"], "s": round(p["s"] + desde, 3),
                         "e": round(p["e"] + desde, 3)})
    for p in meta.get("palabras") or []:
        if p["s"] >= hasta - 1e-6:
            palabras.append({"w": p["w"], "s": round(p["s"] + delta, 3),
                             "e": round(p["e"] + delta, 3)})

    escenas, reparto = _reparto(nuevos, palabras)
    fichas, ordenadas = [], []
    for bloque in nuevos:
        tramo = reparto.get(bloque["id"], [])
        ordenadas.extend(tramo)
        fichas.append({"id": bloque["id"], "texto": bloque["texto"],
                       "narracion": marcas_tts.limpiar(bloque["texto"]),
                       "t_in": round(tramo[0]["s"], 3) if tramo else None,
                       "t_out": round(tramo[-1]["e"], 3) if tramo else None,
                       "palabras": len(tramo)})

    nombre = meta.get("archivo") or NOMBRE_PISTA
    with open(os.path.join(destino, nombre), "wb") as fh:
        fh.write(wav)
    salidas = dict(meta)
    salidas.update({
        "pista": os.path.join(destino, nombre), "archivo": nombre,
        "duracion": round(len(_pcm_de(wav)) / bytes_seg, 3),
        "palabras": ordenadas, "bloques": fichas,
        "secciones": _fichas_de_seccion(lista, fichas),
        "resumen": f"{seccion_id} regrabada ({len(trozo.split())} palabras)",
    })
    salidas.pop("transcript", None)
    meta_nueva = dict(salidas)
    meta_nueva["transcript"] = " ".join(b["texto"].strip() for b in nuevos)
    comun.escribir_json(os.path.join(destino, NOMBRE_META), meta_nueva)
    avisa(1.0, salidas["resumen"])
    return salidas, nuevos

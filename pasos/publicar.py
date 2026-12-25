"""PUBLICAR: los textos por red, las cuentas de cada proyecto y los envios.

Lo que el Studio hace con un video YA MONTADO para que llegue a las redes
(TikTok, Instagram Reels, YouTube y Facebook), a mano o con Upload-Post, ya o
programado en hora de Lima. Decidido por el dueño entre el 13 y el 16-10-2026
(documento `estado/redes_parrilla_publicar_2026-10-15.md` del Proyecto).

    ajustes_de(raiz, cid)            lo fijo de un proyecto: perfil, redes,
    guardar_ajustes(raiz, cid, ...)  hora, firma, hashtags, tono, IA...
    ficha(raiz, info, ajustes)       la ficha de publicar de un video
    guardar_ficha(raiz, pid, ...)    redes elegidas y textos editados a mano
    lanzar_textos(...)               Claude escribe los textos (en un hilo)
    enviar(...)                      prepara los envios y los sube (en un hilo)
    refrescar(raiz)                  pregunta a Upload-Post por lo pendiente
    cola(raiz, videos, desde, dias)  la cola y el calendario
    actualizar_metricas(...)         las cifras de lo publicado (Upload-Post)
    leer_guardadas(raiz, pids)       lo que Upload-Post ya tiene leido (gratis)
    resultados(raiz, videos, cid)    el resumen por proyecto
    periodos(raiz, videos, cid)      esta semana y este mes, frente al anterior
    lo_que_funciono(raiz, videos)    los posts que mejor fueron: para la
                                     pantalla, la Parrilla y el piloto

DONDE VIVE
----------
Todo en `<proyectos>/_sistema/publicar/`, FUERA de la carpeta de cada video, a
proposito:

  - nada de aqui entra en ninguna firma: escribir un texto para TikTok no
    puede dejar obsoleto el render (regla 1 de CLAUDE.md). Lo unico que toca
    la carpeta del video son dos REGISTROS que ya existen para eso: los
    tokens de Claude de los textos en su `coste.jsonl` (sin dolares: van
    contra la suscripcion) y una linea en su bitacora por cada envio;
  - duplicar un video no duplica sus envios (una copia que «ya esta publicada»
    en TikTok seria mentira), y copiar su carpeta a mano tampoco (R4);
  - `asvs actualizar` no lo toca: son datos, como las notas.

    _sistema/publicar/ajustes.json         {"proyectos": {cid: {...}}}
    _sistema/publicar/videos/<pid>.json    {"redes", "textos", "capitulos",
                                            "huella", "envios": [...]}

LO QUE NO SE NEGOCIA
--------------------
1. **Nada sale sin confirmacion.** La pantalla pregunta antes de enviar y el
   servidor exige `confirmado: true` (no se puede desactivar: lo pidio el
   dueño). Un piloto automatico futuro dejara los envios en «espera tu OK».
2. **Una subida no se reintenta sola.** Si Upload-Post no contesta a mitad, el
   envio queda en «comprobar»: reenviar podria publicarlo dos veces en la red
   de un cliente. Lo mismo un envio que ya esta publicado o programado en esa
   red con ese mismo MP4: repetirlo pide decirlo (`repetir`).
3. **Si una red falla, las demas siguen.** Cada red es su propio envio, con su
   estado y su enlace.
4. **La clave nunca baja a la pantalla.** Se pone en Configuracion → Publicar
   en redes (el almacen de `pasos/claves.py`, espejada en el `.env` de
   secretos como `UPLOADPOST_API_KEY`); la pantalla solo ve los cuatro
   ultimos caracteres.
"""
import datetime as dt
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import time
import uuid

try:
    from . import claves as CLAVES
    from . import cli_claude, comun
except ImportError:                                   # corriendo desde pasos/
    import claves as CLAVES
    import cli_claude
    import comun

RAIZ_ESTUDIO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import sys                                            # noqa: E402
if RAIZ_ESTUDIO not in sys.path:
    sys.path.insert(0, RAIZ_ESTUDIO)
from motores.publicar_uploadpost import cliente as UP  # noqa: E402
from motores.publicar_uploadpost import simulado as UP_SIMULADO  # noqa: E402
from motores.metricas_meta import cliente as MM                 # noqa: E402
from motores.metricas_meta import simulado as MM_SIMULADO       # noqa: E402
import publicar_seo as SEO                                     # noqa: E402
import seo_real as SR                                          # noqa: E402
import seo_canal as SC                                         # noqa: E402
import publicar_redes as RD                                    # noqa: E402
import youtube_cupo as YC                                      # noqa: E402
from nucleo.proyecto import escribir_json, leer_json  # noqa: E402

ZONA = "America/Lima"
REDES = UP.REDES
NOMBRE_RED = {"tiktok": "TikTok", "instagram": "Instagram Reels",
              "youtube": "YouTube", "facebook": "Facebook", **RD.NOMBRE}
REDES_CLASICAS = UP.REDES_CLASICAS
#: Las que tienen TÍTULO además del texto.
CON_TITULO = ("youtube", "facebook") + tuple(RD.TITULOS)

#: Clave de los ajustes de los videos que no estan en ningun proyecto.
SIN_PROYECTO = "_sin"

#: Estados de un envio. «espera_ok» es uno preparado y sin confirmar.
ESTADOS = ("espera_ok", "enviando", "programado", "publicando", "publicado",
           "fallido", "cancelado", "comprobar", "a_mano")
#: Los que todavia pueden cambiar solos (se preguntan a Upload-Post).
PENDIENTES = ("enviando", "programado", "publicando", "comprobar")
#: Los que cuentan como «ya va a salir o salio» para no repetir sin querer.
VIVOS = ("enviando", "programado", "publicando", "publicado", "comprobar", "a_mano")

#: Los textos son lo que se lee del vídeo: van con opus/medium (16-10-2026; con
#: sonnet/low salían planos). Se cambia con ESTUDIO_PUBLICAR_MODELO/_ESFUERZO.
MODELO = os.environ.get("ESTUDIO_PUBLICAR_MODELO") or "opus"
ESFUERZO = os.environ.get("ESTUDIO_PUBLICAR_ESFUERZO") or "medium"
#: Tope de UNA llamada para los textos. Sin el, opus/medium daba ~16 minutos
#: de techo y un CLI colgado dejaba la ficha «escribiendo» todo ese rato. En el
#: servidor tardan 10-20 s (17-10-2026).
TECHO_TEXTOS_S = int(os.environ.get("ESTUDIO_PUBLICAR_TECHO_S") or 240)
MAX_MATERIAL = 6000
MAX_GUION = 9000
#: Cada cuanto se puede volver a preguntar por el mismo envio, en segundos.
RESPIRO_CONSULTA_S = float(os.environ.get("ESTUDIO_PUBLICAR_RESPIRO") or 15)
#: Un envio «enviando» sin hilo vivo (el servicio se reinicio a mitad) pasa a
#: «comprobar» despues de esto.
HUERFANO_S = 900

_LOCKS = {}
_LOCK_LOCKS = threading.Lock()
_ESCRIBIENDO = {}              # pid -> {"desde", "redes"}
_ERRORES_TEXTOS = {}           # pid -> mensaje del ultimo fallo
_REDES_FALLIDAS = {}           # pid -> las redes de ese intento (para «Reintentar»)
_SUBIENDO = set()              # lotes con hilo vivo
_ULTIMA_CONSULTA = {}          # lote -> time.time()
_NO_LO_CONOCE = {}             # lote -> cuantas veces seguidas Upload-Post dijo 404
#: Tras tantas consultas seguidas en las que Upload-Post no conoce un envio (y
#: con media hora de margen desde que se creo), se da por no llegado.
VECES_NO_LO_CONOCE = 5
_ESTADO_CLAVE = {"probada": None}


class ErrorPublicar(ValueError):
    """Lo pedido no se puede hacer, con el motivo en castellano. `codigo` HTTP."""

    def __init__(self, mensaje, codigo=400):
        super().__init__(mensaje)
        self.codigo = int(codigo)


def _lock(clave):
    with _LOCK_LOCKS:
        if clave not in _LOCKS:
            _LOCKS[clave] = threading.RLock()
        return _LOCKS[clave]


def _zona():
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(ZONA)
    except Exception:                                   # noqa: BLE001
        return dt.timezone(dt.timedelta(hours=-5))      # Lima no cambia de hora


def ahora_lima():
    return dt.datetime.now(_zona()).replace(microsecond=0)


def _iso_lima(momento=None):
    return (momento or ahora_lima()).strftime("%Y-%m-%dT%H:%M:%S")


def _leer_momento(texto):
    """«2026-10-17T19:00» en hora de Lima -> datetime con zona, o None."""
    texto = str(texto or "").strip()
    if not texto:
        return None
    try:
        momento = dt.datetime.fromisoformat(texto)
    except ValueError:
        return None
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=_zona())
    return momento.astimezone(_zona())


# ------------------------------------------------------------------- ficheros

def carpeta(raiz):
    return os.path.join(raiz, "_sistema", "publicar")


def _ruta_ajustes(raiz):
    return os.path.join(carpeta(raiz), "ajustes.json")


def _ruta_video(raiz, pid):
    if not re.match(r"^[a-z0-9_]+$", str(pid or "")) or str(pid).startswith("_"):
        raise ErrorPublicar("ese vídeo no existe", 404)
    return os.path.join(carpeta(raiz), "videos", f"{pid}.json")


def _escribir(ruta, datos):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    escribir_json(ruta, datos)


def _leer_video(raiz, pid):
    """ESTRICTO, como el piloto: un fichero que está y no se entiende es un 503,
    nunca «sin envíos» (dejaría publicar otra vez lo que ya salió)."""
    try:
        datos = leer_json(_ruta_video(raiz, pid), {}, estricto=True)
        if not isinstance(datos, dict):
            raise ValueError("no trae una ficha")
    except (ValueError, OSError) as fallo:
        if isinstance(fallo, ErrorPublicar):
            raise
        raise ErrorPublicar(
            "la ficha de Publicar de este vídeo está dañada y no se sabe si ya se publicó. No se ha "
            f"tocado nada ni se manda nada: avisa para revisar _sistema/publicar/videos/{pid}.json",
            503) from None
    datos.setdefault("redes", [])
    datos.setdefault("textos", {})
    datos.setdefault("capitulos", [])
    datos.setdefault("envios", [])
    return datos


def _repasar_video(raiz, pid):
    """Como `_leer_video`, para los repasos de TODOS los vídeos: uno dañado no
    deja sin cola ni sin cifras a los demás. Trae `ilegible` y ningún envío."""
    try:
        return _leer_video(raiz, pid)
    except ErrorPublicar as fallo:
        if fallo.codigo != 503:
            raise
        return {"redes": [], "textos": {}, "capitulos": [], "envios": [], "ilegible": True}


# ---------------------------------------------------------------------- clave

def clave():
    """(clave, de donde sale). Nunca se devuelve por la API: solo el origen.

    La casilla de Configuracion la guarda en el almacen de claves
    (`pasos/claves.py`), que la espeja en el .env de secretos; una puesta a mano
    en ese .env tambien vale. `UPLOADPOST_API_KEY` en el entorno del servicio,
    la ultima."""
    try:
        bruto = CLAVES._leer_json(CLAVES.FICHERO, {}) or {}
        propia = str(((bruto.get("uploadpost") or {}).get("clave")) or "").strip()
        if propia:
            return propia, "almacen"
        guardada = str(CLAVES.leer()["uploadpost"]["clave"] or "").strip()
        if guardada:
            return guardada, "env"
    except Exception:                                   # noqa: BLE001
        pass
    entorno = str(os.environ.get("UPLOADPOST_API_KEY") or "").strip()
    if entorno:
        return entorno, "entorno"
    return "", ""


def simulado():
    """Sin Upload-Post de verdad: con ESTUDIO_UPLOADPOST_SIMULADO, o con
    ESTUDIO_SIMULAR=1, que en las suites quiere decir «ningun servicio de fuera»."""
    return bool(os.environ.get("ESTUDIO_UPLOADPOST_SIMULADO")) or _simular_todo()


def _simular_todo():
    return str(os.environ.get("ESTUDIO_SIMULAR", "")).strip().lower() in ("1", "si", "true")


def cliente(raiz=None):
    """El cliente de Upload-Post que toca: el simulado o el de verdad."""
    if simulado():
        ruta = os.environ.get("ESTUDIO_UPLOADPOST_SIMULADO") or ""
        if not ruta and raiz:
            ruta = os.path.join(carpeta(raiz), "uploadpost_simulado.json")
        return UP_SIMULADO.SimuladoUploadPost(ruta or None)
    valor, _origen = clave()
    if not valor:
        raise ErrorPublicar(
            "falta la clave de Upload-Post: ponla en Configuración → Publicar en "
            "redes (nunca en un chat). Sin clave puedes publicar a mano: copia "
            "los textos y descarga el MP4.", 409)
    return UP.ClienteUploadPost(valor)


def estado_clave():
    valor, origen = clave()
    return {"puesta": bool(valor) or simulado(), "origen": "simulado" if simulado() else origen,
            "cola": CLAVES.tapar(valor) if valor and not simulado() else "",
            "simulado": simulado(), "probada": _ESTADO_CLAVE["probada"]}


def probar_clave(raiz=None):
    try:
        r = cliente(raiz).probar()
    except UP.ErrorUploadPost as fallo:
        _ESTADO_CLAVE["probada"] = {"ok": False, "mensaje": str(fallo), "cuando": _iso_lima()}
        return dict(_ESTADO_CLAVE["probada"])
    _ESTADO_CLAVE["probada"] = {"ok": True, "mensaje": "Upload-Post acepta la clave"
                                + (f" · plan {r['plan']}" if r.get("plan") else ""),
                                "cuando": _iso_lima()}
    return dict(_ESTADO_CLAVE["probada"])


def _por_upload_post(fn, *args, **kwargs):
    """Llama al cliente y convierte su fallo en uno de los nuestros."""
    try:
        return fn(*args, **kwargs)
    except UP.ErrorUploadPost as fallo:
        raise _convertir(fallo) from None


def _convertir(fallo):
    codigo = 502 if fallo.codigo in (0, 500, 502, 503) else (
        409 if fallo.codigo in (401, 403, 429) else 400)
    return ErrorPublicar(str(fallo), codigo)


# -------------------------------------------------------------------- ajustes

AJUSTES_DEFECTO = {
    "perfil": "",                       # el perfil de Upload-Post de este proyecto
    "redes": list(REDES_CLASICAS),      # las que salen marcadas en un video nuevo
    "redes_visibles": list(REDES_CLASICAS),  # las que se enseñan en este proyecto
    "hora": "19:00",                    # hora de Lima por defecto al programar
    "firma": "",                        # se añade al final de cada texto
    "hashtags": "",                     # los fijos del proyecto
    "tono": "",                         # como escribe los textos Claude
    "marcar_ia": True,                  # avisar en cada red de que es IA
    "usar_emojis": True,                # el sí/no de antes: se lee, ver `nivel_emojis`
    "emojis": "",                       # ninguno/sobrio/normal/vistoso; "" = el de fábrica
    "emojis_marca": "",                 # los emojis propios del proyecto (su firma)
    "avisar_youtube": True,             # notificar a los suscriptores
    "subtitulos_youtube": True,         # subir la pista de subtitulos (extras-youtube)
    "privacidad_youtube": "public",
    "facebook_pagina": "",              # id de la pagina, si hay mas de una
    "cuentas": {},                      # lo ultimo que dijo Upload-Post del perfil
    "cuentas_vistas": "",
    "seguidores": {},                   # lo ultimo que dijo de cada cuenta
    "seguidores_al": "",
    "propuesta_palabras": {},           # lo que propuso Claude (publicar-seo)
}
AJUSTES_DEFECTO.update(SEO.AJUSTES_SEO)
AJUSTES_DEFECTO.update(RD.AJUSTES_REDES)
LARGOS = {"firma": 400, "hashtags": 400, "tono": 600, "perfil": 60,
          "facebook_pagina": 40}


def _clave_proyecto(cid):
    cid = str(cid or "").strip()
    return cid or SIN_PROYECTO


def ajustes_de(raiz, cid):
    datos = leer_json(_ruta_ajustes(raiz), {}) or {}
    propio = ((datos.get("proyectos") or {}).get(_clave_proyecto(cid))) or {}
    salida = json.loads(json.dumps(AJUSTES_DEFECTO))
    if isinstance(propio, dict):
        salida.update({k: v for k, v in propio.items() if k in AJUSTES_DEFECTO})
    # el nivel que vale, LEÍDO (no se escribe): `usar_emojis: False` guardado
    # es «ninguno»; sin nada, «vistoso»
    salida["emojis"] = nivel_emojis(propio if isinstance(propio, dict) else {})
    salida["usar_emojis"] = salida["emojis"] != "ninguno"
    return salida


def todos_los_ajustes(raiz):
    datos = leer_json(_ruta_ajustes(raiz), {}) or {}
    return {k: ajustes_de(raiz, k) for k in (datos.get("proyectos") or {})}


def _validar_ajustes(cambios):
    limpios = {}
    for k, v in (cambios or {}).items():
        if k not in AJUSTES_DEFECTO or k in ("cuentas", "cuentas_vistas",
                                             "seguidores", "seguidores_al",
                                             "propuesta_palabras"):
            continue
        if k in SEO.AJUSTES_SEO:
            try:
                limpios[k] = SEO.validar(k, v)
            except SEO.ErrorSeo as fallo:
                raise ErrorPublicar(str(fallo)) from None
            continue
        if k in RD.AJUSTES_REDES:
            try:
                limpios[k] = RD.validar(k, v)
            except RD.ErrorRedes as fallo:
                raise ErrorPublicar(str(fallo)) from None
            continue
        if k in ("marcar_ia", "avisar_youtube", "usar_emojis", "subtitulos_youtube"):
            if not isinstance(v, bool):
                raise ErrorPublicar(f"«{k}» es sí o no")
            limpios[k] = v
            if k == "usar_emojis" and "emojis" not in (cambios or {}):
                # el sí/no de antes, dicho a mano: manda sobre el nivel guardado
                limpios["emojis"] = NIVEL_EMOJIS_DEFECTO if v else "ninguno"
        elif k == "emojis":
            if v not in NIVELES_EMOJIS:
                raise ErrorPublicar("los emojis van: " + ", ".join(NIVELES_EMOJIS))
            limpios[k] = v
        elif k == "emojis_marca":
            limpios[k] = limpiar_emojis_marca(v)
        elif k in ("redes", "redes_visibles"):
            if not isinstance(v, list) or any(r not in REDES for r in v):
                raise ErrorPublicar("las redes son: " + ", ".join(REDES))
            if k == "redes_visibles" and not v:
                raise ErrorPublicar("deja al menos una red en «Redes de este proyecto»")
            limpios[k] = [r for r in REDES if r in v]
        elif k == "hora":
            if not isinstance(v, str) or not re.match(r"^([01]\d|2[0-3]):[0-5]\d$", v):
                raise ErrorPublicar("la hora va como 19:00")
            limpios[k] = v
        elif k == "privacidad_youtube":
            if v not in ("public", "unlisted", "private"):
                raise ErrorPublicar("en YouTube: public, unlisted o private")
            limpios[k] = v
        else:
            if not isinstance(v, str):
                raise ErrorPublicar(f"«{k}» es un texto")
            v = v.strip()
            if len(v) > LARGOS.get(k, 400):
                raise ErrorPublicar(f"«{k}» pasa de {LARGOS.get(k, 400)} caracteres")
            if k == "perfil" and v and not re.match(r"^[A-Za-z0-9_.\- ]+$", v):
                raise ErrorPublicar("el perfil lleva letras, números, espacios, «_», «-» o «.»")
            limpios[k] = v
    return limpios


def perfil_de_otro(raiz, perfil, cid):
    """El proyecto (otro que `cid`) que ya usa ese perfil de Upload-Post, o ""."""
    perfil = norma_perfil(perfil)
    if not perfil:
        return ""
    datos = leer_json(_ruta_ajustes(raiz), {}) or {}
    for otro, ficha in (datos.get("proyectos") or {}).items():
        if otro != _clave_proyecto(cid) and isinstance(ficha, dict) \
                and norma_perfil(ficha.get("perfil")) == perfil:
            return otro
    return ""


def guardar_ajustes(raiz, cid, cambios, internos=None):
    limpios = _validar_ajustes(cambios)
    if internos:
        limpios.update(internos)
    with _lock("ajustes"):
        # UN PERFIL ES UN CLIENTE: dos proyectos con el mismo perfil publicarian
        # los videos de uno en las cuentas del otro
        if limpios.get("perfil") and perfil_de_otro(raiz, limpios["perfil"], cid):
            raise ErrorPublicar("ese perfil de Upload-Post ya es de otro proyecto: cada "
                                "cliente necesita el suyo", 409)
        datos = leer_json(_ruta_ajustes(raiz), {}) or {}
        proyectos = datos.setdefault("proyectos", {})
        propio = proyectos.setdefault(_clave_proyecto(cid), {})
        # otro perfil = otras cuentas: las vistas del anterior ya no valen
        if "perfil" in limpios and limpios["perfil"] != propio.get("perfil") \
                and "cuentas" not in limpios:
            propio["cuentas"] = {}
            propio["cuentas_vistas"] = ""
            propio["seguidores"] = {}
            propio["seguidores_al"] = ""
        # una red que se quita de «Redes de este proyecto» deja de salir marcada
        # en los videos nuevos; una que se marca por defecto pasa a verse
        if "redes_visibles" in limpios and "redes" not in limpios:
            actuales = propio.get("redes", AJUSTES_DEFECTO["redes"])
            limpios["redes"] = [r for r in actuales if r in limpios["redes_visibles"]]
        if "redes" in limpios and "redes_visibles" not in limpios:
            vistas = set(propio.get("redes_visibles", AJUSTES_DEFECTO["redes_visibles"]))
            limpios["redes_visibles"] = [r for r in REDES if r in vistas | set(limpios["redes"])]
        propio.update(limpios)
        _escribir(_ruta_ajustes(raiz), datos)
    return ajustes_de(raiz, cid)


def perfil_sugerido(cid, nombre):
    base = re.sub(r"[^a-z0-9]+", "_", str(nombre or cid or "studio").lower()).strip("_")
    return (f"studio_{base}"[:40]).strip("_") or "studio"


def recordar_cuentas(raiz, cid, cuentas):
    return guardar_ajustes(raiz, cid, {}, internos={
        "cuentas": cuentas or {}, "cuentas_vistas": _iso_lima()})


# ------------------------------------------------- los perfiles de Upload-Post
#
# Lo que salio en el servidor (16-10-2026): «Crear perfil» mandaba el cuerpo
# vacio, con el plan gratis lleno (2/2) Upload-Post decia «You have reached the
# limit of 2 profiles» aunque el perfil escrito YA existia alli, y «Ver cuentas»
# comparaba el nombre con == y daba por inexistente «Suyu» guardado como «suyu».
# Ahora: se lista antes de crear, se compara sin mayusculas ni espacios, y lo
# que exista se ADOPTA (con su nombre exacto de alli) en vez de crearse.

_PLAN_LLENO = re.compile(r"limit\s+of\s+(\d+)\s+profiles?", re.I)


def norma_perfil(nombre):
    """El nombre de un perfil para comparar: sin mayusculas ni espacios."""
    return re.sub(r"\s+", "", str(nombre or "")).lower()


def buscar_perfil(lista, nombre):
    """El perfil de `lista` (los de `cliente.perfiles()`) que es `nombre`, o None."""
    buscado = norma_perfil(nombre)
    if not buscado:
        return None
    return next((p for p in lista or [] if norma_perfil(p.get("perfil")) == buscado), None)


def mensaje_plan_lleno(n):
    return (f"Tu plan de Upload-Post ya tiene {n} perfiles; usa uno existente "
            "o mejora el plan")


def _log(evento, datos):
    """A la salida del servicio (journalctl -u as-video-studio) y a la bitacora."""
    try:
        print(f"[publicar] {evento} {json.dumps(datos, ensure_ascii=False)}",
              file=sys.stderr, flush=True)
    except (OSError, ValueError):
        pass
    try:
        from nucleo.bitacora import anotar_global
        anotar_global(f"publicar_{evento}", datos)
    except Exception:  # noqa: BLE001 - la bitacora nunca tumba una peticion
        pass


def _redes_conectadas(cuentas):
    return [r for r in REDES if isinstance((cuentas or {}).get(r), dict)]


def perfiles_de_la_cuenta(raiz, cid):
    """Los perfiles que hay de verdad en Upload-Post, para el desplegable:
    {perfiles: [{perfil, redes, de_otro, propio}], limite, plan}. `de_otro` es
    el proyecto de aqui que ya lo usa (no se puede elegir)."""
    lista = _por_upload_post(cliente(raiz).perfiles)
    _log("perfiles_vistos", {"proyecto": _clave_proyecto(cid),
                             "nombres": [p["perfil"] for p in lista["perfiles"]]})
    propio = norma_perfil(ajustes_de(raiz, cid).get("perfil"))
    salida = []
    for p in lista["perfiles"]:
        salida.append({"perfil": p["perfil"], "redes": _redes_conectadas(p["cuentas"]),
                       "de_otro": perfil_de_otro(raiz, p["perfil"], cid),
                       "propio": bool(propio) and norma_perfil(p["perfil"]) == propio})
    return {"perfiles": salida, "limite": lista.get("limite"), "plan": lista.get("plan") or ""}


def usar_perfil(raiz, cid, perfil, crear=True):
    """Apunta `perfil` como el de este proyecto: si ya existe en Upload-Post (sin
    mirar mayusculas ni espacios) lo adopta con su nombre exacto y sus cuentas;
    si no, y `crear`, lo crea. Devuelve (ajustes, "adoptado"|"creado")."""
    perfil = _validar_ajustes({"perfil": perfil}).get("perfil") or ""
    if not perfil:
        raise ErrorPublicar("escribe el nombre del perfil de Upload-Post")
    cli = cliente(raiz)
    lista = None
    try:
        lista = cli.perfiles()
    except UP.ErrorUploadPost as fallo:
        if fallo.codigo in (401, 403):
            raise ErrorPublicar(str(fallo), 409) from None
        # sin lista se intenta crear igual: un 409 de alli dira si ya existia
    if lista is not None:
        _log("perfiles_vistos", {"proyecto": _clave_proyecto(cid), "buscado": perfil,
                                 "nombres": [p["perfil"] for p in lista["perfiles"]]})
        hallado = buscar_perfil(lista["perfiles"], perfil)
        if hallado:
            if perfil_de_otro(raiz, hallado["perfil"], cid):
                raise ErrorPublicar("ese perfil de Upload-Post ya es de otro proyecto: "
                                    "elige otro para este", 409)
            return guardar_ajustes(raiz, cid, {"perfil": hallado["perfil"]}, internos={
                "cuentas": hallado["cuentas"], "cuentas_vistas": _iso_lima()}), "adoptado"
        if not crear:
            raise ErrorPublicar(f"Upload-Post no tiene ningún perfil «{perfil}»: elige uno "
                                "de la lista o pulsa «Crear perfil»", 404)
        limite = lista.get("limite")
        if isinstance(limite, int) and limite > 0 and len(lista["perfiles"]) >= limite:
            raise ErrorPublicar(mensaje_plan_lleno(len(lista["perfiles"])), 409)
    elif not crear:
        raise ErrorPublicar("no he podido pedir la lista de perfiles a Upload-Post; "
                            "prueba otra vez en un momento", 502)
    if perfil_de_otro(raiz, perfil, cid):
        raise ErrorPublicar("ese perfil de Upload-Post ya es de otro proyecto: "
                            "escribe otro nombre para este", 409)
    try:
        hecho = cli.crear_perfil(perfil)
    except UP.ErrorUploadPost as fallo:
        lleno = _PLAN_LLENO.search(str(fallo))
        if lleno:
            raise ErrorPublicar(mensaje_plan_lleno(lleno.group(1)), 409) from None
        if fallo.codigo != 409:
            raise _convertir(fallo) from None
        # ya existia alli (y la lista no lo traia): sus cuentas, con «Ver cuentas»
        return guardar_ajustes(raiz, cid, {"perfil": perfil}, internos={
            "cuentas": {}, "cuentas_vistas": ""}), "adoptado"
    _log("perfil_creado", {"proyecto": _clave_proyecto(cid), "perfil": hecho["perfil"]})
    return guardar_ajustes(raiz, cid, {"perfil": hecho["perfil"]}, internos={
        "cuentas": hecho["cuentas"], "cuentas_vistas": _iso_lima()}), "creado"


def ver_cuentas(raiz, cid):
    """Pregunta a Upload-Post por las cuentas del perfil del proyecto. Si alli
    se escribe distinto (mayusculas), se apunta el nombre de alli."""
    ajustes = ajustes_de(raiz, cid)
    if not ajustes.get("perfil"):
        raise ErrorPublicar("este proyecto todavía no tiene perfil de Upload-Post", 409)
    lista = _por_upload_post(cliente(raiz).perfiles)
    nombres = [p["perfil"] for p in lista["perfiles"]]
    _log("ver_cuentas", {"proyecto": _clave_proyecto(cid), "buscado": ajustes["perfil"],
                         "nombres": nombres})
    propio = buscar_perfil(lista["perfiles"], ajustes["perfil"])
    if propio is None:
        return {"existe": False, "ajustes": ajustes}
    if propio["perfil"] != ajustes["perfil"]:
        return {"existe": True, "ajustes": guardar_ajustes(
            raiz, cid, {"perfil": propio["perfil"]},
            internos={"cuentas": propio["cuentas"], "cuentas_vistas": _iso_lima()})}
    return {"existe": True, "ajustes": recordar_cuentas(raiz, cid, propio["cuentas"])}


# ---------------------------------------------------------------- el video

def medir_mp4(ruta):
    """{duracion, ancho, alto} del MP4 con ffprobe, o {} si no se puede."""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe or not ruta or not os.path.isfile(ruta):
        return {}
    try:
        salida = subprocess.run(
            [ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=width,height:format=duration", "-of", "json", ruta],
            capture_output=True, text=True, timeout=20, check=False).stdout
        datos = json.loads(salida or "{}")
    except (OSError, ValueError, subprocess.SubprocessError):
        return {}
    flujo = (datos.get("streams") or [{}])[0]
    try:
        return {"duracion": round(float((datos.get("format") or {}).get("duration") or 0), 2),
                "ancho": int(flujo.get("width") or 0), "alto": int(flujo.get("height") or 0)}
    except (TypeError, ValueError):
        return {}


def huella_mp4(ruta):
    try:
        info = os.stat(ruta)
    except OSError:
        return ""
    return hashlib.sha256(f"{info.st_size}:{int(info.st_mtime)}".encode()).hexdigest()[:12]


def huella_origen(info):
    """De qué salen los textos: el guion final y el MP4. Si cambia, la ficha
    queda «desactualizada» (los textos hablan de otro vídeo)."""
    trozos = [b.get("texto", "") for b in (info.get("guion") or [])]
    trozos += [str(info.get("mp4_huella") or ""), str(round(float(info.get("duracion_s") or 0)))]
    return hashlib.sha256("\n".join(trozos).encode("utf-8")).hexdigest()[:16]


#: SHORT O VÍDEO NORMAL EN YOUTUBE (20-10-2026: en Publicar no había
#: diferencia). Quien decide es YouTube, por las MEDIDAS del fichero: vertical
#: (o cuadrado) y de hasta 3 minutos sale en Shorts; lo demás, como vídeo. No
#: hay ningún campo de Upload-Post que lo fuerce (docs de /api/upload, 20-10).
#: Lo que sí cambia aquí es CÓMO se publica: un Short lleva «#Shorts» en el
#: título, textos más cortos y ningún capítulo; un vídeo normal, capítulos y
#: una descripción para el buscador. `youtube_formato` de la ficha: «auto»
#: (lo que digan las medidas), «short» o «video»; solo se puede elegir en un
#: vídeo vertical, que es el único caso dudoso.
FORMATOS_YOUTUBE = ("auto", "short", "video")
SHORT_MAX_S = 180
MARCA_SHORT = "#Shorts"


def encaje(red, formato, duracion, youtube=None):
    """Si el vídeo encaja en la red y cómo sale. -> {tipo, nivel, texto}

    `nivel`: ok (sale como debe), aviso (sale, pero no como se espera) o error
    (la red no lo acepta: no se deja enviar). En YouTube, además: `puede_elegir`
    (es vertical: Short o vídeo es una decisión) y `eleccion` (`youtube`, el
    `youtube_formato` de la ficha)."""
    d = float(duracion or 0)
    vertical = formato == "vertical"
    if red == "youtube":
        return _encaje_youtube(vertical, d, youtube)
    if red == "tiktok":
        if d > 600:
            return {"tipo": "", "nivel": "error",
                    "texto": "TikTok no acepta por API vídeos de más de 10 minutos"}
        if not vertical:
            return {"tipo": "vídeo", "nivel": "aviso",
                    "texto": "es horizontal: en TikTok se verá pequeño, con bandas"}
        return {"tipo": "vídeo vertical", "nivel": "ok", "texto": ""}
    if red == "instagram":
        if d > 900:
            return {"tipo": "", "nivel": "error",
                    "texto": "Instagram no acepta Reels de más de 15 minutos"}
        if not vertical:
            return {"tipo": "Reel", "nivel": "aviso",
                    "texto": "es horizontal: como Reel se verá pequeño, con bandas"}
        if d > 180:
            return {"tipo": "Reel", "nivel": "aviso",
                    "texto": "pasa de 3 minutos: Instagram lo enseña poco a quien no te sigue"}
        return {"tipo": "Reel", "nivel": "ok", "texto": ""}
    if red == "facebook":
        if vertical and d <= 90:
            return {"tipo": "Reel", "nivel": "ok", "texto": ""}
        return {"tipo": "vídeo", "nivel": "aviso" if vertical else "ok",
                "texto": "pasa de 90 s: sale como vídeo, no como Reel" if vertical else ""}
    if red in RD.REDES:
        return RD.encaje(red, formato, duracion)
    return {"tipo": "", "nivel": "error", "texto": "red desconocida"}


def _encaje_youtube(vertical, d, eleccion):
    eleccion = eleccion if eleccion in FORMATOS_YOUTUBE else "auto"
    base = {"puede_elegir": vertical, "eleccion": eleccion if vertical else "auto"}
    if not vertical:
        texto = ("es horizontal: YouTube no hace Shorts horizontales, sale como vídeo normal"
                 if eleccion == "short" else "")
        return dict(base, tipo="vídeo", nivel="aviso" if texto else "ok", texto=texto)
    corto = d <= SHORT_MAX_S
    if eleccion == "video":
        return dict(base, tipo="vídeo", nivel="aviso" if corto else "ok",
                    texto=("lo eliges como vídeo normal (sin #Shorts y con capítulos), pero YouTube "
                           "decide por las medidas: un vertical de hasta 3 minutos suele salir "
                           "igualmente en Shorts") if corto else "")
    if eleccion == "short" and not corto:
        return dict(base, tipo="Short", nivel="aviso",
                    texto="pasa de 3 minutos: YouTube lo publicará como vídeo normal aunque lleve "
                          "#Shorts; recórtalo a 3 minutos para que salga en Shorts")
    if corto:
        return dict(base, tipo="Short", nivel="ok", texto="")
    return dict(base, tipo="vídeo", nivel="aviso",
                texto="vertical de más de 3 minutos: no sale como Short, sino como vídeo normal "
                      "(puedes elegir tratarlo como Short)")


def encaje_de(red, info, datos_video=None):
    """`encaje` con lo elegido en la ficha del vídeo (Short o vídeo en YouTube)."""
    return encaje(red, (info or {}).get("formato"), (info or {}).get("duracion_s"),
                  (datos_video or {}).get("youtube_formato"))


def es_short(info, datos_video=None):
    return encaje_de("youtube", info, datos_video).get("tipo") == "Short"


def _origen_escenas(escenas):
    """El segundo del plan en que EMPIEZA el MP4: el render arranca en el `t_in`
    del primer plano (`p8_render`: desfase = escenas[0]["t_in"]), asi que todo
    lo que se cuente en el reloj del plan se le resta para caer en el del video."""
    for e in escenas or []:
        if isinstance(e, dict):
            try:
                return max(0.0, float(e.get("t_in") or 0.0))
            except (TypeError, ValueError):
                return 0.0
    return 0.0


def capitulos_base(escenas, duracion, secciones=None):
    """Los capítulos posibles de YouTube: un bloque del guion, uno. Se juntan los
    de menos de 10 s (YouTube los pide así) y hacen falta tres o no hay.

    Con `secciones` (las de un guion escrito como CLASE, [{bloque, titulo}],
    rama formato-clase) el capítulo es la SECCIÓN y no el bloque: empieza en el
    primer plano de su bloque de apertura y lleva el título que le puso el
    redactor (`titulo`). Sin `secciones`, exactamente lo de siempre."""
    puntos = []
    origen = _origen_escenas(escenas)
    abren = {}
    for ficha in secciones or []:
        bid = str((ficha or {}).get("bloque") or "").strip().upper()
        if bid and bid not in abren:
            abren[bid] = " ".join(str((ficha or {}).get("titulo") or "").split())[:100]
    for e in escenas or []:
        bloque = str(((e.get("origen") or {}).get("bloque")) or "")
        try:
            t = float(e.get("t_in") or 0) - origen
        except (TypeError, ValueError):
            continue
        if abren:
            # POR SECCIONES: un capitulo nuevo solo donde abre una seccion
            # (y en el primer plano); los demas bloques siguen en el suyo
            clave = bloque.strip().upper()
            if not puntos or (clave in abren and clave not in {p["bloque"] for p in puntos}):
                puntos.append({"bloque": clave, "t": t, "titulo": abren.get(clave, ""),
                               "texto": str(e.get("narracion") or "")})
            else:
                puntos[-1]["texto"] += " " + str(e.get("narracion") or "")
            continue
        if not puntos or (bloque and bloque != puntos[-1]["bloque"]):
            puntos.append({"bloque": bloque, "t": t, "texto": str(e.get("narracion") or "")})
        else:
            puntos[-1]["texto"] += " " + str(e.get("narracion") or "")
    if not puntos:
        return []
    puntos[0]["t"] = 0.0
    juntos = []
    for p in puntos:
        if juntos and p["t"] - juntos[-1]["t"] < 10:
            juntos[-1]["texto"] += " " + p["texto"]
        else:
            juntos.append(dict(p))
    if juntos and float(duracion or 0) - juntos[-1]["t"] < 10 and len(juntos) > 1:
        ultimo = juntos.pop()
        juntos[-1]["texto"] += " " + ultimo["texto"]
    if len(juntos) < 3:
        # una clase con menos de tres secciones que valgan (cortas, o un guion
        # que no las marco bien): los capitulos de siempre, por bloques, antes
        # que ninguno
        return capitulos_base(escenas, duracion) if abren else []
    if abren:
        # en una clase, cada capitulo lleva tambien su titulo (vacio si su
        # seccion no lo trae: lo pone Claude al escribir los textos)
        return [{"t": round(p["t"]), "texto": " ".join(p["texto"].split())[:400],
                 "titulo": p.get("titulo") or ""} for p in juntos]
    return [{"t": round(p["t"]), "texto": " ".join(p["texto"].split())[:400]} for p in juntos]


def _marca_de_tiempo(segundos):
    s = int(round(float(segundos or 0)))
    h, m, s = s // 3600, (s % 3600) // 60, s % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


# ---------------------------------------------------------------- los textos

REGLAS_RED = {
    "tiktok": ("Pie de TikTok (no hay título aparte: la primera línea hace de título). "
               "CORTO: 1 a 3 líneas, máximo unos 300 caracteres antes de los hashtags. "
               "La primera línea es un gancho que para el dedo (una pregunta, un dato "
               "que sorprende, una promesa concreta). Usa las palabras clave que se "
               "DICEN en el vídeo, tal cual: TikTok busca por lo que se dice y por lo "
               "que se escribe. CTA corto y directo (comenta, guárdalo, link en bio, "
               "escríbenos). Hashtags: 3 a 5, mezclando 1-2 amplios del tema y 2-3 de "
               "nicho o de la ciudad/zona si el material la nombra."),
    "instagram": ("Pie de un Reel (no hay título aparte: la primera línea hace de "
                  "título). La PRIMERA LÍNEA es lo único que se ve sin pulsar «más»: "
                  "tiene que enganchar sola, en menos de 125 caracteres. Después, 2 a 4 "
                  "párrafos muy cortos separados por una línea en blanco, con frases "
                  "cortas que se lean de un vistazo (puedes usar viñetas con emoji). "
                  "CTA claro: guárdalo, compártelo con quien lo necesita, escríbenos por "
                  "DM, link en bio. Hashtags: 5 a 8, mezclando amplios, de nicho y "
                  "locales si el material nombra la zona."),
    "youtube": ("YouTube: TÍTULO de 40 a 70 caracteres (nunca más de 70: se corta en "
                "el móvil), buscable Y con gancho (lo de «EL TÍTULO ENGANCHA», abajo) y sin "
                "«<» ni «>». DESCRIPCIÓN pensada "
                "para el buscador: las dos primeras líneas repiten la palabra clave y "
                "resumen la promesa del vídeo (es lo que sale en los resultados); "
                "después 1 a 3 párrafos cortos con las palabras clave secundarias "
                "dichas con naturalidad. CTA: suscribirse o el enlace de la "
                "descripción. Hashtags: 3 a 5 (los tres primeros salen encima del "
                "título)."),
    "facebook": ("Facebook: TÍTULO corto (hasta 80 caracteres) con gancho (lo de «EL TÍTULO "
                 "ENGANCHA», abajo), y DESCRIPCIÓN que se "
                 "entienda SIN SONIDO (mucha gente lo ve en silencio): di en el texto "
                 "lo que pasa en el vídeo. Gancho en la primera línea, párrafos cortos "
                 "y fáciles de leer, tono cercano. CTA: enviar mensaje, llamar o "
                 "comentar. Hashtags: 2 a 4."),
}
LIMITES = {"tiktok": 2200, "instagram": 2200, "youtube": 5000, "facebook": 5000, **RD.LIMITES}
REGLAS_RED.update(RD.REGLAS)
#: Un SHORT de YouTube no se escribe como un vídeo largo (20-10-2026): el
#: título se lee encima del vídeo mientras pasa, la descripción casi no se ve.
REGLA_YOUTUBE_SHORT = (
    "YouTube SHORT (vertical de hasta 3 minutos): TÍTULO CORTO, de 30 a 60 "
    "caracteres, que se lea de un vistazo encima del vídeo, con gancho (lo de «EL "
    "TÍTULO ENGANCHA», abajo), sin «<» ni «>» y sin escribir «#Shorts» (lo pone el "
    "Studio). DESCRIPCIÓN breve: 1 a 3 líneas, la primera con la palabra clave y "
    "la promesa del vídeo; nada de capítulos ni párrafos largos. CTA corto: "
    "suscribirse o comentar. Hashtags: 3 a 5.")


#: Notas del dueño, 04-11-2026 (la prueba completa): los títulos de YouTube y
#: Facebook salían descriptivos y planos, «dicen de qué va pero no dan ganas de
#: abrirlo». Va aparte de REGLAS_RED para que la lean las redes con título y
#: no las demás.
REDES_TITULO_GANCHO = ("youtube", "facebook")
#: Segunda vuelta del mismo día: el dueño vio los títulos «igual que antes».
#: Con la frase clave ENTERA obligada al principio («paletas de colores para
#: baño sin ventana», 40 letras) al gancho le quedaban ~20 caracteres. Ahora el
#: título lleva las PALABRAS de la clave donde mejor suenen (YouTube y Facebook
#: buscan por palabras, no por la frase exacta; la frase entera va en la
#: primera línea del texto y en los hashtags) y el gancho manda.
TIPOS_TITULO = (
    ("gancho", "A · Gancho primero",
     "empieza por el PROBLEMA o una PREGUNTA de quien lo sufre y después el tema "
     "(«¿Baño sin ventana y oscuro? 💡 3 paletas de colores que lo cambian»)"),
    ("tema", "B · Tema corto + gancho",
     "el tema dicho CORTO (las 2-4 palabras que lo identifican) y detrás una "
     "CURIOSIDAD fuerte («Baño sin ventana: el color que lo hace ver más grande 🤍»)"),
    ("numero", "C · Número y beneficio",
     "un NÚMERO y un BENEFICIO concreto que el vídeo cumple («3 colores para un baño "
     "sin ventana (el 1.º da más luz) 💡»)"),
    ("mezcla", "D · Mezcla",
     "lo mejor de las tres: la combinación que más ganas dé de abrirlo para ESTE vídeo"),
)
REGLA_TITULO_GANCHO = (
    "EL TÍTULO ENGANCHA (YouTube y Facebook): tiene que dar ganas de abrir el vídeo, "
    "no solo decir de qué va. Lleva las PALABRAS de la palabra clave (no hace falta la "
    "frase entera ni al principio: basta con sus palabras con significado, dichas como "
    "suenen natural, dentro de los primeros 60 caracteres) y UN gancho sacado de lo que "
    "el vídeo enseña de verdad. Elige la forma que mejor enganche para ESTE vídeo: "
    + "; ".join(f"{n}: {d}" for _t, n, d in TIPOS_TITULO[:3]) + ". "
    "MAL, porque solo describe o repite la palabra clave con una coletilla: «Paletas de "
    "colores para baño sin ventana: cuál lo agranda». También mal: «Guía de…», «Todo "
    "sobre…», «X: tres opciones», «En este vídeo…». Sin clickbait que el vídeo no "
    "cumple, sin MAYÚSCULAS enteras y con un solo «¿?» o «¡!» como mucho. 1 o 2 emojis "
    "bien puestos (los que pida el apartado de emojis): pegados a la palabra que "
    "ilustran o cerrando el gancho, nunca en lugar de una palabra. YouTube y Facebook "
    "llevan títulos DISTINTOS (otra forma u otro gancho).")


# ------------------------------------------------------------------ los emojis
#
# Rama `textos-emojis` (20-10-2026). Pedido del dueño: «que no se vean tan
# planos; unos los hace con buenos emojis y otros no». Antes era un sí/no
# (`usar_emojis`) con rangos bajos («1 a 3») y la frase «que aporten, no que
# decoren»: Claude lo leía como permiso para no poner ninguno. Ahora hay un
# NIVEL por proyecto, los emojis de la marca, los números por red y nivel, una
# comprobación que avisa si un texto sale por debajo y «✨ Más emojis».
#
# Lo que NO se puede: emojis dibujados a medida. Las redes solo enseñan los
# emojis estándar de Unicode; lo «propio» de verdad son las COMBINACIONES
# (🎮➕🎉), la lista de emojis de la marca y, en la portada, el grafismo.

NIVELES_EMOJIS = ("ninguno", "sobrio", "normal", "vistoso")
NOMBRE_NIVEL = {"ninguno": "Ninguno", "sobrio": "Sobrio", "normal": "Normal",
                "vistoso": "Vistoso"}
NIVEL_EMOJIS_DEFECTO = "vistoso"
#: Cuántos emojis lleva el TEXTO (la descripción, sin título ni CTA) de cada
#: red, por nivel: (mínimo, máximo) para sobrio, normal y vistoso. El mínimo es
#: el que dispara el aviso de la ficha.
_TABLA_EMOJIS = {
    "tiktok": ((1, 2), (2, 4), (3, 6)),
    "instagram": ((1, 3), (3, 6), (5, 9)),
    "youtube": ((1, 2), (2, 4), (4, 8)),
    "facebook": ((1, 2), (2, 4), (4, 7)),
    "linkedin": ((0, 1), (1, 2), (2, 4)),
    "x": ((0, 1), (1, 2), (1, 3)),
    "threads": ((1, 1), (1, 3), (2, 4)),
    "pinterest": ((0, 1), (1, 2), (1, 3)),
    "bluesky": ((0, 1), (1, 2), (1, 3)),
    "discord": ((1, 2), (2, 4), (3, 6)),
    "telegram": ((1, 2), (2, 4), (3, 6)),
    "mastodon": ((0, 1), (1, 2), (1, 3)),
    "google_business": ((0, 0), (0, 1), (0, 2)),
}
#: Lo mismo para el TÍTULO, en las redes que lo tienen. YouTube con cuidado:
#: detrás de la palabra clave, nunca delante ni en lugar de ella.
_TABLA_EMOJIS_TITULO = {
    "youtube": ((0, 0), (1, 1), (1, 2)),       # 04-11: «1 o 2 emojis bien puestos»
    "facebook": ((0, 0), (1, 1), (1, 2)),
    "linkedin": ((0, 0), (0, 0), (0, 1)),
    "pinterest": ((0, 0), (0, 1), (1, 1)),
}
#: Dónde y cómo van, por red (los números salen de la tabla de arriba).
EMOJIS_RED = {
    "tiktok": "uno abriendo el gancho y otro al cerrar la línea; nunca en lugar de una palabra clave",
    "instagram": "uno abriendo el gancho, uno de viñeta en cada párrafo o beneficio y otro en el CTA",
    "youtube": ("de viñeta en cada párrafo o punto de la descripción (los del TÍTULO, "
                "detrás de la palabra clave: nunca delante ni en lugar de ella)"),
    "facebook": "uno abriendo el gancho y de viñeta en los párrafos",
    "linkedin": "sobrios, de viñeta en una lista de puntos; nada de caras ni fuegos",
    "x": "pegados a la idea, sin quitar sitio a las palabras (280 caracteres)",
    "threads": "uno en el gancho y otro al cerrar",
    "pinterest": "uno en el título y otro en el texto, de objeto o lugar",
    "bluesky": "uno en el gancho y otro al cerrar",
    "discord": "de viñeta en cada punto, como en un anuncio de comunidad",
    "telegram": "de viñeta en cada punto y uno en el CTA",
    "mastodon": "pocos y con sentido",
    "google_business": "como mucho uno o dos (📍 en la zona); es Google, no una red de ocio",
}


def _rango(tabla, red, nivel):
    if nivel not in NIVELES_EMOJIS or nivel == "ninguno":
        return (0, 0)
    fila = tabla.get(red)
    if not fila:
        return (0, 0) if tabla is _TABLA_EMOJIS_TITULO else ((1, 2), (1, 3), (2, 4))[
            NIVELES_EMOJIS.index(nivel) - 1]
    return fila[NIVELES_EMOJIS.index(nivel) - 1]


def rango_emojis(red, nivel, campo="descripcion"):
    """(mínimo, máximo) de emojis de ese campo en esa red con ese nivel."""
    if campo == "titulo":
        return _rango(_TABLA_EMOJIS_TITULO, red, nivel) if red in CON_TITULO else (0, 0)
    return _rango(_TABLA_EMOJIS, red, nivel)


def nivel_emojis(ajustes):
    """El nivel que vale para un proyecto. LEE, no escribe: un proyecto que
    guardó `usar_emojis: False` (el sí/no de antes) es «ninguno»; uno sin nada
    guardado, o con `True`, es el de fábrica («vistoso»)."""
    ajustes = ajustes if isinstance(ajustes, dict) else {}
    nivel = ajustes.get("emojis")
    if nivel in NIVELES_EMOJIS:
        return nivel
    return "ninguno" if ajustes.get("usar_emojis") is False else NIVEL_EMOJIS_DEFECTO


# Lo que es un emoji, sin `regex` ni tablas de fuera (pypi no está en todas
# las máquinas). Un emoji es UNA cosa en pantalla aunque sean varios puntos de
# código: 👍🏽 (con su tono), 👨‍👩‍👧 (unidos con ZWJ), 🇵🇪 (dos letras
# regionales), 1️⃣ (tecla) o ❤️ (con el selector de variante). Se cuentan como uno.
_ZWJ, _VS16, _VS15, _TECLA = 0x200D, 0xFE0F, 0xFE0E, 0x20E3
#: Siempre emoji (los bloques de pictogramas).
_EMOJI_SIEMPRE = ((0x1F000, 0x1F0FF), (0x1F100, 0x1F1E5), (0x1F200, 0x1F2FF),
                  (0x1F300, 0x1F5FF), (0x1F600, 0x1F64F), (0x1F680, 0x1F6FF),
                  (0x1F700, 0x1F77F), (0x1F780, 0x1F7FF), (0x1F800, 0x1F8FF),
                  (0x1F900, 0x1F9FF), (0x1FA00, 0x1FAFF), (0x2600, 0x27BF),
                  (0x2B00, 0x2BFF), (0x231A, 0x231B), (0x23E9, 0x23EC),
                  (0x23F0, 0x23F0), (0x23F3, 0x23F3), (0x25FD, 0x25FE),
                  (0x2934, 0x2935), (0x3297, 0x3297), (0x3299, 0x3299),
                  (0x3030, 0x3030), (0x303D, 0x303D), (0x24C2, 0x24C2))
#: Emoji solo con el selector de variante detrás (© ® ™ ↔ ‼ ⁉ ℹ y las flechas):
#: sin él son signos del texto.
_EMOJI_CON_VS = ((0x00A9, 0x00A9), (0x00AE, 0x00AE), (0x203C, 0x203C),
                 (0x2049, 0x2049), (0x2122, 0x2122), (0x2139, 0x2139),
                 (0x2194, 0x21FF), (0x2300, 0x23FF), (0x25A0, 0x25FF))
_REGIONAL = (0x1F1E6, 0x1F1FF)
_TONOS = (0x1F3FB, 0x1F3FF)
_ETIQUETAS = (0xE0020, 0xE007F)


def _en(cp, rangos):
    return any(a <= cp <= b for a, b in rangos)


def _modificador(cp):
    return cp in (_VS16, _VS15, _TECLA) or _TONOS[0] <= cp <= _TONOS[1] \
        or _ETIQUETAS[0] <= cp <= _ETIQUETAS[1]


def _trozos_emoji(texto):
    """[(inicio, fin)] de cada emoji del texto, contando como uno lo que se ve
    como uno (tonos, ZWJ, banderas, teclas, variantes)."""
    texto = str(texto or "")
    cps = [ord(c) for c in texto]
    trozos, i, n = [], 0, len(cps)
    while i < n:
        cp = cps[i]
        siguiente = cps[i + 1] if i + 1 < n else None
        inicio = i
        if _REGIONAL[0] <= cp <= _REGIONAL[1]:
            # una bandera son dos letras regionales; una suelta también se ve
            i += 2 if siguiente is not None and _REGIONAL[0] <= siguiente <= _REGIONAL[1] else 1
            trozos.append((inicio, i))
            continue
        tecla = cp in (0x23, 0x2A) or 0x30 <= cp <= 0x39
        if tecla:
            j = i + 1
            if j < n and cps[j] == _VS16:
                j += 1
            if j < n and cps[j] == _TECLA:
                trozos.append((inicio, j + 1))
                i = j + 1
                continue
            i += 1
            continue
        es = _en(cp, _EMOJI_SIEMPRE) or (_en(cp, _EMOJI_CON_VS) and siguiente == _VS16)
        if not es:
            i += 1
            continue
        i += 1
        while i < n:
            if _modificador(cps[i]):
                i += 1
            elif cps[i] == _ZWJ and i + 1 < n and (_en(cps[i + 1], _EMOJI_SIEMPRE)
                                                   or _en(cps[i + 1], _EMOJI_CON_VS)):
                i += 2
            else:
                break
        trozos.append((inicio, i))
    return trozos


def contar_emojis(texto):
    """Cuántos emojis se VEN en el texto (👨‍👩‍👧 es uno, 🇵🇪 es uno, 👍🏽 es uno)."""
    return len(_trozos_emoji(texto))


def medida(red, texto):
    """Lo que ocupa un texto como lo cuenta ESA red: en X un emoji o una letra
    china valen 2 (twitter-text); en Threads un emoji vale sus bytes. En las
    demás, los caracteres."""
    texto = str(texto or "")
    if red not in ("x", "threads"):
        return len(texto)
    total, desde = 0, 0
    for a, b in _trozos_emoji(texto) + [(len(texto), len(texto))]:
        suelto = texto[desde:a]
        total += (len(suelto) if red == "threads" else
                  sum(1 if _en(ord(c), _X_VALE_UNO) else 2 for c in suelto))
        total += 0 if a == b else len(texto[a:b].encode("utf-8")) if red == "threads" else 2
        desde = b
    return total


#: Los rangos que X cuenta como 1 (config v3 de twitter-text); lo demás, 2.
_X_VALE_UNO = ((0, 0x10FF), (0x2000, 0x200D), (0x2010, 0x201F), (0x2032, 0x2037))


def quitar_emojis(texto):
    """El texto sin ningún emoji (ni ZWJ ni selectores sueltos)."""
    texto = str(texto or "")
    partes, desde = [], 0
    for a, b in _trozos_emoji(texto):
        partes.append(texto[desde:a])
        desde = b
    partes.append(texto[desde:])
    return re.sub("[‍️︎⃣]", "", "".join(partes))


def _solo_palabras(texto):
    """Para comparar: sin emojis y sin espacios ni saltos de línea."""
    return re.sub(r"\s+", "", quitar_emojis(texto))


def limpiar_emojis_marca(valor):
    """La lista de emojis de la marca: solo emojis (los espacios y las comas
    separan), como mucho 12. Lo que no es un emoji es un error, no se tira."""
    if not isinstance(valor, str):
        raise ErrorPublicar("«emojis de la marca» es un texto")
    valor = valor.strip()
    if not valor:
        return ""
    if re.sub(r"[\s,;·]+", "", quitar_emojis(valor)):
        raise ErrorPublicar("en «emojis de la marca» van solo emojis (🎮 🕹️ 🎉), sin letras")
    trozos = [valor[a:b] for a, b in _trozos_emoji(valor)]
    vistos = []
    for t in trozos:
        if t not in vistos:
            vistos.append(t)
    if len(vistos) > 12:
        raise ErrorPublicar("en «emojis de la marca» caben 12 como mucho: los que sean su firma")
    return " ".join(vistos)


def bloque_emojis(ajustes, redes):
    """El trozo de la instrucción sobre los emojis, según el nivel del proyecto."""
    nivel = nivel_emojis(ajustes)
    if nivel == "ninguno":
        return "Emojis: NINGUNO (el proyecto no los quiere), ni en el título ni en el texto."
    marca = str(ajustes.get("emojis_marca") or "").strip()
    lineas = [f"EMOJIS — nivel «{NOMBRE_NIVEL[nivel]}», elegido por el proyecto:",
              "  - Elígelos por el TEMA de ESTE vídeo: los objetos, lugares, acciones y "
              "emociones que salen en el guion (🎮 consolas, 🎂 cumpleaños, 🏢 empresa, "
              "🏆 torneo, 🍕 comida…). Nada de comodines que valen para todo (✨🔥💯🚀) en "
              "cada texto: como mucho uno, y solo si encaja."]
    if nivel == "vistoso":
        lineas += [
            "  - SIEMPRE con emojis: un texto sin ellos o con menos de los pedidos está MAL.",
            "  - Título (donde lo hay): repartidos, no solo al final: al principio, ENTRE "
            "palabras (justo después de la palabra que ilustran: «Alquila consolas 🎮 para tu "
            "fiesta 🎉») o al final. NUNCA en lugar de la palabra clave ni partiéndola. En "
            "YouTube, la palabra clave va antes que cualquier emoji.",
            "  - La primera línea (el gancho) EMPIEZA con un emoji.",
            "  - Cada párrafo o beneficio empieza con su emoji de viñeta, distinto en cada "
            "uno y a juego con lo que dice (🎮 la consola, 🍿 el ambiente, 🚚 la entrega).",
            "  - Y DENTRO de las frases, no solo al principio o al final de la línea: alguno "
            "justo después de la palabra que ilustra («llevamos el simulador 🏎️ a tu casa»).",
            "  - El CTA lleva un emoji de acción (👉 📩 📲 📅).",
            "  - La ubicación o la zona, si se nombra, va con 📍.",
            "  - Cuando ayude a contar algo, COMBINA dos emojis como si fueran uno "
            "(🎮➕🎉 = fiesta gamer, 🏠➡️🎉 = la fiesta en casa, 🎂🕹️ = cumpleaños con "
            "consolas): son los emojis «propios» de este vídeo. Una o dos por texto.",
        ]
    elif nivel == "normal":
        lineas += [
            "  - El gancho lleva un emoji; si hay una lista de beneficios, cada punto con "
            "su emoji de viñeta; el CTA con uno de acción (👉 📩).",
            "  - En el título, uno al principio, entre palabras (después de la que ilustra) o "
            "al final si encaja; nunca en lugar de la palabra clave.",
            "  - Alguno puede ir dentro de la frase, justo después de la palabra que ilustra.",
            "  - Si ayuda a contar algo, una combinación de dos (🎮➕🎉).",
        ]
    else:
        lineas += ["  - Pocos y con sentido: uno en el gancho o en el CTA. El título, sin emoji."]
    if marca:
        lineas.append(f"  - Emojis de la MARCA (su firma visual): {marca}. Úsalos de preferencia "
                      "en el gancho y en el CTA de cada red, y repítelos entre redes para que "
                      "se reconozca la marca; el resto, del tema del vídeo.")
    lineas.append("  - Cuántos y dónde, por red (en el TEXTO, sin contar título ni CTA):")
    for r in redes:
        mn, mx = rango_emojis(r, nivel)
        trozo = f"    - {NOMBRE_RED[r]}: {mn} a {mx} en el texto, {EMOJIS_RED.get(r, 'pocos y con sentido')}"
        if r in CON_TITULO:
            tmn, tmx = rango_emojis(r, nivel, "titulo")
            trozo += (f"; en el título {tmn if tmn == tmx else f'{tmn} a {tmx}'}"
                      if tmx else "; el título sin emoji")
        lineas.append(trozo + ".")
    return "\n".join(lineas)


def emojis_de_ficha(textos, ajustes, redes):
    """Lo que la ficha enseña: cuántos emojis lleva cada texto y si se queda
    por debajo del nivel. NO entra en la nota SEO: es un aviso aparte."""
    nivel = nivel_emojis(ajustes)
    salida = {"nivel": nivel, "redes": {}}
    for r in redes:
        t = (textos or {}).get(r) or {}
        fila = {}
        for campo in ("titulo", "descripcion"):
            if campo == "titulo" and r not in CON_TITULO:
                continue
            valor = str(t.get(campo) or "")
            mn, mx = rango_emojis(r, nivel, campo)
            hay = contar_emojis(valor)
            fila[campo] = {"hay": hay, "minimo": mn, "maximo": mx,
                           "faltan": bool(valor.strip() and nivel != "ninguno" and hay < mn)}
        salida["redes"][r] = fila
    return salida


SISTEMA_EMOJIS = ("Eres un editor de redes sociales. Tu único trabajo aquí es AÑADIR emojis "
                  "a un texto que ya está escrito, sin tocar ni una letra de lo demás. "
                  "Contestas únicamente con el JSON pedido.")

INSTRUCCION_EMOJIS = """Añade emojis a este {campo} de {red} para que se vea más vistoso.

<video>
{tema}
</video>

<texto_para_emojis>
{texto}
</texto_para_emojis>

REGLAS (si rompes una, el Studio tira tu respuesta):
- Devuelve EXACTAMENTE el mismo texto, con las mismas palabras, en el mismo orden, con
  la misma puntuación, los mismos hashtags y los mismos saltos de línea. Solo puedes
  INSERTAR emojis (y el espacio que los separa). No quites, no cambies ni añadas
  palabras.
- Ahora lleva {hay}; déjalo con {objetivo} en total.
- Emojis del TEMA de este vídeo (objetos, lugares, acciones que salen en él), no
  comodines (✨🔥💯) en todo.{donde}{marca}
- Cuando ayude a contar algo, combina dos como si fueran uno (🎮➕🎉).

Devuelve SOLO este JSON: {{"texto": "el mismo texto con los emojis añadidos"}}
"""

MODELO_EMOJIS = os.environ.get("ESTUDIO_PUBLICAR_EMOJIS_MODELO") or "haiku"
ESFUERZO_EMOJIS = os.environ.get("ESTUDIO_PUBLICAR_EMOJIS_ESFUERZO") or "low"
#: Va en la petición, no en un hilo: detrás del proxy se corta a los 60 s.
TECHO_EMOJIS_S = int(os.environ.get("ESTUDIO_PUBLICAR_EMOJIS_TECHO_S") or 50)
_PARA_SIMULADO = ("🎮", "🎉", "📍", "👉", "🕹️", "🏆")


def comprobar_vestido(original, nuevo):
    """El texto con emojis vale si, quitando emojis y espacios, es el mismo que
    el original, y si lleva más emojis que antes. Si no, ErrorPublicar (422)."""
    nuevo = str(nuevo or "")
    if not nuevo.strip():
        raise ErrorPublicar("Claude no ha devuelto el texto: vuelve a probar", 422)
    if _solo_palabras(nuevo) != _solo_palabras(original):
        raise ErrorPublicar("Claude ha cambiado palabras del texto, no solo los emojis: no se "
                            "ha tocado nada. Vuelve a probar o añádelos a mano", 422)
    if contar_emojis(nuevo) <= contar_emojis(original):
        raise ErrorPublicar("Claude no ha añadido ningún emoji: vuelve a probar", 422)
    return nuevo


def _vestido_simulado(texto, campo, marca, raiz=None, minimo=1):
    """El doble de Claude con ESTUDIO_SIMULAR: un emoji delante de cada línea
    con letras (y en el título, al final), y al final los que falten hasta el
    mínimo pedido. Con `_emojis_cambia_palabras` en la
    carpeta de Publicar, cambia una palabra, para probar que se rechaza."""
    surtido = [marca[a:b] for a, b in _trozos_emoji(marca)] or list(_PARA_SIMULADO)
    if campo == "titulo":
        salida = f"{texto.rstrip()} {surtido[0]}"
    else:
        lineas, k = [], 0
        for linea in texto.split("\n"):
            if linea.strip() and not _trozos_emoji(linea.strip()[:4]):
                linea = f"{surtido[k % len(surtido)]} {linea}"
                k += 1
            lineas.append(linea)
        salida = "\n".join(lineas)
        while contar_emojis(salida) < max(1, minimo, contar_emojis(texto) + 1):
            salida = f"{salida} {surtido[k % len(surtido)]}"
            k += 1
    if raiz and os.path.exists(os.path.join(carpeta(raiz), "_emojis_cambia_palabras")):
        salida = salida.replace(" ", " otra ", 1)
    return json.dumps({"texto": salida}, ensure_ascii=False), {"_coste_anotado": True}


def vestir_con_emojis(raiz, info, red, campo, texto, ajustes, proyecto=None, cwd=None):
    """«✨ Más emojis»: el MISMO texto con emojis añadidos. No guarda nada: la
    pantalla lo pone en el campo y lo guarda por el camino de siempre (la
    pastilla «Guardado»). Barato a propósito: haiku, esfuerzo bajo."""
    if red not in REDES:
        raise ErrorPublicar("esa red no existe")
    if campo not in ("titulo", "descripcion") or (campo == "titulo" and red not in CON_TITULO):
        raise ErrorPublicar("«Más emojis» va con el título o con el texto")
    if texto is None:
        texto = str(((_leer_video(raiz, info["pid"])["textos"].get(red)) or {}).get(campo) or "")
    if not isinstance(texto, str):
        raise ErrorPublicar("«texto» es un texto")
    if not texto.strip():
        raise ErrorPublicar("no hay texto al que añadir emojis: escríbelo o pídeselo a Claude")
    nivel = nivel_emojis(ajustes)
    nivel = "vistoso" if nivel == "ninguno" else nivel
    hay = contar_emojis(texto)
    mn, mx = rango_emojis(red, "vistoso" if nivel == "sobrio" else nivel, campo)
    mx = max(mx, 1)
    objetivo = (f"{max(mx, hay + 1)}" if campo == "titulo" and red == "youtube"
                else f"entre {max(mn, hay + 1)} y {max(mx, hay + 2)}")
    if campo == "titulo":
        # notas del dueño, 24-10-2026: «no solo al final, también entre palabras o
        # al inicio», en el título y en el texto
        donde = ("\n- Es un TÍTULO: reparte los emojis, NO los pongas todos al final: al "
                 "principio, ENTRE palabras (justo después de la palabra que ilustran: "
                 "«Alquila consolas 🎮 para tu fiesta 🎉») y al final. Nunca en lugar de la "
                 "palabra clave ni en medio de ella."
                 + (" En YouTube, la palabra clave va antes que cualquier emoji; el último, al final."
                    if red == "youtube" else ""))
    else:
        donde = ("\n- Repártelos, NO los pongas todos al final: uno abriendo la primera "
                 "línea, uno de viñeta al empezar cada párrafo o punto, y también DENTRO de "
                 "las frases, justo después de la palabra que ilustran («llevamos el "
                 "simulador 🏎️ a tu casa»); 📍 junto a la zona si se nombra.")
    marca = str(ajustes.get("emojis_marca") or "").strip()
    tema = (f"Nombre: {info.get('nombre') or ''}\n"
            + "\n".join(f"- {b.get('texto', '')}" for b in (info.get("guion") or []))[:1500])
    instruccion = INSTRUCCION_EMOJIS.format(
        campo="título" if campo == "titulo" else "texto", red=NOMBRE_RED[red], tema=tema,
        texto=texto, hay=hay, objetivo=objetivo, donde=donde,
        marca=(f"\n- Emojis de la marca (su firma): {marca}. Usa al menos uno." if marca else ""))
    try:
        respuesta, _s = _hablar_con_claude(
            instruccion, SISTEMA_EMOJIS, proyecto, cwd, "emojis para redes",
            lambda: _vestido_simulado(texto, campo, marca, raiz, max(mn, hay + 1)),
            modelo=MODELO_EMOJIS, esfuerzo=ESFUERZO_EMOJIS, tiempo_max_s=TECHO_EMOJIS_S)
    except Exception as fallo:                              # noqa: BLE001
        _log("emojis_fallo", {"video": info["pid"], "red": red, "error": str(fallo)[:600]})
        raise ErrorPublicar(f"Claude no ha contestado: {str(fallo)[:300]}", 502) from None
    try:
        datos = comun.extraer_json(respuesta, "los emojis")
    except Exception:                                       # noqa: BLE001
        raise ErrorPublicar("Claude no ha devuelto el texto: vuelve a probar", 422) from None
    nuevo = str((datos or {}).get("texto") or "") if isinstance(datos, dict) else ""
    if texto == texto.strip():
        nuevo = nuevo.strip()
    comprobar_vestido(texto, nuevo)
    largo = LIMITES[red] if campo == "descripcion" else (
        100 if red == "youtube" else 255 if red == "facebook" else RD.TITULOS.get(red, 100))
    if len(nuevo) > largo:
        raise ErrorPublicar(f"con los emojis pasa de {largo} caracteres: quita algo antes", 422)
    _log("emojis_vestidos", {"video": info["pid"], "red": red, "campo": campo,
                             "antes": hay, "despues": contar_emojis(nuevo)})
    return {"texto": nuevo, "antes": hay, "despues": contar_emojis(nuevo)}

SISTEMA = ("Eres un redactor de redes sociales con oficio: escribes los textos con "
           "los que se publica un vídeo para que la gente pare, lo vea entero y haga "
           "algo. Escribes en el idioma del guion, con el tono pedido, con frases "
           "cortas y saltos de línea que se lean en el móvil. Cada red tiene su "
           "texto: no copies el mismo con otro formato. Nunca inventas datos "
           "(teléfonos, precios, enlaces, fechas, direcciones) que no estén en el "
           "material, y no prometes lo que el vídeo no enseña. Contestas únicamente "
           "con el JSON pedido.")

INSTRUCCION = """Este vídeo ya está montado y hay que publicarlo en: {redes}.

<video>
Nombre: {nombre}
Formato: {formato} · Duración real: {duracion}
Cómo sale en cada red: {encajes}
</video>

<encargo>
Título del encargo: {titulo}
Indicaciones: {instrucciones}
Llamadas a la acción pedidas en el vídeo: {cta}
Material (resumido):
{material}
</encargo>

<guion_final>
{guion}
</guion_final>

<proyecto>
Tono de los textos: {tono}
(La firma y los hashtags fijos del proyecto los añade el Studio después: no los repitas.)
</proyecto>

CÓMO SE ESCRIBE (todas las redes)
- La primera línea es el gancho: lo que hace parar. Nada de «En este vídeo…».
- Frases cortas. Una idea por línea. Línea en blanco entre bloques (en el JSON, "\\n\\n").
- Un solo CTA, claro, con verbo: qué tiene que hacer quien lo ve.
- Hashtags sin almohadilla, mezclando amplios del tema con otros de nicho o de
  la zona (si el material la nombra). Nada de hashtags genéricos vacíos
  («viral», «fyp», «parati») salvo que el tono lo pida.
- {emojis}

REGLAS POR RED
{reglas}
{titulo_gancho}

{seo}

{capitulos}

Devuelve SOLO este JSON, con EXACTAMENTE estas claves de red, en minúsculas y
tal cual: {claves}
{{
  "<red>": {{
    "titulo": "solo YouTube, Facebook, LinkedIn y Pinterest; vacío en las demás",
    "descripcion": "el texto principal (gancho en la primera línea), sin hashtags ni CTA",
    "cta": "una frase de llamada a la acción",
    "hashtags": ["sin almohadilla", "..."],
    "primer_comentario": "opcional: una pregunta o un dato extra, corto",
    "alt": "solo en X, Threads, Pinterest, Bluesky, Discord y Mastodon: lo que SE VE en el vídeo, en una o dos frases, para quien no puede verlo"
  }}{palabra_json}{capitulos_json}
}}
"""


def _cta_como_texto(cta):
    if isinstance(cta, dict):
        return "; ".join(str((v or {}).get("texto") or "") for v in cta.values()
                         if isinstance(v, dict) and v.get("puesto") and v.get("texto")) or "ninguna"
    return str(cta or "ninguna")


def instruccion_textos(info, redes, ajustes, seo="", datos_video=None):
    encajes = {r: encaje_de(r, info, datos_video) for r in redes}
    guion = "\n".join(f"- {b.get('texto', '')}" for b in (info.get("guion") or []))
    caps = info.get("capitulos_base") or []
    con_caps = "youtube" in redes and encajes.get("youtube", {}).get("tipo") == "vídeo" and caps
    capitulos = ""
    if con_caps:
        lista = "\n".join(f"{i + 1}. [{_marca_de_tiempo(c['t'])}] {c['texto'][:240]}"
                          for i, c in enumerate(caps))
        capitulos = ("CAPÍTULOS DE YOUTUBE: estos son los tramos del vídeo, con su hora. "
                     "Pon a cada uno un título de 2 a 6 palabras, en el mismo orden:\n" + lista)
        if any(c.get("titulo") for c in caps):
            # UNA CLASE (rama formato-clase): cada tramo es una seccion y el
            # guion ya le puso titulo. Se le da a Claude para que lo respete
            capitulos += ("\nEste vídeo es una CLASE y cada tramo es una de sus "
                          "secciones, que ya tienen título. Usa esos títulos tal "
                          "cual (solo puedes acortarlos a 6 palabras); invéntalo "
                          "solo en los que no traen:\n"
                          + "\n".join(f"{i + 1}. {c.get('titulo') or '(sin título)'}"
                                      for i, c in enumerate(caps)))
    return INSTRUCCION.format(
        redes=", ".join(NOMBRE_RED[r] for r in redes),
        nombre=info.get("nombre") or "", formato=info.get("formato") or "horizontal",
        duracion=_marca_de_tiempo(info.get("duracion_s") or 0),
        encajes="; ".join(f"{NOMBRE_RED[r]}: {e['tipo'] or '—'}" for r, e in encajes.items()),
        titulo=info.get("titulo") or "—", instrucciones=(info.get("instrucciones") or "—")[:1500],
        cta=_cta_como_texto(info.get("cta")),
        material=(info.get("material") or "—")[:MAX_MATERIAL],
        guion=guion[:MAX_GUION] or "—",
        tono=ajustes.get("tono") or "el del guion",
        emojis=bloque_emojis(ajustes, redes),
        reglas="\n".join(f"- {NOMBRE_RED[r]}: "
                          + (REGLA_YOUTUBE_SHORT if r == "youtube" and encajes[r].get("tipo") == "Short"
                             else REGLAS_RED[r]) for r in redes),
        capitulos=capitulos,
        titulo_gancho=(REGLA_TITULO_GANCHO if any(r in REDES_TITULO_GANCHO for r in redes)
                       else ""),
        claves=", ".join(f'"{r}"' for r in redes),
        seo=seo or "",
        palabra_json=(',\n  "palabra_clave": "la propuesta para este vídeo"' if seo else ""),
        capitulos_json=(',\n  "capitulos": ["título del tramo 1", "..."]' if con_caps else ""))


def _limpiar_hashtags(lista, tope=SEO.TOPE_HASHTAGS_GUARDADOS):
    """Sin «#», sin repetir. NO se corta al tope de una red (antes, a 15 y sin
    decirlo, notas del 19-10): eso lo hace `_texto_para` al componer, y lo dice."""
    salida = []
    for h in (lista if isinstance(lista, list) else re.split(r"[\s,]+", str(lista or ""))):
        h = re.sub(r"[^\w]", "", str(h or "").lstrip("#"), flags=re.U)[:40]
        if h and h.lower() not in {x.lower() for x in salida}:
            salida.append(h)
    return salida[:tope]


#: Como puede llamar Claude a cada red y a cada campo. EL 17-10, EN EL
#: SERVIDOR: «textos_escritos» en el log y la ficha vacía. Claude contestaba con
#: la clave «Instagram Reels» (el nombre que lee en la instrucción) en vez de
#: «instagram», y aquí se buscaba solo la exacta: todo salía vacío sin error.
_ALIAS_RED = {**RD.ALIAS, "tiktok": ("tiktok", "tik tok"),
              "instagram": ("instagram", "instagramreels", "instagram reels", "reels", "ig"),
              "youtube": ("youtube", "youtubeshorts", "youtube shorts", "shorts", "yt"),
              "facebook": ("facebook", "fb", "facebookreels")}
_ALIAS_CAMPO = {"titulo": ("titulo", "título", "title"),
                "descripcion": ("descripcion", "descripción", "description", "texto",
                                "caption", "pie", "copy", "text"),
                "cta": ("cta", "llamada", "llamada_a_la_accion", "call_to_action"),
                "hashtags": ("hashtags", "etiquetas", "tags"),
                "primer_comentario": ("primer_comentario", "first_comment", "comentario"),
                "alt": ("alt", "alt_text", "texto_alternativo", "alttext")}


def _clave_suelta(texto):
    return re.sub(r"[^a-z0-9]", "", str(texto or "").lower()
                  .translate(str.maketrans("áéíóú", "aeiou")))


def _bloque_de_red(datos, red):
    # tambien si viene envuelto: {"textos": {...}} o {"redes": {...}}
    for envoltorio in ("textos", "redes", "networks"):
        if isinstance(datos.get(envoltorio), dict) and not any(
                isinstance(datos.get(r), dict) for r in REDES):
            datos = datos[envoltorio]
            break
    buscadas = {_clave_suelta(a) for a in _ALIAS_RED[red]}
    for clave, valor in datos.items():
        if isinstance(valor, dict) and _clave_suelta(clave) in buscadas:
            return valor
    return {}


def _campo(bruto, campo):
    buscadas = {_clave_suelta(a) for a in _ALIAS_CAMPO[campo]}
    for clave, valor in bruto.items():
        if _clave_suelta(clave) in buscadas and valor not in (None, ""):
            return valor
    return ""


def normalizar_textos(datos, redes, caps_base=None):
    datos = datos if isinstance(datos, dict) else {}
    textos = {}
    for red in redes:
        bruto = _bloque_de_red(datos, red)
        textos[red] = {
            "titulo": " ".join(str(_campo(bruto, "titulo") or "").split())[:100]
            if red in CON_TITULO else "",
            "descripcion": str(_campo(bruto, "descripcion") or "").strip()[:LIMITES[red]],
            "cta": " ".join(str(_campo(bruto, "cta") or "").split())[:300],
            "hashtags": _limpiar_hashtags(_campo(bruto, "hashtags"), SEO.tope_hashtags(red)),
            "primer_comentario": " ".join(str(_campo(bruto, "primer_comentario") or "").split())[:500],
            "alt": " ".join(str(_campo(bruto, "alt") or "").split())[:1000] if red in RD.ALT else "",
        }
    capitulos = []
    titulos = datos.get("capitulos") if isinstance(datos.get("capitulos"), list) else []
    for i, c in enumerate(caps_base or []):
        titulo = " ".join(str(titulos[i] if i < len(titulos) else "").split())[:80]
        # en una clase, si Claude no lo puso, el titulo de su seccion
        # (rama formato-clase); los capitulos de siempre no traen `titulo`
        titulo = titulo or " ".join(str(c.get("titulo") or "").split())[:80]
        if titulo:
            capitulos.append({"t": c["t"], "titulo": titulo})
    if capitulos and len(capitulos) != len(caps_base or []):
        capitulos = []           # a medias no valen: YouTube los quiere todos
    return textos, capitulos


def _textos_simulados(info, redes, raiz=None):
    """El doble de Claude con ESTUDIO_SIMULAR=1: textos fijos sacados del guion,
    con la misma forma que la respuesta de verdad. Ni CLI ni tokens. Con el
    fichero `_sistema/publicar/_fallar_textos` falla, como el CLI sin cupo."""
    if raiz and os.path.exists(os.path.join(carpeta(raiz), "_fallar_textos")):
        time.sleep(2)             # que se vea «Claude está escribiendo» antes del fallo
        raise RuntimeError("el CLI de Claude no ha contestado (simulado)")
    primera = ((info.get("guion") or [{}])[0].get("texto") or info.get("nombre") or "")
    datos = {}
    for red in redes:
        datos[red] = {"titulo": (info.get("nombre") or "Vídeo")[:90]
                      if red in CON_TITULO else "",
                      "alt": "Una persona juega en el salón." if red in RD.ALT else "",
                      "descripcion": f"[{NOMBRE_RED[red]}] {primera}"[:500],
                      "cta": "Escríbenos para reservar.",
                      "hashtags": ["prueba", red]}
    caps = info.get("capitulos_base") or []
    if caps:
        datos["capitulos"] = [f"Parte {i + 1}" for i in range(len(caps))]
    datos["palabra_clave"] = "consolas para fiestas en casa"
    # con `_textos_lentos`, como el CLI de verdad (10-20 s en el servidor)
    lento = raiz and os.path.exists(os.path.join(carpeta(raiz), "_textos_lentos"))
    time.sleep(6 if lento else 0.3)
    return json.dumps(datos, ensure_ascii=False), {"usage": {}, "_coste_anotado": True}


def _escribir_textos(raiz, info, redes, ajustes, proyecto, cwd, aprendido=None, recientes=None):
    """El hilo que habla con Claude. Apunta los tokens en el vídeo."""
    pid = info["pid"]
    inicio = time.time()
    try:
        datos_video = _leer_video(raiz, pid)
        palabra = SEO.palabra_del_video(datos_video, ajustes, info)
        seo = SEO.bloque_instruccion(ajustes, palabra, redes,
                                     recientes=recientes,
                                     aprendido=aprendido, info=info,
                                     busquedas=SR.resumen_para_claude(seo_real_de(datos_video),
                                                                      palabra))
        coste = None
        try:
            from nucleo import coste as coste_mod          # noqa: PLC0415
            coste = coste_mod
        except Exception:                                   # noqa: BLE001
            coste = None
        instruccion = instruccion_textos(info, redes, ajustes, seo, datos_video)

        def llamar():
            return cli_claude.ejecutar(
                instruccion, modelo=MODELO, esfuerzo=ESFUERZO, cwd=cwd,
                base_tiempo_s=180, tiempo_max_s=TECHO_TEXTOS_S, sistema=SISTEMA,
                extra=["--no-session-persistence"], para="los textos para redes")

        if _simular_todo():
            llamar = lambda: _textos_simulados(info, redes, raiz)  # noqa: E731
        if coste is not None and proyecto is not None:
            with coste.contexto(proyecto, "render"):
                respuesta, sobre = llamar()
                if isinstance(sobre, dict) and not sobre.get("_coste_anotado"):
                    coste.reportar_claude(sobre, operacion="los textos para redes")
                    sobre["_coste_anotado"] = True
        else:
            respuesta, sobre = llamar()
        datos = comun.extraer_json(respuesta, "los textos para redes")
        textos, capitulos = normalizar_textos(datos, redes, info.get("capitulos_base"))
        # LO QUE VINO VACÍO NO PISA NADA, y si no vino nada es un fallo que se
        # ve (con «Reintentar»), no un «escritos» con la ficha en blanco
        vacias = [r for r in redes if not textos[r]["descripcion"]]
        claves = sorted(datos.keys())[:12] if isinstance(datos, dict) else []
        if vacias:
            _log("textos_incompletos", {"video": pid, "vacias": vacias, "claves": claves,
                                         "respuesta": str(respuesta)[:600]})
        textos = {r: t for r, t in textos.items() if t["descripcion"]}
        a_mano = []
        if not textos:
            raise RuntimeError("Claude ha contestado sin ningún texto que se pueda usar "
                               f"(vino con: {', '.join(map(str, claves)) or 'nada'})")
        propuesta = ""
        if isinstance(datos, dict):
            propuesta = " ".join(str(datos.get("palabra_clave") or "").split())[:80]
        with _lock(pid):
            ficha = _leer_video(raiz, pid)
            # LO QUE SE ESCRIBIÓ A MANO MIENTRAS CLAUDE REDACTABA SE QUEDA, campo a
            # campo: manda lo distinto de lo que había al empezar
            for red, nuevo in textos.items():
                antes = datos_video["textos"].get(red) or {}
                ahora = ficha["textos"].get(red) or {}
                suyos = {k: v for k, v in ahora.items() if v and v != antes.get(k)}
                if suyos:
                    a_mano.append(red)
                    nuevo.update(suyos)
            ficha["textos"].update(textos)
            if propuesta:
                ficha["palabra_propuesta"] = propuesta
            ficha.pop("seo_propuesta", None)       # la de los textos de antes ya no vale
            if "youtube" in redes:
                ficha["capitulos"] = capitulos
            ficha["huella"] = huella_origen(info)
            ficha["escritos"] = _iso_lima()
            ficha["editado"] = bool(a_mano)
            _escribir(_ruta_video(raiz, pid), ficha)
        _ERRORES_TEXTOS.pop(pid, None)
        if vacias:
            # unas sí y otras no: lo que falta se dice, con «Reintentar» solo de esas
            _ERRORES_TEXTOS[pid] = ("Claude no ha devuelto el texto de "
                                    + ", ".join(NOMBRE_RED[r] for r in vacias)
                                    + ": pulsa «Reintentar»")
            _REDES_FALLIDAS[pid] = vacias
        _log("textos_escritos", {"video": pid, "redes": list(textos), "modelo": MODELO,
                                 "segundos": round(time.time() - inicio, 1)})
        # «Optimizar SEO al escribir los textos»: la segunda pasada, ya aplicada
        # (solo las redes que Claude acaba de escribir enteras: lo hecho a mano no)
        de_claude = [r for r in textos if r not in a_mano]
        if ajustes.get("optimizar_al_escribir") and de_claude:
            # su fallo es SUYO: los textos ya están escritos y no se piden otra vez
            try:
                _optimizar(raiz, info, de_claude, ajustes, proyecto, cwd, aplicar=True)
            except Exception as fallo:                      # noqa: BLE001
                _log("seo_optimizar_fallo", {"clave": pid, "error": str(fallo)[:600]})
                _SEO_ERRORES[("optimizar", pid)] = (
                    f"los textos están escritos, pero la revisión SEO falló: {str(fallo)[:300]}",
                    time.time())
    except Exception as fallo:                              # noqa: BLE001
        # SE APUNTA: el 16-10 fallo en el servidor sin dejar rastro en ningun log
        import traceback                                    # noqa: PLC0415
        _log("textos_fallo", {"video": pid, "redes": redes, "modelo": MODELO,
                              "tipo": type(fallo).__name__, "error": str(fallo)[:800],
                              "traza": traceback.format_exc()[-1500:]})
        _ERRORES_TEXTOS[pid] = (f"no se han podido escribir los textos: "
                                f"{str(fallo)[:400]}")
        _REDES_FALLIDAS[pid] = list(redes)
    finally:
        _ESCRIBIENDO.pop(pid, None)


def lanzar_textos(raiz, info, redes, ajustes, proyecto=None, cwd=None, en_hilo=True,
                  aprendido=None, recientes=None):
    """Claude escribe los textos de las redes pedidas. Va en un hilo: detrás del
    proxy una petición de más de un minuto se corta."""
    pid = info["pid"]
    redes = [r for r in (redes or []) if r in REDES]
    if not redes:
        raise ErrorPublicar("elige al menos una red")
    if not info.get("montado"):
        raise ErrorPublicar("este vídeo todavía no está montado", 409)
    with _lock(pid):
        if pid in _ESCRIBIENDO:
            raise ErrorPublicar("ya se están escribiendo los textos de este vídeo", 409)
        _ESCRIBIENDO[pid] = {"desde": _iso_lima(), "redes": redes}
    _ERRORES_TEXTOS.pop(pid, None)
    if not en_hilo:
        _escribir_textos(raiz, info, redes, ajustes, proyecto, cwd, aprendido, recientes)
        return
    threading.Thread(target=_escribir_textos, name=f"textos-{pid}", daemon=True,
                     args=(raiz, info, redes, ajustes, proyecto, cwd, aprendido, recientes)).start()


# ------------------------------------------------------------- el SEO con Claude
#
# Tres pasadas que van en hilo (detrás del proxy una petición de más de un
# minuto se corta) y se siguen preguntando por la ficha: «Optimizar SEO»
# (deja una PROPUESTA campo a campo, que la persona acepta o no), «Dame 3
# ganchos» (deja tres primeras líneas para elegir) y «Proponer palabras clave»
# (en los ajustes del proyecto). Ninguna pisa un texto: lo que cambia lo
# acepta alguien.

_SEO_TRABAJANDO = {}           # (tipo, clave) -> {"desde", ...}
_SEO_ERRORES = {}              # (tipo, clave) -> (mensaje, cuándo)
#: Un fallo de una pasada SEO se enseña este rato (o hasta volver a lanzarla).
CADUCA_ERROR_SEO_S = 900


def _error_seo(tipo, clave):
    dato = _SEO_ERRORES.get((tipo, clave))
    if not dato:
        return ""
    if time.time() - dato[1] > CADUCA_ERROR_SEO_S:
        _SEO_ERRORES.pop((tipo, clave), None)
        return ""
    return dato[0]


def _hablar_con_claude(instruccion, sistema, proyecto, cwd, para, simulado,
                       modelo=None, esfuerzo=None, tiempo_max_s=None):
    """(texto, sobre) de Claude, con su coste apuntado en el vídeo si lo hay.
    `modelo`/`esfuerzo`/`tiempo_max_s` solo para lo corto («✨ Más emojis»)."""
    def llamar():
        if _simular_todo():
            return simulado()
        return cli_claude.ejecutar(
            instruccion, modelo=modelo or MODELO, esfuerzo=esfuerzo or ESFUERZO, cwd=cwd,
            base_tiempo_s=180, tiempo_max_s=tiempo_max_s or TECHO_TEXTOS_S, sistema=sistema,
            extra=["--no-session-persistence"], para=para)
    try:
        from nucleo import coste                            # noqa: PLC0415
    except Exception:                                       # noqa: BLE001
        coste = None
    if coste is not None and proyecto is not None:
        with coste.contexto(proyecto, "render"):
            respuesta, sobre = llamar()
            if isinstance(sobre, dict) and not sobre.get("_coste_anotado"):
                coste.reportar_claude(sobre, operacion=para)
                sobre["_coste_anotado"] = True
        return respuesta, sobre
    return llamar()


def _en_marcha(tipo, clave, extra=None):
    with _LOCK_LOCKS:
        if (tipo, clave) in _SEO_TRABAJANDO:
            raise ErrorPublicar("ya está en marcha: espera a que termine", 409)
        _SEO_TRABAJANDO[(tipo, clave)] = dict(extra or {}, desde=_iso_lima())
        _SEO_ERRORES.pop((tipo, clave), None)


def _lanzar_seo(tipo, clave, fn, en_hilo):
    def trabajo():
        try:
            fn()
        except Exception as fallo:                          # noqa: BLE001
            import traceback                                # noqa: PLC0415
            _log(f"seo_{tipo}_fallo", {"clave": clave, "error": str(fallo)[:600],
                                       "traza": traceback.format_exc()[-1200:]})
            _SEO_ERRORES[(tipo, clave)] = (f"{str(fallo)[:400]}", time.time())
        finally:
            _SEO_TRABAJANDO.pop((tipo, clave), None)
    if en_hilo:
        threading.Thread(target=trabajo, name=f"seo-{tipo}-{clave}", daemon=True).start()
    else:
        trabajo()


def _optimizar_simulado(datos_video, redes):
    salida = {"palabra_clave": "consolas para fiestas en casa"}
    for red in redes:
        t = (datos_video.get("textos") or {}).get(red) or {}
        # el primero repite la nota del Studio (y no se enseña); el segundo, no
        salida[red] = {"fallos": ["la primera línea no dice la palabra clave",
                                  "el texto no dice para qué tipo de fiesta es"],
                       "campos": {"descripcion": {
                           "despues": "[SEO] " + str(t.get("descripcion") or ""),
                           "porque": "la palabra clave va en la primera línea"},
                           "primer_comentario": {"despues": "¿Cuál elegirías tú?",
                                                 "porque": "invita a comentar"}}}
    time.sleep(0.3)
    return json.dumps(salida, ensure_ascii=False), {"_coste_anotado": True}


def _optimizar(raiz, info, redes, ajustes, proyecto, cwd, aplicar=False):
    pid = info["pid"]
    datos = _leer_video(raiz, pid)
    palabra = SEO.palabra_del_video(datos, ajustes, info)
    real = seo_real_de(datos)
    notas, textos = {}, {}
    for red in redes:
        t = datos["textos"].get(red) or {}
        if not str(t.get("descripcion") or "").strip():
            continue
        comp = componer(red, t, ajustes, info, datos.get("capitulos"), datos)
        notas[red] = nota_seo(red, t, comp, ajustes, datos, info, palabra, real)
        textos[red] = {k: t.get(k) for k in SEO.CAMPOS_OPTIMIZABLES
                       if k != "titulo" or red in CON_TITULO}
    if not textos:
        raise ErrorPublicar("no hay textos que optimizar: pide antes los textos a Claude o escríbelos")
    instruccion = SEO.INSTRUCCION_OPTIMIZAR.format(
        nombre=info.get("nombre") or pid, duracion=_marca_de_tiempo(info.get("duracion_s") or 0),
        palabra=palabra or "(ninguna: propón tú la de este vídeo)",
        secundarias="; ".join(SEO.secundarias_del_video(ajustes, info)) or "—",
        zona=ajustes.get("zona") or "—", evitar=ajustes.get("evitar") or "—",
        guion=("\n".join(f"- {b.get('texto', '')}" for b in (info.get("guion") or []))[:3000]
               or str(info.get("material") or "")[:2000] or "—"),
        busquedas=SR.resumen_para_claude(real, palabra) or "(sin investigar)",
        aprendido="\n".join(f"- {a}" for a in ((real or {}).get("ganchos") or [])[:5]) or "—",
        textos=json.dumps(textos, ensure_ascii=False, indent=1),
        nota=SR.nota_como_texto(notas),
        reglas="\n".join(f"- {NOMBRE_RED[r]}: {REGLAS_RED[r]}" for r in textos)
        + (f"\n{REGLA_TITULO_GANCHO}" if any(r in REDES_TITULO_GANCHO for r in textos) else ""),
        claves=", ".join(f'"{r}"' for r in textos))
    respuesta, _sobre = _hablar_con_claude(
        instruccion, SEO.SISTEMA_OPTIMIZAR, proyecto, cwd, "optimizar el SEO de los textos",
        lambda: _optimizar_simulado(datos, list(textos)))
    bruto = comun.extraer_json(respuesta, "la revisión SEO")
    propuesta = SEO.normalizar_optimizacion(bruto, list(textos))
    if not propuesta:
        raise RuntimeError("Claude no ha devuelto ninguna revisión que se pueda usar")
    # lo que Claude repite de la nota del Studio no sale dos veces (notas del 19-10)
    for red, p in propuesta.items():
        p["fallos"] = SEO.fallos_nuevos(p.get("fallos"), notas.get(red))
    palabra_propuesta = SEO.palabra_de_optimizacion(bruto)
    with _lock(pid):
        ficha = _leer_video(raiz, pid)
        # «ANTES» ES LO QUE SE LE MANDÓ A CLAUDE, no lo que hay ahora: si alguien
        # retocó un campo mientras Claude revisaba, aceptar ese campo da 409 y
        # no pisa el retoque (revisión del 18-10)
        tocados = {}
        for red, p in propuesta.items():
            p["antes"] = {k: (textos.get(red) or {}).get(k) for k in p["campos"]}
            actual = ficha["textos"].get(red) or {}
            tocados[red] = [k for k in p["campos"]
                            if (actual.get(k) or None) != (p["antes"][k] or None)]
        ficha["seo_propuesta"] = {"al": _iso_lima(), "redes": propuesta}
        if palabra_propuesta:
            # la misma que deja «Que Claude escriba»: la pantalla la ofrece con
            # «Usar "…"» en el punto de la palabra clave
            ficha["palabra_propuesta"] = palabra_propuesta
        if aplicar:
            _aceptar_seo(ficha, {r: [k for k in p["campos"] if k not in tocados[r]]
                                 for r, p in propuesta.items()})
        _escribir(_ruta_video(raiz, pid), ficha)
    _log("seo_optimizado", {"video": pid, "redes": list(propuesta), "aplicado": aplicar})


def _aceptar_seo(ficha, aceptar):
    """Aplica a los textos los campos aceptados de la propuesta SEO: {red: [campos]}.
    Un campo cambiado a mano DESPUÉS de la propuesta no se pisa: se dice."""
    if not isinstance(aceptar, dict):
        raise ErrorPublicar("«aceptar_seo» va como {red: [campos]}")
    propuesta = ((ficha.get("seo_propuesta") or {}).get("redes")) or {}
    for red, campos in aceptar.items():
        if red not in propuesta or not isinstance(campos, list):
            raise ErrorPublicar("esa propuesta ya no está: vuelve a pedirla")
        p = propuesta[red]
        actual = dict(ficha["textos"].get(red) or {})
        for campo in campos:
            if campo not in p["campos"]:
                continue
            antes = (p.get("antes") or {}).get(campo)
            if (actual.get(campo) or None) != (antes or None):
                raise ErrorPublicar(f"has cambiado «{campo}» de {NOMBRE_RED[red]} después de "
                                    "pedir la revisión: vuelve a pedirla para no pisar lo tuyo", 409)
            actual[campo] = p["campos"][campo]["despues"]
            del p["campos"][campo]
        ficha["textos"][red] = actual
        if not p["campos"]:
            del propuesta[red]
    if not propuesta:
        ficha.pop("seo_propuesta", None)


def lanzar_optimizar(raiz, info, redes, ajustes, proyecto=None, cwd=None, en_hilo=True):
    redes = [r for r in (redes or []) if r in REDES]
    if not redes:
        raise ErrorPublicar("elige al menos una red")
    if info["pid"] in _ESCRIBIENDO:
        raise ErrorPublicar("Claude todavía está escribiendo los textos: espera a que acabe", 409)
    _en_marcha("optimizar", info["pid"], {"redes": redes})
    _lanzar_seo("optimizar", info["pid"],
                lambda: _optimizar(raiz, info, redes, ajustes, proyecto, cwd), en_hilo)


def _emojis_de_ganchos(ajustes):
    nivel = nivel_emojis(ajustes)
    marca = str(ajustes.get("emojis_marca") or "").strip()
    firma = f" Los de la marca ({marca}) van primero si encajan." if marca else ""
    return {"ninguno": "Sin emojis.",
            "sobrio": "Puedes usar un emoji.",
            "normal": "Al menos dos de los tres llevan un emoji del tema del vídeo." + firma,
            "vistoso": ("Los tres EMPIEZAN con un emoji del tema del vídeo (concreto, no un "
                        "comodín como ✨🔥), y pueden cerrar con otro o con una combinación "
                        "de dos (🎮➕🎉)." + firma)}[nivel]


def _ganchos(raiz, info, red, ajustes, proyecto, cwd):
    pid = info["pid"]
    datos = _leer_video(raiz, pid)
    texto = str((datos["textos"].get(red) or {}).get("descripcion") or "")
    instruccion = SEO.INSTRUCCION_GANCHOS.format(
        red=NOMBRE_RED[red], largo=SEO.PRIMERA_LINEA.get(red) or 100,
        palabra=SEO.palabra_del_video(datos, ajustes, info) or "(sin palabra clave)",
        emojis=_emojis_de_ganchos(ajustes),
        texto=texto[:1500] or "—",
        guion="\n".join(f"- {b.get('texto', '')}" for b in (info.get("guion") or []))[:3000] or "—")
    respuesta, _s = _hablar_con_claude(
        instruccion, SISTEMA, proyecto, cwd, "ganchos para redes",
        lambda: (json.dumps({"ganchos": [f"¿{red} 1?", f"Gancho {red} 2", f"Gancho {red} 3"]}),
                 {"_coste_anotado": True}))
    ganchos = SEO.normalizar_ganchos(comun.extraer_json(respuesta, "los ganchos"))
    if not ganchos:
        raise RuntimeError("Claude no ha devuelto ningún gancho")
    with _lock(pid):
        ficha = _leer_video(raiz, pid)
        ficha.setdefault("ganchos", {})[red] = ganchos
        _escribir(_ruta_video(raiz, pid), ficha)


def lanzar_ganchos(raiz, info, red, ajustes, proyecto=None, cwd=None, en_hilo=True):
    if red not in REDES:
        raise ErrorPublicar("esa red no existe")
    _en_marcha(f"ganchos_{red}", info["pid"])
    _lanzar_seo(f"ganchos_{red}", info["pid"],
                lambda: _ganchos(raiz, info, red, ajustes, proyecto, cwd), en_hilo)


def usar_gancho(raiz, pid, red, indice):
    """Pone el gancho elegido como primera línea del texto de esa red."""
    with _lock(pid):
        ficha = _leer_video(raiz, pid)
        ganchos = (ficha.get("ganchos") or {}).get(red) or []
        if isinstance(indice, bool) or not isinstance(indice, int) or not 0 <= indice < len(ganchos):
            raise ErrorPublicar("ese gancho ya no está")
        gancho = ganchos[indice]
        actual = dict(ficha["textos"].get(red) or {})
        lineas = str(actual.get("descripcion") or "").split("\n")
        resto = "\n".join(lineas[1:]).lstrip("\n") if lineas and lineas[0].strip() else \
            str(actual.get("descripcion") or "")
        actual["descripcion"] = (gancho + ("\n\n" + resto if resto.strip() else ""))[:LIMITES[red]]
        ficha["textos"][red] = actual
        ficha["editado"] = True
        ficha.get("ganchos", {}).pop(red, None)
        # la propuesta SEO de ese texto era sobre el de antes del gancho
        propuesta = ((ficha.get("seo_propuesta") or {}).get("redes")) or {}
        ((propuesta.get(red) or {}).get("campos") or {}).pop("descripcion", None)
        if red in propuesta and not propuesta[red].get("campos"):
            del propuesta[red]
        if not propuesta:
            ficha.pop("seo_propuesta", None)
        _escribir(_ruta_video(raiz, pid), ficha)
    return ficha


# ------------------------------------------- «Dame 4 títulos» (titulos-gancho)
# Notas del dueño, 04-11-2026: «dame las 3 opciones y una 4.ª de mezcla para
# escoger». Una llamada corta, solo títulos, a pedido; quedan en la ficha de
# Publicar (`titulos_opciones`), fuera de params y firmas, hasta que se elige.

INSTRUCCION_TITULOS = """Escribe 4 títulos para {red} de este vídeo, uno de cada forma:
{formas}

Reglas:
- Hasta {largo} caracteres cada uno (cuenta los emojis).
- Llevan las palabras de la palabra clave «{palabra}» donde suenen natural (no hace
  falta la frase entera ni al principio), dentro de los primeros 60 caracteres.
- Cada uno con UN gancho sacado de lo que el vídeo enseña de verdad: nada que el vídeo
  no cumpla, sin MAYÚSCULAS enteras, un solo «¿?» o «¡!» como mucho.
- {emojis}
- MAL (solo describe): «{palabra}: cuál lo agranda». Que ninguno sea así.
- En el idioma y el tono del texto.

<texto_actual>
{texto}
</texto_actual>

<guion>
{guion}
</guion>

Devuelve SOLO este JSON: {{"titulos": {{{claves}}}}}
"""


def normalizar_titulos(datos, largo):
    """{tipo: título} -> [{"tipo", "nombre", "titulo"}] en el orden A, B, C, D."""
    bruto = (datos or {}).get("titulos") if isinstance(datos, dict) else None
    if isinstance(bruto, list):
        bruto = {t: v for (t, _n, _d), v in zip(TIPOS_TITULO, bruto)}
    salida = []
    for tipo, nombre, _d in TIPOS_TITULO:
        texto = " ".join(str((bruto or {}).get(tipo) or "").split())
        texto = re.sub(r"[<>]", "", texto)[:largo].strip()
        if texto and texto not in [x["titulo"] for x in salida]:
            salida.append({"tipo": tipo, "nombre": nombre, "titulo": texto})
    return salida


def _largo_titulo(red, info, datos):
    if red == "youtube":
        return 60 if encaje_de(red, info, datos).get("tipo") == "Short" else 70
    return 80


def _titulos(raiz, info, red, ajustes, proyecto, cwd):
    pid = info["pid"]
    datos = _leer_video(raiz, pid)
    largo = _largo_titulo(red, info, datos)
    t = datos["textos"].get(red) or {}
    nivel = nivel_emojis(ajustes)
    mn, mx = rango_emojis(red, nivel, "titulo")
    emojis = (f"De {mn} a {mx} emojis cada uno, pegados a la palabra que ilustran o "
              "cerrando el gancho." if mx else "Sin emojis.")
    instruccion = INSTRUCCION_TITULOS.format(
        red=NOMBRE_RED[red], largo=largo,
        formas="\n".join(f"- {tipo} ({n}): {d}" for tipo, n, d in TIPOS_TITULO),
        palabra=SEO.palabra_del_video(datos, ajustes, info) or "(la de lo que trata el vídeo)",
        emojis=emojis,
        texto=(f"Título: {t.get('titulo') or '—'}\n" + str(t.get("descripcion") or ""))[:1500],
        guion="\n".join(f"- {b.get('texto', '')}" for b in (info.get("guion") or []))[:3000] or "—",
        claves=", ".join(f'"{tipo}": "..."' for tipo, _n, _d in TIPOS_TITULO))
    respuesta, _s = _hablar_con_claude(
        instruccion, SISTEMA, proyecto, cwd, "títulos para redes",
        lambda: (json.dumps({"titulos": {
            "gancho": f"¿Problema {red}? 💡 la solución",
            "tema": f"Tema {red}: lo que nadie mira 🤍",
            "numero": f"3 ideas para {red} (la 1.ª sorprende) 💡",
            "mezcla": f"¿Problema {red}? 3 ideas que lo cambian 🎨"}}, ensure_ascii=False),
                 {"_coste_anotado": True}))
    titulos = normalizar_titulos(comun.extraer_json(respuesta, "los títulos"), largo)
    if not titulos:
        raise RuntimeError("Claude no ha devuelto ningún título")
    with _lock(pid):
        ficha = _leer_video(raiz, pid)
        ficha.setdefault("titulos_opciones", {})[red] = titulos
        _escribir(_ruta_video(raiz, pid), ficha)


def lanzar_titulos(raiz, info, red, ajustes, proyecto=None, cwd=None, en_hilo=True):
    if red not in REDES_TITULO_GANCHO:
        raise ErrorPublicar("«Dame 4 títulos» va con YouTube y Facebook")
    _en_marcha(f"titulos_{red}", info["pid"])
    _lanzar_seo(f"titulos_{red}", info["pid"],
                lambda: _titulos(raiz, info, red, ajustes, proyecto, cwd), en_hilo)


def usar_titulo(raiz, pid, red, indice):
    """Pone el título elegido en esa red. No toca nada más."""
    with _lock(pid):
        ficha = _leer_video(raiz, pid)
        opciones = (ficha.get("titulos_opciones") or {}).get(red) or []
        if isinstance(indice, bool) or not isinstance(indice, int) or not 0 <= indice < len(opciones):
            raise ErrorPublicar("ese título ya no está")
        actual = dict(ficha["textos"].get(red) or {})
        actual["titulo"] = opciones[indice]["titulo"]
        ficha["textos"][red] = actual
        ficha["editado"] = True
        ficha.get("titulos_opciones", {}).pop(red, None)
        # la propuesta SEO del título era sobre el de antes
        propuesta = ((ficha.get("seo_propuesta") or {}).get("redes")) or {}
        ((propuesta.get(red) or {}).get("campos") or {}).pop("titulo", None)
        if red in propuesta and not propuesta[red].get("campos"):
            del propuesta[red]
        if not propuesta:
            ficha.pop("seo_propuesta", None)
        _escribir(_ruta_video(raiz, pid), ficha)
    return ficha


# ------------------------------------------------- SEO de verdad (rama seo-real)
# «Investigar búsquedas»: lo que la gente busca de verdad (autocompletado de
# YouTube y Google, Perú), la competencia con la API de YouTube si hay clave y
# cómo le fue a cada frase en la cuenta. Va en hilo como las demás pasadas SEO
# y deja la investigación en la ficha (`seo_real`); no cambia ningún texto.

def clave_youtube():
    """La clave de la API de datos de YouTube ("" si no hay). Nunca sale por la API."""
    try:
        bruto = CLAVES._leer_json(CLAVES.FICHERO, {}) or {}
        propia = str(((bruto.get("youtube") or {}).get("clave")) or "").strip()
        if propia:
            return propia
        guardada = str((CLAVES.leer().get("youtube") or {}).get("clave") or "").strip()
        if guardada:
            return guardada
    except Exception:                                       # noqa: BLE001
        pass
    # sin la suya, la de «Analizar cuentas» (rama cierre-studio): es la misma
    # clave de Google
    return (str(os.environ.get("YOUTUBE_API_KEY") or "").strip()
            or CLAVES.clave_youtube_de_cuentas())


def seo_real_de(datos):
    """La investigación del vídeo, sin lo de YouTube si pasa de 30 días."""
    real = (datos or {}).get("seo_real")
    if not isinstance(real, dict) or not real.get("candidatas"):
        return None
    if _con_datos_youtube(real) and SR.caducada(real):
        return SR.sin_youtube(real)
    return real


def _con_datos_youtube(real):
    return any((c.get("competencia") or {}).get("valor") is not None
               for c in (real or {}).get("candidatas") or [])


def _caducar_seo_real(raiz, pid):
    with _lock(pid):
        ficha = _leer_video(raiz, pid)
        real = ficha.get("seo_real")
        if isinstance(real, dict) and _con_datos_youtube(real) and SR.caducada(real):
            ficha["seo_real"] = SR.sin_youtube(real)
            _escribir(_ruta_video(raiz, pid), ficha)


def nota_seo(red, textos_red, compuesto, ajustes, datos_video, info, palabra, real=None):
    """LA nota SEO de una red: relevancia, demanda e historial (`seo_real`),
    con los detalles de forma de `publicar_seo.nota` aparte y sin contar."""
    forma = SEO.nota(red, textos_red, compuesto, ajustes, datos_video, info, palabra)
    return SR.nota(forma, palabra, info, ajustes, real)


def posts_con_cifras(raiz, videos, cid, dias=365):
    """[{red, vistas, palabra, gancho}] de lo publicado del proyecto con vistas."""
    desde = ahora_lima() - dt.timedelta(days=dias)
    salida, cache = [], {}
    try:
        publicados = _publicados(raiz, _de_proyecto(videos, cid), desde)
    except Exception:                                       # noqa: BLE001
        return []
    for v, e in publicados:
        m = e.get("metricas") or {}
        vistas = m.get("vistas")
        if isinstance(vistas, bool) or not isinstance(vistas, (int, float)):
            continue
        if v["pid"] not in cache:
            cache[v["pid"]] = _leer_video(raiz, v["pid"])
        datos = cache[v["pid"]]
        palabra = e.get("palabra") if "palabra" in e else SEO.palabra_del_video(
            datos, ajustes_de(raiz, v.get("cliente") or SIN_PROYECTO))
        gancho = e.get("primera_linea") if "primera_linea" in e else primera_linea(
            (datos["textos"].get(e.get("red")) or {}).get("descripcion"))
        salida.append({"red": e.get("red"), "vistas": vistas, "palabra": palabra or "",
                       "gancho": gancho or ""})
    return salida


def _investigar(raiz, info, ajustes, videos, cid):
    pid = info["pid"]
    datos = _leer_video(raiz, pid)
    posts = posts_con_cifras(raiz, videos, cid)
    # fase 3 (seo-real-3): lo que ya te trae vistas en YouTube y Google Trends
    avisos_canal, filas = [], []
    if SC.conectado():
        try:
            filas = SC.busquedas_del_canal(raiz)
        except Exception as fallo:                          # noqa: BLE001
            # lo del canal es un añadido: si falla, se dice y se investiga igual
            avisos_canal.append(f"tu canal: {str(fallo)[:200]}")
    real = SR.investigar(info, ajustes, datos, raiz, posts=posts, clave_yt=clave_youtube(),
                         del_canal=filas, enriquecer=_enriquecer(raiz, filas, SR.publico_de(ajustes)))
    real["avisos"] = avisos_canal + list(real.get("avisos") or [])
    real["con_canal"] = bool(filas)
    real["ganchos"] = aprendido_de_resultados(raiz, videos, cid)
    with _lock(pid):
        ficha = _leer_video(raiz, pid)
        ficha["seo_real"] = real
        _escribir(_ruta_video(raiz, pid), ficha)
    _log("seo_investigado", {"video": pid, "candidatas": len(real["candidatas"]),
                             "youtube": real["con_youtube"]})


def _enriquecer(raiz, filas, publico=None):
    """Lo de la fase 3 sobre las candidatas: el canal (sus búsquedas ya suman a
    «Tu historial») y Google Trends para las cinco mejores (sube o baja), en el
    país del proyecto (`publico`, vidiq-2; None es Perú)."""
    def hecho(candidatas, avisos):
        for c in candidatas:
            SC.con_el_canal(c, filas)
        mejores = sorted(candidatas, key=lambda c: -(c.get("puntuacion") or 0))[:5]
        t = SC.tendencias([c["frase"] for c in mejores], raiz, publico)
        if t.get("error"):
            avisos.append(f"Google Trends (experimental): {t['error']}; la tendencia queda sin dato")
        for c in mejores:
            SC.con_tendencia(c, (t.get("frases") or {}).get(" ".join(c["frase"].split())[:80]))
    return hecho


def video_de_youtube(datos):
    """El id del vídeo publicado en YouTube (el último con enlace), o ""."""
    for e in reversed(datos.get("envios") or []):
        if e.get("red") == "youtube" and e.get("estado") in ("publicado", "a_mano"):
            vid = SC.id_de_youtube(e.get("url"))
            if vid:
                return vid
    return ""


def _encontraron(raiz, info):
    pid = info["pid"]
    vid = video_de_youtube(_leer_video(raiz, pid))
    try:
        resultado = SC.como_te_encontraron(raiz, vid)
    except SC.ErrorCanal as fallo:
        raise RuntimeError(str(fallo)) from None
    with _lock(pid):
        ficha = _leer_video(raiz, pid)
        ficha["seo_youtube"] = resultado
        _escribir(_ruta_video(raiz, pid), ficha)
    _log("seo_encontraron", {"video": pid, "busquedas": len(resultado.get("busquedas") or [])})


def lanzar_encontraron(raiz, info, en_hilo=True):
    """«Cómo te encontraron»: lo que dice YouTube Analytics del vídeo ya
    publicado (en hilo; `seo.trabajando.encontraron`)."""
    if not SC.conectado():
        raise ErrorPublicar("conecta antes tu canal de YouTube en Configuración", 409)
    if not video_de_youtube(_leer_video(raiz, info["pid"])):
        raise ErrorPublicar("este vídeo todavía no está publicado en YouTube (o no tiene su enlace)", 409)
    _en_marcha("encontraron", info["pid"])
    _lanzar_seo("encontraron", info["pid"], lambda: _encontraron(raiz, info), en_hilo)


def lanzar_investigar(raiz, info, ajustes, videos, cid, en_hilo=True):
    """«Investigar búsquedas»: en hilo; se sigue preguntando por la ficha
    (`seo.trabajando.investigar`)."""
    _en_marcha("investigar", info["pid"])
    _lanzar_seo("investigar", info["pid"],
                lambda: _investigar(raiz, info, ajustes, videos, cid), en_hilo)


def sugerencias_de_busqueda(frase, plazo=4, publico=None):
    """Lo que YouTube sugiere al escribir la frase, o None si el servidor no
    puede salir a internet (se dice, no se inventa)."""
    if _simular_todo():
        return [f"{frase} precio", f"{frase} cerca de mi"]
    # el mismo autocompletado que «Investigar búsquedas» (el país del proyecto)
    try:
        lista = SR.sugerencias(frase, "youtube", None, publico)
    except Exception:                                       # noqa: BLE001
        return None
    return None if lista is None else [str(x) for x in lista][:8]


def _proponer_palabras(raiz, cid, nombre, marca, contexto, proyecto, cwd):
    ajustes = ajustes_de(raiz, cid)
    instruccion = SEO.INSTRUCCION_PALABRAS.format(
        nombre=nombre or cid, marca=(marca or "—")[:1500], zona=ajustes.get("zona") or "—",
        contexto=(contexto or "—")[:8000])
    respuesta, _s = _hablar_con_claude(
        instruccion, SISTEMA, proyecto, cwd, "palabras clave del proyecto",
        lambda: (json.dumps({"principal": {"frase": "alquiler de consolas en Lima",
                                           "porque": "es lo que se busca"},
                             "secundarias": [{"frase": "fiestas infantiles", "porque": "x"}],
                             "zona": {"frase": "Lima, Perú", "porque": "y"}}),
                 {"_coste_anotado": True}))
    propuesta = SEO.normalizar_palabras(comun.extraer_json(respuesta, "las palabras clave"))
    con_internet = True
    for item in [propuesta["principal"]] + propuesta["secundarias"]:
        sug = sugerencias_de_busqueda(item["frase"], publico=SR.publico_de(ajustes))
        if sug is None:
            con_internet = False
            break
        item["sugerencias"] = sug
    propuesta["internet"] = con_internet
    propuesta["al"] = _iso_lima()
    guardar_ajustes(raiz, cid, {}, internos={"propuesta_palabras": propuesta})


def lanzar_palabras(raiz, cid, nombre, marca, contexto, proyecto=None, cwd=None, en_hilo=True):
    _en_marcha("palabras", _clave_proyecto(cid))
    _lanzar_seo("palabras", _clave_proyecto(cid),
                lambda: _proponer_palabras(raiz, cid, nombre, marca, contexto, proyecto, cwd),
                en_hilo)


def estado_palabras(cid):
    clave = _clave_proyecto(cid)
    return {"trabajando": ("palabras", clave) in _SEO_TRABAJANDO,
            "error": _error_seo("palabras", clave)}


def hashtags_recientes(raiz, pids, sin_pid=None, cuantos=5):
    """Los hashtags de los últimos vídeos del proyecto (`pids`), para no
    repetir el mismo bloque en todos los posts."""
    filas = []
    for pid in pids or []:
        if pid == sin_pid:
            continue
        try:
            datos = _leer_video(raiz, pid)
        except ErrorPublicar:
            continue
        if datos.get("escritos"):
            filas.append((str(datos["escritos"]), datos))
    vistos = []
    for _al, datos in sorted(filas, key=lambda x: x[0], reverse=True)[:cuantos]:
        for t in (datos.get("textos") or {}).values():
            for h in (t or {}).get("hashtags") or []:
                if h not in vistos:
                    vistos.append(h)
    return vistos[:30]


def primera_linea(texto):
    """La primera línea con algo (el gancho), recortada."""
    for linea in str(texto or "").splitlines():
        if linea.strip():
            return " ".join(linea.split())[:200]
    return ""


def aprendido_de_resultados(raiz, videos, cid):
    """Las primeras líneas de los posts que mejor fueron, con sus vistas, para
    dárselas a Claude como ejemplo (publicar-redes-2: `lo_que_funciono`)."""
    try:
        mejores = lo_que_funciono(raiz, videos, cid, dias=90, por="vistas", cuantos=5)
    except Exception:                                       # noqa: BLE001
        return []
    salida = []
    for p in mejores.get("posts") or []:
        primera = (str(p.get("descripcion") or "").strip().splitlines() or [""])[0][:160]
        if primera:
            vistas = (p.get("metricas") or {}).get("vistas")
            salida.append(f"{NOMBRE_RED.get(p['red'], p['red'])}, {vistas} vistas: «{primera}»")
    return salida


def _texto_para(textos_red, ajustes, extra="", red=None):
    """(texto, tags, sobran): los hashtags de la red y los fijos del proyecto,
    hasta el tope de ESA red; `sobran` son los que no caben (y no se mandan)."""
    partes = [str(textos_red.get("descripcion") or "").strip()]
    if extra:
        partes.append(extra)
    if textos_red.get("cta"):
        partes.append(str(textos_red["cta"]).strip())
    if ajustes.get("firma"):
        partes.append(str(ajustes["firma"]).strip())
    todos = _limpiar_hashtags(list(textos_red.get("hashtags") or [])
                              + _limpiar_hashtags(ajustes.get("hashtags") or ""))
    tope = SEO.tope_hashtags(red)
    tags, sobran = todos[:tope], todos[tope:]
    if tags:
        partes.append(" ".join(f"#{t}" for t in tags))
    return "\n\n".join(p for p in partes if p), tags, sobran


def marcar_short(titulo, descripcion):
    """(titulo, descripcion) de un Short con «#Shorts»: en el título si cabe
    (YouTube corta en 100), si no al final de la descripción; nunca dos veces."""
    if re.search(r"#shorts\b", f"{titulo}\n{descripcion}", re.I):
        return titulo, descripcion
    if len(titulo) + len(MARCA_SHORT) + 1 <= 100:
        return f"{titulo} {MARCA_SHORT}".strip(), descripcion
    return titulo, (f"{descripcion}\n\n{MARCA_SHORT}" if descripcion else MARCA_SHORT)[:LIMITES["youtube"]]


def _cortar(red, texto, tope):
    """El principio del texto que cabe en `tope`, sin partir un emoji."""
    if medida(red, texto) <= tope:
        return texto
    fin = min(len(texto), max(0, tope))
    while fin and medida(red, texto[:fin]) > tope:
        fin -= 1
    for a, b in _trozos_emoji(texto):
        if a < fin < b:
            fin = a
    return texto[:fin].rstrip()


def _descripcion_que_cabe(red, texto, tope):
    """La descripción hasta la última palabra entera que cabe, con «…». «» si no
    queda sitio para algo que se entienda."""
    if tope < 40:
        return ""
    corto = _cortar(red, texto, tope - medida(red, "…"))
    espacio = max(corto.rfind(" "), corto.rfind("\n"))
    if espacio > len(corto) * 0.6:
        corto = corto[:espacio]
    return corto.rstrip(" ,;:.") + "…"


def componer(red, textos_red, ajustes, info, capitulos=None, datos_video=None):
    """Lo que sale en la red: el texto para copiar y los campos de Upload-Post."""
    textos_red = textos_red or {}
    palabra = SEO.palabra_del_video(datos_video, ajustes, info)
    titulo = str(textos_red.get("titulo") or "").strip()
    extra = ""
    # los capitulos, solo en un video de YouTube de verdad: un Short no los usa
    if red == "youtube" and capitulos and encaje_de(red, info, datos_video).get("tipo") == "vídeo":
        extra = "\n".join(f"{_marca_de_tiempo(c['t'])} {c['titulo']}" for c in capitulos)
    texto, tags, sobran = _texto_para(textos_red, ajustes, extra, red)
    limite = LIMITES[red]
    avisos = []
    if sobran:
        avisos.append(f"{len(sobran)} hashtag{'s' if len(sobran) > 1 else ''} no cabe"
                      f"{'n' if len(sobran) > 1 else ''} en {NOMBRE_RED[red]} (admite "
                      f"{SEO.tope_hashtags(red)}, contando los fijos del proyecto) y no se "
                      f"manda{'n' if len(sobran) > 1 else ''}: " + " ".join(f"#{t}" for t in sobran))
    usados = medida(red, texto)               # entero, antes de recortar: el contador de la ficha
    if usados > limite:
        # se recorta la DESCRIPCIÓN: cortando por el final se perdían la llamada a
        # la acción, la firma y los hashtags
        entera = str(textos_red.get("descripcion") or "").strip()
        corta = _descripcion_que_cabe(red, entera, limite - medida(red, texto[len(entera):]))
        avisos.append(f"el texto pasa de {limite} caracteres (con la llamada a la acción y los hashtags): "
                      + ("la descripción se corta al enviarlo" if corta else "se corta al enviarlo"))
        texto = corta + texto[len(entera):] if corta else _cortar(red, texto, limite)
    campos = {}
    ia = bool(ajustes.get("marcar_ia"))
    tipo = encaje_de(red, info, datos_video).get("tipo")
    if red == "tiktok":
        campos["tiktok_title"] = texto
        if ia:
            campos["is_aigc"] = True
    elif red == "instagram":
        campos["instagram_title"] = texto
        campos["media_type"] = "REELS"
        if ia:
            campos["is_ai_generated"] = True
    elif red == "youtube":
        titulo = re.sub(r"[<>]", "", titulo or info.get("nombre") or "Vídeo")[:100]
        descripcion = re.sub(r"[<>]", "", texto)
        if tipo == "Short":
            titulo, marcada = marcar_short(titulo, descripcion)
            if marcada != descripcion:
                texto = descripcion = marcada        # lo que se copia, igual que lo que sale
        campos["youtube_title"] = titulo
        campos["youtube_description"] = descripcion
        # las etiquetas: la palabra clave, las secundarias y los hashtags
        etiquetas = SEO.etiquetas_youtube(ajustes, palabra, tags, info)
        if etiquetas:
            campos["tags[]"] = etiquetas
        campos["privacyStatus"] = ajustes.get("privacidad_youtube") or "public"
        # YouTube avisa de fabrica: solo se manda cuando NO se quiere (el campo
        # no esta en la documentacion de Upload-Post que se leyo; ver NOVEDADES)
        if not ajustes.get("avisar_youtube"):
            campos["notifySubscribers"] = False
            # el nombre que trae ahora la documentación de /api/upload (20-10)
            campos["youtube_notify_subscribers"] = False
        if ia:
            campos["containsSyntheticMedia"] = True
        if not titulo.strip():
            avisos.append("YouTube necesita título")
    elif red in RD.REDES:
        extra, avisos_red = RD.campos(red, texto, titulo, textos_red, ajustes, info, ia)
        campos.update(extra)
        avisos += avisos_red
    elif red == "facebook":
        campos["facebook_title"] = titulo[:255]
        campos["facebook_description"] = texto
        campos["facebook_media_type"] = "REELS" if tipo == "Reel" else "VIDEO"
        if ajustes.get("facebook_pagina"):
            campos["facebook_page_id"] = ajustes["facebook_pagina"]
        if ia:
            campos["facebook_is_ai_generated"] = True
    extra_seo, avisos_seo = SEO.campos_extra(red, textos_red, ajustes, datos_video, info, palabra)
    campos.update(extra_seo)
    avisos += avisos_seo
    if not str(textos_red.get("descripcion") or "").strip():
        avisos.append("sin texto todavía")
    return {"texto": texto, "titulo": titulo if red in CON_TITULO else "",
            "campos": campos, "avisos": avisos, "tags": tags, "usados": usados}


# ----------------------------------------------------------- textos a mano

MAX_TEXTO_PORTADA_GUION = 80
MAX_IMAGEN_PORTADA_GUION = 600


def limpiar_portada_guion(valor):
    """La portada propuesta en el guion de la Parrilla (rama portada-en-guion,
    04-11): {texto, imagen} limpios, o {} si no dice qué imagen dibujar.

    Vive en la ficha de Publicar del vídeo, fuera de params y firmas (regla 1):
    la escribe la creación del vídeo y la corrige la caja de Publicar."""
    valor = valor if isinstance(valor, dict) else {}
    imagen = " ".join(str(valor.get("imagen") or "").split())[:MAX_IMAGEN_PORTADA_GUION]
    if not imagen:
        return {}
    texto = " ".join(str(valor.get("texto") or "").split())[:MAX_TEXTO_PORTADA_GUION]
    return {"texto": texto, "imagen": imagen}


def guardar_portada_guion(raiz, pid, valor):
    """La portada del guion, al crear el vídeo. Solo si el guion la trae: un
    vídeo sin ella no gana ningún campo. -> lo guardado o {}"""
    limpia = limpiar_portada_guion(valor)
    if not limpia:
        return {}
    with _lock(pid):
        ficha = _leer_video(raiz, pid)
        ficha["portada_guion"] = dict(limpia, origen="parrilla")
        _escribir(_ruta_video(raiz, pid), ficha)
    return ficha["portada_guion"]


def marcar_copiado(raiz, pid, red=""):
    """Apunta que se copiaron los textos de una red para publicarlos a mano. -> {red: cuando}

    Rama piloto-lista (11-11-2026): el piloto quita de su lista un video que
    ya salio, y copiar sus textos es la forma de publicar sin Upload-Post. No
    es un envio (no cuenta como publicado en ninguna otra parte): solo esto."""
    red = red if red in REDES else "_"
    with _lock(pid):
        ficha = _leer_video(raiz, pid)
        copiado = dict(ficha.get("copiado") or {})
        copiado[red] = ahora_lima().strftime("%Y-%m-%dT%H:%M:%S")
        ficha["copiado"] = copiado
        _escribir(_ruta_video(raiz, pid), ficha)
    return copiado


#: Tope de lo que se guarda de un texto (la red más larga admite 5.000)
MAX_TEXTO_GUARDADO = 10000


def guardar_ficha(raiz, pid, cambios):
    cambios = cambios if isinstance(cambios, dict) else {}
    with _lock(pid):
        ficha = _leer_video(raiz, pid)
        if "redes" in cambios:
            redes = cambios["redes"]
            if not isinstance(redes, list) or any(r not in REDES for r in redes):
                raise ErrorPublicar("las redes son: " + ", ".join(REDES))
            ficha["redes"] = [r for r in REDES if r in redes]
            ficha["redes_puestas"] = True
        if "textos" in cambios:
            textos = cambios["textos"]
            if not isinstance(textos, dict):
                raise ErrorPublicar("«textos» va por red")
            for red, valor in textos.items():
                if red not in REDES or not isinstance(valor, dict):
                    raise ErrorPublicar(f"red desconocida: {red}")
                actual = dict(ficha["textos"].get(red) or {})
                for campo in ("titulo", "descripcion", "cta"):
                    if campo in valor:
                        if not isinstance(valor[campo], str):
                            raise ErrorPublicar(f"«{campo}» es un texto")
                        # EL TEXTO SE GUARDA ENTERO aunque pase del límite: cortarlo aquí
                        # se comía el final sin decirlo. Lo corta `componer`, con su aviso
                        if campo == "descripcion" and len(valor[campo]) > MAX_TEXTO_GUARDADO:
                            raise ErrorPublicar(f"el texto de {NOMBRE_RED[red]} pasa de "
                                                f"{MAX_TEXTO_GUARDADO} caracteres: acórtalo")
                        actual[campo] = valor[campo] if campo == "descripcion" \
                            else valor[campo][:LIMITES[red]]
                if "hashtags" in valor:
                    actual["hashtags"] = _limpiar_hashtags(valor["hashtags"])
                if "alt" in valor:
                    if not isinstance(valor["alt"], str):
                        raise ErrorPublicar("«alt» es un texto")
                    actual["alt"] = " ".join(valor["alt"].split())[:1000]
                if "primer_comentario" in valor:
                    if not isinstance(valor["primer_comentario"], str):
                        raise ErrorPublicar("«primer_comentario» es un texto")
                    actual["primer_comentario"] = valor["primer_comentario"].strip()[:500]
                ficha["textos"][red] = actual
            ficha["editado"] = True
        if "capitulos" in cambios:
            caps = cambios["capitulos"]
            if not isinstance(caps, list):
                raise ErrorPublicar("«capitulos» es una lista")
            limpios = []
            for c in caps[:60]:
                if isinstance(c, dict) and str(c.get("titulo") or "").strip():
                    try:
                        limpios.append({"t": max(0, int(c.get("t") or 0)),
                                        "titulo": " ".join(str(c["titulo"]).split())[:80]})
                    except (TypeError, ValueError):
                        raise ErrorPublicar("cada capítulo lleva su segundo y su título") from None
            ficha["capitulos"] = limpios
        for campo, largo in (("palabra_clave", 80), ("colaboradores", 200), ("etiquetas", 600)):
            if campo in cambios:
                if not isinstance(cambios[campo], str) or len(cambios[campo]) > largo:
                    raise ErrorPublicar(f"«{campo}» es un texto de hasta {largo} caracteres")
                ficha[campo] = " ".join(cambios[campo].split())
        if "aceptar_seo" in cambios:
            _aceptar_seo(ficha, cambios["aceptar_seo"])
        if cambios.get("descartar_seo"):
            ficha.pop("seo_propuesta", None)
        if isinstance(cambios.get("rechazar_seo"), dict):
            # «Dejar el mío»: ese cambio sale de la propuesta y el texto no se toca
            redes_p = ((ficha.get("seo_propuesta") or {}).get("redes")) or {}
            for red, campos in cambios["rechazar_seo"].items():
                for campo in campos if isinstance(campos, list) else []:
                    ((redes_p.get(red) or {}).get("campos") or {}).pop(campo, None)
                if red in redes_p and not redes_p[red].get("campos"):
                    del redes_p[red]
            if not redes_p:
                ficha.pop("seo_propuesta", None)
        if "youtube_formato" in cambios:
            if cambios["youtube_formato"] not in FORMATOS_YOUTUBE:
                raise ErrorPublicar("«youtube_formato» es auto, short o video")
            if cambios["youtube_formato"] == "auto":
                ficha.pop("youtube_formato", None)
            else:
                ficha["youtube_formato"] = cambios["youtube_formato"]
        if "portada_guion" in cambios:
            # la portada propuesta en el guion (rama portada-en-guion): se
            # corrige, no se borra; sin descripción no hay nada que dibujar
            if not isinstance(cambios["portada_guion"], dict):
                raise ErrorPublicar("«portada_guion» es {texto, imagen}")
            for campo in ("texto", "imagen"):
                if not isinstance(cambios["portada_guion"].get(campo, ""), str):
                    raise ErrorPublicar(f"«{campo}» de la portada es un texto")
            nueva = limpiar_portada_guion(cambios["portada_guion"])
            if not nueva.get("imagen"):
                raise ErrorPublicar("la portada del guion necesita la descripción de su imagen")
            ficha["portada_guion"] = dict(ficha.get("portada_guion") or {}, **nueva)
        if "portada" in cambios:
            ficha["portada"] = _validar_portada(cambios["portada"], ficha.get("portada"))
            if cambios["portada"].get("quitar_imagen"):
                try:
                    os.remove(ruta_portada(raiz, pid))
                except OSError:
                    pass
                ficha["portada"]["imagen"] = ""
        _escribir(_ruta_video(raiz, pid), ficha)
    return ficha


# ------------------------------------------------- los subtitulos de YouTube
#
# EXTRAS DE YOUTUBE (rama `extras-youtube`, 12-11-2026). Upload-Post sube a
# YouTube una pista de subtitulos (`youtube_subtitle_file_N`, con su idioma
# BCP-47): YouTube la ensena con «CC», la usa para buscar y, con ella, sus
# traducciones automaticas salen mucho mejor que desde el audio. Se sacan de lo
# MISMO que dibuja el subtitulo del video (`subtitulos.de_escena`: las marcas
# de tiempo de cada palabra de la voz y lo corregido a mano), asi que dicen lo
# que se oye y cuando se oye. Un plano cuyo texto y marcas no cuadran no da
# subtitulo (la misma guarda que el video): mejor un hueco que uno desplazado.

#: El nombre que YouTube ensena para cada idioma de la pista
NOMBRES_IDIOMA_SUBTITULOS = {"es": "Español", "en": "English", "pt": "Português",
                             "fr": "Français", "it": "Italiano", "de": "Deutsch"}
#: Lo minimo que dura un subtitulo en pantalla, en segundos
MIN_SUBTITULO_S = 0.6


def _tiempo_srt(segundos):
    ms = int(round(max(0.0, float(segundos)) * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def idioma_bcp47(idioma):
    """«es», «es-PE», «español» -> «es»; vacio -> «es» (el idioma del Estudio);
    lo que no se entiende -> «»: sin pista, mejor que una con la etiqueta mal."""
    crudo = str(idioma or "").split("(")[0].strip().lower().replace("_", "-")
    if not crudo:
        return "es"
    if crudo in ("español", "espanol", "castellano", "spanish"):
        return "es"
    if crudo in ("english", "inglés", "ingles"):
        return "en"
    if crudo in ("português", "portugues", "portuguese"):
        return "pt"
    base = crudo.split("-")[0]
    return base if re.fullmatch(r"[a-z]{2,3}", base or "") else ""


def subtitulos_srt(escenas, idioma=None, escritos=None, duracion=None):
    """El fichero .srt del video, de sus escenas montadas. -> str («» si nada).

    `escenas`: las del plan (con `t_in`, `narracion` y `marcas`), en el reloj
    del video. `escritos`: {id_escena: (texto, ancla)} con lo corregido a mano
    (lo mismo que usa el subtitulo dibujado). Los subtitulos van en orden, sin
    pisarse y sin pasar de `duracion`."""
    import subtitulos as SUB
    piezas = []
    origen = _origen_escenas(escenas)
    for e in escenas or []:
        if not isinstance(e, dict):
            continue
        try:
            t_in = float(e.get("t_in") or 0.0) - origen
        except (TypeError, ValueError):
            continue
        texto, ancla = (escritos or {}).get(str(e.get("id")), ("", ""))
        try:
            trozos = SUB.de_escena(e, idioma=idioma, texto=texto or "", ancla=ancla or "")
        except Exception:                                   # noqa: BLE001
            trozos = []
        for t in trozos:
            # «-->» es la flecha del propio formato: dentro del texto lo rompe
            linea = " ".join(str(t.get("texto") or "").replace("-->", "→").split())
            if not linea:
                continue
            piezas.append([t_in + float(t["desde"]), t_in + float(t["hasta"]), linea])
    piezas.sort(key=lambda x: x[0])
    tope = float(duracion) if duracion else None
    salida = []
    for i, (desde, hasta, linea) in enumerate(piezas):
        siguiente = piezas[i + 1][0] if i + 1 < len(piezas) else None
        hasta = max(hasta, desde + MIN_SUBTITULO_S)
        if siguiente is not None:
            hasta = min(hasta, siguiente)
        if tope is not None:
            if desde >= tope:
                break
            hasta = min(hasta, tope)
        if hasta <= desde:
            continue
        salida.append(f"{len(salida) + 1}\n{_tiempo_srt(desde)} --> {_tiempo_srt(hasta)}\n{linea}\n")
    return "\n".join(salida)


def ruta_subtitulos(raiz, pid, lote):
    """El .srt que se manda con un lote (uno por lote: dos envios no se pisan)."""
    _ruta_video(raiz, pid)                         # valida el pid
    nombre = f"{pid}_{re.sub(r'[^a-z0-9]', '', str(lote).lower())[:16]}.srt"
    return os.path.join(carpeta(raiz), "subtitulos", nombre)


def campos_subtitulos(raiz, info, redes, lote, ajustes):
    """({campos}, [ficheros]) de la pista de subtitulos de YouTube, o ({}, [])
    si no va YouTube, el proyecto la apago o el video no da subtitulos."""
    if "youtube" not in (redes or []) or not (ajustes or {}).get("subtitulos_youtube", True):
        return {}, []
    idioma = idioma_bcp47((info or {}).get("idioma"))
    if not idioma:
        return {}, []
    # se calcula AQUI, al mandar, y no al abrir cada pantalla de Publicar
    srt = (info or {}).get("srt")
    srt = str((srt() if callable(srt) else srt) or "").strip()
    if not srt:
        return {}, []
    ruta = ruta_subtitulos(raiz, info["pid"], lote)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    temporal = f"{ruta}.{uuid.uuid4().hex[:6]}.tmp"
    with open(temporal, "w", encoding="utf-8") as fh:
        fh.write(srt + "\n")
    os.replace(temporal, ruta)
    return ({"youtube_subtitle_language_0": idioma,
             "youtube_subtitle_name_0": NOMBRES_IDIOMA_SUBTITULOS.get(idioma, idioma)},
            [("youtube_subtitle_file_0", ruta)])


# ------------------------------------------------------------------ la portada
#
# Lo que cada red acepta (docs de Upload-Post, 16-10-2026):
#   Instagram: thumb_offset (ms) o cover_image (JPEG, 8 MB)
#   TikTok:    cover_timestamp (ms) o tiktok_cover_image (solo con la funcion
#              «cover_image» en la cuenta: por eso va aparte y apagado)
#   YouTube:   thumbnail (2 MB; solo canales VERIFICADOS: aparte y apagado)
#   Facebook:  facebook_thumbnail (10 MB), solo si sale como VIDEO, no Reel
# Sin nada elegido no se manda nada y cada red pone la suya.

PORTADA_DEFECTO = {"ms": None, "imagen": "", "youtube": False, "tiktok_imagen": False}
MAX_BYTES_PORTADA = 15 * 1024 * 1024
#: YouTube no acepta una miniatura de mas de 2 MB.
MAX_BYTES_MINIATURA = 2 * 1024 * 1024


def portada_de(datos):
    salida = dict(PORTADA_DEFECTO)
    if isinstance((datos or {}).get("portada"), dict):
        salida.update({k: v for k, v in datos["portada"].items() if k in PORTADA_DEFECTO})
    return salida


def _validar_portada(cambios, actual):
    if not isinstance(cambios, dict):
        raise ErrorPublicar("«portada» va como {ms, youtube, tiktok_imagen}")
    salida = portada_de({"portada": actual})
    if "ms" in cambios:
        ms = cambios["ms"]
        if ms is None or ms == "":
            salida["ms"] = None
        else:
            try:
                ms = int(ms)
            except (TypeError, ValueError):
                raise ErrorPublicar("el fotograma de la portada va en milisegundos") from None
            if ms < 0 or ms > 4 * 3600 * 1000:
                raise ErrorPublicar("ese fotograma no está en el vídeo")
            salida["ms"] = ms
    for k in ("youtube", "tiktok_imagen"):
        if k in cambios:
            if not isinstance(cambios[k], bool):
                raise ErrorPublicar(f"«{k}» es sí o no")
            salida[k] = cambios[k]
    return salida


def ruta_portada(raiz, pid, cual="imagen"):
    """`cual`: "imagen" (la subida) o el lote cuyo fotograma se manda: cada
    lote el suyo, para que dos envios a la vez no se pisen."""
    _ruta_video(raiz, pid)                         # valida el pid
    nombre = f"{pid}.jpg" if cual == "imagen" else \
        f"{pid}_fotograma_{re.sub(r'[^a-z0-9]', '', str(cual).lower())[:16]}.jpg"
    return os.path.join(carpeta(raiz), "portadas", nombre)


def _ffmpeg():
    ruta = shutil.which("ffmpeg")
    if not ruta:
        raise ErrorPublicar("falta ffmpeg en el servidor", 500)
    return ruta


def fotograma(mp4, ms, destino, ancho=0, calidad=3):
    """Saca el fotograma del segundo ms/1000 a un JPEG. Devuelve `destino`."""
    if not mp4 or not os.path.isfile(mp4):
        raise ErrorPublicar("no encuentro el MP4 del vídeo", 404)
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    temporal = f"{destino}.{uuid.uuid4().hex[:6]}.jpg"
    orden = [_ffmpeg(), "-v", "error", "-y", "-ss", f"{max(0, int(ms or 0)) / 1000:.3f}",
             "-i", mp4, "-frames:v", "1"]
    if ancho:
        orden += ["-vf", f"scale={int(ancho)}:-2"]
    orden += ["-q:v", str(calidad), temporal]
    try:
        subprocess.run(orden, capture_output=True, timeout=40, check=False)
        if not os.path.isfile(temporal) or os.path.getsize(temporal) == 0:
            # pasado el final ffmpeg no saca nada
            raise ErrorPublicar("ese momento está fuera del vídeo", 400)
        os.replace(temporal, destino)
    except (OSError, subprocess.SubprocessError) as fallo:
        raise ErrorPublicar(f"no he podido sacar el fotograma: {fallo}", 500) from None
    finally:
        _quitar(temporal)
    return destino


def _quitar(ruta):
    try:
        os.remove(ruta)
    except OSError:
        pass


def guardar_imagen_portada(raiz, pid, contenido, extension):
    """La imagen subida, pasada a JPEG de 1920 px como mucho y menos de 2 MB
    (lo mas estricto: la miniatura de YouTube)."""
    if extension not in (".jpg", ".jpeg", ".png", ".webp"):
        raise ErrorPublicar("la portada tiene que ser JPG, PNG o WebP")
    if not contenido or len(contenido) > MAX_BYTES_PORTADA:
        raise ErrorPublicar("la portada tiene que pesar menos de 15 MB")
    # EL FORMATO LO DICEN LOS BYTES, y ffmpeg lo lee SOLO como imagen: si
    # adivinara, un «.png» que fuera una lista HLS podria leer ficheros del
    # servidor y devolverlos en la portada.
    if contenido[:8] == b"\x89PNG\r\n\x1a\n":
        lector = "png_pipe"
    elif contenido[:3] == b"\xff\xd8\xff":
        lector = "jpeg_pipe"
    elif contenido[:4] == b"RIFF" and contenido[8:12] == b"WEBP":
        lector = "webp_pipe"
    else:
        raise ErrorPublicar("esa imagen no es un JPG, PNG o WebP de verdad")
    destino = ruta_portada(raiz, pid)
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    original = f"{destino}.{uuid.uuid4().hex[:8]}.subida"
    with open(original, "wb") as fh:
        fh.write(contenido)
    try:
        for calidad in (3, 6, 10, 16):
            temporal = f"{destino}.{uuid.uuid4().hex[:6]}.jpg"
            subprocess.run([_ffmpeg(), "-v", "error", "-y", "-f", lector, "-i", original,
                            "-frames:v", "1",
                            "-vf", "scale='min(1920,iw)':-2", "-q:v", str(calidad), temporal],
                           capture_output=True, timeout=40, check=False)
            try:
                if not os.path.isfile(temporal) or not os.path.getsize(temporal):
                    raise ErrorPublicar("esa imagen no se puede leer")
                if os.path.getsize(temporal) <= MAX_BYTES_MINIATURA or calidad == 16:
                    os.replace(temporal, destino)
                    break
            finally:
                _quitar(temporal)
    except (OSError, subprocess.SubprocessError) as fallo:
        raise ErrorPublicar(f"no he podido guardar la portada: {fallo}", 500) from None
    finally:
        _quitar(original)
    sello = hashlib.sha1(contenido).hexdigest()[:10]
    with _lock(pid):
        ficha = _leer_video(raiz, pid)
        ficha["portada"] = dict(portada_de(ficha), imagen=sello)
        _escribir(_ruta_video(raiz, pid), ficha)
    return ficha["portada"]


#: Las redes que admiten portada por Upload-Post (21-10-2026). Las demás
#: (Threads, Bluesky, Discord, Telegram, Mastodon, Google) no tienen ningún
#: campo de portada: no se les manda nada.
REDES_CON_PORTADA = ("instagram", "tiktok", "youtube", "facebook", "linkedin", "x", "pinterest")


def tiktok_puede_portada(ajustes):
    """¿La cuenta de TikTok del proyecto tiene la capacidad «cover_image»?
    (la dice Upload-Post al ver las cuentas)."""
    cuenta = ((ajustes or {}).get("cuentas") or {}).get("tiktok") or {}
    return "cover_image" in (cuenta.get("capacidades") or [])


def campos_portada(raiz, info, datos, redes, lote="vista", ajustes=None):
    """(campos, ficheros) de la portada para Upload-Post, segun lo elegido."""
    portada = portada_de(datos)
    campos, ficheros = {}, []
    imagen = ruta_portada(raiz, info["pid"]) if portada["imagen"] else ""
    if imagen and not os.path.isfile(imagen):
        imagen = ""
    ms = portada["ms"]
    if not imagen and ms is None:
        return campos, ficheros
    # SIEMPRE DENTRO DEL VIDEO: si se volvio a montar mas corto, el momento
    # elegido podria caer fuera y la red rechazar la subida
    try:
        duracion_ms = int(float(info.get("duracion_s") or 0) * 1000)
    except (TypeError, ValueError):
        duracion_ms = 0
    if ms is not None and duracion_ms > 0:
        ms = max(0, min(int(ms), duracion_ms - 100))
    foto = imagen
    if not foto and (("youtube" in redes and portada["youtube"])
                     or any(r in redes for r in ("facebook", "linkedin", "x"))):
        try:
            foto = fotograma(info.get("mp4"), ms, ruta_portada(raiz, info["pid"], lote))
        except ErrorPublicar:
            foto = ""            # sin el fotograma, cada red pone la suya
    if "instagram" in redes:
        if imagen:
            ficheros.append(("cover_image", imagen))
        else:
            campos["thumb_offset"] = str(ms)
    if "tiktok" in redes:
        if imagen and (portada["tiktok_imagen"] or tiktok_puede_portada(ajustes)):
            ficheros.append(("tiktok_cover_image", imagen))
        elif ms is not None:
            campos["cover_timestamp"] = int(ms)
    if "youtube" in redes and portada["youtube"] and foto \
            and os.path.getsize(foto) <= MAX_BYTES_MINIATURA:
        ficheros.append(("thumbnail", foto))
    if "facebook" in redes and foto and \
            encaje_de("facebook", info, datos).get("tipo") != "Reel":
        ficheros.append(("facebook_thumbnail", foto))
    # LINKEDIN Y X (21-10): el mismo campo «thumbnail» que YouTube. YouTube va
    # en su propia subida cuando sale con otras redes; aun así, si va en la
    # misma, solo se manda si a YouTube también se le quería mandar.
    otras = [r for r in ("linkedin", "x") if r in redes]
    if otras and foto and not any(n == "thumbnail" for n, _r in ficheros) \
            and ("youtube" not in redes or portada["youtube"]) \
            and os.path.getsize(foto) <= MAX_BYTES_MINIATURA:
        ficheros.append(("thumbnail", foto))
    # PINTEREST: la imagen (en base64) o el momento del vídeo, en segundos
    if "pinterest" in redes:
        if imagen:
            with open(imagen, "rb") as fh:
                campos["pinterest_cover_image_data"] = base64.b64encode(fh.read()).decode("ascii")
            campos["pinterest_cover_image_content_type"] = "image/jpeg"
        elif ms is not None:
            campos["pinterest_cover_image_key_frame_time"] = str(max(0, int(ms) // 1000))
    return campos, ficheros


def portada_mandada(red, campos, ficheros):
    """Lo que se mandó de portada a UNA red, en palabras (portadas-2, 21-10):
    el envío lo guarda para que se vea si la portada salió de aquí o no."""
    nombres = {nombre for nombre, _ruta in ficheros or []}
    campos = campos or {}

    def segundo(ms):
        try:
            return f"el fotograma del segundo {int(ms) / 1000:.1f}".replace(".", ",")
        except (TypeError, ValueError):
            return "un fotograma"
    if red == "instagram":
        if "cover_image" in nombres:
            return "tu imagen de portada"
        return segundo(campos["thumb_offset"]) if "thumb_offset" in campos else ""
    if red == "tiktok":
        if "tiktok_cover_image" in nombres:
            return "tu imagen de portada (solo si tu cuenta tiene el permiso «cover_image»)"
        return segundo(campos["cover_timestamp"]) if "cover_timestamp" in campos else ""
    if red == "youtube":
        return "tu miniatura (solo si el canal está verificado)" if "thumbnail" in nombres else ""
    if red == "facebook":
        return "tu miniatura" if "facebook_thumbnail" in nombres else ""
    if red in ("linkedin", "x"):
        return "tu miniatura" if "thumbnail" in nombres else ""
    if red == "pinterest":
        if "pinterest_cover_image_data" in campos:
            return "tu imagen de portada"
        if "pinterest_cover_image_key_frame_time" in campos:
            return f"el fotograma del segundo {campos['pinterest_cover_image_key_frame_time']}"
        return ""
    return None          # una red sin portada por Upload-Post: no se dice nada


# -------------------------------------------------------------- la ficha

#: LO PROGRAMADO QUE YA DEBIÓ SALIR (20-10-2026: a las 12:22 seguían en
#: «programado» cuatro envíos de las 09:00). Pasado este margen desde su hora,
#: la pantalla dice «debería haber salido a las 09:00» con «Comprobar».
MARGEN_SALIDA_S = 600
#: Si Upload-Post sigue sin dar su estado, cada cuánto se le vuelve a preguntar
#: (una hora después de su hora ya no cambia cada 15 s).
RESPIRO_VENCIDO_S = 300


def debio_salir(e, ahora=None):
    """True si un envío programado ya pasó su hora (con margen) y sigue como
    programado: Upload-Post todavía no ha dicho que salió."""
    if (e or {}).get("estado") != "programado":
        return False
    momento = _leer_momento(e.get("cuando"))
    ahora = ahora or ahora_lima()
    return bool(momento and (ahora - momento).total_seconds() > MARGEN_SALIDA_S)


def _envio_publico(e):
    return dict(_envio_publico_campos(e), debio_salir=debio_salir(e))


def _envio_publico_campos(e):
    return {k: (sin_ceros_imposibles(e.get(k)) if k == "metricas" else e.get(k)) for k in (
        "id", "red", "estado", "modo", "cuando", "creado", "actualizado", "url",
        "error", "lote", "perfil", "mp4_huella", "nota", "programado_para", "sin_hora",
        "metricas", "enviado", "texto_publicado", "recortado", "tipo", "portada",
        "subtitulos", "a_su_hora", "sube", "subido", "vuelve")}


def redes_visibles(ajustes, datos=None):
    """Las redes que se enseñan en un proyecto (publicar-mas): las que se
    eligieron en «Redes de este proyecto», mas las que ya se usan (marcadas por
    defecto, marcadas en el video o con algun envio): una red con un envio no
    desaparece de la pantalla por quitarla de la lista."""
    datos = datos or {}
    puestas = set(ajustes.get("redes_visibles") or REDES_CLASICAS)
    puestas |= set(ajustes.get("redes") or [])
    if datos.get("redes_puestas"):
        puestas |= set(datos.get("redes") or [])
    puestas |= {e.get("red") for e in datos.get("envios") or []}
    return [r for r in REDES if r in puestas]


def ficha(raiz, info, ajustes):
    """Todo lo que la pantalla de un vídeo necesita para publicarlo."""
    pid = info["pid"]
    datos = _leer_video(raiz, pid)
    redes = datos["redes"] if datos.get("redes_puestas") else list(ajustes.get("redes") or REDES)
    huella = huella_origen(info) if info.get("montado") else ""
    hay_textos = any(str((datos["textos"].get(r) or {}).get("descripcion") or "").strip()
                     for r in REDES)
    desactualizada = bool(hay_textos and datos.get("huella") and huella
                          and datos["huella"] != huella)
    compuestos = {r: componer(r, datos["textos"].get(r), ajustes, info, datos.get("capitulos"),
                              datos)
                  for r in REDES}
    palabra, origen = SEO.palabra_y_origen(datos, ajustes, info)
    con_youtube = clave_youtube()
    real = seo_real_de(datos)
    if real is not None and real is not datos.get("seo_real"):
        _caducar_seo_real(raiz, pid)          # lo de YouTube no se guarda más de 30 días
    notas_seo = {r: nota_seo(r, datos["textos"].get(r), compuestos[r], ajustes, datos, info,
                             palabra, real)
                 for r in REDES}
    for r in compuestos:
        compuestos[r].pop("campos", None)
    # «CON ESTOS CAMBIOS: 57 → 72» (notas del 19-10): la misma nota del Studio,
    # sobre los textos con lo que Claude propone y nadie ha aceptado todavía
    con_propuesta = {}
    for r, p in (((datos.get("seo_propuesta") or {}).get("redes")) or {}).items():
        if r not in REDES or not (p or {}).get("campos"):
            continue
        nuevos = dict(datos["textos"].get(r) or {},
                      **{c: v.get("despues") for c, v in p["campos"].items()})
        con_propuesta[r] = nota_seo(r, nuevos, componer(r, nuevos, ajustes, info, datos.get("capitulos"),
                                                         datos),
                                    ajustes, datos, info, palabra, real)["nota"]
    envios = [_envio_publico(e) for e in datos["envios"]]
    try:
        cambiados = programados_cambiados(datos, ajustes, info)
        # cancelarlo cuando no se podría volver a programar es quedarse sin él
        espera = _espera_al_cliente(raiz, pid, info, ajustes, [c["red"] for c in cambiados],
                                    datos=datos) if cambiados else ""
    except Exception as fallo:                              # noqa: BLE001
        # un aviso no puede dejar sin ficha al vídeo
        _log("programados_cambiados", {"video": pid, "error": str(fallo)[:300]})
        cambiados, espera = [], ""
    return {
        "pid": pid, "nombre": info.get("nombre") or pid,
        "cliente": info.get("cliente") or "", "cliente_nombre": info.get("cliente_nombre") or "",
        "montado": bool(info.get("montado")), "mp4": info.get("mp4_rel") or "",
        "formato": info.get("formato") or "horizontal",
        "duracion_s": info.get("duracion_s") or 0,
        "redes": redes, "textos": datos["textos"], "capitulos": datos.get("capitulos") or [],
        "redes_visibles": redes_visibles(ajustes, datos),
        # lo que la pantalla necesita saber de cada red para pintar sus campos
        "formato_redes": {r: {"titulo": (100 if r == "youtube" else 255 if r == "facebook"
                                         else RD.TITULOS.get(r, 0)),
                              "alt": RD.ALT.get(r, 0), "limite": LIMITES.get(r, 0),
                              "falta": RD.falta(r, ajustes) if r in RD.REDES else "",
                              "cifras": r in UP.CON_CIFRAS_POST}
                          for r in REDES},
        "capitulos_posibles": len(info.get("capitulos_base") or []),
        "compuestos": compuestos,
        "encaje": {r: encaje_de(r, info, datos) for r in REDES},
        "youtube_formato": datos.get("youtube_formato") or "auto",
        "desactualizada": desactualizada, "escritos": datos.get("escritos") or "",
        "editado": bool(datos.get("editado")),
        "portada": portada_de(datos),
        # la portada propuesta en el guion de la Parrilla ({} si no la trae)
        "portada_guion": dict(datos.get("portada_guion") or {}),
        # ¿la cuenta de TikTok tiene «cover_image»? (portadas-2: entonces lleva tu imagen sola)
        "tiktok_portada_propia": tiktok_puede_portada(ajustes),
        # cuántos emojis lleva cada texto y si se queda corto (aviso aparte: la
        # nota SEO no lo cuenta)
        "emojis": emojis_de_ficha(datos["textos"], ajustes, REDES),
        "seo": {
            "palabra": palabra, "palabra_propia": str(datos.get("palabra_clave") or ""),
            "palabra_propuesta": str(datos.get("palabra_propuesta") or ""),
            "colaboradores": str(datos.get("colaboradores") or ""),
            "etiquetas": str(datos.get("etiquetas") or ""),
            "notas": notas_seo, "propuesta": datos.get("seo_propuesta") or {},
            "notas_con_propuesta": con_propuesta,
            "ganchos": datos.get("ganchos") or {},
            "titulos": datos.get("titulos_opciones") or {},
            "trabajando": {t: dict(v) for (t, c), v in list(_SEO_TRABAJANDO.items()) if c == pid},
            "errores": {t: _error_seo(t, c) for (t, c) in list(_SEO_ERRORES) if c == pid
                        and _error_seo(t, c)},
            "nombre_fichero": SEO.nombre_fichero(palabra, info.get("nombre"), pid),
            # rama seo-real: la última investigación de búsquedas y si la
            # palabra del proyecto se ha dejado fuera por no ser de este vídeo
            "real": real or {},
            # vidiq-2: dónde se miden las búsquedas de este proyecto ahora
            "publico": SR.vista_publico(SR.publico_de(ajustes)),
            "palabra_origen": origen,
            "proyecto_fuera": bool(ajustes.get("palabra_clave") and not datos.get("palabra_clave")
                                   and origen != "proyecto"),
            "con_youtube": bool(con_youtube),
            "cupo_youtube": SR.cupo(raiz) if con_youtube else None,
            # fase 3 (seo-real-3): el canal conectado y lo que dijo del vídeo
            "canal": SC.estado(),
            # lo de YouTube Analytics, 30 días como mucho (como lo de la API de datos)
            "encontraron": ({} if SR.caducada(datos.get("seo_youtube"))
                            else datos.get("seo_youtube") or {}),
            "en_youtube": bool(video_de_youtube(datos)),
        },
        "escribiendo": pid in _ESCRIBIENDO, "error_textos": _ERRORES_TEXTOS.get(pid, ""),
        "error_redes": _REDES_FALLIDAS.get(pid, []) if pid in _ERRORES_TEXTOS else [],
        "escribiendo_desde": (_ESCRIBIENDO.get(pid) or {}).get("desde", ""),
        "escribiendo_redes": (_ESCRIBIENDO.get(pid) or {}).get("redes", []),
        "envios": sorted(envios, key=lambda e: str(e.get("cuando") or ""), reverse=True),
        "programados_cambiados": cambiados,
        "programados_freno": _por_que_espera(espera) if espera else "",
        "freno_cliente": _freno_por_red(raiz, pid, info, ajustes, redes, datos),
        "ajustes": {k: v for k, v in ajustes.items() if k != "cuentas"},
        "cuentas": ajustes.get("cuentas") or {},
        "clave": estado_clave(), "hora_sugerida": proxima_hora(ajustes.get("hora")),
        "ahora": _iso_lima(),
    }


def proxima_hora(hora):
    """La próxima vez que el reloj de Lima marca esa hora (hoy o mañana)."""
    try:
        h, m = [int(x) for x in str(hora or "19:00").split(":")]
    except ValueError:
        h, m = 19, 0
    ahora = ahora_lima()
    momento = ahora.replace(hour=h, minute=m, second=0)
    if momento <= ahora + dt.timedelta(minutes=5):
        momento += dt.timedelta(days=1)
    return momento.strftime("%Y-%m-%dT%H:%M")


# ---------------------------------------------------------------- enviar

def textos_para_el_cliente(datos, ajustes, info=None):
    """{red: {titulo, texto, primer_comentario}} de cada red con texto: lo que
    SALE, compuesto como al enviarlo (`componer`: la llamada a la acción, la
    firma, los hashtags que caben, los capítulos de YouTube, #Shorts y el
    recorte de la red), para que el cliente apruebe eso mismo
    (publicar-redes-3)."""
    salida = {}
    for red in REDES:
        t = ((datos or {}).get("textos") or {}).get(red) or {}
        if not str(t.get("descripcion") or "").strip():
            continue
        if info:
            comp = componer(red, t, ajustes or {}, info, (datos or {}).get("capitulos"), datos)
            titulo, texto = comp.get("titulo") or "", comp.get("texto") or ""
        else:
            titulo, texto = str(t.get("titulo") or ""), _texto_para(t, ajustes or {}, "", red)[0]
        salida[red] = {"titulo": titulo, "texto": texto,
                       "primer_comentario": str(t.get("primer_comentario") or "")}
    return salida


def _espera_al_cliente(raiz, pid, info, ajustes, redes, datos=None):
    """«pendiente», «cambios» o «cambiado» si el vídeo espera al cliente para
    salir en esas redes (pasos/aprobacion.py); «ilegible» si no se pueden leer
    las aprobaciones (FALLA CERRADO); "" si puede salir. `datos`: los textos
    que se van a mandar (si no, los de ahora)."""
    try:
        from pasos import aprobacion
    except ImportError:                                     # pragma: no cover
        import aprobacion
    datos = datos if datos is not None else _leer_video(raiz, pid)
    por_red = textos_para_el_cliente(datos, ajustes, info)
    try:
        return aprobacion.espera_al_cliente(
            raiz, pid, aprobacion.huellas_por_red(info.get("mp4_huella") or "", por_red),
            [r for r in redes if r in por_red])
    except aprobacion.ErrorAprobacion:
        return "ilegible"


def _freno_por_red(raiz, pid, info, ajustes, redes, datos):
    """{red: por qué} de las elegidas que el cliente no ha aprobado: la ficha lo
    dice ANTES de pulsar, con lo mismo que mira `enviar`."""
    if not _espera_al_cliente(raiz, pid, info, ajustes, redes, datos=datos):
        return {}
    frenos = {r: _espera_al_cliente(raiz, pid, info, ajustes, [r], datos=datos) for r in redes}
    return {r: _por_que_espera(e) for r, e in frenos.items() if e}


def _por_que_espera(espera):
    return {"cambios": "el cliente ha pedido cambios en este vídeo",
            "cambiado": "el cliente no ha aprobado lo que saldría ahora (cambió el vídeo o el "
                        "texto de una red, o esa red no la vio)",
            "ilegible": "no puedo leer las aprobaciones de los clientes (el fichero está dañado)",
            }.get(espera, "el cliente todavía no ha aprobado este vídeo")


def enviar(raiz, info, ajustes, cuerpo, en_hilo=True):
    """Prepara un envío por red y, si está confirmado, lo sube.

    cuerpo = {redes: [...], modo: ahora|programar|pendiente, cuando: «AAAA-MM-DDTHH:MM»,
              confirmado: bool, repetir: bool}
    """
    pid = info["pid"]
    cuerpo = cuerpo if isinstance(cuerpo, dict) else {}
    redes = cuerpo.get("redes")
    if not isinstance(redes, list) or not redes or any(r not in REDES for r in redes):
        raise ErrorPublicar("elige al menos una red")
    redes = [r for r in REDES if r in redes]
    modo = cuerpo.get("modo")
    if modo not in ("ahora", "programar", "pendiente"):
        raise ErrorPublicar("«modo» es ahora, programar o pendiente")
    if not info.get("montado") or not info.get("mp4") or not os.path.isfile(info["mp4"]):
        raise ErrorPublicar("este vídeo todavía no está montado: móntalo antes de publicarlo", 409)
    if modo != "pendiente" and cuerpo.get("confirmado") is not True:
        raise ErrorPublicar("falta confirmar el envío: nada sale sin tu OK", 400)
    # LA APROBACIÓN DEL CLIENTE (publicar-redes-3): con un enlace vigente que el
    # cliente no ha aprobado, el vídeo no sale (quedar en «espera tu OK», sí).
    # Una red SIN texto se dice más abajo como «falta el texto». Se vuelve a
    # mirar en `_subir_lote` con los MISMOS textos que se mandan.
    espera = (_espera_al_cliente(raiz, pid, info, ajustes, redes)
              if modo != "pendiente" else "")
    if espera:
        raise ErrorPublicar(
            _por_que_espera(espera) + ": no sale hasta que lo apruebe. Si quieres publicarlo "
            "igualmente, anula su enlace en «Aprobación del cliente».", 409)
    cuando = None
    if modo in ("programar", "pendiente") and cuerpo.get("cuando"):
        momento = _leer_momento(cuerpo.get("cuando"))
        if momento is None:
            raise ErrorPublicar("la fecha va como 2026-10-17T19:00 (hora de Lima)")
        if momento <= ahora_lima() + dt.timedelta(minutes=2):
            raise ErrorPublicar("esa hora ya ha pasado (o es ahora mismo): elige una futura")
        if momento > ahora_lima() + dt.timedelta(days=364):
            raise ErrorPublicar("Upload-Post programa como mucho con un año de antelación")
        cuando = momento.strftime("%Y-%m-%dT%H:%M:%S")
    elif modo == "programar":
        raise ErrorPublicar("falta el día y la hora")
    perfil = str(ajustes.get("perfil") or "").strip()
    if modo != "pendiente" and not perfil:
        raise ErrorPublicar("este proyecto no tiene perfil de Upload-Post: ponlo en "
                            "Publicar → Ajustes → Conexión (o publica a mano)", 409)
    if modo != "pendiente":
        cliente(raiz)                      # sin clave, se dice ANTES de apuntar nada
    errores = [f"{NOMBRE_RED[r]}: {encaje(r, info.get('formato'), info.get('duracion_s'))['texto']}"
               for r in redes
               if encaje(r, info.get("formato"), info.get("duracion_s"))["nivel"] == "error"]
    errores += [f"{NOMBRE_RED[r]}: {RD.falta(r, ajustes)}" for r in redes if RD.falta(r, ajustes)]
    if errores:
        raise ErrorPublicar("; ".join(errores))
    # UNA RED SIN CUENTA CONECTADA gastaria una subida del mes para nada (Upload-
    # Post la salta). Solo si ya se miraron las cuentas: sin mirar, no se sabe.
    cuentas = ajustes.get("cuentas") or {}
    if modo != "pendiente" and ajustes.get("cuentas_vistas"):
        sin_cuenta = [NOMBRE_RED[r] for r in redes if r in cuentas and (
            not cuentas.get(r) or (cuentas.get(r) or {}).get("reconectar"))]
        if sin_cuenta:
            raise ErrorPublicar(
                ", ".join(sin_cuenta) + " no tiene cuenta conectada en Upload-Post. Conéctala "
                "(Publicar → Ajustes → Conexión → «Conectar» y después «Ver cuentas») o quítala de este envío.", 409)
    with _lock(pid):
        datos = _leer_video(raiz, pid)
        if not cuerpo.get("repetir"):
            # CUALQUIER envio vivo de este video en esa red, sea cual sea el MP4:
            # volver a montar (un subtitulo) cambia el fichero, no el video
            vivos = [e for e in datos["envios"]
                     if e.get("red") in redes and e.get("estado") in VIVOS]
            if vivos:
                nombres = ", ".join(sorted({NOMBRE_RED[e["red"]] for e in vivos}))
                otro = any(e.get("mp4_huella") != info.get("mp4_huella") for e in vivos)
                raise ErrorPublicar(
                    f"este vídeo ya está publicado o programado en {nombres}"
                    + (" (con un montaje anterior)" if otro else "")
                    + ". Si de verdad quieres publicarlo otra vez, confírmalo.", 409)
        esperan = [r for r in redes if any(e.get("red") == r and e.get("estado") == "espera_ok"
                                           for e in datos["envios"])]
        if modo == "pendiente" and esperan:
            # ni con `repetir`: dos iguales esperando el mismo OK no sirven de nada
            raise ErrorPublicar(
                "ya hay un envío esperando tu OK en " + ", ".join(NOMBRE_RED[r] for r in esperan)
                + ": dale el OK o cancélalo (en «Envíos» o en el calendario) antes de dejar otro", 409)
        sin_texto = [NOMBRE_RED[r] for r in redes
                     if not str((datos["textos"].get(r) or {}).get("descripcion") or "").strip()]
        if sin_texto and modo != "pendiente":
            raise ErrorPublicar("falta el texto de " + ", ".join(sin_texto)
                                + ": escríbelo o pide que lo escriba Claude", 409)
        # GOOGLE BUSINESS VA EN SU PROPIA SUBIDA: su texto es el «title» común de
        # Upload-Post, y en una subida con otras redes ese «title» es otro
        lote = uuid.uuid4().hex[:20]
        lote_gbp = uuid.uuid4().hex[:20]
        # YOUTUBE Y FACEBOOK, EN SU PROPIA SUBIDA cuando van con otras redes
        # (19-10-2026): en una subida el «title» común es su título, y si
        # Upload-Post (o la red) usa «title» en vez de «instagram_title», el
        # post de Instagram saldría solo con el título de YouTube. Separadas,
        # el «title» de la otra subida es el texto completo (titulo_general).
        lote_titulo = lote
        if any(r in TITULO_MANDA for r in redes) and \
                any(r not in TITULO_MANDA and r != "google_business" for r in redes):
            lote_titulo = uuid.uuid4().hex[:20]
        # YOUTUBE PROGRAMADO, EN LA SUYA: se sube a otra hora que las demás
        # (youtube_cupo), y en una misma subida la hora es de todas
        lote_yt = uuid.uuid4().hex[:20] if cuando and len(redes) > 1 else lote_titulo
        nuevos = []
        for red in redes:
            nuevos.append({
                "id": uuid.uuid4().hex[:12], "red": red, "perfil": perfil,
                "lote": (lote_gbp if red == "google_business" else lote_yt if red == "youtube"
                         else lote_titulo if red in TITULO_MANDA else lote),
                "estado": "espera_ok" if modo == "pendiente" else "enviando",
                "modo": "ahora" if modo == "ahora" else "programado",
                "cuando": cuando or _iso_lima(), "creado": _iso_lima(),
                "actualizado": _iso_lima(), "url": "", "error": "",
                "mp4_huella": info.get("mp4_huella") or "",
                # la duracion del MP4 que sale (retencion-meta): con ella, el
                # tiempo medio de Instagram se dice tambien en % del video
                "duracion_s": info.get("duracion_s") or None,
                "sin_hora": modo == "pendiente" and not cuando,
                # cómo sale (Short o vídeo en YouTube, Reel en Instagram…): la
                # cola lo dice y no cambia si después se elige otra cosa
                "tipo": encaje_de(red, info, datos).get("tipo") or "",
                # con qué palabra clave y qué primera línea salió (publicar-mas):
                # la tabla de «lo que funcionó» no cambia si después se edita
                "palabra": SEO.palabra_del_video(datos, ajustes, info)[:80],
                "primera_linea": primera_linea(
                    (datos["textos"].get(red) or {}).get("descripcion")),
            })
        datos["envios"].extend(nuevos)
        _escribir(_ruta_video(raiz, pid), datos)
    if modo != "pendiente":
        for cual in sorted({e["lote"] for e in nuevos}):
            _subir_lote(raiz, info, ajustes, cual, en_hilo=en_hilo)
    return [_envio_publico(e) for e in nuevos]


def confirmar(raiz, info, ajustes, eid, cuerpo, en_hilo=True):
    """Un envío en «espera tu OK» sale ya (o a su hora)."""
    cuerpo = cuerpo if isinstance(cuerpo, dict) else {}
    if cuerpo.get("confirmado") is not True:
        raise ErrorPublicar("falta confirmar el envío: nada sale sin tu OK")
    pid = info["pid"]
    with _lock(pid):
        datos = _leer_video(raiz, pid)
        envio = next((e for e in datos["envios"] if e.get("id") == eid), None)
        if envio is None:
            raise ErrorPublicar("ese envío no existe", 404)
        if envio.get("estado") != "espera_ok":
            raise ErrorPublicar("ese envío ya no espera confirmación", 409)
    # se rehace como un envío nuevo con lo que se pida ahora: la hora puede
    # haber pasado mientras esperaba
    pedido = {"redes": [envio["red"]], "confirmado": True,
              "repetir": bool(cuerpo.get("repetir")),
              "modo": cuerpo.get("modo") or ("programar" if not envio.get("sin_hora") else "ahora"),
              "cuando": cuerpo.get("cuando") or (envio.get("cuando") if not envio.get("sin_hora") else "")}
    nuevos = enviar(raiz, info, ajustes, pedido, en_hilo=en_hilo)
    with _lock(pid):
        datos = _leer_video(raiz, pid)
        for e in datos["envios"]:
            if e.get("id") == eid:
                e["estado"] = "cancelado"
                e["nota"] = "confirmado: sigue en el envío nuevo"
                e["actualizado"] = _iso_lima()
        _escribir(_ruta_video(raiz, pid), datos)
    return nuevos


#: Las redes cuyo «title» general manda: si van en la subida, «title» es su título.
TITULO_MANDA = ("youtube", "facebook")


def titulo_general(redes, compuestos, info):
    """El «title» común de Upload-Post (19-10-2026).

    Con YouTube o Facebook en la subida, es su título. Sin ellos, era la PRIMERA
    LÍNEA del texto, y en producción los posts de Instagram salieron solo con
    esa línea: Upload-Post (o la red) usaba «title» en vez de
    «instagram_title». Ahora es el texto COMPLETO de la primera red, el mismo
    que su `<red>_title`, así que da igual cuál de los dos use."""
    for red in TITULO_MANDA:
        if red in redes and (compuestos.get(red) or {}).get("titulo"):
            return compuestos[red]["titulo"][:100 if red == "youtube" else 255]
    for red in redes:
        texto = str((compuestos.get(red) or {}).get("texto") or "").strip()
        if texto:
            return texto[:LIMITES.get(red, 2200)]
    return (info.get("nombre") or "Vídeo")[:100]


#: Los campos de texto que se guardan en cada envío («Ver lo que se mandó»).
_CAMPOS_TEXTO = re.compile(r"(^title$|_title$|_description$|^description$|_alt_text$|"
                           r"^first_comment$|_first_comment$|_link$)")


def textos_enviados(campos):
    return {k: v for k, v in campos.items()
            if isinstance(v, str) and _CAMPOS_TEXTO.search(k)}


def _campo_de_red(campo, red):
    """Si un campo de texto es de esa red (o común a todas)."""
    if campo in ("title", "description", "first_comment"):
        return True
    return campo.startswith(f"{red}_")


def campos_del_lote(redes, datos, ajustes, info):
    """Los campos de texto y de ajustes que salen en UNA subida con esas redes."""
    campos, compuestos = {}, {}
    for red in redes:
        compuestos[red] = componer(red, datos["textos"].get(red), ajustes, info,
                                   datos.get("capitulos"), datos)
        campos.update(compuestos[red]["campos"])
    campos["title"] = titulo_general(redes, compuestos, info)
    if redes == ["google_business"]:
        # su texto ES el «title» (hasta 1.500): ver enviar()
        gbp = componer("google_business", datos["textos"].get("google_business"), ajustes,
                       info, None, datos)
        campos["title"] = gbp["texto"][:RD.LIMITES["google_business"]]
    return campos


def _portada_para(red, datos, ajustes, info):
    """La portada elegida, solo si a ESA red le llega (ver `campos_portada`): la
    imagen o el momento. «» = la pone la red."""
    if red not in REDES_CON_PORTADA:
        return ""
    portada = portada_de(datos)
    if red == "youtube" and not portada["youtube"]:
        return ""
    if red == "facebook" and encaje_de("facebook", info, datos).get("tipo") == "Reel":
        return ""
    if portada["imagen"] and (red != "tiktok" or portada["tiktok_imagen"]
                              or tiktok_puede_portada(ajustes)):
        return str(portada["imagen"])
    return "" if portada["ms"] is None else int(portada["ms"])


#: Cómo se llama en la pantalla cada cosa que puede haber cambiado. Lo que no está
#: aquí es «los ajustes de la red».
_NOMBRE_CAMBIO = {"portada": "la portada", "tags[]": "las etiquetas", "privacyStatus": "quién lo ve",
                  "collaborators": "los colaboradores", "user_tags": "a quién etiquetas",
                  "facebook_page_id": "la página de Facebook"}


def ajustes_que_salen(red, datos, ajustes, info):
    """Lo que no es texto y también sale en esa red: la portada y sus campos
    propios (etiquetas, quién lo ve, colaboradores, página…). -> dict comparable"""
    campos = componer(red, datos["textos"].get(red), ajustes, info,
                      datos.get("capitulos"), datos)["campos"]
    salida = {k: v for k, v in campos.items() if not (isinstance(v, str) and _CAMPOS_TEXTO.search(k))}
    salida["portada"] = _portada_para(red, datos, ajustes, info)
    return salida


def _lo_que_cambia(red, mandado, apuntados, campos, ajustes_ahora):
    """Qué es distinto entre lo que se mandó a una red y lo de ahora. -> [frases]"""
    que = []
    if isinstance(mandado, dict) and mandado:
        ahora = {k: v for k, v in textos_enviados(campos).items() if _campo_de_red(k, red)}
        # el «title» común lleva el texto de OTRA red de la misma subida: con
        # campos propios, solo cuentan los suyos
        if any(k.startswith(f"{red}_") for d in (mandado, ahora) for k in d):
            mandado, ahora = ({k: v for k, v in d.items() if k != "title"}
                              for d in (mandado, ahora))
        distintos = [k for k in set(mandado) | set(ahora)
                     if _normal(mandado.get(k)) != _normal(ahora.get(k))]
        con_titulo = red in ("youtube", "facebook")
        if con_titulo and f"{red}_title" in distintos:
            que.append("el título")
        if any(not (con_titulo and k == f"{red}_title") for k in distintos):
            que.append("el texto")
    if isinstance(apuntados, dict):
        for k in list(_NOMBRE_CAMBIO) + sorted(set(apuntados) | set(ajustes_ahora)):
            nombre = _NOMBRE_CAMBIO.get(k, "los ajustes de la red")
            if apuntados.get(k) != ajustes_ahora.get(k) and nombre not in que:
                que.append(nombre)
    return que


def programados_cambiados(datos, ajustes, info):
    """Los envíos YA PROGRAMADOS que saldrían con algo distinto de lo que hay
    ahora en la ficha. -> [{id, red, lote, cuando, que: [«el texto»…], dudoso?}]

    Upload-Post guarda lo que se le mandó al programar: cambiar después el texto,
    la portada o el montaje no llega solo a la red (22-12-2026). Se compara con lo
    apuntado al mandarlo; lo que un envío viejo no apuntó no se inventa. Uno cuya
    hora ya pasó no sale aquí: puede que esté publicado."""
    salida, por_lote = [], {}
    for e in datos.get("envios") or []:
        if e.get("estado") != "programado" or _su_hora_paso(e):
            continue
        lote, red = e.get("lote"), e.get("red")
        if lote not in por_lote:
            redes = [x["red"] for x in datos["envios"] if x.get("lote") == lote]
            por_lote[lote] = campos_del_lote(redes, datos, ajustes, info)
        ahora = ajustes_que_salen(red, datos, ajustes, info)
        que = _lo_que_cambia(red, e.get("enviado"), e.get("ajustes_mandados"), por_lote[lote], ahora)
        huella, dudoso = e.get("mp4_huella"), False
        for antes in e.get("intentos_antes") or []:
            # se reintentó con la misma clave: si un intento anterior llegó, Upload-Post
            # se quedó con LO DE ENTONCES y no con lo del último
            if que:
                break
            que = _lo_que_cambia(red, antes.get("enviado"), antes.get("ajustes_mandados"),
                                 por_lote[lote], ahora)
            dudoso = bool(que)
        if huella and info.get("mp4_huella") and huella != info["mp4_huella"]:
            que.append("el vídeo montado")
        if que:
            salida.append({"id": e.get("id"), "red": red, "lote": lote,
                           "cuando": e.get("cuando") or "", "que": que,
                           **({"dudoso": True} if dudoso else {})})
    return salida


def _su_hora_paso(envio):
    momento = _leer_momento(envio.get("cuando")) if envio.get("cuando") else None
    return bool(momento and momento <= ahora_lima())


def _normal(texto):
    return " ".join(str(texto or "").split())


def comparar_publicado(envio, texto_red):
    """Si Upload-Post devuelve el texto que quedó en la red, se compara con lo
    mandado: más corto (más de un 5 % y de 10 letras) es que la red lo recortó."""
    texto_red = _normal(texto_red)
    if not texto_red:
        return
    envio["texto_publicado"] = texto_red[:3000]
    mandado = _normal((envio.get("enviado") or {}).get(f"{envio['red']}_title")
                      or (envio.get("enviado") or {}).get(f"{envio['red']}_description")
                      or (envio.get("enviado") or {}).get("title"))
    if mandado and len(texto_red) < len(mandado) * 0.95 and len(mandado) - len(texto_red) > 10:
        envio["recortado"] = (f"la red lo recortó: llegaron {len(texto_red)} de "
                              f"{len(mandado)} caracteres")
    else:
        envio.pop("recortado", None)


def _actualizar_lote(raiz, pid, lote, fn):
    with _lock(pid):
        datos = _leer_video(raiz, pid)
        tocados = 0
        for e in datos["envios"]:
            if e.get("lote") == lote:
                fn(e)
                e["actualizado"] = _iso_lima()
                tocados += 1
        if tocados:
            _escribir(_ruta_video(raiz, pid), datos)
        return tocados


def _subir_lote(raiz, info, ajustes, lote, en_hilo=True):
    pid = info["pid"]
    datos = _leer_video(raiz, pid)
    envios = [e for e in datos["envios"] if e.get("lote") == lote]
    if not envios:
        return
    redes = [e["red"] for e in envios]
    # LA APROBACIÓN DEL CLIENTE, otra vez y con LOS MISMOS textos que se van a
    # mandar (un texto cambiado entre el «Publicar» y la subida no se cuela)
    espera = _espera_al_cliente(raiz, pid, info, ajustes, redes, datos=datos)
    if espera:
        motivo = _por_que_espera(espera) + ": no se ha mandado"
        _actualizar_lote(raiz, pid, lote, lambda e: e.update(estado="fallido", error=motivo))
        _SUBIENDO.discard(lote)          # (reintentar lo apuntó antes de llamar)
        return
    campos = campos_del_lote(redes, datos, ajustes, info)
    ajustes_mandados = {r: ajustes_que_salen(r, datos, ajustes, info) for r in redes}
    try:
        extra, ficheros = campos_portada(raiz, info, datos, redes, lote, ajustes=ajustes)
    except Exception as fallo:                              # noqa: BLE001
        # la portada nunca deja un envio colgado: sale sin ella
        _log("portada_fallo", {"video": pid, "error": str(fallo)[:300]})
        extra, ficheros = {}, []
    campos.update(extra)
    # LOS SUBTITULOS DE YOUTUBE (extras-youtube): nunca dejan un envio colgado
    try:
        extra_sub, ficheros_sub = campos_subtitulos(raiz, info, redes, lote, ajustes)
    except Exception as fallo:                              # noqa: BLE001
        _log("subtitulos_fallo", {"video": pid, "error": str(fallo)[:300]})
        extra_sub, ficheros_sub = {}, []
    campos.update(extra_sub)
    ficheros = list(ficheros) + ficheros_sub
    # «Subtítulos: …» en la ficha solo cuando Upload-Post se queda el envio
    # (en `aplicar`); un reintento empieza sin ella
    nombre_sub = extra_sub.get("youtube_subtitle_name_0") if ficheros_sub else ""
    # LO QUE SE MANDÓ, tal cual (solo los textos; la clave nunca va en `campos`):
    # «Ver lo que se mandó» en la ficha y la comparación con lo publicado
    enviado = textos_enviados(campos)

    def guardar_intento(e):
        # un reintento va con la MISMA clave: vale lo del primero que llegó, y no
        # se sabe cuál fue
        if e.get("reintentado") and isinstance(e.get("enviado"), dict):
            antes = {"enviado": e["enviado"], "ajustes_mandados": e.get("ajustes_mandados")}
            if antes not in (e.get("intentos_antes") or []):
                e["intentos_antes"] = (e.get("intentos_antes") or []) + [antes]
    _actualizar_lote(raiz, pid, lote, guardar_intento)
    _actualizar_lote(raiz, pid, lote, lambda e: e.update(
        enviado={k: v for k, v in enviado.items() if _campo_de_red(k, e["red"])},
        subtitulos="",
        # la portada elegida y los ajustes de la red al mandarlo: con el texto, es
        # lo que mira `programados_cambiados` si se toca algo antes de que salga
        ajustes_mandados=ajustes_mandados[e["red"]],
        # QUÉ PORTADA SE MANDÓ (portadas-2): «» = ninguna, la puso la red
        portada=portada_mandada(e["red"], extra, ficheros)))
    cuando = envios[0]["cuando"] if envios[0].get("modo") == "programado" else None
    # YOUTUBE, CON EL CUPO RECIÉN RENOVADO: `cuando` sigue siendo la hora a la que
    # sale; `sube`, la hora a la que se manda a YouTube (vacía = ya)
    cupo = YC.plan(_leer_momento(cuando), ahora_lima(), ZONA, campos.get("privacyStatus")) \
        if cuando and redes == ["youtube"] else None
    nota_cupo = ""
    if cupo:
        cuando = cupo["sube"]
        campos["youtube_publish_at"] = cupo["publish_at"]
        nota_cupo = YC.NOTA
        if campos.pop("youtube_first_comment", None):
            nota_cupo += "; " + YC.NOTA_SIN_COMENTARIO
    _actualizar_lote(raiz, pid, lote, lambda e: e.update(
        a_su_hora=bool(cupo), sube=(cupo or {}).get("sube") or "", subido=False))
    perfil = envios[0].get("perfil") or ajustes.get("perfil")
    # EL NOMBRE DEL FICHERO lleva la palabra clave; el MP4 del proyecto no cambia
    nombre_subido = SEO.nombre_fichero(SEO.palabra_del_video(datos, ajustes, info),
                                       info.get("nombre"), pid)

    _SUBIENDO.add(lote)          # ANTES del hilo: /refrescar no lo da por huerfano

    def trabajo():
        try:
            r = cliente(raiz).publicar(perfil, redes, info["mp4"], campos, cuando=cuando,
                                       zona=ZONA, id_propio=lote, ficheros=ficheros,
                                       nombre_video=nombre_subido)
        except UP.ErrorUploadPost as fallo:
            mensaje = str(fallo)
            if fallo.sin_respuesta:
                _actualizar_lote(raiz, pid, lote, lambda e: e.update(
                    estado="comprobar", error=f"{mensaje}. No se reenvía solo, para no "
                    "publicarlo dos veces: se sigue preguntando por él."))
            else:
                _actualizar_lote(raiz, pid, lote, lambda e: e.update(
                    estado="fallido", error=mensaje))
            return
        except ErrorPublicar as fallo:
            _actualizar_lote(raiz, pid, lote, lambda e: e.update(
                estado="fallido", error=str(fallo)))
            return
        except Exception as fallo:                          # noqa: BLE001
            _actualizar_lote(raiz, pid, lote, lambda e: e.update(
                estado="comprobar", error=f"fallo inesperado al subir: {str(fallo)[:300]}"))
            return
        finally:
            _SUBIENDO.discard(lote)
            for _campo, ruta in ficheros:
                if os.path.basename(ruta).startswith(f"{pid}_fotograma_"):
                    _quitar(ruta)
            # el .srt ya viajo dentro de la peticion (tambien la programada):
            # un reintento lo vuelve a escribir
            for _campo, ruta in ficheros_sub:
                _quitar(ruta)
        resultados = r.get("resultados") or {}

        def aplicar(e):
            e["request_id"] = r.get("request_id") or ""
            e["job_id"] = r.get("job_id") or ""
            if r.get("programado_para"):
                e["programado_para"] = r["programado_para"]
            propio = resultados.get(e["red"])
            if propio:
                e["estado"] = propio["estado"] if propio["estado"] in ESTADOS else "publicando"
                e["url"] = propio.get("url") or ""
                e["error"] = propio.get("error") or ""
                comparar_publicado(e, propio.get("texto"))
            else:
                e["estado"] = "programado" if r.get("modo") == "programado" else "publicando"
                e["error"] = ""
            if cupo:
                _aun_no_es_su_hora(e)
            if r.get("avisos") or nota_cupo:
                e["nota"] = "; ".join([nota_cupo] * bool(nota_cupo) + (r.get("avisos") or []))[:500]
            if (propio or {}).get("vuelve"):
                e["error"], e["nota"] = "", _nota_vuelve(propio["vuelve"])
                e["vuelve"] = propio["vuelve"]
            if nombre_sub and e["red"] == "youtube" and e["estado"] != "fallido":
                e["subtitulos"] = nombre_sub
        _actualizar_lote(raiz, pid, lote, aplicar)

    if en_hilo:
        threading.Thread(target=trabajo, name=f"subida-{lote}", daemon=True).start()
    else:
        trabajo()


def _nota_vuelve(cuando):
    """Sin cupo de YouTube y Upload-Post lo sube solo después: que nadie lo mande
    otra vez, o saldría dos veces."""
    try:
        m = dt.datetime.fromisoformat(str(cuando).replace("Z", "+00:00"))
        m = m if m.tzinfo else m.replace(tzinfo=dt.timezone.utc)
        hora = m.astimezone(YC.ZoneInfo(ZONA)).strftime(" el %d/%m a las %H:%M (hora de Lima)")
    except ValueError:
        hora = " cuando se renueve"
    return ("sin cupo de YouTube ahora: Upload-Post lo sube solo" + hora
            + ". No lo mandes otra vez ni lo subas a mano, o saldría dos veces")


def _aun_no_es_su_hora(e, ahora=None):
    """Un envío de `youtube_cupo` que Upload-Post ya subió está en YouTube en
    PRIVADO hasta su hora: sigue «programado» (con su enlace), no «publicado»."""
    if not e.get("a_su_hora") or e.get("estado") not in ("publicado", "publicando"):
        return
    momento = _leer_momento(e.get("cuando"))
    if momento and momento > (ahora or ahora_lima()):
        if e["estado"] == "publicado":
            e["subido"] = True
        e["estado"] = "programado"


def _redes_resueltas(envios, lote):
    """Las redes de un envío sin confirmar que ya no hay que mandar: quitadas de
    la lista, con otro resultado, o con otro envío vivo después (subida a mano)."""
    suyos = [(i, e) for i, e in enumerate(envios) if e.get("lote") == lote]
    return sorted({e["red"] for i, e in suyos
                   if e.get("estado") != "comprobar"
                   or any(d.get("red") == e["red"] and d.get("lote") != lote
                          and d.get("estado") in VIVOS for d in envios[i + 1:])}, key=REDES.index)


def reintentar(raiz, info, ajustes, eid, en_hilo=True):
    """Vuelve a mandar un envío en «comprobar» CON SU MISMA clave de idempotencia:
    si Upload-Post ya lo tenía, devuelve el mismo trabajo y no se publica dos veces."""
    pid = info["pid"]
    with _lock(pid):
        datos = _leer_video(raiz, pid)
        envio = next((e for e in datos["envios"] if e.get("id") == eid), None)
        if envio is None:
            raise ErrorPublicar("ese envío no existe", 404)
        if envio.get("estado") != "comprobar" or not envio.get("lote"):
            raise ErrorPublicar("solo se reintenta un envío que quedó sin confirmar "
                                "(«comprobar»); lo demás se publica otra vez como envío nuevo", 409)
        if envio["lote"] in _SUBIENDO:
            raise ErrorPublicar("ese envío se está subiendo ahora mismo", 409)
        ya = _redes_resueltas(datos["envios"], envio["lote"])
        if ya:
            # reintentar manda el envío ENTERO: volvería a publicar lo que alguien
            # quitó o subió por su cuenta. Con otra clave podría salir dos veces esta
            nombres = ", ".join(NOMBRE_RED[r] for r in ya)
            raise ErrorPublicar(
                f"no se puede reintentar: se mandaría también a {nombres}, que ya quitaste, subiste o "
                f"mandaste aparte. Mira en {NOMBRE_RED[envio['red']]} si salió; si no, pulsa «Quitar de "
                "la lista» y publícalo como envío nuevo", 409)
        # LA APROBACIÓN DEL CLIENTE (publicar-redes-3): reintentar también espera
        espera = _espera_al_cliente(raiz, pid, info, ajustes, [envio.get("red")])
        if espera:
            raise ErrorPublicar(_por_que_espera(espera) + ": no sale hasta que lo apruebe, o "
                                "anula su enlace", 409)
        if envio.get("modo") == "programado":
            momento = _leer_momento(envio.get("cuando"))
            if momento and momento <= ahora_lima() + dt.timedelta(minutes=2):
                raise ErrorPublicar("su hora ya pasó: mira en Upload-Post si salió, y si no, "
                                    "publícalo como envío nuevo", 409)
        cliente(raiz)
        # mirar y pasar a «enviando» bajo el MISMO cerrojo: dos clics, una subida
        for e in datos["envios"]:
            if e.get("lote") == envio["lote"]:
                e.update(estado="enviando", error="", nota="reintentado con la misma clave",
                         reintentado=_iso_lima(), actualizado=_iso_lima())
        _escribir(_ruta_video(raiz, pid), datos)
        _SUBIENDO.add(envio["lote"])
    _NO_LO_CONOCE.pop(envio["lote"], None)
    _subir_lote(raiz, info, ajustes, envio["lote"], en_hilo=en_hilo)
    return {"lote": envio["lote"]}


def _ya_se_sube(e, ahora=None):
    """Un envío de `youtube_cupo` que ya tocaba subir (o se subió al momento, sin
    `sube`): puede estar en YouTube aunque falte mucho para su hora."""
    if not e.get("a_su_hora"):
        return False
    sube = _leer_momento(e["sube"]) if e.get("sube") else None
    return sube is None or sube <= (ahora or ahora_lima())


YA_EN_YOUTUBE = ("ya está subido a YouTube, en privado hasta su hora: cámbialo o bórralo en "
                 "YouTube Studio")


def _comprobar_vencido(raiz, pid, envio):
    """Antes de cancelar uno cuya hora ya pasó: vuelve solo si Upload-Post dice
    que sigue en cola; si no, ErrorPublicar. Darlo por cancelado cuando ya salió
    haría publicarlo dos veces."""
    lote = envio["lote"]
    espera = ErrorPublicar("su hora ya pasó y el Studio está comprobando si salió: espera un "
                           "momento y vuelve a intentarlo", 409)
    if refrescar(raiz, lote=lote).get("ocupado"):
        raise espera
    ahora_ = next((e for e in _leer_video(raiz, pid)["envios"] if e.get("id") == envio.get("id")), {})
    if ahora_.get("estado") == "programado" and ahora_.get("subido"):
        raise ErrorPublicar(YA_EN_YOUTUBE, 409)
    if ahora_.get("estado") != "programado":
        raise ErrorPublicar("su hora ya pasó: el Studio acaba de comprobarlo y ya no está programado; "
                            "mira cómo quedó", 409)
    try:
        general = cliente(raiz).estado(job_id=envio["job_id"]).get("estado") or ""
    except UP.ErrorUploadPost as fallo:
        if fallo.codigo != 404:
            # caido o con la clave rechazada: no es que no lo sepa, es que no contesta
            raise ErrorPublicar(f"su hora ya pasó y no se ha podido preguntar a Upload-Post si "
                                f"salió ({fallo}): vuelve a intentarlo o míralo en la red", 409) from fallo
        general = ""
    if general in ("scheduled", "pending", "queued"):
        return
    if general in ("processing", "in_progress"):
        raise ErrorPublicar("su hora ya pasó y se está publicando ahora mismo: ya no se puede "
                            "cancelar", 409)
    if not debio_salir(ahora_):
        raise ErrorPublicar("su hora acaba de pasar y puede que ya esté publicado: espera unos "
                            "minutos a que el Studio lo compruebe, o míralo en la red", 409)
    # nadie dice como quedo: a «comprobar», que pide mirarlo y se puede quitar
    _actualizar_lote(raiz, pid, lote, lambda x: x.update(
        estado="comprobar", error="su hora ya pasó y Upload-Post no dice si salió: míralo en la "
        "red y quítalo de la lista") if x.get("estado") == "programado" else None)
    raise ErrorPublicar("su hora ya pasó y Upload-Post no dice si salió: míralo en la red y, "
                        "después, quítalo de la lista", 409)


def cancelar(raiz, pid, eid):
    with _lock(pid):
        datos = _leer_video(raiz, pid)
        envio = next((e for e in datos["envios"] if e.get("id") == eid), None)
    if envio is None:
        raise ErrorPublicar("ese envío no existe", 404)
    estado = envio.get("estado")
    if estado == "programado":
        if envio.get("subido"):
            raise ErrorPublicar(YA_EN_YOUTUBE, 409)
        if not envio.get("job_id"):
            raise ErrorPublicar("Upload-Post todavía no le ha dado número de trabajo a este "
                                "envío: espera un momento y vuelve a intentarlo", 409)
        if _su_hora_paso(envio) or _ya_se_sube(envio):
            _comprobar_vencido(raiz, pid, envio)
            datos = _leer_video(raiz, pid)       # alguna red de ese envío pudo salir ya
        hermanos = [e for e in datos["envios"] if e.get("lote") == envio.get("lote")
                    and e.get("estado") == "programado"]
        _por_upload_post(cliente(raiz).cancelar, envio["job_id"])
        # Upload-Post cancela el TRABAJO entero: todas las redes de ese envío
        _actualizar_lote(raiz, pid, envio["lote"], lambda e: e.update(
            estado="cancelado", nota="cancelado antes de salir") if e.get("estado") == "programado" else None)
        return {"cancelados": [e["red"] for e in hermanos]}
    if estado == "espera_ok":
        with _lock(pid):
            datos = _leer_video(raiz, pid)
            for e in datos["envios"]:
                if e.get("id") == eid:
                    e["estado"] = "cancelado"
                    e["actualizado"] = _iso_lima()
            _escribir(_ruta_video(raiz, pid), datos)
        return {"cancelados": [envio["red"]]}
    if estado in ("fallido", "comprobar"):
        # «Quitar de la lista»: un fallo ya visto (o un «comprobar» que ya se
        # miro en Upload-Post) no se queda en «Te necesitan» para siempre
        with _lock(pid):
            datos = _leer_video(raiz, pid)
            for e in datos["envios"]:
                if e.get("id") == eid:
                    e["nota"] = ("fallo descartado" if estado == "fallido"
                                 else "quitado de la lista tras mirarlo en Upload-Post")
                    e["estado"] = "cancelado"
                    e["actualizado"] = _iso_lima()
            _escribir(_ruta_video(raiz, pid), datos)
        return {"cancelados": [envio["red"]]}
    raise ErrorPublicar("solo se cancela lo que está programado o esperando tu OK "
                        "(y un fallo se quita de la lista)", 409)


def marcar_a_mano(raiz, info, red, url=""):
    """«Lo he subido yo»: queda en el historial con su enlace, si lo hay."""
    if red not in REDES:
        raise ErrorPublicar("red desconocida")
    url = str(url or "").strip()
    if url and not re.match(r"^https?://\S+$", url):
        raise ErrorPublicar("el enlace empieza por https://")
    pid = info["pid"]
    with _lock(pid):
        datos = _leer_video(raiz, pid)
        envio = {"id": uuid.uuid4().hex[:12], "red": red, "lote": "", "perfil": "",
                 "estado": "a_mano", "modo": "manual", "cuando": _iso_lima(),
                 "creado": _iso_lima(), "actualizado": _iso_lima(), "url": url[:500],
                 "error": "", "mp4_huella": info.get("mp4_huella") or "",
                 "duracion_s": info.get("duracion_s") or None}
        datos["envios"].append(envio)
        _escribir(_ruta_video(raiz, pid), datos)
    return _envio_publico(envio)


# ------------------------------------------------------------- refrescar

def _videos_con_ficha(raiz):
    base = os.path.join(carpeta(raiz), "videos")
    try:
        nombres = sorted(os.listdir(base))
    except OSError:
        return []
    return [n[:-5] for n in nombres if n.endswith(".json") and re.match(r"^[a-z0-9_]+\.json$", n)]


_LOCK_REFRESCO = threading.Lock()


def refrescar(raiz, limite=8, lote=None):
    """Pregunta a Upload-Post por lo que sigue en el aire. -> {consultados, cambios}

    De uno en uno: con dos pestañas abiertas, el segundo no pregunta lo mismo.
    Con `lote` («Comprobar» de un programado que ya debió salir) pregunta SOLO
    por ese, ya, sin esperar el respiro, y dice cómo quedó (`estados`)."""
    if not _LOCK_REFRESCO.acquire(blocking=lote is not None, timeout=10 if lote else -1):
        return {"consultados": 0, "cambios": 0, "ocupado": True}
    try:
        if lote:
            _ULTIMA_CONSULTA.pop(lote, None)
        r = _refrescar(raiz, limite, lote)
    finally:
        _LOCK_REFRESCO.release()
    if lote:
        r["estados"] = sorted({e.get("estado") for pid in _videos_con_ficha(raiz)
                               for e in _repasar_video(raiz, pid)["envios"] if e.get("lote") == lote})
    return r


def _refrescar(raiz, limite, solo=None):
    pendientes = {}
    ahora = ahora_lima()
    for pid in _videos_con_ficha(raiz):
        for e in _repasar_video(raiz, pid)["envios"]:
            estado = e.get("estado")
            if estado not in PENDIENTES or not e.get("lote"):
                continue
            if solo and e["lote"] != solo:
                continue
            if estado == "enviando":
                if e["lote"] in _SUBIENDO:
                    continue
                creado = _leer_momento(e.get("reintentado") or e.get("creado"))
                if creado and (ahora - creado).total_seconds() > HUERFANO_S:
                    _actualizar_lote(raiz, pid, e["lote"], lambda x: x.update(
                        estado="comprobar", error="la subida se cortó a medias (el "
                        "servicio se reinició): no se reenvía sola; mira en Upload-Post"))
                continue
            if e.get("subido"):
                # ya está en YouTube con su hora puesta: lo publica YouTube y a
                # Upload-Post no le queda nada que contar
                if estado == "programado" and not _su_hora_paso(e):
                    continue
                _actualizar_lote(raiz, pid, e["lote"], lambda x: x.update(
                    estado="publicado", error="") if x.get("subido") else None)
                continue
            if estado == "programado" and e.get("job_id"):
                # el que se sube antes de su hora se mira desde que se sube: si
                # falla, se sabe de madrugada y no cuando ya tenía que verse
                momento = _leer_momento(e.get("sube") or e.get("cuando"))
                if momento and momento > ahora and not _ya_se_sube(e, ahora):
                    continue
            pendientes.setdefault(e["lote"], (pid, e))
    if not pendientes:
        return {"consultados": 0, "cambios": 0}
    try:
        cli = cliente(raiz)
    except ErrorPublicar:
        return {"consultados": 0, "cambios": 0, "sin_clave": True}
    # EL RESPIRO ANTES DE CORTAR, y primero lo que hace mas que no se mira: con
    # el corte primero, ocho envios atascados dejaban sin mirar a todos los demas
    def respiro(par):
        e = par[1]
        momento = _leer_momento(e.get("cuando"))
        if e.get("estado") == "programado" and momento and (ahora - momento).total_seconds() > 3600:
            return RESPIRO_VENCIDO_S
        return RESPIRO_CONSULTA_S
    listos = [(lote, par) for lote, par in pendientes.items()
              if time.time() - _ULTIMA_CONSULTA.get(lote, 0) >= respiro(par)]
    listos.sort(key=lambda x: _ULTIMA_CONSULTA.get(x[0], 0))
    consultados = cambios = 0
    for lote, (pid, e) in listos[:limite]:
        _ULTIMA_CONSULTA[lote] = time.time()
        consultados += 1
        try:
            if e.get("job_id"):
                r = cli.estado(job_id=e["job_id"])
            else:
                r = cli.estado(request_id=e.get("request_id") or lote)
        except UP.ErrorUploadPost as fallo:
            if fallo.codigo == 404:
                veces = _NO_LO_CONOCE.get(lote, 0) + 1
                _NO_LO_CONOCE[lote] = veces
                creado = _leer_momento(e.get("creado"))
                viejo = creado is None or (ahora - creado).total_seconds() > 1800
                # SOLO lo que era para «ya»: de una programada no esta claro que
                # Upload-Post responda por request_id, y darla por no llegada
                # dejaria publicarla otra vez mientras sigue programada alli
                if veces >= VECES_NO_LO_CONOCE and viejo and e.get("modo") == "ahora" \
                        and e.get("estado") in ("comprobar", "publicando"):
                    _actualizar_lote(raiz, pid, lote, lambda x: x.update(
                        estado="fallido", error="Upload-Post no conoce este envío: no llegó. "
                        "Puedes publicarlo otra vez."))
                    _NO_LO_CONOCE.pop(lote, None)
                    cambios += 1
                # UNO PROGRAMADO QUE YA DEBIÓ SALIR y del que Upload-Post no da
                # estado: no se da por fallido (puede haber salido) ni se deja
                # en «programado» para siempre: pasa a «comprobar», que pide
                # mirarlo y no deja publicarlo otra vez sin preguntar
                elif veces >= VECES_NO_LO_CONOCE and e.get("estado") == "programado" \
                        and debio_salir(e, ahora):
                    hora = str(e.get("cuando") or "")[11:16]
                    _actualizar_lote(raiz, pid, lote, lambda x: x.update(
                        estado="comprobar", error=f"debería haber salido a las {hora} y Upload-Post "
                        "no da su estado: mira en la red si salió") if x.get("estado") == "programado" else None)
                    _NO_LO_CONOCE.pop(lote, None)
                    cambios += 1
            continue
        _NO_LO_CONOCE.pop(lote, None)
        redes = r.get("redes") or {}
        general = r.get("estado") or ""
        nuevo_job = r.get("job_id") or ""

        def aplicar(x, redes=redes, general=general, nuevo_job=nuevo_job):
            if nuevo_job and not x.get("job_id"):
                x["job_id"] = nuevo_job
            propio = redes.get(x["red"])
            if x["estado"] == "cancelado" and (propio or {}).get("estado") != "publicado":
                return              # quitado de la lista: solo vuelve si resulta que salió
            if general in ("cancelled", "canceled"):
                x["estado"] = "cancelado"
                return
            if general in ("scheduled", "pending", "queued") and x.get("modo") == "programado" \
                    and x["estado"] in ("publicando", "comprobar"):
                x["estado"] = "programado"
                x["error"] = ""
                return
            if propio:
                nuevo = propio["estado"]
                if nuevo == "procesando":
                    nuevo = "publicando"
                if nuevo == "publicando" and x["estado"] == "programado":
                    momento = _leer_momento(x.get("cuando"))
                    if momento and momento > ahora:
                        nuevo = "programado"        # aun no es su hora
                if nuevo in ESTADOS and nuevo != x["estado"]:
                    x["estado"] = nuevo
                if propio.get("url"):
                    x["url"] = propio["url"]
                if propio.get("vuelve"):
                    x["error"], x["nota"] = "", _nota_vuelve(propio["vuelve"])
                    x["vuelve"] = propio["vuelve"]
                elif propio.get("error"):
                    x["error"] = propio["error"]
                elif nuevo == "publicado":
                    x["error"] = ""
                comparar_publicado(x, propio.get("texto"))
            elif general == "completed" and redes and x["estado"] in ("publicando", "comprobar", "programado"):
                # dice cómo quedaron las otras y de esta nada: no se da por salida
                x["estado"] = "comprobar"
                x["error"] = ("Upload-Post terminó el envío y no dice cómo quedó esta red: mira en ella "
                              "si salió")
            elif general == "completed" and x["estado"] in ("publicando", "comprobar", "programado"):
                x["estado"] = "publicado"
                x["error"] = ""
            elif general == "failed":
                x["estado"] = "fallido"
                x["error"] = r.get("mensaje") or "Upload-Post dice que falló"
            elif general in ("processing", "in_progress") and x["estado"] == "comprobar":
                x["estado"] = "publicando"
                x["error"] = ""
            _aun_no_es_su_hora(x, ahora)
            if x.get("vuelve") and (x.get("subido") or x["estado"] not in ("programado", "publicando")):
                x["vuelve"] = ""            # ya entró, o ya no va a volver

        antes = json.dumps(_leer_video(raiz, pid)["envios"], sort_keys=True)
        _actualizar_lote(raiz, pid, lote, aplicar)
        if json.dumps(_leer_video(raiz, pid)["envios"], sort_keys=True) != antes:
            cambios += 1
    # las memorias de consulta no crecen sin fin
    vivos = set(pendientes)
    for memoria in (_ULTIMA_CONSULTA, _NO_LO_CONOCE):
        for lote in [k for k in memoria if k not in vivos]:
            memoria.pop(lote, None)
    return {"consultados": consultados, "cambios": cambios}


# ------------------------------------------------------------------ cola

def _fallos_superados(envios):
    """{id: "salio" | "reenviado"} de los fallos (o «comprobar») de una red tras
    los que hubo otro envío de ESA red (notas del 19-10: un fallo reenviado que
    salió seguía en «Te necesitan» y en el contador de la barra). `envios` va en
    el orden en que se crearon, como en la ficha guardada.

    Un FALLO lo supera cualquier envío posterior vivo (ya se volvió a mandar).
    Un «COMPROBAR» solo uno que SALIÓ: puede que ya esté publicado, y con otro
    solo programado detrás es justo cuando hay que mirarlo, o saldría dos veces
    (revisión independiente, 19-10)."""
    superados = {}
    for i, e in enumerate(envios):
        if e.get("estado") not in ("fallido", "comprobar"):
            continue
        despues = [d.get("estado") for d in envios[i + 1:] if d.get("red") == e.get("red")]
        if any(d in ("publicado", "a_mano") for d in despues):
            superados[e.get("id")] = "salio"
        elif e.get("estado") == "fallido" and any(d in VIVOS for d in despues):
            superados[e.get("id")] = "reenviado"
    return superados


def cola(raiz, videos, desde=None, dias=7):
    """Los vídeos listos para publicar y los envíos de la semana.

    `videos` = [{pid, nombre, cliente, cliente_nombre, montado, actualizado}] de
    los que quien pregunta PUEDE ver (los de un proyecto con clave cerrado ya
    vienen quitados)."""
    try:
        dias = max(1, min(int(dias or 7), 42))
    except (TypeError, ValueError):
        dias = 7
    inicio = _leer_momento(desde) if desde else None
    hoy = ahora_lima().replace(hour=0, minute=0, second=0)
    if inicio is None:
        inicio = hoy - dt.timedelta(days=hoy.weekday())       # el lunes
    inicio = inicio.replace(hour=0, minute=0, second=0)
    fin = inicio + dt.timedelta(days=dias)
    visibles = {v["pid"]: v for v in videos}
    con_ficha = set(_videos_con_ficha(raiz))
    listos, envios = [], []
    ajustes_por = {}
    for v in videos:
        datos = _repasar_video(raiz, v["pid"]) if v["pid"] in con_ficha else None
        if v.get("cliente", "") not in ajustes_por:
            ajustes_por[v.get("cliente", "")] = ajustes_de(raiz, v.get("cliente", ""))
        propios = (datos or {}).get("envios") or []
        resumen, salio = {}, {}
        for e in propios:                      # en orden: el ultimo manda
            if e.get("estado") == "cancelado":
                continue
            resumen[e["red"]] = e.get("estado")
            if e.get("estado") in ("publicado", "a_mano"):
                salio[e["red"]] = e["estado"]
        resumen.update({r: est for r, est in salio.items()
                        if resumen.get(r) not in ("programado", "enviando", "publicando")})
        if v.get("montado"):
            listos.append(dict(v, envios=resumen,
                               # su ficha no se puede leer: no es «por publicar»
                               ilegible=bool((datos or {}).get("ilegible")),
                               redes_visibles=redes_visibles(ajustes_por[v.get("cliente", "")], datos),
                               redes_elegidas=(datos or {}).get("redes")
                               if (datos or {}).get("redes_puestas") else None,
                               textos=bool(datos and any(
                                   (datos.get("textos") or {}).get(r, {}).get("descripcion")
                                   for r in REDES))))
        superados = _fallos_superados(propios)
        for e in propios:
            momento = _leer_momento(e.get("cuando"))
            if momento is None:
                continue
            superado = e.get("id") in superados
            # lo que te necesita sale aunque sea de otra semana (un fallo que
            # ya se volvió a mandar y salió, no: ya no te necesita)
            if inicio <= momento < fin or (e.get("estado") in ("espera_ok", "fallido", "comprobar")
                                           and not superado):
                envios.append(dict(_envio_publico(e), pid=v["pid"], superado=superado,
                                   superado_como=superados.get(e.get("id"), ""),
                                   video=visibles[v["pid"]].get("nombre") or v["pid"],
                                   cliente=v.get("cliente") or "",
                                   cliente_nombre=v.get("cliente_nombre") or ""))
    envios.sort(key=lambda e: str(e.get("cuando") or ""))
    listos.sort(key=lambda v: str(v.get("actualizado") or ""), reverse=True)
    dias_lista = [(inicio + dt.timedelta(days=i)).strftime("%Y-%m-%d") for i in range(dias)]
    hoy_txt = hoy.strftime("%Y-%m-%d")
    return {"listos": listos, "envios": envios, "dias": dias_lista,
            "desde": inicio.strftime("%Y-%m-%d"), "hoy": hoy_txt, "ahora": _iso_lima(),
            "de_hoy": [e for e in envios if str(e.get("cuando") or "").startswith(hoy_txt)],
            "esperan_ok": [e for e in envios if e.get("estado") == "espera_ok"],
            "fallidos": [e for e in envios if e.get("estado") in ("fallido", "comprobar")
                         and not e.get("superado")],
            "clave": estado_clave()}


# ----------------------------------------------------------------- metricas
#
# LAS CIFRAS DE LO PUBLICADO (rama publicar-redes-1, segunda parte). Upload-Post
# las pide EN VIVO a cada red y deja 100 consultas cada 5 minutos por cuenta,
# asi que aqui se piden solo al pulsar «Actualizar», como mucho LOTES_POR_VUELTA
# envios por vez, y un envio que se miro hace menos de RESPIRO_METRICAS_S no se
# vuelve a pedir. Lo ultimo que se supo se guarda en el propio envio
# (`metricas`, con su hora), y de ahi sale todo lo que se ensena: la ficha, el
# resumen por proyecto y, mas adelante, la Parrilla y el piloto.
#
# Un numero que la red no da se queda en None: «no lo dice» no es «cero».

METRICAS = ("vistas", "me_gusta", "comentarios", "compartidos", "guardados")
#: La retencion (publicar-redes-2): no se suma, se promedia PONDERADA POR VISTAS
#: (un post de 50 vistas no pesa lo mismo que uno de 100.000). Son tres medidas
#: distintas que no se mezclan (ver el cliente): `vista_entera` (TikTok: la
#: fraccion que lo vio hasta el final), `media_vista` (YouTube: que parte se ve
#: de media; pasa de 1 si se vuelve a ver) y `tiempo_medio_s`.
RETENCION = ("vista_entera", "media_vista", "tiempo_medio_s", "salto_3s")
#: METRICAS COMPLETAS (rama `metricas-completas`, 11-11-2026): las demas cuentas
#: que Upload-Post ya trae. Se SUMAN como las de arriba, pero van aparte para no
#: cambiar lo que otros leen de METRICAS (el informe, la Parrilla, el piloto).
#: Las impresiones NO son vistas (veces que se enseño, no que se reprodujo) y el
#: alcance sumado cuenta dos veces a quien vio dos posts: la pantalla lo dice.
EXTRAS = ("alcance", "impresiones", "nuevos_seguidores", "visitas_perfil", "vistas_facebook",
          "tiempo_total_s", "reposts")
#: Lo que no es una cuenta: la curva de retencion de TikTok y los repartos (de
#: donde vinieron las vistas, que publico). Se guarda por envio y no se suma.
DETALLE = ("curva", "mitad_s", "fuentes", "publico")
#: Todo lo que se apunta de un envio
CAMPOS_ENVIO = METRICAS + EXTRAS + RETENCION + DETALLE
#: LA RETENCION DE META (rama `retencion-meta`, 19-11-2026). De Instagram y
#: Facebook, Upload-Post da las cuentas pero no cuanto se vio cada video: eso
#: sale de la API de Meta (`medir_meta`). UNA FUENTE POR CIFRA: en esas redes
#: estas claves las escribe SOLO Meta, y lo que Upload-Post traiga con ese
#: nombre se ignora (si un dia empieza a mandarlo, no se pelean). `salto_3s`:
#: la parte que lo salto en los 3 primeros segundos (Instagram).
META_POR_RED = {
    "instagram": ("media_vista", "tiempo_medio_s", "tiempo_total_s", "salto_3s", "reposts"),
    "facebook": ("media_vista", "tiempo_medio_s", "tiempo_total_s", "nuevos_seguidores",
                 "curva", "mitad_s"),
}
#: Lo que Meta deja en `metricas` ademas de sus cifras: cuando se leyo y por
#: que no se pudo. Upload-Post no lo borra al apuntar lo suyo.
META_RELOJ = ("meta_al", "meta_error", "meta_detalle", "meta_busqueda", "meta_busqueda_al")

#: Las cifras de Meta que escribe Upload-Post cuando no hay token de Meta
SIN_META_DE_UPLOAD_POST = ("nuevos_seguidores", "tiempo_total_s", "tiempo_medio_s")


def _claves_de_upload_post(red, con_meta=True):
    """Las cifras de un envio que escribe Upload-Post: todas menos las de Meta.
    Sin token de Meta (`con_meta` False), nadie las escribiria: entonces
    tambien son suyas (seguidores nuevos y tiempo visto; CIS 1b, 25-11)."""
    de_meta = META_POR_RED.get(red) or ()
    if not con_meta:
        # solo las que Upload-Post da de verdad para esas redes; las demás de
        # Meta (curva, salto…) no: con token, una suya se haría pasar por de Meta
        de_meta = tuple(k for k in de_meta if k not in SIN_META_DE_UPLOAD_POST)
    return tuple(k for k in CAMPOS_ENVIO if k not in de_meta)



def _meta_activo():
    """Si hay quien lea la retencion de Meta (token puesto, o simulado)."""
    return simulado() or bool(_token_meta())
#: Cifras que NO pueden ser 0 si el post tiene vistas: un post visto 200 veces
#: llegó al menos a una persona y alguien lo vio algún segundo. Y sin vistas
#: todavía (TikTok las completa en horas), un 0 suelto tampoco dice nada. Ese 0 es el
#: «no lo sé» de la red (TikTok da `reach: 0`; un Short, `average_time_watched:
#: 0`), y enseñarlo como «0 personas alcanzadas» o «0 % visto de media» era
#: mentir (prueba del servidor, 12-11). `vista_entera` sí puede ser 0 (nadie
#: llegó al final) y queda fuera.
SIN_CERO_CON_VISTAS = ("alcance", "impresiones", "tiempo_total_s", "media_vista", "tiempo_medio_s")


def sin_ceros_imposibles(m):
    """Las cifras de un envío con los ceros que no pueden ser (ver
    `SIN_CERO_CON_VISTAS`) en None: «no lo dice», no «cero». No cambia el
    dict que recibe. -> dict (o lo mismo si no es un dict)"""
    if not isinstance(m, dict):
        return m
    vistas = m.get("vistas")
    # solo con «0 vistas» de verdad un 0 de alcance es un cero (2.ª revisión, 12-11)
    if isinstance(vistas, (int, float)) and not isinstance(vistas, bool) and vistas <= 0:
        return m
    ceros = [k for k in SIN_CERO_CON_VISTAS
             if isinstance(m.get(k), (int, float)) and not isinstance(m.get(k), bool) and m[k] == 0]
    return dict(m, **{k: None for k in ceros}) if ceros else m
LOTES_POR_VUELTA = 30
RESPIRO_METRICAS_S = float(os.environ.get("ESTUDIO_METRICAS_RESPIRO") or 600)


def _id_de_envio(e):
    """Con que id se le pregunta a Upload-Post por un envio: el que DEVOLVIO al
    subirlo, y si no devolvio ninguno, el que le mandamos (el lote)."""
    return e.get("request_id") or e.get("lote") or ""


def _lotes_publicados(raiz, pids):
    """{id del envio: [(pid, envio)]} de lo publicado por Upload-Post (los «a
    mano» no tienen numero de envio y no se pueden preguntar)."""
    lotes = {}
    for pid in pids:
        for e in _repasar_video(raiz, pid)["envios"]:
            # Discord, Telegram, Mastodon y Google Business no dan cifras por
            # post: preguntar por ellas gastaria del cupo para nada
            if e.get("estado") == "publicado" and e.get("lote") \
                    and e.get("red") in UP.CON_CIFRAS_POST:
                lotes.setdefault(_id_de_envio(e), []).append((pid, e))
    return lotes


def _mirado_hace(envios):
    momentos = [_leer_momento((e.get("metricas") or {}).get("al")) for _p, e in envios]
    momentos = [m for m in momentos if m]
    if len(momentos) < len(envios) or not momentos:
        return None
    return (ahora_lima() - min(momentos)).total_seconds()


_LOCK_METRICAS = threading.Lock()
#: Tope de tiempo de una vuelta: detras del proxy una peticion de mas de 60 s
#: se corta. Lo que no de tiempo queda en `pendientes` para la siguiente.
TOPE_VUELTA_S = float(os.environ.get("ESTUDIO_METRICAS_TOPE") or 40)
#: Plazo de cada consulta en vivo: una consulta no se EMPIEZA si no cabe entera
#: dentro del tope (antes una empezada a los 39 s con plazo de 30 llegaba a ~70 s
#: y el proxy cortaba la peticion de la pantalla a los 60).
PLAZO_METRICAS_S = 15


def actualizar_metricas(raiz, pids, forzar=False, limite=LOTES_POR_VUELTA,
                        solo=None, tope=None, espacio_s=0.0, respiro_s=None):
    """Pide a Upload-Post las cifras de lo publicado de estos videos.
    -> {"consultados", "actualizados", "pendientes", "errores": [...], "ocupado"?}

    De una en una (dos pestañas no gastan el doble del cupo de consultas).
    `solo` (ids de envio), `tope` (segundos) y `espacio_s` (pausa entre
    consultas) son para las cifras automaticas (`publicar_auto`), que no corren
    detras del proxy y no deben comerse el cupo de quien pulsa «Actualizar»."""
    if not _LOCK_METRICAS.acquire(blocking=False):
        return {"consultados": 0, "actualizados": 0, "pendientes": 0, "ocupado": True,
                "errores": ["ya se están pidiendo las cifras: espera un momento"]}
    try:
        return _actualizar_metricas(raiz, pids, forzar, limite, solo=solo,
                                    tope=tope, espacio_s=espacio_s, respiro_s=respiro_s)
    finally:
        _LOCK_METRICAS.release()


def _actualizar_metricas(raiz, pids, forzar, limite, solo=None, tope=None, espacio_s=0.0,
                         respiro_s=None):
    tope = float(tope or TOPE_VUELTA_S)
    respiro = RESPIRO_METRICAS_S if respiro_s is None else float(respiro_s)
    lotes = _lotes_publicados(raiz, pids)
    candidatos = []
    for lote, envios in lotes.items():
        if solo is not None and lote not in solo:
            continue
        hace = _mirado_hace(envios)
        if not forzar and hace is not None and hace < respiro:
            continue
        candidatos.append((hace if hace is not None else float("inf"), lote, envios))
    # primero lo que nunca se miro, despues lo que hace mas que no
    candidatos.sort(key=lambda x: -x[0])
    if not candidatos:
        return {"consultados": 0, "actualizados": 0, "pendientes": 0, "errores": []}
    cli = cliente(raiz)
    consultados = actualizados = 0
    errores = []
    arranque = time.time()
    for i, (_hace, lote, envios) in enumerate(candidatos[:limite]):
        if i and espacio_s:
            time.sleep(espacio_s)
        if time.time() - arranque > tope - PLAZO_METRICAS_S:
            break
        try:
            cifras = cli.metricas_post(lote, plazo=PLAZO_METRICAS_S)
        except UP.ErrorUploadPost as fallo:
            if fallo.codigo == 429:
                errores.append("Upload-Post pide esperar unos minutos (demasiadas consultas)")
                break
            consultados += 1
            errores.append(str(fallo)[:200])
            # la consulta entera fallo: se apunta el motivo, pero NO la hora,
            # para que el respiro no impida volver a intentarlo
            _apuntar_metricas(raiz, envios, None, error=str(fallo)[:300])
            if fallo.sin_respuesta:
                break                       # Upload-Post no contesta: no seguir
            continue
        consultados += 1
        actualizados += _apuntar_metricas(raiz, envios, cifras)
    return {"consultados": consultados, "actualizados": actualizados,
            "pendientes": max(0, len(candidatos) - consultados), "errores": errores[:5]}


def _apuntar_metricas(raiz, envios, cifras, error=""):
    """Guarda en cada envio lo que trae `cifras` (o solo el error). -> cuantos"""
    al = _iso_lima()
    con_meta = _meta_activo()
    por_pid = {}
    for pid, e in envios:
        por_pid.setdefault(pid, set()).add(e["id"])
    hechos = 0
    for pid, ids in por_pid.items():
        with _lock(pid):
            datos = _leer_video(raiz, pid)
            for e in datos["envios"]:
                if e.get("id") not in ids:
                    continue
                viejas = e.get("metricas") or {}
                if cifras is None:
                    e["metricas"] = dict(viejas, error=error)
                    continue
                propias = cifras.get(e["red"])
                if propias is None:
                    e["metricas"] = dict(viejas, al=al,
                                         error="Upload-Post no trae cifras de esta red")
                    continue
                suyas = _claves_de_upload_post(e["red"], con_meta)
                nuevas = {k: propias.get(k) for k in suyas}
                # una consulta sin cifras (TikTok las completa en horas) no
                # borra las que ya se sabian
                for k in nuevas:
                    if nuevas[k] is None and viejas.get(k) is not None:
                        nuevas[k] = viejas[k]
                # la curva y su «mitad» van JUNTAS (2.ª revision, 11-11): una
                # curva nueva que no baja del 50 % trae mitad_s None, y eso es
                # una respuesta, no un «no lo se»
                if "curva" in suyas and propias.get("curva") is not None:
                    nuevas["mitad_s"] = propias.get("mitad_s")
                # lo de Meta se queda tal cual (retencion-meta): no es suyo
                for k in tuple(x for x in (META_POR_RED.get(e["red"]) or ())
                               if con_meta or x not in SIN_META_DE_UPLOAD_POST) + META_RELOJ:
                    if k in viejas:
                        nuevas[k] = viejas[k]
                nuevas.update(al=al, error=propias.get("error") or "")
                # el reloj de la lectura guardada es suyo: una lectura en vivo no
                # lo borra (sin el, una guardada MAS VIEJA volvia a pisar la
                # retencion de YouTube)
                for k in ("guardada_al", "guardada"):
                    if k in viejas:
                        nuevas[k] = viejas[k]
                # los ceros que no pueden ser, fuera también de lo ya guardado
                e["metricas"] = sin_ceros_imposibles(nuevas)
                if propias.get("url") and not e.get("url"):
                    e["url"] = propias["url"]
                if propias.get("post_id"):
                    e["post_id"] = propias["post_id"]
                hechos += 1
            _escribir(_ruta_video(raiz, pid), datos)
    return hechos


# LA LECTURA GUARDADA (publicar-redes-2, 17-10-2026). Upload-Post guarda lo
# ultimo que leyo EN VIVO de cada post y lo devuelve por otra ruta que NO gasta
# del limite de consultas. No sustituye a la lectura en vivo (solo trae posts que
# ya se leyeron alguna vez), pero es el unico sitio donde YouTube da su
# retencion, y recoge lo leido desde la web de Upload-Post. Se pide tras cada
# «Actualizar», una vez por perfil, y solo pisa lo que sabemos si es MAS NUEVO.

_LOCK_GUARDADAS = threading.Lock()


def _momento_utc(texto):
    """Un `captured_at` de Upload-Post (ISO con zona, o sin ella = UTC)."""
    texto = str(texto or "").strip().replace("Z", "+00:00")
    if not texto:
        return None
    try:
        momento = dt.datetime.fromisoformat(texto)
    except ValueError:
        return None
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=dt.timezone.utc)
    return momento.astimezone(_zona()).replace(microsecond=0)


def leer_guardadas(raiz, pids, dias=90, paginas=None, plazo=None, hasta_momento=None):
    """Completa las cifras de lo publicado con la lectura guardada de Upload-Post.
    -> {"leidos", "actualizados", "errores", "ocupado"?}. No gasta consultas del
    limite. `hasta_momento` (time.time()): no se empieza otro perfil despues.

    Sin `until` a proposito: Upload-Post filtra por el dia de captura (en UTC) y
    desde las 19:00 de Lima ya es mañana alli; con «hoy en Lima» se quedaba fuera
    justo la lectura que se acababa de hacer."""
    if not _LOCK_GUARDADAS.acquire(blocking=False):
        return {"leidos": 0, "actualizados": 0, "errores": [], "ocupado": True}
    try:
        por_perfil = {}
        for pid in pids:
            for e in _repasar_video(raiz, pid)["envios"]:
                if e.get("estado") == "publicado" and e.get("lote") and e.get("perfil") \
                        and (e.get("post_id") or e.get("url")):
                    por_perfil.setdefault(e["perfil"], []).append((pid, e))
        if not por_perfil:
            return {"leidos": 0, "actualizados": 0, "errores": []}
        cli = cliente(raiz)
        hoy = ahora_lima()
        # un dia de mas: el filtro de Upload-Post va por el dia en UTC
        desde = (hoy - dt.timedelta(days=dias + 1)).strftime("%Y-%m-%d")
        leidos = actualizados = 0
        errores = []
        for perfil, envios in por_perfil.items():
            if hasta_momento is not None and time.time() >= hasta_momento:
                errores.append("lectura guardada: no dio tiempo a todos los perfiles; "
                               "vuelve a pulsar «Actualizar»")
                break
            try:
                extra = {k: v for k, v in (("paginas", paginas), ("plazo", plazo)) if v}
                r = cli.metricas_guardadas(perfil, desde=desde, **extra)
            except UP.ErrorUploadPost as fallo:
                errores.append(f"lectura guardada: {str(fallo)[:200]}")
                if fallo.sin_respuesta:
                    break
                continue
            posts = r.get("posts") or []
            leidos += len(posts)
            # por (red, id del post) y, si no hay id, por (red, enlace); si un
            # post sale dos veces, se queda la lectura mas nueva
            indice = {}
            nunca = dt.datetime.min.replace(tzinfo=dt.timezone.utc)
            for post in posts:
                for clave_post in ((post["red"], "id", post.get("post_id")),
                                   (post["red"], "url", post.get("url"))):
                    if not clave_post[2]:
                        continue
                    viejo = indice.get(clave_post)
                    if viejo is None or (_momento_utc(post.get("al")) or nunca) > \
                            (_momento_utc(viejo.get("al")) or nunca):
                        indice[clave_post] = post
            actualizados += _apuntar_guardadas(raiz, envios, indice)
        return {"leidos": leidos, "actualizados": actualizados, "errores": errores[:5]}
    finally:
        _LOCK_GUARDADAS.release()


def _apuntar_guardadas(raiz, envios, indice):
    con_meta = _meta_activo()
    por_pid = {}
    for pid, e in envios:
        por_pid.setdefault(pid, set()).add(e["id"])
    hechos = 0
    for pid, ids in por_pid.items():
        with _lock(pid):
            datos = _leer_video(raiz, pid)
            cambio = False
            for e in datos["envios"]:
                if e.get("id") not in ids:
                    continue
                post = (indice.get((e["red"], "id", e.get("post_id"))) if e.get("post_id") else None) \
                    or (indice.get((e["red"], "url", e.get("url"))) if e.get("url") else None)
                if not post:
                    continue
                viejas = e.get("metricas") or {}
                cuando = _momento_utc(post.get("al"))
                if cuando is None:
                    continue
                # DOS RELOJES. Las cifras (vistas, me gusta…) tambien llegan en
                # vivo: lo guardado solo las pisa si es MAS NUEVO que nuestra
                # ultima lectura (`al`). La retencion de YouTube solo llega por
                # aqui, y Upload-Post sella su lectura un momento ANTES de que
                # nosotros apuntemos la nuestra: comparada con `al` nunca seria
                # «mas nueva» y se quedaria para siempre en la primera cifra. Lleva
                # su propio reloj (`guardada_al`): manda la lectura guardada mas
                # reciente.
                sabido = _leer_momento(viejas.get("al"))
                cifras_nuevas = sabido is None or cuando > sabido
                guardada = _leer_momento(viejas.get("guardada_al"))
                retencion_nueva = guardada is None or cuando >= guardada
                nuevas = dict(viejas)
                tocado = False
                for k in _claves_de_upload_post(e["red"], con_meta):
                    if k == "mitad_s":
                        continue        # solo se escribe junto a su curva (abajo)
                    valor = post.get(k)
                    if valor is None:
                        continue
                    manda = retencion_nueva if k in RETENCION else cifras_nuevas
                    # lo que no sabiamos se pone, aunque la lectura sea mas vieja
                    if (manda or viejas.get(k) is None) and nuevas.get(k) != valor:
                        nuevas[k] = valor
                        tocado = True
                        if k == "curva":
                            # su «mitad» con ella, aunque sea None (ver arriba)
                            nuevas["mitad_s"] = post.get("mitad_s")
                if retencion_nueva and nuevas.get("guardada_al") != _iso_lima(cuando):
                    nuevas["guardada_al"] = _iso_lima(cuando)
                # un 0 que la limpieza vuelve a quitar no es un cambio (árbitro, 12-11)
                if tocado and all(sin_ceros_imposibles(nuevas).get(k) == viejas.get(k)
                                  for k in CAMPOS_ENVIO):
                    tocado = False
                    nuevas = dict(nuevas, **{k: viejas.get(k) for k in CAMPOS_ENVIO})
                if not tocado:
                    if nuevas != viejas:
                        e["metricas"] = nuevas      # solo el reloj: sin contarlo
                        cambio = True
                    continue
                if cifras_nuevas:
                    nuevas["al"] = _iso_lima(cuando)
                    nuevas["error"] = ""
                nuevas["guardada"] = True
                e["metricas"] = sin_ceros_imposibles(nuevas)
                if post.get("post_id") and not e.get("post_id"):
                    e["post_id"] = post["post_id"]
                cambio = True
                hechos += 1
            if cambio:
                _escribir(_ruta_video(raiz, pid), datos)
    return hechos


#: Tras la lectura en vivo, la guardada se pide solo si queda tiempo de sobra
#: en la peticion (detras del proxy se corta a los 60 s), con plazo corto y de
#: los ultimos dias: lo recien leido en vivo esta ahi con fecha de hoy.
MARGEN_GUARDADAS_S = 15
PLAZO_GUARDADAS_S = 12
#: Los seguidores (ruta del proyecto) se piden solo si no han pasado mas de
#: estos segundos: su consulta puede tardar 30 y el proxy corta a los 60.
TOPE_SEGUIDORES_S = 20


def medir(raiz, pids, forzar=False):
    """«Actualizar» entero: la lectura en vivo (con su limite) y, despues, la
    guardada (sin limite) para la retencion de YouTube y lo leido en otro sitio.
    En paralelo, desde el principio, la retencion de Instagram y Facebook con
    la API de Meta (no gasta del cupo de Upload-Post: `medir_meta`).
    -> lo de `actualizar_metricas` mas {"guardadas": n, "meta": {...}}"""
    arranque = time.time()
    meta = _HiloMeta(raiz, pids, forzar, arranque)
    try:
        r = _medir_upload_post(raiz, pids, forzar, arranque)
    finally:
        # se espera a Meta como mucho hasta el final de la franja de la peticion
        meta.esperar(arranque + TOPE_VUELTA_S)
    meta.mezclar_en(r)
    _segunda_pasada_meta(raiz, pids, arranque, r)
    return r


def _segunda_pasada_meta(raiz, pids, arranque, r):
    """El numero del post de Instagram o Facebook lo trae Upload-Post en su
    primera lectura en vivo, que corre A LA VEZ que Meta: un video recien
    publicado llega a Meta sin numero y se quedaria sin retencion hasta el
    siguiente «Actualizar». Si queda tiempo en la peticion, una segunda vuelta
    SOLO para los que nunca leyo Meta y ya tienen numero."""
    if (r.get("meta") or {}).get("motivo") or (r.get("meta") or {}).get("a_medias") \
            or (r.get("meta") or {}).get("sin_tiempo"):
        return              # la primera vuelta ya dijo que no (caducado, cupo, red…)
    if meta_sin_leer := _envios_meta(raiz, pids, False, solo_nunca=True):
        # sin pasar de la franja de los seguidores (la ruta del proyecto los
        # pide despues si da tiempo: arbitro del tren, 25-11)
        hasta = min(time.time() + TOPE_META_S, arranque + TOPE_VUELTA_S - 1,
                    arranque + TOPE_SEGUIDORES_S - 1)
        if not _cabe(hasta):
            return
        try:
            m = medir_meta(raiz, pids, hasta=hasta, solo={e["id"] for _p, e in meta_sin_leer})
        except Exception as fallo:                       # noqa: BLE001
            # como en el hilo: «Actualizar» no puede caer por esto
            r.setdefault("errores", []).append(f"Instagram y Facebook: {str(fallo)[:150]}")
            return
        if m.get("ocupado"):
            return
        previo = dict(r.get("meta") or {})
        for k in ("leidos", "actualizados"):
            previo[k] = (previo.get(k) or 0) + (m.get(k) or 0)
        if m.get("motivo"):
            previo["motivo"] = m["motivo"]
        r["meta"] = previo
        if m.get("errores"):
            vistos = set(r.get("errores") or [])
            r["errores"] = (r.get("errores") or []) + [x for x in m["errores"] if x not in vistos]


def _medir_upload_post(raiz, pids, forzar, arranque):
    r = actualizar_metricas(raiz, pids, forzar=forzar)
    r["guardadas"] = 0
    r["arranque"] = arranque
    if r.get("ocupado"):
        return r
    if time.time() - arranque > TOPE_VUELTA_S - MARGEN_GUARDADAS_S:
        return r
    # el tope cuenta tambien la ultima consulta: se empieza un perfil solo si
    # da tiempo a esperarlo entero
    g = leer_guardadas(raiz, pids, dias=7, paginas=1, plazo=PLAZO_GUARDADAS_S,
                       hasta_momento=arranque + TOPE_VUELTA_S - PLAZO_GUARDADAS_S)
    r["guardadas"] = g["actualizados"]
    r["errores"] = (r.get("errores") or []) + g["errores"]
    return r


# ------------------------------------------------- la retencion de Meta
#
# RAMA `retencion-meta` (19-11-2026; plan en el Proyecto,
# `estado/plan_retencion_meta_2026-11-12.md`). Solo al pulsar «Actualizar»
# (`medir`); las cifras automaticas (`publicar_auto`) NO la traen. Corre en
# su propio hilo y con su propio tope, para no alargar la peticion (el proxy
# corta a los 60 s), y aunque Upload-Post este ocupado o pida esperar.
#
# El token es el mismo que el Studio ya guarda para leer cuentas de Instagram
# (Configuracion → Cuentas que te gustan), leido por contrato: el fichero
# `<secretos>/lectura_redes.json`, como hace `cuentas_ajenas`.

_LOCK_META = threading.Lock()
#: Franja de Meta dentro de «Actualizar»: no se empieza una llamada que no
#: quepa entera (cada una tiene `MM.PLAZO_S`).
TOPE_META_S = float(os.environ.get("ESTUDIO_META_TOPE") or 12)
RESPIRO_META_S = float(os.environ.get("ESTUDIO_META_RESPIRO") or RESPIRO_METRICAS_S)
#: Como dice cada motivo a quien mira la pantalla
AVISOS_META = {
    "sin_token": "Instagram y Facebook: para ver cuánto se vio cada vídeo, pon el token de "
                 "Meta en Configuración → Analizar cuentas",
    "sin_permiso": "Instagram y Facebook: al token de Meta le falta un permiso (read_insights "
                   "para Facebook, instagram_manage_insights para Instagram); genera uno nuevo",
    "caducado": "Instagram y Facebook: el token de Meta ha caducado; genera uno nuevo y "
                "pégalo en Configuración",
    "cupo": "Instagram y Facebook: Meta pide esperar un rato; vuelve a pulsar «Actualizar» "
            "más tarde",
    "red": "Instagram y Facebook: no se ha podido hablar con Meta esta vez",
    "tiempo": "Instagram y Facebook: no dio tiempo a todo esta vez; vuelve a pulsar «Actualizar»",
}
#: Lo que dice la tarjeta de cada envío cuando el problema es del TOKEN, no del
#: vídeo (prueba del servidor, 25-11: sin instagram_manage_insights la tarjeta
#: decía «Meta no ha devuelto las cifras de este vídeo»). Sin reloj: en cuanto
#: se pone un token bueno, se vuelve a pedir.
TARJETA_META = {
    # sin token a secas no se marca ninguna tarjeta: quien no usa Meta vería el
    # aviso en todas; basta el aviso general de «Actualizar»
    "sin_permiso": "al token de Meta le falta un permiso (instagram_manage_insights para "
                   "Instagram, read_insights para Facebook)",
    "caducado": "el token de Meta ha caducado; genera uno nuevo",
}


def _marcar_token(resultados, envios, motivo, red=None, permiso=""):
    """Los envíos (de esa red) que se quedaron sin leer por un problema del
    token llevan en su tarjeta ese problema (y no el de una lectura anterior).
    `permiso`: el que nombró Meta (si no nombró ninguno, el de esa red)."""
    if motivo == "sin_permiso" and (permiso or red in PERMISO_DE):
        texto = f"al token de Meta le falta el permiso {permiso or PERMISO_DE[red]}"
    else:
        texto = TARJETA_META.get(motivo)
    if not texto:
        return
    for pid, e in envios:
        if e["id"] not in resultados and (red is None or e["red"] == red):
            resultados[e["id"]] = (pid, {"error": texto, "sin_reloj": True}, {})


def _token_meta():
    carpeta = os.environ.get("ESTUDIO_SECRETOS") or CLAVES.CARPETA_SECRETOS
    datos = leer_json(os.path.join(carpeta, "lectura_redes.json"), {}) or {}
    return str((datos if isinstance(datos, dict) else {}).get("meta_token") or "").strip()


def cliente_meta():
    """El de Meta que toca: el simulado si Upload-Post tambien lo esta."""
    if simulado():
        return MM_SIMULADO.SimuladoMeta()
    return MM.ClienteMeta(_token_meta(), base=os.environ.get("ESTUDIO_META_BASE") or None)


def _envios_meta(raiz, pids, forzar, solo_nunca=False, solo=None):
    """[(pid, envio)] de Instagram y Facebook que toca leer: lo nunca leido
    primero, y lo leido hace menos de RESPIRO_META_S fuera (salvo `forzar`).
    `solo_nunca`: solo los que Meta no ha leido nunca; `solo`: esos ids."""
    ahora = ahora_lima()
    salida = []
    for pid in pids:
        for e in _repasar_video(raiz, pid)["envios"]:
            if e.get("red") not in META_POR_RED or e.get("estado") not in ("publicado", "a_mano"):
                continue
            if not (e.get("meta_id") or e.get("post_id")):
                continue
            if solo is not None and e.get("id") not in solo:
                continue
            # Meta solo da la retención de los Reels: lo que salió como otra
            # cosa (un carrusel, una foto) no se le pregunta
            if e["red"] == "instagram" and e.get("tipo") \
                    and str(e["tipo"]).strip().lower() != "reel":
                continue
            m_e = e.get("metricas") or {}
            if solo_nunca and (m_e.get("meta_al") or m_e.get("meta_error")):
                continue
            al = _leer_momento(m_e.get("meta_al"))
            if al and not forzar and (ahora - al).total_seconds() < RESPIRO_META_S:
                continue
            salida.append(((ahora - al).total_seconds() if al else float("inf"), pid, e))
    salida.sort(key=lambda x: -x[0])
    return [(pid, e) for _h, pid, e in salida]


def _pagina_del_perfil(raiz, perfil):
    """La pagina de Facebook elegida en el proyecto de ese perfil de
    Upload-Post (el envio sabe su perfil, no su proyecto)."""
    if not perfil:
        return ""
    datos = leer_json(_ruta_ajustes(raiz), {}) or {}
    for propio in (datos.get("proyectos") or {}).values():
        if isinstance(propio, dict) and propio.get("perfil") == perfil:
            return str(propio.get("facebook_pagina") or "")
    return ""


def _pagina_de(paginas, e, ajustes_pagina):
    """La pagina (con su token) de un envio de Facebook: la del proyecto, la
    que nombra el post («pagina_post») o, si solo hay una, esa."""
    ident = str(e.get("post_id") or "")
    prefijo = ident.split("_")[0] if MM.es_pagina_post(ident) else ""
    for buscado in (ajustes_pagina, prefijo):
        if buscado:
            for p in paginas:
                if p["id"] == str(buscado) and p.get("token"):
                    return p
    con_token = [p for p in paginas if p.get("token")]
    return con_token[0] if len(con_token) == 1 else None


def medir_meta(raiz, pids, forzar=False, hasta=None, solo=None):
    """La retencion de Instagram y Facebook de estos videos (`solo`: esos
    envios). -> {"leidos", "actualizados", "pendientes", "errores": [...], "ocupado"?}"""
    if not _LOCK_META.acquire(blocking=False):
        return {"leidos": 0, "actualizados": 0, "pendientes": 0, "errores": [], "ocupado": True}
    try:
        return _medir_meta(raiz, pids, forzar, hasta or time.time() + TOPE_META_S, solo=solo)
    finally:
        _LOCK_META.release()


def _cabe(hasta):
    return time.time() + MM.PLAZO_S <= hasta


def _medir_meta(raiz, pids, forzar, hasta, solo=None):
    envios = _envios_meta(raiz, pids, forzar, solo=solo)
    vacio = {"leidos": 0, "actualizados": 0, "pendientes": 0, "errores": []}
    if not envios:
        return vacio
    cli = cliente_meta()
    # el propio cliente no empieza una llamada que no quepa entera en la franja
    cli.hasta = hasta
    if not getattr(cli, "simulado", False) and not cli.token:
        return dict(vacio, errores=[AVISOS_META["sin_token"]], motivo="sin_token")
    resultados = {}                 # id del envio -> (pid, cifras|{"error"}, extra)
    errores = []
    # CADA RED POR SU LADO (arbitro del tren, 25-11): un token sin
    # instagram_manage_insights no puede dejar sin leer Facebook, ni marcar sus
    # tarjetas. Lo que vale para las dos (caducado, cupo, red, tiempo) si para.
    motivos = {}
    ig = [(pid, e) for pid, e in envios if e["red"] == "instagram"]
    fb = [(pid, e) for pid, e in envios if e["red"] == "facebook"]
    leidos = 0
    sin_cifras = []
    # FACEBOOK PRIMERO (árbitro, 25-11): son pocas llamadas, y un lote de
    # Instagram lento (Meta tarda con 25 Reels de métricas) se comía la franja
    # entera y Facebook no se leía nunca. Lo que vale para las dos (caducado,
    # cupo, red, tiempo) para también Instagram.
    # los de Facebook que la última vez TARDARON DEMASIADO, detrás de
    # Instagram: uno que siempre tarda se comía la franja en cada vuelta y los
    # Reels ya leídos no se refrescaban nunca (árbitro, 6.ª vuelta)
    lento = MM.TEXTO_DE_MOTIVO["lento"]
    fb_lentos = [(pid, e) for pid, e in fb if (e.get("metricas") or {}).get("meta_error") == lento]
    fb_primero = [(pid, e) for pid, e in fb if (pid, e) not in fb_lentos]
    cerradas = {}               # páginas sin permiso: id -> (nombre, fallo)

    def leer_facebook(lista):
        nonlocal leidos
        if not lista or motivos.get("facebook"):
            return
        try:
            leidos += _leer_fb(raiz, cli, lista, hasta, resultados, cerradas)
        except MM.ErrorMeta as fallo:
            motivos["facebook"] = fallo.motivo
            _avisar_meta(errores, "facebook", fallo)
            # todo Facebook (también los lentos que aún no se pidieron)
            _marcar_token(resultados, fb, fallo.motivo, "facebook", getattr(fallo, "permiso", ""))

    leer_facebook(fb_primero)
    global_fb = motivos.get("facebook") in MOTIVOS_DE_LAS_DOS
    if motivos.get("facebook") == "caducado":
        # el token entero: las tarjetas de Instagram también lo dicen
        _marcar_token(resultados, ig, "caducado", "instagram")
    if ig and not global_fb and _cabe(hasta) and not cli.cerca_del_cupo:
        try:
            leidos += _leer_ig(cli, ig, hasta, resultados, sin_cifras)
        except MM.ErrorMeta as fallo:
            motivos["instagram"] = fallo.motivo
            _avisar_meta(errores, "instagram", fallo)
            _marcar_token(resultados, ig, fallo.motivo, "instagram", getattr(fallo, "permiso", ""))
            if fallo.motivo == "caducado":
                _marcar_token(resultados, fb, "caducado", "facebook")
    if fb_lentos and not any(m in MOTIVOS_DE_LAS_DOS for m in motivos.values()) \
            and _cabe(hasta) and not cli.cerca_del_cupo:
        leer_facebook(fb_lentos)
    # una página sin permiso no deja sin leer las demás: se dice cuál
    if cerradas and not motivos.get("facebook"):
        for nombre, fallo in cerradas.values():
            _avisar_meta(errores, "facebook", fallo, f" en la página «{nombre}»" if nombre else "")
        # TODOS los de Facebook se quedaron por el permiso (no por un vídeo
        # borrado o la franja): como antes, para todo Facebook
        if all((resultados.get(e["id"]) or (0, {}, {}))[1].get("sin_permiso") for _p, e in fb):
            motivos["facebook"] = "sin_permiso"
    # los Reels que Meta no reconoce, por su enlace: DESPUÉS de Facebook, con
    # lo que quede de franja (no puede dejar a Facebook sin leer)
    if sin_cifras and not motivos.get("instagram") \
            and not any(m in MOTIVOS_DE_LAS_DOS for m in motivos.values()) \
            and _cabe(hasta) and not cli.cerca_del_cupo:
        _ig_por_enlace(cli, sin_cifras, hasta, resultados)
    fatal = next((m for m in motivos.values() if m in MOTIVOS_DE_LAS_DOS), "") \
        or next((m for m in motivos.values() if m), "")
    if getattr(cli, "retiradas", None):
        errores.append("Instagram y Facebook: Meta ya no da " + ", ".join(sorted(set(cli.retiradas)))
                       + "; esa cifra no se ha podido leer")
    if cli.cerca_del_cupo and fatal != "cupo":
        errores.append(AVISOS_META["cupo"])
        fatal = "cupo"          # y sin segunda vuelta: no se vuelve a llamar a Meta
    sin_tiempo = bool(getattr(cli, "sin_tiempo", False))
    if sin_tiempo and fatal != "tiempo":
        errores.append(AVISOS_META["tiempo"])
    hechos = _apuntar_meta(raiz, resultados)
    vistos, unicos = set(), []
    for x in errores:
        if x not in vistos:
            vistos.add(x)
            unicos.append(x)
    r = {"leidos": leidos, "actualizados": hechos,
         "pendientes": max(0, len(envios) - len(resultados)), "errores": unicos[:5]}
    if fatal:
        r["motivo"] = fatal
    if sin_tiempo:
        r["sin_tiempo"] = True      # sin segunda pasada: repetiría lo mismo
    return r


#: Lo que para las dos redes a la vez (el token entero, el cupo, la red, el
#: tiempo). «sin_permiso» NO: cada red pide su permiso.
MOTIVOS_DE_LAS_DOS = ("sin_token", "caducado", "cupo", "red", "tiempo")
#: El permiso que pide cada red, para decirlo bien en la pantalla
PERMISO_DE = {"instagram": "instagram_manage_insights", "facebook": "read_insights"}


def _avisar_meta(errores, red, fallo, donde=""):
    if fallo.motivo == "sin_permiso":
        # el que NOMBRA Meta (pages_show_list, pages_read_engagement…); si no
        # nombra ninguno, el de esa red (árbitro del tren, 25-11)
        permiso = getattr(fallo, "permiso", "") or PERMISO_DE[red]
        errores.append(f"{NOMBRE_RED.get(red, red)}: al token de Meta le falta el permiso "
                       f"{permiso}{donde}; genera uno nuevo con él")
    elif fallo.motivo in AVISOS_META:
        errores.append(AVISOS_META[fallo.motivo])
    elif fallo.motivo == "paginas":
        errores.append(f"{NOMBRE_RED.get(red, red)}: {fallo}; vuelve a pulsar «Actualizar» más tarde")
    else:
        # nunca el mensaje crudo de Meta (en inglés) en la pantalla
        errores.append(f"{NOMBRE_RED.get(red, red)}: {MM.texto_para_envio(fallo)}")


def _leer_ig(cli, ig, hasta, resultados, sin_cifras=None):
    """Instagram: resolver y pedir las cifras en la misma llamada, en lotes.
    Lo que Meta no contesta con el id del envío va a `sin_cifras`, para
    buscarlo por su enlace DESPUÉS de leer Facebook (`_ig_por_enlace`)."""
    leidos = 0
    for i in range(0, len(ig), MM.TOPE_LOTE):
        if not _cabe(hasta) or cli.cerca_del_cupo:
            break
        trozo = ig[i:i + MM.TOPE_LOTE]
        ids = [str(e.get("meta_id") or e.get("post_id")) for _p, e in trozo]
        try:
            cifras = cli.instagram(ids)
        except MM.ErrorMeta as fallo:
            # lo leído antes del fallo (ya contado en el cupo) no se tira
            parcial = getattr(fallo, "parcial", None) or {}
            for (pid, e), ident in zip(trozo, ids):
                if ident in parcial:
                    resultados[e["id"]] = (pid, parcial[ident], {"meta_id": ident})
            raise
        lento = MM.TEXTO_DE_MOTIVO["lento"]
        for (pid, e), ident in zip(trozo, ids):
            if ident in cifras:
                resultados[e["id"]] = (pid, cifras[ident], {"meta_id": ident})
                if cifras[ident].get("error") == lento:
                    continue    # no se leyó: Meta tardó (árbitro, 1.ª vuelta)
                leidos += 1
                if sin_cifras is not None and cifras[ident].get("error") \
                        and not cifras[ident].get("tipo"):
                    sin_cifras.append((pid, e, ident))
    return leidos


def _ig_por_enlace(cli, sin_cifras, hasta, resultados):
    """EL ID DE VERDAD DE UN REEL (prueba del servidor, 25-11: Meta no daba
    las cifras de ningún Reel con el id que trae Upload-Post). Con el código
    corto de su enlace (instagram.com/reel/<código>/) se busca en los medios
    de las cuentas de Instagram del token y, si sale otro id, se pide con ese
    y se guarda como `meta_id`. Lo que pasó en la búsqueda va en su propia
    clave (`meta_busqueda`), aparte de lo que dijo Meta (`meta_detalle`).
    Una búsqueda HECHA (entera, o que Meta no dejó hacer) lleva su respiro
    (`meta_busqueda_al`) aunque se pulse «Actualizar» seguido; una cortada
    por tiempo o cupo se repite la próxima vez. Nunca lanza."""
    ahora = ahora_lima()
    buscados = {}
    for pid, e, ident in sin_cifras:
        antes = _leer_momento((e.get("metricas") or {}).get("meta_busqueda_al"))
        if antes and (ahora - antes).total_seconds() < RESPIRO_META_S:
            continue
        codigo = MM.shortcode_ig(e.get("url")) or MM.shortcode_ig(e.get("post_id"))
        if codigo:
            buscados.setdefault(codigo, []).append((pid, e, ident))
    if not buscados:
        return

    def apuntar(codigos, que, hecha):
        for codigo in codigos:
            for pid, e, _ident in buscados[codigo]:
                previo = (resultados.get(e["id"]) or (pid, {}, {}))[1]
                if previo.get("error"):
                    resultados[e["id"]] = (pid, dict(previo, busqueda=que[:300], buscado=hecha), {})

    try:
        cuentas = [p for p in cli.paginas() if p.get("ig_id")]
    except MM.ErrorMeta:
        return
    if not cuentas:
        apuntar(list(buscados), "búsqueda por enlace: el token no ve ninguna cuenta de Instagram", True)
        return
    hallados, mirado, cerradas, completa = {}, [], [], True
    sin_tiempo_antes = getattr(cli, "sin_tiempo", False)
    for cuenta in {c["ig_id"]: c for c in cuentas}.values():
        if not _cabe(hasta) or cli.cerca_del_cupo:
            completa = False
            break
        if len(hallados) == len(buscados):
            break
        nombre = "@" + (cuenta.get("ig_usuario") or cuenta["ig_id"])
        try:
            medios, entera = cli.medios_ig(cuenta["ig_id"])
        except MM.ErrorMeta as fallo:
            if fallo.motivo in ("tiempo", "cupo") or fallo.motivo in MOTIVOS_DE_LAS_DOS:
                completa = False
                break
            # Meta no deja leer los medios de ESA cuenta (p. ej. un #10): se
            # dice con lo que contestó, y cuenta como mirada
            cerradas.append(f"{nombre} no deja leer sus medios ({getattr(fallo, 'detalle', '') or fallo})"[:160])
            continue
        mirado.append(f"{nombre} ({len(medios)} más recientes)")
        completa = completa and entera
        for m in medios:
            codigo = m.get("shortcode") or MM.shortcode_ig(m.get("permalink"))
            if codigo in buscados and m.get("id"):
                hallados[codigo] = m["id"]
        if not entera:
            break
    # cortarse la BÚSQUEDA no es «no dio tiempo» a leer: eso ya se leyó
    cli.sin_tiempo = sin_tiempo_antes
    sin_hallar = [c for c in buscados if c not in hallados]
    if sin_hallar:
        partes = ([f"no está en {', '.join(mirado)}"] if mirado else []) + cerradas
        apuntar(sin_hallar, ("búsqueda por enlace: " + ("; ".join(partes) or "no se miró ninguna cuenta")
                             if completa else
                             "búsqueda por enlace a medias (no dio tiempo): mirado "
                             + ("; ".join(mirado + cerradas) or "nada")),
                completa)
    nuevos = {c: i for c, i in hallados.items()
              if any(i != ident for _p, _e, ident in buscados[c])}
    mismos = [c for c in hallados if c not in nuevos]
    if mismos:
        # está, y con el MISMO id: el fallo no es el id (permiso, cuenta…)
        apuntar(mismos, "búsqueda por enlace: es el mismo id, el fallo no es el id", True)
    if not nuevos or not _cabe(hasta) or cli.cerca_del_cupo:
        return
    try:
        cifras = cli.instagram(list(nuevos.values()))
    except MM.ErrorMeta:
        return
    for codigo, nuevo in nuevos.items():
        for pid, e, _viejo in buscados[codigo]:
            if nuevo in cifras:
                que = f"búsqueda por enlace: encontrado con otro id ({nuevo})"
                resultados[e["id"]] = (pid, dict(cifras[nuevo], busqueda=que, buscado=True),
                                       {"meta_id": nuevo})


def _leer_fb(raiz, cli, fb, hasta, resultados, cerradas=None):
    """Facebook: con el token de la pagina (me/accounts solo si hace falta).
    Lo que falla por UN post (borrado, sin video) se apunta en ese envio, con
    su reloj, y se sigue con los demas (arbitro del tren, 25-11). Una PAGINA
    sin permiso tampoco para las demas: sus envios lo dicen y la pagina va a
    `cerradas` {id: (nombre, fallo)}, que dura toda la vuelta (no se le
    vuelve a preguntar)."""
    leidos = 0
    cerradas = {} if cerradas is None else cerradas
    try:
        paginas = cli.paginas()
    except MM.ErrorMeta as fallo:
        if fallo.motivo in MM.FATALES:
            raise
        # no es cosa de un vídeo: es la lista de páginas del token
        raise MM.ErrorMeta("no se han podido leer las páginas a las que llega el token de Meta",
                           "paginas") from None
    for pid, e in fb:
        if not _cabe(hasta) or cli.cerca_del_cupo:
            break
        ajustes_pagina = _pagina_del_perfil(raiz, e.get("perfil"))
        pagina = _pagina_de(paginas, e, ajustes_pagina)
        if not pagina:
            resultados[e["id"]] = (pid, {"error": "el token de Meta no llega a la "
                                                  "página de este vídeo"}, {})
            continue
        if pagina["id"] in cerradas:
            _sin_permiso_fb(resultados, pid, e, cerradas[pagina["id"]][1])
            continue
        ident = str(e.get("meta_id") or e.get("post_id") or "")
        if MM.es_pagina_post(ident) and not e.get("meta_id"):
            try:
                ident = cli.resolver_fb(pagina["token"], ident)
            except MM.ErrorMeta as fallo:
                if fallo.motivo == "sin_permiso":
                    _cerrar_pagina(cerradas, pagina, fallo)
                    _sin_permiso_fb(resultados, pid, e, fallo)
                    continue
                if fallo.motivo in MM.FATALES:
                    raise
                resultados[e["id"]] = (pid, {"error": MM.texto_para_envio(fallo)}, {})
                continue
            if not ident:
                resultados[e["id"]] = (pid, {"error": "ese post de Facebook no lleva "
                                                      "vídeo"}, {})
                continue
            if not _cabe(hasta):
                break
        try:
            cifras = cli.facebook(pagina["token"], [(ident, e.get("duracion_s"))])
        except MM.ErrorMeta as fallo:
            if fallo.motivo != "sin_permiso":
                raise
            _cerrar_pagina(cerradas, pagina, fallo)
            _sin_permiso_fb(resultados, pid, e, fallo)
            continue
        if ident in cifras:
            leidos += 1
            extra = {"meta_id": ident}
            if cifras[ident].get("tipo"):
                extra["meta_tipo"] = cifras[ident]["tipo"]
            resultados[e["id"]] = (pid, cifras[ident], extra)
    return leidos


def _cerrar_pagina(cerradas, pagina, fallo):
    cerradas[pagina["id"]] = (pagina.get("nombre") or "", fallo)


def _sin_permiso_fb(resultados, pid, e, fallo):
    """La tarjeta de un envio de una pagina sin permiso: sin reloj (en cuanto
    haya un token con el permiso, se lee)."""
    permiso = getattr(fallo, "permiso", "") or PERMISO_DE["facebook"]
    resultados[e["id"]] = (pid, {"error": f"al token de Meta le falta el permiso {permiso}",
                                 "sin_reloj": True, "sin_permiso": True}, {})


def _apuntar_meta(raiz, resultados):
    """Guarda lo de Meta en cada envio. Se vuelve a leer el envio bajo su
    cerrojo y solo se mezclan las claves de Meta: Upload-Post puede haber
    escrito lo suyo mientras (corren a la vez), y nada suyo se pisa. -> cuantos"""
    por_pid = {}
    for id_envio, (pid, cifras, extra) in resultados.items():
        por_pid.setdefault(pid, {})[id_envio] = (cifras, extra)
    al = _iso_lima()
    hechos = 0
    for pid, suyos in por_pid.items():
        with _lock(pid):
            datos = _leer_video(raiz, pid)
            cambio = False
            for e in datos["envios"]:
                if e.get("id") not in suyos:
                    continue
                cifras, extra = suyos[e["id"]]
                m = dict(e.get("metricas") or {})
                if cifras.get("error"):
                    if cifras.get("sin_reloj") and m.get("meta_error") == str(cifras["error"])[:200]:
                        continue    # ya lo dice: no se reescribe el fichero cada vez
                    m["meta_error"] = str(cifras["error"])[:200]
                    # lo que dijo Meta, sin tokens, para el diagnóstico del servidor
                    # (y nada de uno viejo junto a un error nuevo)
                    if cifras.get("detalle"):
                        m["meta_detalle"] = str(cifras["detalle"])[:300]
                    else:
                        m.pop("meta_detalle", None)
                    # lo de la búsqueda por enlace, en su clave: se SUSTITUYE
                    if cifras.get("busqueda"):
                        m["meta_busqueda"] = str(cifras["busqueda"])[:300]
                    if cifras.get("buscado"):
                        m["meta_busqueda_al"] = al
                    # con su reloj: un envío que Meta no contesta no se vuelve a
                    # preguntar hasta pasado el respiro (antes iba el primero de
                    # la cola en cada «Actualizar» y rompía el lote entero)
                    if not cifras.get("sin_reloj"):
                        m["meta_al"] = al
                    e["metricas"] = m
                    cambio = True
                    continue
                for k in META_POR_RED[e["red"]]:
                    if k == "mitad_s":
                        continue
                    valor = cifras.get(k)
                    if valor is None:
                        continue        # Meta aun no lo sabe: no borra lo de antes
                    m[k] = valor
                    if k == "curva":
                        m["mitad_s"] = cifras.get("mitad_s")
                # Instagram no da la duracion: el % sale de la del MP4 que se mando
                if e["red"] == "instagram" and m.get("tiempo_medio_s") is not None:
                    dur = e.get("duracion_s")
                    if isinstance(dur, (int, float)) and dur > 0:
                        parte = m["tiempo_medio_s"] / dur
                        if 0 <= parte <= 10:
                            m["media_vista"] = round(parte, 4)
                m["meta_al"], m["meta_error"] = al, ""
                m.pop("meta_detalle", None)
                if cifras.get("busqueda"):
                    m["meta_busqueda"] = str(cifras["busqueda"])[:300]
                else:
                    # leído con su id de siempre: lo de una búsqueda vieja ya no vale
                    m.pop("meta_busqueda", None)
                if cifras.get("buscado"):
                    m["meta_busqueda_al"] = al
                e["metricas"] = sin_ceros_imposibles(m)
                for k, v in extra.items():
                    if v and e.get(k) != v:
                        e[k] = v
                cambio = True
                hechos += 1
            if cambio:
                _escribir(_ruta_video(raiz, pid), datos)
    return hechos


class _HiloMeta:
    """`medir_meta` en un hilo aparte, con su propia franja dentro de la de
    «Actualizar». Si no termina a tiempo, sigue y escribe cuando acabe (bajo
    el cerrojo de cada video); la respuesta dice que quedo a medias."""

    def __init__(self, raiz, pids, forzar, arranque):
        self.resultado = None
        hasta = min(arranque + TOPE_META_S, arranque + TOPE_VUELTA_S - 1)

        def correr():
            try:
                self.resultado = medir_meta(raiz, pids, forzar=forzar, hasta=hasta)
            except Exception as fallo:                       # noqa: BLE001
                self.resultado = {"leidos": 0, "actualizados": 0, "pendientes": 0,
                                  "errores": [f"Instagram y Facebook: {str(fallo)[:150]}"]}
        self.hilo = threading.Thread(target=correr, daemon=True, name="metricas-meta")
        self.hilo.start()

    def esperar(self, hasta):
        self.hilo.join(max(0.0, hasta - time.time()))

    def mezclar_en(self, r):
        m = self.resultado
        if m is None:
            r["meta"] = {"a_medias": True}
            r.setdefault("errores", []).append(
                "Instagram y Facebook: no dio tiempo esta vez; vuelve a pulsar «Actualizar»")
            return
        r["meta"] = {k: m.get(k) for k in ("leidos", "actualizados", "pendientes", "motivo", "ocupado",
                                           "sin_tiempo")
                     if m.get(k) is not None}
        if m.get("ocupado"):
            r.setdefault("errores", []).append(
                "Instagram y Facebook: ya se están leyendo (otro «Actualizar» o las cifras "
                "automáticas); vuelve a pulsar en un par de minutos")
        if m.get("errores"):
            r["errores"] = (r.get("errores") or []) + m["errores"]


def tableros_pinterest(raiz, cid):
    """Los tableros de Pinterest del perfil del proyecto, para elegir uno."""
    perfil = ajustes_de(raiz, cid).get("perfil")
    if not perfil:
        raise ErrorPublicar("este proyecto todavía no tiene perfil de Upload-Post", 409)
    return {"tableros": _por_upload_post(cliente(raiz).tableros_pinterest, perfil)}


def actualizar_seguidores(raiz, cid):
    """Seguidores, alcance y vistas de las cuentas del perfil del proyecto. Lo
    que una red no de esta vez no borra lo ultimo que se supo de ella."""
    ajustes = ajustes_de(raiz, cid)
    perfil = ajustes.get("perfil")
    if not perfil:
        raise ErrorPublicar("este proyecto todavía no tiene perfil de Upload-Post", 409)
    cuentas = ajustes.get("cuentas") or {}
    if not ajustes.get("cuentas_vistas"):
        raise ErrorPublicar("pulsa antes «Ver cuentas» en Publicar → Ajustes → Conexión: así se sabe "
                            "qué cuentas tiene conectadas", 409)
    conectadas = [r for r in REDES if cuentas.get(r) and r in UP.CON_SEGUIDORES]
    pagina = ajustes.get("facebook_pagina") or None
    if "facebook" in conectadas and not pagina:
        conectadas.remove("facebook")      # Upload-Post pide la pagina para Facebook
    if not conectadas:
        return ajustes
    cifras = _por_upload_post(cliente(raiz).analiticas_perfil, perfil, conectadas,
                              pagina_facebook=pagina)
    with _lock("ajustes"):
        ahora = ajustes_de(raiz, cid)
        if ahora.get("perfil") != perfil:
            return ahora                    # cambio el perfil mientras: no son suyas
        juntas = dict(ahora.get("seguidores") or {})
        for red, nuevo in cifras.items():
            viejo = juntas.get(red) or {}
            mezcla = dict(nuevo)
            for k in ("seguidores", "alcance", "vistas"):
                if mezcla.get(k) is None and viejo.get(k) is not None:
                    mezcla[k] = viejo[k]
            juntas[red] = mezcla
        return guardar_ajustes(raiz, cid, {}, internos={"seguidores": juntas,
                                                         "seguidores_al": _iso_lima()})


def _suma(destino, metricas):
    # lo guardado antes del arreglo puede traer esos ceros: no suman (12-11)
    metricas = sin_ceros_imposibles(metricas)
    for k in METRICAS + EXTRAS:
        v = (metricas or {}).get(k)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            destino[k] = (destino.get(k) or 0) + (round(float(v), 1) if k == "tiempo_total_s" else int(v))
            # cuántas publicaciones entran en esa cifra (revisión, 12-11): no
            # todas las redes dan todo, y un total de 2 de 5 tiene que decirlo
            destino[f"_c_{k}"] = (destino.get(f"_c_{k}") or 0) + 1
    vistas = (metricas or {}).get("vistas")
    peso = float(vistas) if isinstance(vistas, (int, float)) and vistas > 0 else 0.0
    for k in RETENCION:
        v = (metricas or {}).get(k)
        # el salto de los 3 primeros segundos de un Reel con pocas vistas no dice
        # nada, y en un total juntado con TikTok no se notaría (árbitro, 24-11)
        if k == "salto_3s" and not (isinstance(vistas, (int, float)) and vistas >= MIN_VISTAS_PROPORCION):
            continue
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            destino[f"_n_{k}"] = (destino.get(f"_n_{k}") or 0) + 1
            destino[f"_s_{k}"] = (destino.get(f"_s_{k}") or 0) + float(v)
            # la media ponderada por vistas; sin vistas, la media simple
            destino[f"_ps_{k}"] = (destino.get(f"_ps_{k}") or 0) + float(v) * peso
            destino[f"_p_{k}"] = (destino.get(f"_p_{k}") or 0) + peso
            if peso:
                destino[f"_pn_{k}"] = (destino.get(f"_pn_{k}") or 0) + 1


def _medias(destino):
    """Cierra una suma: la retencion pasa a ser la media de los posts que la
    dan (no de todos: los que no la dan no cuentan como cero). Y cada cifra
    sumada dice de cuántas publicaciones sale (`<cifra>_posts`)."""
    for k in METRICAS + EXTRAS:
        n = destino.pop(f"_c_{k}", None)
        if n is not None:
            destino[f"{k}_posts"] = n
    for k in RETENCION:
        n = destino.pop(f"_n_{k}", 0)
        suma = destino.pop(f"_s_{k}", 0)
        suma_pesada = destino.pop(f"_ps_{k}", 0)
        pesos = destino.pop(f"_p_{k}", 0)
        con_peso = destino.pop(f"_pn_{k}", 0)
        valor = (suma_pesada / pesos) if pesos else (suma / n if n else None)
        destino[k] = round(valor, 1 if k == "tiempo_medio_s" else 4) if valor is not None else None
        # cuantos posts entran DE VERDAD en esa media: con vistas, solo los que
        # pesan; sin ninguna vista, todos
        destino[f"{k}_posts"] = con_peso if pesos else n
    return destino


def _de_proyecto(videos, cid):
    """Los videos de un proyecto (cid None: todos los que se pueden ver)."""
    if cid is None:
        return list(videos)
    return [v for v in videos if (v.get("cliente") or SIN_PROYECTO) == (cid or SIN_PROYECTO)]


def _publicados(raiz, videos, desde, hasta=None):
    """[(video, envio)] de lo publicado (tambien a mano) entre `desde` y
    `hasta` (la hora de publicar), de los videos dados."""
    con_ficha = set(_videos_con_ficha(raiz))
    salida = []
    for v in videos:
        if v["pid"] not in con_ficha:
            continue
        for e in _repasar_video(raiz, v["pid"])["envios"]:
            if e.get("estado") not in ("publicado", "a_mano"):
                continue
            momento = _leer_momento(e.get("cuando"))
            if momento is None or momento < desde or (hasta is not None and momento >= hasta):
                continue
            salida.append((v, e))
    return salida


def rango_fechas(dias=30, desde=None, hasta=None):
    """El periodo de Resultados (rango-fechas): los ultimos `dias` dias, o de
    `desde` a `hasta` («AAAA-MM-DD», hora de Lima, LOS DOS DIAS INCLUIDOS).
    Sin `hasta`, hasta ahora; `hasta` sin `desde`, se ignora. Un rango al reves
    se da la vuelta; mas de 366 dias o una fecha mal escrita es un 400.
    -> (inicio, fin|None, dias, rango|None) con rango {"desde", "hasta"}"""
    texto_desde = str(desde or "").strip()
    if not texto_desde:
        try:
            dias = max(1, min(int(dias or 30), 365))
        except (TypeError, ValueError):
            dias = 30
        return ahora_lima() - dt.timedelta(days=dias), None, dias, None

    def _dia(texto):
        try:
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", texto):
                raise ValueError(texto)
            return dt.date.fromisoformat(texto)
        except ValueError:
            raise ErrorPublicar(f"la fecha va como 2026-12-01 (llegó «{texto[:20]}»)", 400) from None

    primero = _dia(texto_desde)
    texto_hasta = str(hasta or "").strip()
    hoy = ahora_lima().date()
    ultimo = _dia(texto_hasta) if texto_hasta else hoy
    if ultimo < primero:
        primero, ultimo = ultimo, primero
    dias = (ultimo - primero).days + 1
    if dias > 366:
        raise ErrorPublicar("el periodo puede ser de un año como mucho", 400)
    zona = _zona()
    inicio = dt.datetime.combine(primero, dt.time(), tzinfo=zona)
    fin = dt.datetime.combine(ultimo + dt.timedelta(days=1), dt.time(), tzinfo=zona)
    return inicio, fin, dias, {"desde": primero.isoformat(), "hasta": ultimo.isoformat()}


def resultados(raiz, videos, cid, dias=30, desde=None, hasta=None):
    """El resumen de un proyecto: lo publicado en los ultimos `dias` dias (o
    entre `desde` y `hasta`, ver `rango_fechas`), con las cifras que se sepan.
    `videos` son los que quien pregunta puede ver."""
    desde, hasta, dias, rango = rango_fechas(dias, desde, hasta)
    por_red = {r: {"posts": 0} for r in REDES}
    total = {"posts": 0}
    filas, sin_cifras, mirado = {}, 0, None
    for v, e in _publicados(raiz, _de_proyecto(videos, cid), desde, hasta):
        m = e.get("metricas") or {}
        por_red[e["red"]]["posts"] += 1
        total["posts"] += 1
        _suma(por_red[e["red"]], m)
        _suma(total, m)
        fila = filas.setdefault(v["pid"], {"pid": v["pid"], "nombre": v.get("nombre") or v["pid"],
                                           "redes": {}, "_suma": {}})
        _suma(fila["_suma"], m)
        # dos envios a la misma red (un reenvio, uno a mano) se SUMAN aqui
        # igual que en el total: el detalle cuadra con la suma
        propia = fila["redes"].setdefault(e["red"], {"url": ""})
        _suma(propia, m)
        if e.get("url"):
            propia["url"] = e["url"]
        if not any(isinstance(m.get(k), (int, float)) for k in METRICAS):
            sin_cifras += 1
        al = _leer_momento(m.get("al"))
        if al and (mirado is None or al > mirado):
            mirado = al
    lista = []
    for fila in filas.values():
        suma = _medias(fila.pop("_suma"))
        for propia in fila["redes"].values():
            _medias(propia)
        lista.append(dict(fila, **{k: suma.get(k) for k in METRICAS + EXTRAS + RETENCION}))
    lista.sort(key=lambda f: (f.get("vistas") or 0), reverse=True)
    for r in por_red.values():
        _medias(r)
    _medias(total)
    ajustes = ajustes_de(raiz, cid)
    return {"proyecto": cid or SIN_PROYECTO, "dias": dias, "desde": desde.strftime("%Y-%m-%d"),
            "rango": rango, "total": total, "por_red": por_red, "videos": lista[:50],
            "sin_cifras": sin_cifras, "mirado": mirado.strftime("%Y-%m-%dT%H:%M") if mirado else "",
            "seguidores": ajustes.get("seguidores") or {},
            "seguidores_al": ajustes.get("seguidores_al") or "",
            "perfil": ajustes.get("perfil") or "", "clave": estado_clave()}


# ---------------------------------------------------- semana, mes y lo mejor
#
# Todo esto se calcula con lo que YA se sabe (las cifras guardadas en cada
# envio): no pregunta a nadie y no gasta consultas. Lo de «esta semana» es lo
# PUBLICADO esta semana, con sus cifras de hoy; no las vistas ganadas en la semana
# (Upload-Post no da el historico dia a dia de cada post).

def _totales(pares):
    total = {"posts": 0}
    for _v, e in pares:
        total["posts"] += 1
        _suma(total, e.get("metricas") or {})
    return _medias(total)


def _inicio_semana(momento):
    return (momento - dt.timedelta(days=momento.weekday())).replace(hour=0, minute=0, second=0)


def _inicio_mes(momento):
    return momento.replace(day=1, hour=0, minute=0, second=0)


def periodos(raiz, videos, cid, ahora=None):
    """Esta semana (desde el lunes) y este mes (desde el dia 1), frente al MISMO
    TRAMO del periodo anterior, en hora de Lima: un jueves a mediodia se compara
    con la semana pasada hasta el jueves a mediodia, no con la semana entera
    (comparado con la entera, cada lunes salia «−80 %»). -> {"semana", "mes"}"""
    ahora = ahora or ahora_lima()
    propios = _de_proyecto(videos, cid)
    salida = {}
    semana = _inicio_semana(ahora)
    mes = _inicio_mes(ahora)
    mes_antes = _inicio_mes(mes - dt.timedelta(days=1))
    # el mismo dia del mes pasado (el 31 de un mes de 30 dias se queda en su ultimo)
    dias_mes_antes = (mes - mes_antes).days
    tope_mes = mes_antes + min(ahora - mes, dt.timedelta(days=dias_mes_antes))
    for nombre, desde, antes, tope in (
            ("semana", semana, semana - dt.timedelta(days=7), ahora - dt.timedelta(days=7)),
            ("mes", mes, mes_antes, tope_mes)):
        pares = _publicados(raiz, propios, antes)
        este = [(v, e) for v, e in pares if _leer_momento(e.get("cuando")) >= desde]
        previo = [(v, e) for v, e in pares if _leer_momento(e.get("cuando")) < min(desde, tope)]
        salida[nombre] = {"desde": desde.strftime("%Y-%m-%d"),
                          "anterior_desde": antes.strftime("%Y-%m-%d"),
                          "anterior_hasta": _iso_lima(min(desde, tope)),
                          "actual": _totales(este), "anterior": _totales(previo)}
    return salida


#: Por que se puede ordenar «lo que funciono». `interaccion` es (me gusta +
#: comentarios + compartidos + guardados) / vistas; con pocas vistas no dice nada,
#: asi que un post entra en esa lista (y en la de retencion) solo con
#: MIN_VISTAS_PROPORCION vistas o mas.
ORDENES = ("vistas", "interaccion", "vista_entera", "media_vista")
MIN_VISTAS_PROPORCION = 50
_DIAS_SEMANA = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")


def _interaccion(m):
    vistas = m.get("vistas")
    if not isinstance(vistas, (int, float)) or vistas <= 0:
        return None
    partes = [m.get(k) for k in ("me_gusta", "comentarios", "compartidos", "guardados")]
    partes = [p for p in partes if isinstance(p, (int, float))]
    if not partes:
        return None
    return round(sum(partes) / vistas, 4)


def lo_que_funciono(raiz, videos, cid=None, dias=30, red=None, por="vistas", cuantos=10,
                    desde=None, hasta=None):
    """EL PUNTO DE LECTURA de los resultados: los posts que mejor fueron, con
    lo que hace falta para repetirlos (red, dia y hora de Lima, textos, cifras).
    Lo usan Publicar → Resultados, la linea de Inicio y, mas adelante, la
    Parrilla («Desde mis resultados») y el piloto. Solo lee lo guardado.

    `cid` None: todos los videos dados (ya filtrados por lo que se puede ver).
    -> {"por", "dias", "red", "posts": [{pid, nombre, cliente, red, cuando, dia,
        hora, url, titulo, descripcion, metricas, interaccion}]}
    `desde`/`hasta`: un periodo de fechas en vez de `dias` (`rango_fechas`)."""
    desde, hasta, dias, rango = rango_fechas(dias, desde, hasta)
    try:
        cuantos = max(1, min(int(cuantos or 10), 50))
    except (TypeError, ValueError):
        cuantos = 10
    por = por if por in ORDENES else "vistas"
    red = red if red in REDES else None
    filas = []
    textos_de = {}
    for v, e in _publicados(raiz, _de_proyecto(videos, cid), desde, hasta):
        if red and e["red"] != red:
            continue
        # los ceros que son «no lo sé» (12-11) no ordenan ni se enseñan: un Short
        # con «0 % visto de media» guardado antes no entra en ese ranking, y
        # esto se le da a Claude como ejemplo
        m = sin_ceros_imposibles(e.get("metricas") or {})
        vistas = m.get("vistas")
        if not isinstance(vistas, (int, float)):
            continue
        interaccion = _interaccion(m)
        if por != "vistas" and vistas < MIN_VISTAS_PROPORCION:
            continue
        valor = vistas if por == "vistas" else (interaccion if por == "interaccion"
                                               else m.get(por))
        if not isinstance(valor, (int, float)):
            continue
        if v["pid"] not in textos_de:
            textos_de[v["pid"]] = _leer_video(raiz, v["pid"])["textos"]
        texto = textos_de[v["pid"]].get(e["red"]) or {}
        momento = _leer_momento(e.get("cuando"))
        filas.append((valor, {
            "pid": v["pid"], "nombre": v.get("nombre") or v["pid"],
            "cliente": v.get("cliente") or "", "red": e["red"],
            "cuando": _iso_lima(momento), "dia": _DIAS_SEMANA[momento.weekday()],
            "hora": momento.strftime("%H:%M"), "url": e.get("url") or "",
            "titulo": str(texto.get("titulo") or "")[:200],
            "descripcion": str(texto.get("descripcion") or "")[:600],
            "metricas": {k: m.get(k) for k in METRICAS + EXTRAS + RETENCION},
            "interaccion": interaccion, "mirado": m.get("al") or ""}))
    filas.sort(key=lambda x: x[0], reverse=True)
    return {"por": por, "dias": dias, "red": red or "", "desde": desde.strftime("%Y-%m-%d"),
            "rango": rango,
            "minimo_vistas": MIN_VISTAS_PROPORCION if por != "vistas" else 0,
            "posts": [f for _v, f in filas[:cuantos]]}


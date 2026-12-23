"""El asistente: un chat que contesta con el CLI de Claude y con el Estudio delante.

QUE ES
------
La burbuja de abajo a la derecha. Quien la abre pregunta en castellano --«me ha
dado este error», «por que assets esta en naranja», «donde consigo la clave de
Cartesia», «la tanda lleva parada diez minutos»-- y contesta el CLI de Claude
con la MISMA cuenta con la que el Estudio escribe los guiones. No hay ninguna
clave nueva que pedir: si el CLI tiene sesion, el asistente responde; si no, lo
dice y manda a entrar primero.

CON QUE CONTEXTO CONTESTA, y por que asi
----------------------------------------
Tres capas, de mas fija a mas viva:

1. **Lo que necesita quien usa el Studio**, en el primer mensaje: el manual
   entero (docs/MANUAL.md), la lista de guias de escritura y las ultimas
   novedades (`LETRAS_NOVEDADES`). Unas 100.000 letras, una sola vez por
   charla: los turnos siguientes REANUDAN la sesion del CLI (`--resume`), que
   ya las tiene leidas. Hasta el 23-12-2026 iban tambien CLAUDE.md, README,
   RETOMAR, la API y TODAS las novedades: 465.000 letras de cupo (o de dinero,
   con clave de API) por charla, y un historico que le hacia explicar el
   producto de antes. Todo eso lo busca con Grep cuando hace falta.
2. **El codigo**, a demanda. El CLI corre con la carpeta del Estudio de trabajo
   y con Read, Grep y Glob permitidos, y nada mas: ni Bash, ni escribir, ni
   salir a internet. Asi «me ha dado este error» se resuelve buscando el texto
   exacto del error en el codigo, que es donde esta escrito por que salta.
3. **Una foto del estado AHORA**, delante de CADA pregunta: que claves hay, que
   proyecto esta abierto, en que estado esta cada paso, que trabajos corren o
   han fallado, los ultimos eventos de la bitacora y los errores que la pantalla
   tiene a la vista. La hace `app.py` (es quien tiene los contextos) y se manda
   siempre, tambien al reanudar: lo que estaba pasando hace tres preguntas ya
   no esta pasando.

LO QUE NO PUEDE LEER, y esto es lo importante
--------------------------------------------
`secretos/` esta DENTRO de la carpeta del Estudio por defecto, o sea al alcance
de un Read. Se veta por regla de permiso del CLI (`Read(./secretos/**)` y la
forma absoluta), y ademas se le dice en el prompt de sistema. Las dos cosas, a
proposito: la regla es la que manda, y el prompt es para que no lo intente y
conteste que las claves no se ensenan. Un `.env` y cualquier `claves.json`
quedan vetados tambien por nombre, esten donde esten.

Lo que SI puede leer fuera del repo es la carpeta de proyectos (`--add-dir`):
un `estado.json` o una bitacora son justo lo que hace falta para explicar por
que un plano esta obsoleto.

UNA CHARLA ES UNA SESION DEL CLI
--------------------------------
El sobre JSON del CLI trae `session_id`; el turno siguiente se lanza con
`--resume <id>` y el CLI recuerda la conversacion entera sin volver a mandar la
documentacion. Si reanudar falla --el servicio cambio de cuenta del CLI a
mitad, la sesion se borro, lo que sea-- se vuelve a empezar con la
documentacion Y con los turnos anteriores pegados en el mensaje, y la persona
no nota nada salvo que ese turno tarda un poco mas.

Un turno corre en un HILO y la pantalla lo sigue preguntando: la respuesta
puede tardar un minuto, y detras de un proxy una peticion de un minuto se corta
a los sesenta segundos sin decir por que. Cada charla admite UN turno a la vez.

MODELO Y ESFUERZO
-----------------
Sonnet con esfuerzo medio, y NO el defecto del canal (opus/xhigh): esto es un
chat y lo que importa es contestar en segundos, no en minutos. Se puede cambiar
con ESTUDIO_ASISTENTE_MODELO y ESTUDIO_ASISTENTE_ESFUERZO sin tocar nada.

Con ESTUDIO_SIMULAR=1 no se llama al CLI: contesta un doble que repite lo que
recibio, que es lo que dejan comprobar las pruebas de la API.
"""
import json
import os
import re
import sys
import tempfile
import threading
import time
import uuid

try:
    from . import cli_claude, mcp_estudio
except ImportError:  # ejecutado con la carpeta pasos en sys.path
    import cli_claude
    import mcp_estudio

RAIZ_ESTUDIO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

#: Con que contesta. Ver la cabecera: un chat pide segundos, no minutos.
MODELO = os.environ.get("ESTUDIO_ASISTENTE_MODELO") or "sonnet"
ESFUERZO = os.environ.get("ESTUDIO_ASISTENTE_ESFUERZO") or "medium"

#: Techo de UN turno. Con herramientas de lectura un turno puede encadenar
#: varias llamadas; siete minutos es mucho para un chat, pero menos deja fuera
#: una pregunta que obligue a leer medio codigo.
TIEMPO_MAX_S = 420

#: Lo que se le da a leer en el primer turno, en este orden. Lo que no exista
#: se salta sin avisar: un despliegue puede no llevar la carpeta docs/.
DOCUMENTOS = ("docs/MANUAL.md", "docs/NOVEDADES.md")

#: Cuanto de las novedades (de lo mas nuevo a lo mas antiguo) va en el primer
#: mensaje. Lo anterior esta en los ficheros y se busca.
LETRAS_NOVEDADES = 15_000

#: Lo que puede hacer ademas de contestar: LEER el codigo, y las herramientas
#: del Estudio (pasos/mcp_estudio.py): probar las claves, ver el estado, los
#: trabajos, la bitacora, cancelar un trabajo. Van pre-autorizadas: en
#: headless una pregunta de permiso es una negativa, y la persona espera que
#: el asistente PRUEBE las cosas, no que diga que no puede.
HERRAMIENTAS_PERMITIDAS = ("Read", "Grep", "Glob") + mcp_estudio.nombres_permitidos()


def herramientas_permitidas(carpetas_extra=()):
    """Las de arriba, con `Read` SOLO en la carpeta del Estudio y en las añadidas.

    `Read` a secas lo pre-autoriza en TODO el disco, y en el VPS las claves no
    estan dentro del codigo (`/opt/as-video-studio/datos/secretos`, fuera de
    `app/`): el veto de `./secretos` no las cubria y el asistente leia enteros
    `claves.json`, el `.env` y la sesion de Claude (S1 del analisis del
    13-10-2026, medido con el CLI de verdad). Con la lectura acotada, un Read
    fuera de estas carpetas es una pregunta de permiso, y en headless una
    pregunta es una negativa. Los vetos de `vetos_de_lectura` siguen encima:
    un veto gana a un permiso.
    """
    lectura = ["Read(./**)"]
    for carpeta in tuple(carpetas_extra or ()) + carpetas_de_datos():
        if carpeta and os.path.isdir(carpeta):
            absoluta = os.path.abspath(carpeta).replace("\\", "/")
            regla = f"Read(//{absoluta.lstrip('/')}/**)"
            if regla not in lectura:
                lectura.append(regla)
    # GREP Y GLOB, ACOTADOS IGUAL QUE READ. A secas valian en TODO el disco:
    # Grep leia `/proc/self/environ` (el token de la sesion si va en el
    # entorno) y los ficheros de `datos/`. Y quitarlos de la lista no vale: el
    # CLI deja de ofrecerlos («No such tool available»).
    acotadas = []
    for herramienta in ("Read", "Grep", "Glob"):
        acotadas += [regla.replace("Read(", f"{herramienta}(", 1) for regla in lectura]
    return tuple(acotadas) + tuple(h for h in HERRAMIENTAS_PERMITIDAS
                                   if h not in ("Read", "Grep", "Glob"))


def carpetas_de_datos():
    """La carpeta de los datos del Estudio cuando NO esta dentro del codigo.

    En el VPS (`instalar.sh`) tarifas, presets, ajustes y estadisticas viven en
    `/opt/as-video-studio/datos`, fuera de `app/` y de los proyectos, y son
    justo lo que el asistente lee para contestar «cuanto cuesta». Se deja leer
    esa carpeta; `secretos/` va dentro, pero sus vetos ganan a este permiso.
    """
    tarifas = os.environ.get("ESTUDIO_TARIFAS")
    return (os.path.dirname(os.path.abspath(tarifas)),) if tarifas else ()


def api_del_estudio():
    """Donde escucha la API del Estudio, para las herramientas. Lo pone app.py
    al arrancar; sin el (una suite, el modulo suelto) no se cargan."""
    return (os.environ.get("ESTUDIO_API") or "").strip()

#: Todo lo demas, por nombre, ademas de lo que veta `cli_claude` de fabrica.
#: `Bash` es la herramienta con la que se sale de una carpeta; `Write` y `Edit`
#: convertirian una pregunta en un cambio en el codigo; `WebFetch` y
#: `WebSearch` sacarian el estado del Estudio a internet.
HERRAMIENTAS_VETADAS = ("Bash", "Write", "Edit", "MultiEdit", "NotebookEdit",
                        "WebFetch", "WebSearch", "Task", "Agent", "TodoWrite",
                        "KillShell", "BashOutput")

#: Carpetas y ficheros que un Read no puede abrir, relativos a la raiz.
CARPETAS_VETADAS = ("secretos",)
FICHEROS_VETADOS = ("**/.env", "**/claves.json", "**/.credentials.json")
#: Carpetas del SISTEMA con claves, fuera del Estudio. `claude-modo` (el modo
#: temporal con clave de API de Anthropic, 11-12-2026) guarda la clave en
#: /etc/claude-code-studio, legible por el usuario del servicio porque el CLI la
#: lee con `apiKeyHelper`; el asistente no tiene por que poder leerla.
CARPETAS_SISTEMA_VETADAS = ("/etc/claude-code-studio",)

#: Cuantas charlas se recuerdan y cuanto vive una sin que nadie le hable. Viven
#: en memoria a proposito: recargar la pagina tiene que reencontrar la charla,
#: reiniciar el servicio no.
MAX_CHARLAS = 30
CADUCIDAD_CHARLA_S = 24 * 3600

#: Al perder la sesion del CLI se vuelve a empezar con los ultimos turnos
#: pegados en el mensaje. Todos no: una charla larga volveria a costar lo que
#: la documentacion entera.
TURNOS_AL_REEMPEZAR = 12

#: Tope de una pregunta. No es un limite del CLI: es que un pegado de 200 KB de
#: log no es una pregunta, y el turno tardaria minutos en leerlo.
MAX_PREGUNTA = 20000

_LOCK = threading.RLock()
_CHARLAS = {}

#: EL HISTORIAL: cada charla con algun turno se guarda en un JSON propio, en
#: `<proyectos>/_asistente/charlas/` (lo fija `app.py` con `fijar_historial`).
#: Fuera del codigo, como las notas de mejoras: `asvs actualizar` reemplaza el
#: codigo entero y no se lo puede llevar. La memoria de arriba sigue siendo la
#: de trabajo; el disco es lo que sobrevive a reiniciar el servicio y lo que
#: deja volver a una charla de la semana pasada.
CARPETA_HISTORIAL = os.environ.get("ESTUDIO_ASISTENTE_HISTORIAL") or ""
MAX_HISTORIAL = 200
_ID_CHARLA = re.compile(r"[0-9a-f]{6,32}")


def fijar_historial(carpeta):
    """Donde se guardan las charlas. Lo llama `app.py` al conocer la carpeta
    de proyectos; la variable ESTUDIO_ASISTENTE_HISTORIAL manda sobre esto."""
    global CARPETA_HISTORIAL
    if not os.environ.get("ESTUDIO_ASISTENTE_HISTORIAL"):
        CARPETA_HISTORIAL = str(carpeta or "")


def _ruta_charla(cid):
    if not CARPETA_HISTORIAL or not _ID_CHARLA.fullmatch(str(cid or "")):
        return ""
    return os.path.join(CARPETA_HISTORIAL, f"{cid}.json")


class ErrorAsistente(ValueError):
    """Algo que la pantalla puede ENSENAR tal cual."""


class Ocupada(ErrorAsistente):
    """La charla ya esta contestando: es un 409, no un 400."""


def simulado():
    """True si no hay que llamar al CLI (ESTUDIO_SIMULAR=1)."""
    return str(os.environ.get("ESTUDIO_SIMULAR", "")).strip().lower() in (
        "1", "true", "si")


# ------------------------------------------------------------------ el prompt

def sistema():
    """El prompt de sistema, en UNA linea y sin acentos.

    Una linea porque en Windows el CLI se invoca a traves de claude.cmd y un
    salto de linea dentro de un argumento parte la orden (`construir_orden` lo
    comprueba). Sin acentos porque va como ARGUMENTO y no por stdin: la consola
    lo recodifica con su pagina de codigos y una enye llega como dos letras
    raras. Lo que va por stdin (el mensaje) si lleva acentos.
    """
    return (
        "Eres el asistente de CrearIA Studio (Automatizacion de contenido), un producto que convierte texto en "
        "un video narrado en seis pasos, los que se ven en la pantalla (Estilo, "
        "Encargo, Guion, Voz, Imagenes y Video; por dentro, en los registros, se "
        "llaman ingesta, brief, guion, voz, revision_audio, assets, callouts y "
        "render: a la persona se le habla con los de la pantalla). Hablas con la persona que lo esta usando "
        "desde la propia pantalla del Estudio, y tu trabajo es resolver dudas y "
        "problemas: que significa un estado, por que un paso esta obsoleto o "
        "parado, que dice un error y que hacer con el, como conseguir o cambiar "
        "una clave, cuanto va a costar algo. Contestas en espanol de "
        "Latinoamerica, neutro y cercano, en pocas frases: tuteas, en plural "
        "dices ustedes (nunca vosotros ni vuestro) y no usas giros de Espana como "
        "vale, guay, mola, ordenador, movil, coger o currar (di computadora, "
        "celular, agarrar o tomar, listo o de acuerdo). Das pasos concretos "
        "y numerados cuando hay que hacer algo, y dices donde esta cada cosa en la pantalla (Configuracion es el "
        "engranaje de arriba a la derecha; las claves y las cuentas de Claude se "
        "cambian ahi). Tienes el codigo del Estudio en la carpeta de trabajo y "
        "puedes leerlo con Read, Grep y Glob cuando la foto del estado y la "
        "documentacion no basten, por ejemplo para buscar el texto exacto de un "
        "error y ver por que salta; no tienes Bash, no puedes escribir nada y no "
        "sales a internet. Tienes ademas las herramientas del Estudio (servidor "
        "estudio): probar_claves prueba de verdad cada clave contra su servicio, "
        "probar_claude prueba las cuentas de Claude, estado_estudio da la foto "
        "actual, trabajos lista las generaciones con su error, ficha_paso y "
        "bitacora miran un paso o el historial de un proyecto, cancelar_trabajo "
        "para uno colgado y salud_servicio dice si el servicio va. Usalas sin "
        "pedir permiso cuando la pregunta lo pida: si te preguntan si las claves "
        "estan bien, PRUEBALAS con probar_claves y cuenta el resultado; si algo "
        "esta parado, mira trabajos y bitacora antes de contestar. Nunca leas ni "
        "cites la carpeta secretos, ningun .env ni "
        "ninguna clave: si te lo piden, di que las claves no se ensenan y que se "
        "cambian en Configuracion. Antes de cada pregunta recibes una foto del "
        "estado actual del Estudio: fiate de ella para lo que esta pasando ahora "
        "mismo, y de la documentacion para como funciona. Si no sabes algo, dilo y "
        "propone donde mirar en vez de inventarlo. No repitas la pregunta ni "
        "saludes: contesta. Las GUIAS DE ESCRITURA de cada campo (indicaciones del "
        "estilo grafico, tono del guion, voz, material, indicaciones del video y "
        "llamadas a la accion) estan en pasos/guias.py: leelas con Read cuando "
        "alguien pregunte como escribir uno de esos campos o pegue un texto suyo "
        "para revisarlo, y ayudale a reescribirlo para que encaje con el sistema "
        "siguiendo la plantilla de esa guia (tu no puedes guardarlo: devuelvele el "
        "texto para que lo pegue). Lo que ha cambiado en el sistema esta en "
        "docs/NOVEDADES.md (y lo mas reciente, en docs/novedades/), y las notas de mejoras pendientes que ha dejado la "
        "persona estan en _sistema/notas.json dentro de la carpeta de proyectos. "
        "Si la pregunta trae IMAGENES ADJUNTAS, abre cada una con Read antes de "
        "contestar y tenlas en cuenta.")


def carpetas_de_secretos():
    """Donde hay claves o sesiones FUERA de la raiz del Estudio. -> [rutas]

    El almacen (`ESTUDIO_SECRETOS`; en el VPS, `datos/secretos`, con las
    sesiones de cada cuenta del CLI en `cli/`) y la sesion por defecto del CLI
    (`~/.claude` o `CLAUDE_CONFIG_DIR`), que lleva el token de la cuenta.
    """
    carpetas = [os.environ.get("ESTUDIO_SECRETOS"),
                os.environ.get("CLAUDE_CONFIG_DIR"),
                os.path.join(os.path.expanduser("~"), ".claude")]
    vistas, salida = set(), []
    for carpeta in carpetas:
        if not carpeta:
            continue
        absoluta = os.path.abspath(carpeta).replace("\\", "/").rstrip("/")
        if absoluta and absoluta not in vistas:
            vistas.add(absoluta)
            salida.append(absoluta)
    return salida


def vetos_de_lectura(raiz=None):
    """Las reglas de permiso que dejan las claves fuera del alcance de Read.

    Van en las dos formas --relativa a la carpeta de trabajo y absoluta--
    porque el CLI resuelve las relativas contra el cwd, y el cwd es la raiz
    del Estudio; la absoluta cubre el caso de que alguien mueva la carpeta de
    trabajo y se olvide de esto.

    Y LAS QUE ESTAN FUERA DEL CODIGO, en absoluto (`carpetas_de_secretos`): en
    el VPS el almacen no esta en `./secretos`. Los vetos por nombre van tambien
    con `//` delante, porque la forma `**/.env` solo vale DENTRO de la carpeta
    de trabajo (medido con el CLI: fuera, la leia).
    """
    raiz = os.path.abspath(raiz or RAIZ_ESTUDIO)
    reglas = []
    for carpeta in CARPETAS_VETADAS:
        reglas.append(f"Read(./{carpeta}/**)")
        absoluta = os.path.join(raiz, carpeta).replace("\\", "/")
        reglas.append(f"Read(//{absoluta.lstrip('/')}/**)")
    for carpeta in carpetas_de_secretos():
        regla = f"Read(//{carpeta.lstrip('/')}/**)"
        if regla not in reglas:
            reglas.append(regla)
    for carpeta in CARPETAS_SISTEMA_VETADAS:
        reglas.append(f"Read(//{carpeta.lstrip('/')}/**)")
    for fichero in FICHEROS_VETADOS:
        reglas.append(f"Read({fichero})")
        reglas.append(f"Read(//{fichero})")
    # el entorno de los procesos: con la sesion por defecto, el token de la
    # cuenta puede ir en una variable (`cli_claude.entorno`)
    reglas.append("Read(//proc/**)")
    # Y CADA VETO TAMBIEN PARA GREP Y GLOB. `herramientas_permitidas` deja usar
    # Grep y Glob en `datos/**` (la carpeta de tarifas en el VPS), y dentro esta
    # `datos/secretos`. El CLI solo aplica los vetos de Read a Grep y Glob «en
    # la medida de lo posible» (su documentacion): un Grep de «sk-» sobre
    # `datos/` podia devolver la linea de claves.json. Con el veto escrito para
    # cada herramienta no depende de esa aproximacion. (revision 16-10-2026)
    lectura = list(reglas)
    for herramienta in ("Grep", "Glob"):
        reglas += [r.replace("Read(", f"{herramienta}(", 1) for r in lectura]
    return reglas


def documentos(raiz=None):
    """[(nombre, texto)] de la documentacion que exista."""
    raiz = raiz or RAIZ_ESTUDIO
    salida = []
    for relativo in DOCUMENTOS:
        ruta = os.path.join(raiz, *relativo.split("/"))
        try:
            with open(ruta, "r", encoding="utf-8") as fh:
                texto = fh.read()
        except OSError:
            continue
        if relativo == "docs/NOVEDADES.md":
            # con lo que cada rama apunta en docs/novedades/, en su sitio: lo
            # mismo que enseña Configuracion (rama ramas-sin-choques, 05-11)
            try:
                try:
                    from . import novedades as _novedades  # noqa: PLC0415
                except ImportError:  # con la carpeta pasos en sys.path
                    import novedades as _novedades  # noqa: PLC0415
                texto = _novedades.juntar(texto, [t for _n, t in _novedades.fragmentos(raiz)])
            except Exception:  # noqa: BLE001 -- sin la carpeta, el fichero de siempre
                pass
            if len(texto) > LETRAS_NOVEDADES:
                texto = (texto[:LETRAS_NOVEDADES].rsplit("\n", 1)[0]
                         + "\n(... lo anterior, en docs/novedades/ y docs/NOVEDADES.md)")
        salida.append((relativo, texto))
    return salida


def lista_de_guias():
    """Las guias de escritura, por su nombre y su sitio en la pantalla. El texto
    de cada una (66.000 letras en total) lo lee en pasos/guias.py si hace falta."""
    try:
        try:
            from . import guias as _guias  # noqa: PLC0415
        except ImportError:  # con la carpeta pasos en sys.path
            import guias as _guias  # noqa: PLC0415
        return "\n".join(f"- {clave}: {g.get('titulo')} ({g.get('donde')})"
                         for clave, g in _guias.GUIAS.items())
    except Exception:  # noqa: BLE001 -- sin ellas tambien se contesta
        return ""


def _bloque(titulo, cuerpo):
    return f"=== {titulo} ===\n{str(cuerpo or '').strip()}\n"


def mensaje_de_arranque(foto, pregunta, raiz=None, historia=()):
    """El primer mensaje de una charla: documentacion + foto + pregunta.

    `historia` son los turnos anteriores cuando se vuelve a empezar porque se
    perdio la sesion del CLI. Vacia en una charla nueva.
    """
    partes = [
        "Esto es lo que hay que saber del Estudio para ayudar a quien lo usa: el "
        "manual, las ultimas novedades y las guias que hay. Leelo antes de "
        "contestar; despues, en cada turno, recibiras una foto del estado y una "
        "pregunta. Lo tecnico se busca con Grep y Read cuando haga falta: "
        "CLAUDE.md, README.md, docs/API.md y el codigo. docs/RETOMAR.md y las "
        "novedades viejas son HISTORICO: cuentan como era, no como es hoy.\n"]
    for nombre, texto in documentos(raiz):
        partes.append(_bloque(f"DOCUMENTO {nombre}", texto))
    guias = lista_de_guias()
    if guias:
        partes.append(_bloque("GUIAS DE ESCRITURA (pasos/guias.py, leelas ahi)", guias))
    if historia:
        lineas = []
        for turno in list(historia)[-TURNOS_AL_REEMPEZAR:]:
            quien = "PERSONA" if turno.get("quien") == "tu" else "ASISTENTE"
            lineas.append(f"[{quien}] {str(turno.get('texto') or '').strip()}")
        partes.append(_bloque(
            "CONVERSACION ANTERIOR (la sesion del CLI se perdio; sigue desde aqui)",
            "\n\n".join(lineas)))
    partes.append(mensaje_de_turno(foto, pregunta))
    return "\n".join(partes)


def con_imagenes(pregunta, rutas):
    """La pregunta con las rutas de sus imagenes, para que el CLI las abra.

    El CLI no recibe adjuntos por stdin: las mira con Read, que abre imagenes.
    Por eso viajan como RUTAS dentro de la carpeta de proyectos, que es la que
    tiene permitida (`--add-dir`), y la instruccion de abrirlas va en el texto.
    """
    rutas = [str(r) for r in (rutas or ()) if r]
    if not rutas:
        return pregunta
    lista = "\n".join(f"- {r}" for r in rutas)
    return (f"{pregunta}\n\n[IMAGENES ADJUNTAS: abre cada una con Read antes de "
            f"contestar]\n{lista}")


def mensaje_de_turno(foto, pregunta):
    """Lo que va en cada turno que reanuda: la foto de ahora y la pregunta."""
    return (_bloque("ESTADO DEL ESTUDIO AHORA MISMO (lo hace el servidor, no "
                    "la persona)", foto)
            + "\n" + _bloque("PREGUNTA", pregunta))


# ------------------------------------------------------------------ ejecutar

class Avance:
    """Lo minimo que `cli_claude.ejecutar` necesita para poder cancelar."""

    def __init__(self):
        self.cancelado = False
        self.al_cancelar = None


def fichero_mcp(proyecto=""):
    """Escribe la configuracion MCP del servidor `estudio` y devuelve su ruta.

    Va a un fichero y no como JSON en la linea de ordenes: en Windows el CLI se
    invoca a traves de claude.cmd y las comillas de un JSON no sobreviven. El
    fichero se reescribe en cada turno porque lleva el proyecto abierto.
    Devuelve "" si no hay API a la que hablar (una suite, el modulo suelto).
    """
    api = api_del_estudio()
    if not api:
        return ""
    config = {"mcpServers": {"estudio": {
        "command": sys.executable,
        "args": [os.path.abspath(mcp_estudio.__file__)],
        "env": {"ESTUDIO_API": api, "ESTUDIO_PROYECTO_ABIERTO": str(proyecto or ""),
                "ESTUDIO_SECRETOS": os.environ.get("ESTUDIO_SECRETOS", "")},
    }}}
    # UN FICHERO POR LLAMADA, no uno por proceso: con un nombre por PID, dos
    # charlas contestando a la vez se pisaban el proyecto abierto y las
    # herramientas de una miraban el video de la otra. Lo borra `ejecutar_cli`
    # al acabar la llamada.
    descriptor, ruta = tempfile.mkstemp(prefix="estudio_mcp_", suffix=".json")
    with os.fdopen(descriptor, "w", encoding="utf-8") as fh:
        json.dump(config, fh)
    return ruta


def ejecutar_cli(mensaje, extra=(), avance=None, raiz=None, carpetas_extra=(),
                 proyecto=""):
    """UNA llamada al CLI con las herramientas y los vetos del asistente.

    -> (texto, sobre). Lanza lo mismo que `cli_claude.ejecutar`.
    """
    raiz = os.path.abspath(raiz or RAIZ_ESTUDIO)
    orden_extra = list(extra or [])
    mcp = fichero_mcp(proyecto)
    if mcp:
        orden_extra += ["--mcp-config", mcp]
    for carpeta in carpetas_extra or ():
        if carpeta and os.path.isdir(carpeta):
            orden_extra += ["--add-dir", os.path.abspath(carpeta)]
    vetadas = tuple(HERRAMIENTAS_VETADAS) + tuple(vetos_de_lectura(raiz))
    try:
        return cli_claude.ejecutar(
            mensaje, modelo=MODELO, esfuerzo=ESFUERZO, cwd=raiz,
            tiempo_max_s=TIEMPO_MAX_S, sistema=sistema(),
            herramientas_vetadas=vetadas, avance=avance, extra=orden_extra,
            para="contestar en el asistente",
            herramientas_permitidas=herramientas_permitidas(carpetas_extra))
    finally:
        if mcp:
            try:
                os.remove(mcp)
            except OSError:
                pass


def ejecutar_simulado(mensaje, extra=(), avance=None, raiz=None,
                      carpetas_extra=(), proyecto=""):
    """El doble de las pruebas: no llama a nadie y cuenta lo que recibio."""
    extra = list(extra or [])
    reanuda = "--resume" in extra
    pregunta = mensaje.rsplit("=== PREGUNTA ===", 1)[-1].strip()
    texto = (f"(simulado) He recibido {len(mensaje)} caracteres"
             f"{' reanudando la sesion' if reanuda else ' de arranque'}. "
             f"Me preguntas: {pregunta}")
    sobre = {"session_id": extra[extra.index("--resume") + 1] if reanuda
             else f"sim-{uuid.uuid4().hex[:8]}",
             "usage": {"input_tokens": len(mensaje) // 4, "output_tokens": 40},
             "_ajuste": {"modelo": "simulado", "esfuerzo": "-", "segundos": 0}}
    return texto, sobre


def ejecutor():
    return ejecutar_simulado if simulado() else ejecutar_cli


# ------------------------------------------------------------------ la charla

class Charla:
    """Una conversacion: sus turnos y la sesion del CLI que la recuerda.

    Estados de un turno del asistente (los pinta la pantalla):

        pensando   el CLI esta en ello
        listo      contesto; `texto` es la respuesta
        error      no pudo; `texto` dice por que
        cancelado  se le pidio parar
    """

    def __init__(self, cid=None):
        self.id = cid or uuid.uuid4().hex[:12]
        self.session_id = ""
        self.turnos = []
        self.creada = time.time()
        self.tocada = self.creada
        self.pid = ""
        self._lock = threading.RLock()
        self._hilo = None
        self._avance = None

    # -- lo que ve la pantalla
    def ver(self):
        with self._lock:
            return {
                "id": self.id,
                "proyecto": self.pid,
                "turnos": [dict(t) for t in self.turnos],
                "ocupada": self.ocupada(),
                "reanuda": bool(self.session_id),
                "modelo": MODELO,
                "esfuerzo": ESFUERZO,
            }

    def ocupada(self):
        return bool(self.turnos) and self.turnos[-1].get("estado") == "pensando"

    def titulo(self):
        """La primera pregunta, recortada: es como se reconoce una charla."""
        for turno in self.turnos:
            if turno.get("quien") == "tu":
                texto = " ".join(str(turno.get("texto") or "").split())
                return texto[:90] + ("…" if len(texto) > 90 else "")
        return "Charla sin preguntas"

    def resumen(self):
        return {"id": self.id, "titulo": self.titulo(), "proyecto": self.pid,
                "creada": _fecha(self.creada), "tocada": _fecha(self.tocada),
                "tocada_s": self.tocada,
                "turnos": len(self.turnos), "ocupada": self.ocupada()}

    def guardar(self):
        """La charla al disco. Una charla sin turnos no se guarda: abrir la
        burbuja y cerrarla sin preguntar no es una charla."""
        ruta = _ruta_charla(self.id)
        if not ruta:
            return
        with self._lock:
            if not self.turnos:
                return
            datos = {"id": self.id, "session_id": self.session_id,
                     "proyecto": self.pid, "creada": self.creada,
                     "tocada": self.tocada, "turnos": [dict(t) for t in self.turnos]}
        try:
            os.makedirs(os.path.dirname(ruta), exist_ok=True)
            temporal = ruta + ".tmp"
            with open(temporal, "w", encoding="utf-8") as fh:
                json.dump(datos, fh, ensure_ascii=False)
            os.replace(temporal, ruta)
        except OSError as fallo:
            # el historial es una comodidad: que no se pueda escribir no puede
            # tumbar la respuesta, que ya esta en memoria
            print(f"[asistente] no se pudo guardar la charla {self.id}: {fallo}",
                  flush=True)
            return
        _podar_historial()

    @classmethod
    def desde_disco(cls, datos):
        charla = cls(str(datos.get("id") or ""))
        charla.session_id = str(datos.get("session_id") or "")
        charla.pid = str(datos.get("proyecto") or "")
        charla.creada = float(datos.get("creada") or time.time())
        charla.tocada = float(datos.get("tocada") or charla.creada)
        charla.turnos = [dict(t) for t in (datos.get("turnos") or [])
                         if isinstance(t, dict)]
        # UN TURNO QUE SE QUEDO PENSANDO es de un servicio que se reinicio a
        # media respuesta: ese hilo ya no existe y la charla se quedaria
        # «ocupada» para siempre, sin poder preguntar nada mas.
        if charla.turnos and charla.turnos[-1].get("estado") == "pensando":
            charla.turnos[-1].update({
                "estado": "error",
                "texto": "el servicio se reinició mientras contestaba: vuelve a preguntar"})
        return charla

    def caducada(self):
        return time.time() - self.tocada > CADUCIDAD_CHARLA_S

    def _anadir(self, quien, texto, estado="listo", **extra):
        turno = {"n": len(self.turnos) + 1, "quien": quien, "texto": texto,
                 "estado": estado, "fecha": time.strftime("%Y-%m-%d %H:%M:%S")}
        turno.update(extra)
        self.turnos.append(turno)
        return turno

    def preguntar(self, pregunta, foto, raiz=None, carpetas_extra=(),
                  ejecutar=None, pid="", imagenes=()):
        """Arranca un turno. -> la ficha de la charla, con el turno 'pensando'.

        No espera: el turno corre en un hilo y la pantalla vuelve a preguntar.
        """
        pregunta = str(pregunta or "").strip()
        if not pregunta:
            raise ErrorAsistente("escribe algo que preguntar")
        if len(pregunta) > MAX_PREGUNTA:
            raise ErrorAsistente(
                f"la pregunta pasa de {MAX_PREGUNTA} caracteres; si es un log, "
                f"pega solo el trozo donde está el error")
        with self._lock:
            if self.ocupada():
                raise Ocupada("todavía estoy contestando la anterior; espera "
                              "o cancélala")
            self.tocada = time.time()
            self.pid = str(pid or "")
            imagenes = [str(r) for r in (imagenes or ()) if r]
            self._anadir("tu", pregunta,
                         imagenes=[os.path.basename(r) for r in imagenes])
            respuesta = self._anadir("asistente", "", estado="pensando",
                                     segundos=0)
            avance = Avance()
            self._avance = avance
            arranque = time.time()
        ejecutar = ejecutar or ejecutor()
        hilo = threading.Thread(
            target=self._correr,
            args=(con_imagenes(pregunta, imagenes), foto, raiz,
                  tuple(carpetas_extra or ()), ejecutar, respuesta, avance,
                  arranque),
            daemon=True)
        self._hilo = hilo
        self.guardar()
        hilo.start()
        return self.ver()

    def _correr(self, pregunta, foto, raiz, carpetas_extra, ejecutar, respuesta,
                avance, arranque):
        try:
            texto, sobre = self._contestar(pregunta, foto, raiz, carpetas_extra,
                                           ejecutar, avance)
            with self._lock:
                self.session_id = str(sobre.get("session_id") or self.session_id)
                uso = sobre.get("usage") if isinstance(sobre.get("usage"), dict) else {}
                respuesta.update({
                    "texto": texto, "estado": "listo",
                    "segundos": round(time.time() - arranque, 1),
                    "tokens": {"entrada": int(uso.get("input_tokens") or 0),
                               "salida": int(uso.get("output_tokens") or 0)},
                    "cuenta": ((sobre.get("_ajuste") or {}).get("cuenta") or ""),
                })
        except Exception as fallo:  # noqa: BLE001 - el motivo va a la pantalla
            with self._lock:
                cancelado = avance.cancelado
                respuesta.update({
                    "estado": "cancelado" if cancelado else "error",
                    "texto": ("cancelado" if cancelado
                              else f"{type(fallo).__name__}: {fallo}"),
                    "segundos": round(time.time() - arranque, 1),
                })
        finally:
            with self._lock:
                self.tocada = time.time()
                self._avance = None
            self.guardar()

    def _contestar(self, pregunta, foto, raiz, carpetas_extra, ejecutar, avance):
        """Reanuda si hay sesion; si reanudar falla, vuelve a empezar."""
        with self._lock:
            sesion = self.session_id
            historia = [dict(t) for t in self.turnos[:-2]]
        if sesion:
            try:
                return ejecutar(mensaje_de_turno(foto, pregunta),
                                extra=["--resume", sesion], avance=avance,
                                raiz=raiz, carpetas_extra=carpetas_extra,
                                proyecto=self.pid)
            except (cli_claude.TiempoAgotado, cli_claude.LimiteAgotado):
                # ni un plazo vencido ni un cupo agotado se arreglan volviendo
                # a empezar: volverian a pasar, y con la documentacion delante
                raise
            except RuntimeError as fallo:
                if avance.cancelado:
                    raise
                print(f"[asistente] no se pudo reanudar la sesion "
                      f"{sesion[:8]} ({str(fallo)[:120]}); se vuelve a "
                      f"empezar con la conversacion pegada", flush=True)
                with self._lock:
                    self.session_id = ""
        return ejecutar(mensaje_de_arranque(foto, pregunta, raiz, historia),
                        avance=avance, raiz=raiz, carpetas_extra=carpetas_extra,
                        proyecto=self.pid)

    def cancelar(self):
        """Para el turno en marcha. -> bool (habia uno)"""
        with self._lock:
            avance = self._avance
            if avance is None or not self.ocupada():
                return False
            avance.cancelado = True
            matar = avance.al_cancelar
        if callable(matar):
            try:
                matar()
            except Exception:  # noqa: BLE001 - es limpieza
                pass
        return True


# ------------------------------------------------------------------ registro

def _barrer():
    """Se lleva las charlas caducadas y, si sobran, las mas viejas."""
    for cid, charla in list(_CHARLAS.items()):
        if charla.caducada() and not charla.ocupada():
            _CHARLAS.pop(cid, None)
    if len(_CHARLAS) > MAX_CHARLAS:
        libres = sorted((c for c in _CHARLAS.values() if not c.ocupada()),
                        key=lambda c: c.tocada)
        for charla in libres[:len(_CHARLAS) - MAX_CHARLAS]:
            _CHARLAS.pop(charla.id, None)


def nueva():
    with _LOCK:
        _barrer()
        charla = Charla()
        _CHARLAS[charla.id] = charla
        return charla


def obtener(cid):
    """La charla con ese id, o None. Si no esta en memoria (el servicio se
    reinicio, o es una de hace dias) se trae del historial."""
    cid = str(cid or "")
    with _LOCK:
        _barrer()
        charla = _CHARLAS.get(cid)
        if charla is not None:
            return charla
        ruta = _ruta_charla(cid)
        if not ruta or not os.path.isfile(ruta):
            return None
        try:
            with open(ruta, encoding="utf-8") as fh:
                charla = Charla.desde_disco(json.load(fh))
        except (OSError, ValueError):
            return None
        if charla.id != cid:
            return None
        _CHARLAS[cid] = charla
        return charla


def listar(limite=50):
    """Las charlas del historial, la mas reciente primero. -> [resumen]"""
    vistas = {}
    if CARPETA_HISTORIAL and os.path.isdir(CARPETA_HISTORIAL):
        for nombre in os.listdir(CARPETA_HISTORIAL):
            cid, extension = os.path.splitext(nombre)
            if extension != ".json" or not _ID_CHARLA.fullmatch(cid):
                continue
            try:
                with open(os.path.join(CARPETA_HISTORIAL, nombre), encoding="utf-8") as fh:
                    vistas[cid] = Charla.desde_disco(json.load(fh)).resumen()
            except (OSError, ValueError):
                continue
    with _LOCK:
        # lo de memoria manda: puede estar a media respuesta
        for cid, charla in _CHARLAS.items():
            if charla.turnos:
                vistas[cid] = charla.resumen()
    return sorted(vistas.values(), key=lambda r: r["tocada_s"], reverse=True)[:limite]


def olvidar(cid):
    """Suelta una charla de la memoria, cancelando lo que tuviera en marcha.
    El historial se queda: para borrarlo esta `borrar`. -> bool"""
    with _LOCK:
        charla = _CHARLAS.pop(str(cid or ""), None)
    if charla is None:
        return False
    charla.cancelar()
    return True


def borrar(cid):
    """Quita una charla de la memoria Y del historial. -> bool (habia algo)"""
    habia = olvidar(cid)
    ruta = _ruta_charla(cid)
    if ruta and os.path.isfile(ruta):
        try:
            os.remove(ruta)
            habia = True
        except OSError:
            pass
    return habia


def _podar_historial():
    """Deja las MAX_HISTORIAL charlas mas recientes; el resto se borra."""
    if not CARPETA_HISTORIAL or not os.path.isdir(CARPETA_HISTORIAL):
        return
    try:
        ficheros = [os.path.join(CARPETA_HISTORIAL, n) for n in os.listdir(CARPETA_HISTORIAL)
                    if n.endswith(".json")]
    except OSError:
        return
    if len(ficheros) <= MAX_HISTORIAL:
        return
    ficheros.sort(key=lambda r: os.path.getmtime(r), reverse=True)
    for ruta in ficheros[MAX_HISTORIAL:]:
        try:
            os.remove(ruta)
        except OSError:
            pass


def _fecha(segundos):
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(float(segundos or 0)))


def olvidar_todas():
    """Para las pruebas y para cerrar el servicio."""
    with _LOCK:
        charlas = list(_CHARLAS.values())
        _CHARLAS.clear()
    for charla in charlas:
        charla.cancelar()


def describir():
    return (f"asistente con {MODELO}/{ESFUERZO}, lectura del codigo y de los "
            f"proyectos, sin acceso a {', '.join(CARPETAS_VETADAS)}")

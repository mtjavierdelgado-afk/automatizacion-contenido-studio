"""
Prueba del «Formato clase» (rama formato-clase, 17-12-2026).

    python pasos/prueba_formato_clase.py
    python pasos/prueba_formato_clase.py --huellas   # imprime las huellas de hoy

Lo que se comprueba, y por que importa cada cosa:

  1. SIN la estructura «clase», el prompt del guion sale BYTE A BYTE como en
     main antes de esta rama. No basta con mirar que «no aparece la palabra
     clase»: un espacio de mas en el prompt es otro prompt, y otro guion. Por
     eso se comparan HUELLAS (sha256) de varios prompts representativos
     calculadas con el codigo de main (01787f7) contra las de ahora.
     Si un dia alguien cambia el prompt A PROPOSITO, esta prueba falla y hay
     que regenerar las huellas con `--huellas` (y decirlo en su rama): es lo
     que tiene que pasar, porque cambiar el prompt cambia los guiones.
  2. Con «clase», el prompt lleva la estructura de una clase (objetivo, mapa,
     secciones idea -> ejemplo -> error, comprobacion, resumen y CTA), cuantas
     secciones segun la duracion, y sigue respetando las etiquetas y las reglas.
  3. Los PARAMS que escribe crear un video sin estructura son los de siempre,
     y el montaje de un video nuevo de clase es el vivo con cifras y barra,
     respetando lo que traiga el estilo y lo que pida el encargo.
  4. Los capitulos de YouTube salen por secciones cuando el guion es de clase,
     y exactamente como antes cuando no.

NINGUNA llamada de pago: todo con dobles, sin Claude, sin OpenAI, sin Cartesia.
"""
import hashlib
import json
import os
import sys
import tempfile

# Como en prueba_p3: la salud del CLI y los ajustes, fuera del almacen de verdad.
os.environ["ESTUDIO_SECRETOS"] = tempfile.mkdtemp(prefix="secretos_prueba_")
os.environ.setdefault("ESTUDIO_AJUSTES", os.path.join(tempfile.mkdtemp(prefix="ajustes_"), "ajustes.json"))

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import camara  # noqa: E402
import p3_guion  # noqa: E402
import publicar  # noqa: E402

FALLOS = []
CUENTA = [0]


def comprobar(condicion, texto):
    CUENTA[0] += 1
    if condicion:
        print(f"  ok   {texto}")
    else:
        print(f"  FALLO {texto}")
        FALLOS.append(texto)


def igual(obtenido, esperado, texto):
    comprobar(obtenido == esperado, texto if obtenido == esperado
              else f"{texto}: salio {obtenido!r}, se esperaba {esperado!r}")


# ------------------------------------------------------------ los prompts

TRANSCRIPT = [{"t_in": i * 4, "t_out": i * 4 + 4, "texto": t} for i, t in enumerate((
    "Una hoja de calculo guarda datos en celdas ordenadas por filas y columnas.",
    "Una formula empieza siempre por el signo igual y puede sumar un rango.",
    "La funcion BUSCARV busca un valor en la primera columna de una tabla.",
    "Si el rango no esta fijado con el simbolo de dolar, al copiar la formula se mueve.",
    "Una tabla dinamica resume miles de filas en segundos sin escribir formulas.",
))]

ETIQUETAS = ("ENSEÑA: a usar BUSCARV sin errores.\n"
             "ÁNGULO: arreglar en directo una hoja de ventas rota.\n"
             "EMPIEZA POR: «Tu hoja de ventas tiene un error que no ves.»\n"
             "DEJA FUERA: macros y Power Query.")


def _brief(segundos, presupuesto=1400):
    brief = {"instrucciones": "Tono cercano, de profesor paciente.",
             "presupuesto_palabras": presupuesto,
             "margen": {"minimo": int(presupuesto * 0.9), "maximo": int(presupuesto * 1.1)},
             "palabras_por_bloque": 30, "idioma_salida_nombre": "español"}
    if segundos is not None:
        brief["duracion_objetivo_s"] = segundos
    return brief


ANTERIOR = {"titulo": "Guion viejo", "guion": [
    {"id": "B001", "texto": "Primer bloque viejo."},
    {"id": "B002", "texto": "Segundo bloque viejo.", "abre_seccion": True}]}


def casos(extra=None):
    """Los prompts representativos. `extra` se mezcla en los params del guion:
    con None son los params de siempre (y sus huellas, las de main)."""
    extra = dict(extra or {})

    def pr(segundos, params=None, anterior=None, correcciones=(), previo=None,
           presupuesto=1400):
        opciones = p3_guion._normalizar({**(params or {}), **extra})
        return p3_guion._instruccion(TRANSCRIPT, {"titulo": "Material", "duracion_s": 20,
                                                  "palabras_transcript": 70},
                                     _brief(segundos, presupuesto), anterior, opciones,
                                     list(correcciones), "es", previo)
    previo = {"_bloques": [{"id": "B001", "texto": "Uno dos tres."}]}
    return {
        "largo_600": pr(600),
        "largo_600_etiquetas": pr(600, {"prompt_general": ETIQUETAS}),
        "largo_240_sin_anotaciones": pr(240, {"anotaciones_voz": False}),
        "largo_900_anterior_vuelta": pr(900, {"instruccion_vuelta": "mas directo"},
                                        anterior=ANTERIOR),
        "largo_600_correcciones": pr(600, correcciones=["recorta a 1500"], previo=previo),
        "largo_personaje": pr(600, {"cta": {"presentacion": {"puesto": True,
                                                              "texto": "Soy Ana"}}}),
        "corto_60": pr(60, {"prompt_general": ETIQUETAS}, presupuesto=130),
        "corto_120": pr(120, presupuesto=260),
        "propio_600": pr(600, {"guion_propio": True, "prompt_general": ETIQUETAS}),
        "sin_duracion": pr(None),
        "latam": pr(600, {"variante_idioma": "latam"}),
    }


def huellas(extra=None):
    return {k: hashlib.sha256(v.encode("utf-8")).hexdigest()[:16]
            for k, v in casos(extra).items()}


#: Las huellas de los prompts de arriba con el codigo de MAIN (01787f7), antes
#: de esta rama. Ver el punto 1 de la cabecera.
HUELLAS_MAIN = {
    "corto_120": "6484e210343a202c",
    "corto_60": "3cd9dcdd81830ebc",
    "largo_240_sin_anotaciones": "fd78f95f1931bd09",
    "largo_600": "a05d2195a154ac48",
    "largo_600_correcciones": "2d5889d83e948342",
    "largo_600_etiquetas": "5f58cb7f63da2edd",
    "largo_900_anterior_vuelta": "42fee9a83e0eb129",
    "largo_personaje": "4a0c9e80cb444294",
    "latam": "d500d50929df0e93",
    "propio_600": "e8a7d4f1f3413355",
    "sin_duracion": "a05d2195a154ac48",
}


def prueba_sin_clase_byte_a_byte():
    print("\n[1] sin la estructura «clase», el prompt es el de main, byte a byte")
    ahora = huellas()
    for nombre, huella in HUELLAS_MAIN.items():
        igual(ahora.get(nombre), huella, f"el prompt «{nombre}» sale igual que en main")
    igual(sorted(ahora), sorted(HUELLAS_MAIN), "y son los mismos casos")


def prueba_sin_clase_vacia_y_rara():
    print("\n[1b] «estructura» vacia, o en un corto o un guion propio, no cambia nada")
    sin = casos()
    igual(casos({"estructura": ""}), sin, "con «estructura» vacia, los once prompts son los de siempre")
    con = casos({"estructura": "clase"})
    for nombre in ("corto_60", "corto_120", "propio_600"):
        igual(con[nombre], sin[nombre],
              f"«{nombre}» con «clase» sale igual: en un corto o un guion de la casa no se aplica")
    for nombre in ("largo_600", "largo_600_etiquetas", "largo_900_anterior_vuelta",
                   "sin_duracion", "latam"):
        comprobar(con[nombre] != sin[nombre], f"«{nombre}» con «clase» si cambia")
    igual(p3_guion._normalizar({"estructura": "rara"}, estricto=False)["estructura"], "",
          "un valor raro guardado se lee como la de siempre (sin romper el paso)")
    try:
        p3_guion._normalizar({"estructura": "rara"})
        comprobar(False, "un valor raro, al ejecutar, se dice")
    except ValueError as fallo:
        comprobar("estructura" in str(fallo), "un valor raro, al ejecutar, se dice")
    igual(p3_guion._normalizar({"estructura": " Clase "})["estructura"], "clase",
          "«Clase» con mayusculas y espacios vale")
    igual(p3_guion.PARAMS_POR_DEFECTO["estructura"], "", "por defecto, la de siempre")


def prueba_prompt_de_clase():
    print("\n[2] el prompt de una clase")
    con = casos({"estructura": "clase"})
    clase = con["largo_600"]
    for trozo, que in (
            ("canal de clases en video", "se presenta como guionista de clases"),
            ("UNA CLASE: unos 10 min", "dice que es una clase y cuanto dura"),
            ("al terminar sabras", "pide el objetivo como algo que se podra hacer"),
            ("nunca «conoceras» ni «entenderas»", "con un verbo que se pueda comprobar"),
            ("EL MAPA", "pide el mapa de la clase"),
            ("LAS 4 SECCIONES DE CONTENIDO", "diez minutos son cuatro partes de contenido"),
            ("LA IDEA:", "cada seccion con su idea"),
            ("EL EJEMPLO:", "con su ejemplo"),
            ("EL ERROR COMUN O EL MATIZ", "con su error comun"),
            ("SIN inventar ninguna cifra", "sin inventar datos"),
            ("nunca uno inventado", "ni errores inventados"),
            ("LA PAUSA DE COMPROBACION", "con su pausa de comprobacion"),
            ("detras de la seccion 3 de 4", "colocada hacia los dos tercios"),
            ('<break time=\\"2000ms\\"/>'.replace("\\", ""), "con un silencio tras la pregunta"),
            ("EL RESUMEN", "con el resumen"),
            ("vuelta al objetivo", "que vuelve al objetivo"),
            ("la llamada a la accion", "y la llamada a la accion al final"),
            ("En total son 7 secciones", "4 + 3 secciones en total"),
            ('"titulo_seccion"', "cada seccion con su titulo para los capitulos"),
            ("no se locuta", "el titulo no se locuta"),
            ("Puede coincidir con las palabras del mapa", "puede coincidir con el mapa (sin contradecirse)"),
            ("leerlo como un rotulo («Parte dos: ...»)", "pero no se lee como rotulo"),
            ("REDACTA DE NUEVO, Y EL ORDEN LO PONE LA CLASE", "la regla 1 de una clase"),
            ("En esta clase son 7, NI UNA MAS", "la regla 11 con la cuenta"),
            ("La UNICA excepcion es el resumen final", "la regla 12 deja repasar en el resumen"),
            ("se usa en la apertura, con el objetivo", "la regla 13 de una clase"),
            ("nunca quites los ejemplos ni la comprobacion", "recortar no quita los ejemplos"),
            ("¿el objetivo dice algo que quien mira podra HACER?", "y se relee al final"),
            ('"titulo_seccion": "Lo que vas a aprender"', "el ejemplo de salida lleva titulos"),
            ("7. Respeta cifras, fechas y nombres propios del material. No inventes",
             "y siguen las reglas de siempre (no inventar)"),
            ("8. TODO CON LETRAS", "todo con letras"),
    ):
        comprobar(trozo in clase, que)
    for trozo, que in (("POCOS TEMAS", "sin la estructura de documental"),
                       ("canal de video documental", "ni la presentacion de documental"),
                       ("cuatro o seis", "ni sus cuatro a seis paradas"),
                       ("CORTO:", "ni la de los cortos")):
        comprobar(trozo not in clase, que)
    comprobar('<break time=' not in con["largo_240_sin_anotaciones"].split("== FORMATO DE SALIDA ==")[1]
              and "2000ms" not in con["largo_240_sin_anotaciones"],
              "sin anotaciones de voz, ni el ejemplo ni la pausa piden etiquetas")
    etiq = con["largo_600_etiquetas"]
    comprobar("Es el OBJETIVO de la clase" in etiq and "Es la UNICA idea del video" not in etiq,
              "ENSEÑA pasa a ser el objetivo de la clase")
    comprobar("Es el HILO de la clase" in etiq and "en el centro del video" not in etiq,
              "el ANGULO es el hilo de los ejemplos")
    comprobar("«Tu hoja de ventas tiene un error que no ves»" in etiq
              and "«macros y Power Query»" in etiq,
              "EMPIEZA POR y DEJA FUERA siguen mandando")
    comprobar(etiq.index("LO QUE PIDE ESTE VIDEO") > etiq.index("COMO SE ESTRUCTURA"),
              "las etiquetas van detras de la estructura y mandan sobre ella")
    # CAMBIAR DE ESTRUCTURA con un guion ya escrito: «toca solo lo que pide la
    # instruccion» no se puede cumplir, asi que se dice que se reescriba entero
    a_clase = con["largo_900_anterior_vuelta"]
    comprobar("== GUION ANTERIOR" in a_clase and "ESTA VEZ CAMBIA LA ESTRUCTURA" in a_clase
              and "se pide como una CLASE" in a_clase and "Toca SOLO" not in a_clase,
              "de relato a clase: el guion de antes es solo fuente, se reescribe entero")
    anterior_clase = dict(ANTERIOR, estructura="clase")

    def con_anterior(extra):
        opciones = p3_guion._normalizar({"instruccion_vuelta": "mas directo", **extra})
        return p3_guion._instruccion(TRANSCRIPT, {}, _brief(900), anterior_clase, opciones, [], "es")
    sigue = con_anterior({"estructura": "clase"})
    comprobar("LO QUE CUESTA CAMBIAR" in sigue and "ESTA VEZ CAMBIA" not in sigue,
              "de clase a clase: se cuida lo que cuesta cambiar, como siempre")
    propio = con_anterior({"guion_propio": True})
    comprobar("ESTA VEZ CAMBIA" not in propio,
              "con un guion de la casa no se pide reescribir: se respeta")
    vuelve = con_anterior({})
    comprobar("ESTA VEZ CAMBIA LA ESTRUCTURA" in vuelve and "estructura de siempre" in vuelve
              and "POCOS TEMAS" in vuelve,
              "de clase a relato: se reescribe con la estructura de siempre")

    # CUANTAS SECCIONES, SEGUN LA DURACION
    for segundos, esperado in ((121, 2), (300, 2), (450, 3), (600, 4), (900, 6),
                               (1200, 7), (1500, 7), (3600, 7), (None, 2), ("raro", 2)):
        igual(p3_guion.secciones_de(segundos), esperado, f"{segundos!r} s son {esperado} partes")
    for segundos, esperado in ((375, 3), (675, 5), (975, 7), (225, 2), (525, 4)):
        igual(p3_guion.secciones_de(segundos), esperado,
              f"{segundos} s son {esperado} partes (medio hacia arriba, como la pantalla)")
    def instr(segundos):
        return p3_guion._instruccion(TRANSCRIPT, {}, _brief(segundos), None,
                                     p3_guion._normalizar({"estructura": "clase"}), [], "es")
    comprobar("MINI-PREGUNTA" not in instr(600), "con 4 partes, una sola comprobacion")
    comprobar("MINI-PREGUNTA de una sola frase al final de la seccion 2" in instr(750),
              "con 5 partes, ademas una mini-pregunta hacia la mitad")
    comprobar("MINI-PREGUNTA" in instr(1500), "y con 7 tambien")
    for k, tras in ((2, 1), (3, 2), (4, 3), (5, 4), (6, 4), (7, 5)):
        igual(p3_guion._comprobacion_tras(k), tras,
              f"con {k} partes, la comprobacion va detras de la {tras}")
    comprobar("LAS 7 SECCIONES DE CONTENIDO" in casos({"estructura": "clase"})["largo_900_anterior_vuelta"]
              or "LAS 6 SECCIONES DE CONTENIDO" in casos({"estructura": "clase"})["largo_900_anterior_vuelta"],
              "quince minutos son seis partes")
    igual(p3_guion.es_clase({"duracion_objetivo_s": 600}, {"estructura": "clase"}), True,
          "diez minutos con «clase» es una clase")
    igual(p3_guion.es_clase({"duracion_objetivo_s": 90}, {"estructura": "clase"}), False,
          "un corto con «clase» sigue siendo un corto")
    igual(p3_guion.es_clase({"duracion_objetivo_s": 600},
                            {"estructura": "clase", "guion_propio": True}), False,
          "un guion de la casa se respeta")
    igual(p3_guion.es_clase({"duracion_objetivo_s": 600}, {}), False, "sin pedirla, no")

    # EL REINTENTO de una clase pide mas ejemplos, no mas temas
    brief = _brief(600)
    motivos = p3_guion._problemas([{"id": "B001", "texto": "corto"}], 40, brief,
                                  p3_guion._normalizar({"estructura": "clase"}), "es")
    comprobar(any("desarrolla mas los ejemplos de cada seccion" in m for m in motivos),
              "si se queda corto, el reintento pide desarrollar los ejemplos")
    motivos = p3_guion._problemas([{"id": "B001", "texto": "largo"}], 4000, brief,
                                  p3_guion._normalizar({"estructura": "clase"}), "es")
    comprobar(any("sin quitar los ejemplos ni la comprobacion" in m for m in motivos),
              "si se pasa, recorta sin quitar ejemplos")
    motivos = p3_guion._problemas([{"id": "B001", "texto": "corto"}], 40, brief,
                                  p3_guion._normalizar({}), "es")
    comprobar(any("desarrolla mas los hechos del material" in m for m in motivos),
              "sin clase, el reintento de siempre")


def prueba_bloques_y_secciones():
    print("\n[3] los titulos de seccion y el guion guardado")
    bloques = p3_guion._normalizar_bloques({"bloques": [
        {"id": "B001", "texto": "uno", "abre_seccion": True, "titulo_seccion": "  Lo que  vas a aprender "},
        {"id": "B002", "texto": "dos"},
        {"id": "B003", "texto": "tres", "abre_seccion": True, "titulo_seccion": ""}]})
    igual(bloques[0].get("titulo_seccion"), "Lo que vas a aprender", "el titulo se guarda limpio")
    igual(p3_guion._titulo_seccion({"titulo_seccion": "Fijar <break time=\"700ms\"/> el > rango"}),
          {"titulo_seccion": "Fijar el rango"}, "sin etiquetas ni «<>» (YouTube no los admite)")
    comprobar("titulo_seccion" not in bloques[1] and "titulo_seccion" not in bloques[2],
              "un bloque sin titulo no lleva la clave")
    sin = p3_guion._normalizar_bloques({"bloques": [{"id": "B001", "texto": "uno",
                                                     "abre_seccion": True}]})
    igual(sorted(sin[0]), ["abre_seccion", "id", "personaje", "texto"],
          "un bloque de siempre trae las claves de siempre")
    igual(p3_guion._secciones_del_guion(
        [{"id": "B001", "abre_seccion": True}, {"id": "B002"}, {"id": "B003", "abre_seccion": True}],
        {"B001": "Apertura"}),
        [{"bloque": "B001", "titulo": "Apertura"}, {"bloque": "B003", "titulo": ""}],
        "las secciones salen de los bloques que abren, con su titulo o vacio")


def _redactar_con_doble(estructura, duracion=600):
    """Redacta un guion entero con un doble del CLI. -> (documento, instruccion)"""
    import shutil
    import prueba_p3 as P3
    base = tempfile.mkdtemp(prefix="prueba_clase_")
    try:
        proyecto, _estado = P3.preparar_proyecto(base, "Clase", duracion=duracion)
        respuesta = {"titulo": "BUSCARV sin errores", "bloques": [
            {"id": "B001", "texto": "Al terminar sabrás usar BUSCARV. " + "uno " * 60,
             "abre_seccion": True, "titulo_seccion": "Lo que vas a aprender"},
            {"id": "B002", "texto": "Primero esto, después aquello. " + "dos " * 60},
            {"id": "B003", "texto": "La primera parte. " + "tres " * 60,
             "abre_seccion": True, "titulo_seccion": "Qué es BUSCARV"},
            {"id": "B004", "texto": "¿Qué harías tú? " + "cuatro " * 60,
             "abre_seccion": True, "titulo_seccion": "Ponte a prueba"},
            {"id": "B005", "texto": "Ahora ya sabes. " + "cinco " * 60,
             "abre_seccion": True}]}
        original = p3_guion.subprocess.Popen
        p3_guion.subprocess.Popen = lambda *a, **k: P3.ProcesoFalso(
            0, P3.sobre_cli(json.dumps(respuesta)))
        try:
            params = {"reintentos": 0}
            if estructura is not None:
                params["estructura"] = estructura
            p3_guion.ejecutar(proyecto, params, lambda v, m="": v)
        finally:
            p3_guion.subprocess.Popen = original
        trabajo = proyecto.ruta_trabajo("guion", crear=False)
        with open(os.path.join(trabajo, "guion.json"), encoding="utf-8") as fh:
            documento = json.load(fh)
        with open(os.path.join(trabajo, "instruccion_1.txt"), encoding="utf-8") as fh:
            instruccion = fh.read()
        return documento, instruccion
    finally:
        shutil.rmtree(base, ignore_errors=True)


def prueba_redactar_de_verdad_con_doble():
    print("\n[3b] el paso entero, con un doble del CLI (sin pagar nada)")
    documento, instruccion = _redactar_con_doble("clase")
    comprobar("UNA CLASE" in instruccion, "el prompt que se manda es el de una clase")
    igual(documento.get("estructura"), "clase", "el guion guardado dice que es una clase")
    igual(documento.get("secciones"), [
        {"bloque": "B001", "titulo": "Lo que vas a aprender"},
        {"bloque": "B003", "titulo": "Qué es BUSCARV"},
        {"bloque": "B004", "titulo": "Ponte a prueba"},
        {"bloque": "B005", "titulo": ""}], "y sus secciones con sus titulos")
    comprobar(all("titulo_seccion" not in b for b in documento["guion"]),
              "los bloques del guion no cambian de forma (el titulo va aparte)")
    sin, instruccion_sin = _redactar_con_doble(None)
    comprobar("estructura" not in sin and "secciones" not in sin,
              "sin clase, el guion guardado no trae ninguna clave nueva")
    comprobar("UNA CLASE" not in instruccion_sin and "POCOS TEMAS" in instruccion_sin,
              "y el prompt es el de siempre")
    igual(sorted(sin), sorted(k for k in documento if k not in ("estructura", "secciones")),
          "las demas claves del guion son las mismas")
    corto, _ = _redactar_con_doble("clase", duracion=60)
    comprobar("estructura" not in corto, "un corto con «clase» se guarda como un corto")


# ------------------------------------------------------- crear el video

class _EstadoFalso:
    def __init__(self, params=None):
        self.p = json.loads(json.dumps(params or {}))
        self.escrito = []

    def params(self, paso):
        return self.p.get(paso) or {}

    def actualizar_params(self, paso, valores):
        self.escrito.append((paso, json.loads(json.dumps(valores))))
        self.p.setdefault(paso, {}).update(valores)


class _CtxFalso:
    def __init__(self, params=None):
        self.estado = _EstadoFalso(params)
        self.proyecto = type("P", (), {"config": {}, "guardar_config": lambda self: None})()
        self.bitacora = type("B", (), {"anotar": lambda self, *a, **k: None})()
        self.id = "prueba"


def _app():
    os.environ.setdefault("ESTUDIO_PROYECTOS", tempfile.mkdtemp(prefix="proyectos_clase_"))
    import app as A  # noqa: PLC0415
    return A


def prueba_crear_el_video():
    print("\n[4] crear el video: params de siempre y el montaje de una clase")
    A = _app()
    base = {"duracion_objetivo_s": 600, "formato": "horizontal", "material": "m",
            "guion_propio": False, "indicaciones": "x"}
    ctx = _CtxFalso()
    A._sembrar_video_light(ctx, dict(base))
    igual(ctx.estado.escrito, [("ingesta", {"texto": "m"}),
                               ("brief", {"duracion_objetivo_s": 600, "formato": "horizontal"}),
                               ("guion", {"guion_propio": False, "prompt_general": "x"})],
          "sin estructura, crear escribe exactamente los params de siempre")
    ctx = _CtxFalso()
    A._sembrar_video_light(ctx, dict(base, estructura=""))
    comprobar("estructura" not in dict(ctx.estado.escrito)["guion"],
              "con la estructura vacia, tampoco se escribe")
    ctx = _CtxFalso()
    A._sembrar_video_light(ctx, dict(base, estructura="clase"))
    igual(dict(ctx.estado.escrito)["guion"].get("estructura"), "clase",
          "con «clase», el guion la guarda")
    for extra, que in (({"duracion_objetivo_s": 60}, "un corto"),
                       ({"guion_propio": True}, "un guion de la casa")):
        ctx = _CtxFalso()
        A._sembrar_video_light(ctx, dict(base, estructura="clase", **extra))
        comprobar("estructura" not in dict(ctx.estado.escrito)["guion"],
                  f"en {que}, «clase» no se guarda (no haria nada y moveria la firma)")
    for valor, vale in (("clase", True), ("", True), ("rara", False)):
        try:
            A._validar_params("guion", {"estructura": valor}, _CtxFalso())
            comprobar(vale, f"guardar «{valor}» en el guion {'vale' if vale else 'es un 400'}")
        except A.ErrorApi:
            comprobar(not vale, f"guardar «{valor}» en el guion {'vale' if vale else 'es un 400'}")
    try:
        A._sembrar_video_light(_CtxFalso(), dict(base, estructura="otra"))
        comprobar(False, "una estructura que no existe es un 400")
    except A.ErrorApi as fallo:
        igual(getattr(fallo, "status_code", getattr(fallo, "codigo", 400)), 400,
              "una estructura que no existe es un 400")

    def montaje(datos, params=None, pedido=None):
        ctx = _CtxFalso(params)
        A._montaje_al_crear(ctx, datos, pedido or {"montaje": None, "transiciones": None,
                                                   "ritmo": None})
        return [e for e in ctx.estado.escrito if e[0] == "callouts"], ctx

    escrito, _ = montaje({"duracion_objetivo_s": 600})
    igual(escrito, [("callouts", {"montaje": {"reencuadres": True}})],
          "un largo sin estructura: lo de siempre, con un cambio cada pocos segundos")
    escrito, _ = montaje({"duracion_objetivo_s": 600, "estructura": ""})
    igual(escrito, [("callouts", {"montaje": {"reencuadres": True}})],
          "con la estructura vacia, lo mismo")
    escrito, _ = montaje({"duracion_objetivo_s": 600, "estructura": "clase"})
    igual(escrito, [("callouts", {"montaje": {"movimiento": "vivo", "cifras": True,
                                              "barra": True, "reencuadres": True}})],
          "una clase nueva nace con movimiento vivo, cifras y barra")
    escrito, _ = montaje({"duracion_objetivo_s": 600, "estructura": "clase"},
                         {"callouts": {"montaje": {"movimiento": "dinamico",
                                                   "subtitulos": "redes"}}})
    igual(escrito[-1][1]["montaje"], {"movimiento": "dinamico", "subtitulos": "redes",
                                      "cifras": True, "barra": True, "reencuadres": True},
          "encima de lo del estilo: no baja el movimiento ni cambia los subtitulos")
    pedido = {"montaje": {"movimiento": "sobrio", "subtitulos": "clasicos", "gancho": False,
                          "cifras": False, "barra": False, "profundidad": False},
              "transiciones": None, "ritmo": None}
    escrito, _ = montaje({"duracion_objetivo_s": 600, "estructura": "clase"}, pedido=pedido)
    igual(escrito, [], "si el encargo pide otro montaje, manda el encargo")
    escrito, _ = montaje({"duracion_objetivo_s": 600, "estructura": "clase", "guion_propio": True})
    igual(escrito, [("callouts", {"montaje": {"reencuadres": True}})],
          "con «Esto YA es el guion», la clase no cambia el montaje de un largo")
    corto_clase, _ = montaje({"duracion_objetivo_s": 60, "estructura": "clase"})
    corto, _ = montaje({"duracion_objetivo_s": 60})
    igual(corto_clase, corto, "en un corto, la clase no cambia el montaje de los cortos")
    igual(camara.montaje_de_clase(None), dict(camara.MONTAJE_DE_SIEMPRE, movimiento="vivo",
                                              cifras=True, barra=True, reencuadres=True),
          "el montaje de clase, completo")
    igual(camara.para_guardar(camara.montaje_de_clase(None)), camara.MONTAJE_CLASE,
          "y lo que se guarda es solo lo que difiere de siempre")


def prueba_ida_y_vuelta_de_la_firma():
    print("\n[4b] elegir «Clase» y volver a «Relato» deja la firma del guion como estaba")
    A = _app()
    from fastapi.testclient import TestClient  # noqa: PLC0415
    from nucleo import Proyecto  # noqa: PLC0415
    proyecto = Proyecto.crear(A.raiz_proyectos(), "Ida y vuelta")
    cliente = TestClient(A.app)
    ruta = f"/api/proyectos/{proyecto.id}/pasos/guion/params"
    r = cliente.put(ruta, json={"params": {"prompt_general": "x"}})
    igual(r.status_code, 200, "guardar las indicaciones responde 200")
    ctx = A.contexto(proyecto.id)
    antes = ctx.estado.firma("guion")
    cliente.put(ruta, json={"params": {"estructura": " Clase "}})
    igual(ctx.estado.params("guion").get("estructura"), "clase", "«Clase» se guarda normalizada")
    comprobar(ctx.estado.firma("guion") != antes, "y mueve la firma (el guion se rehace)")
    for vacio in ("", None):
        cliente.put(ruta, json={"params": {"estructura": "clase"}})
        r = cliente.put(ruta, json={"params": {"estructura": vacio}})
        igual(r.status_code, 200, f"volver a «Relato» ({vacio!r}) responde 200")
        comprobar("estructura" not in ctx.estado.params("guion"),
                  f"volver a «Relato» ({vacio!r}) QUITA la clave, no escribe {vacio!r}")
        igual(ctx.estado.firma("guion"), antes, f"y la firma vuelve a la de antes ({vacio!r})")
    cliente.put(ruta, json={"params": {"estructura": "", "prompt_general": "y"}})
    igual(ctx.estado.params("guion").get("prompt_general"), "y",
          "lo demas que viaja en la misma peticion se guarda igual")
    r = cliente.put(ruta, json={"params": {"estructura": "rara"}})
    igual(r.status_code, 400, "una estructura que no existe es un 400")

    # «CLASE» DONDE NO HARIA NADA: 409, y no se guarda; volver a «Relato» siempre
    corto = Proyecto.crear(A.raiz_proyectos(), "Clase en un corto")
    ruta_c = f"/api/proyectos/{corto.id}/pasos/guion/params"
    cliente.put(f"/api/proyectos/{corto.id}/pasos/brief/params",
                json={"params": {"duracion_objetivo_s": 60}})
    ctx_c = A.contexto(corto.id)
    firma_c = ctx_c.estado.firma("guion")
    r = cliente.put(ruta_c, json={"params": {"estructura": "clase"}})
    igual(r.status_code, 409, "en un corto, guardar «Clase» es un 409")
    comprobar("2 minutos" in str(r.json()), "con un mensaje claro en español")
    comprobar("estructura" not in ctx_c.estado.params("guion")
              and ctx_c.estado.firma("guion") == firma_c, "y no se guarda nada ni se mueve la firma")
    igual(cliente.put(ruta_c, json={"params": {"estructura": ""}}).status_code, 200,
          "volver a «Relato» en un corto vale")
    cliente.put(f"/api/proyectos/{corto.id}/pasos/brief/params",
                json={"params": {"duracion_objetivo_s": 600}})
    cliente.put(ruta_c, json={"params": {"guion_propio": True}})
    igual(cliente.put(ruta_c, json={"params": {"estructura": "clase"}}).status_code, 409,
          "con «Esto YA es el guion», también 409")
    igual(cliente.put(ruta_c, json={"params": {"guion_propio": False, "estructura": "clase"}}).status_code,
          200, "desmarcarla en la misma petición deja guardar «Clase»")
    igual(ctx_c.estado.params("guion").get("estructura"), "clase", "y se guarda")
    cliente.put(f"/api/proyectos/{corto.id}/pasos/brief/params",
                json={"params": {"duracion_objetivo_s": 60}})
    igual(cliente.put(ruta_c, json={"params": {"estructura": "clase"}}).status_code, 200,
          "si ya la tenía, reenviarla no falla (no cambia nada)")
    r = cliente.put(ruta_c, json={"params": {"estructura": None}})
    comprobar(r.status_code == 200 and "estructura" not in ctx_c.estado.params("guion"),
              "y volver a «Relato» funciona aunque el vídeo se haya quedado corto")

    # «EJECUTAR» CON PARAMS guarda igual que el PUT. NO SE LANZA NADA: este
    # proyecto no tiene material, asi que el guion esta bloqueado y la ruta
    # contesta 409 «bloqueado» DESPUES de guardar los params y antes de llamar
    # a Claude (se comprueba abajo que es ese 409 y no otro)
    ejecutar = f"/api/proyectos/{corto.id}/pasos/guion/ejecutar"
    firma_c = ctx_c.estado.firma("guion")
    r = cliente.post(ejecutar, json={"params": {"estructura": "clase"}})
    igual(r.status_code, 409, "en un corto, ejecutar el guion con «Clase» es un 409")
    comprobar("2 minutos" in str(r.json()), "el de la estructura, no el de «bloqueado»")
    comprobar("estructura" not in ctx_c.estado.params("guion")
              and ctx_c.estado.firma("guion") == firma_c, "y no la guarda")
    A._mezclar_params(ctx_c, "guion", *A._estructura_preparada(ctx_c, "guion", {"estructura": ""}))
    comprobar("estructura" not in ctx_c.estado.params("guion"),
              "la ruta común con «» no escribe «»")
    ctx_c.estado.actualizar_params("guion", {"estructura": "clase"})
    r = cliente.post(ejecutar, json={"params": {"estructura": ""}})
    comprobar(r.status_code == 409 and "bloqueado" in str(r.json()),
              "(el guion de prueba esta bloqueado: no se lanza nada)")
    comprobar("estructura" not in ctx_c.estado.params("guion"),
              "ejecutar con «» QUITA la clave (no escribe «»)")


# ------------------------------------------------------- los capitulos

def _escenas():
    """Planos de 5 s: B001 y B002 (apertura), B003..B006 contenido, B007 resumen."""
    bloques = ["B001", "B001", "B002", "B003", "B003", "B003", "B004", "B004", "B005",
               "B005", "B005", "B006", "B006", "B007", "B007", "B007"]
    return [{"t_in": 2 + 5 * i, "narracion": f"frase {i}", "origen": {"bloque": b}}
            for i, b in enumerate(bloques)]


def prueba_capitulos():
    print("\n[5] los capitulos de YouTube")
    escenas = _escenas()
    siempre = publicar.capitulos_base(escenas, 80)
    igual(siempre, publicar.capitulos_base(escenas, 80, secciones=None),
          "sin secciones, los capitulos son los de siempre")
    igual(siempre, publicar.capitulos_base(escenas, 80, secciones=[]),
          "con la lista vacia, tambien")
    comprobar(all("titulo" not in c for c in siempre), "y no traen titulo")
    # lo que da el capitulos_base de MAIN (01787f7) con estas escenas, copiado tal cual
    igual(siempre, [{"t": 0, "texto": "frase 0 frase 1"},
                    {"t": 10, "texto": "frase 2 frase 3 frase 4 frase 5"},
                    {"t": 30, "texto": "frase 6 frase 7"},
                    {"t": 40, "texto": "frase 8 frase 9 frase 10"},
                    {"t": 55, "texto": "frase 11 frase 12"},
                    {"t": 65, "texto": "frase 13 frase 14 frase 15"}],
          "sin secciones, exactamente lo que daba main (un capitulo por bloque)")
    secciones = [{"bloque": "B001", "titulo": "Lo que vas a aprender"},
                 {"bloque": "B003", "titulo": "Qué es BUSCARV"},
                 {"bloque": "B005", "titulo": "Fijar el rango"},
                 {"bloque": "B007", "titulo": ""}]
    caps = publicar.capitulos_base(escenas, 80, secciones=secciones)
    igual([(c["t"], c["titulo"]) for c in caps],
          [(0, "Lo que vas a aprender"), (15, "Qué es BUSCARV"), (40, "Fijar el rango"),
           (65, "")], "en una clase, un capitulo por SECCION con su titulo")
    comprobar("frase 2" in caps[0]["texto"] and "frase 6" in caps[1]["texto"],
              "cada capitulo lleva el texto de toda su seccion")
    pocas = publicar.capitulos_base(escenas, 80, secciones=secciones[:2])
    igual(pocas, siempre, "con menos de tres secciones que valgan, los capitulos de siempre por bloques")
    igual(publicar.capitulos_base(escenas[:4], 18, secciones=secciones), [],
          "y si tampoco por bloques llegan a tres, ninguno (YouTube pide tres)")

    info = {"capitulos_base": caps, "guion": [], "duracion_s": 80, "nombre": "x"}
    texto = publicar.instruccion_textos(info, ["youtube"], {})
    comprobar("Este vídeo es una CLASE" in texto and "1. Lo que vas a aprender" in texto
              and "4. (sin título)" in texto,
              "a Claude se le dan los titulos de las secciones para respetarlos")
    texto_siempre = publicar.instruccion_textos(dict(info, capitulos_base=siempre),
                                                ["youtube"], {})
    comprobar("CLASE" not in texto_siempre and "CAPÍTULOS DE YOUTUBE" in texto_siempre,
              "sin clase, la instruccion de siempre")
    titulados = [dict(c, titulo=c["titulo"] or "Resumen") for c in caps]
    _textos, capitulos = publicar.normalizar_textos({"youtube": {"descripcion": "d"}},
                                                    ["youtube"], titulados)
    igual([c["titulo"] for c in capitulos], ["Lo que vas a aprender", "Qué es BUSCARV",
                                             "Fijar el rango", "Resumen"],
          "si Claude no devuelve capitulos, quedan los titulos de las secciones")
    _textos, capitulos = publicar.normalizar_textos({"youtube": {"descripcion": "d"}},
                                                    ["youtube"], caps)
    igual(capitulos, [], "con alguno sin titulo y sin Claude, ninguno: a medias no valen")
    _textos, capitulos = publicar.normalizar_textos(
        {"youtube": {"descripcion": "d"}, "capitulos": ["A", "B", "C", "D"]}, ["youtube"], caps)
    igual([c["titulo"] for c in capitulos], ["A", "B", "C", "D"], "lo que devuelve Claude manda")
    _textos, capitulos = publicar.normalizar_textos({"youtube": {"descripcion": "d"}},
                                                    ["youtube"], siempre)
    igual(capitulos, [], "sin clase y sin titulos de Claude, no hay capitulos (como siempre)")


def prueba_pista_de_cartelas():
    print("\n[6] la portada de capitulo en las cartelas")
    A = _app()
    escenas = [{"id": f"S{i:03d}", "duracion": 4, "narracion": "x",
                "origen": {"bloque": b}} for i, b in enumerate(
                    ["B001", "B002", "B003", "B003", "B004", "B005"], start=1)]
    igual(A._escenas_con_capitulos(escenas, None) is escenas, True,
          "sin clase, la misma lista sin tocar")
    marcadas = A._escenas_con_capitulos(escenas, [
        {"bloque": "B001", "titulo": "Apertura"}, {"bloque": "B003", "titulo": "Primera parte"},
        {"bloque": "B005", "titulo": "Resumen"}])
    igual([e.get("capitulo") for e in marcadas],
          [None, None, "Primera parte", None, None, "Resumen"],
          "el primer plano de cada seccion, salvo la apertura")
    comprobar(all("capitulo" not in e for e in escenas), "sobre copias: el plan no se toca")
    import cartelas  # noqa: PLC0415
    comprobar("[empieza capitulo: Primera parte]" in cartelas._planos_legibles(marcadas),
              "el agente de cartelas lo ve como «empieza capitulo»")


def prueba_pantalla_y_guia():
    print("\n[7] la pantalla y la guia")
    import guias  # noqa: PLC0415
    with open(os.path.join(RAIZ, "web", "app.js"), encoding="utf-8") as fh:
        js = fh.read()
    comprobar("{ id: 'estructura', pinta: c => bloqueLight('La estructura del guion'" in js,
              "el bloque esta en BLOQUES_DEL_ENCARGO")
    comprobar("{ clave: 'estructura', paso: 'guion', param: 'estructura' }" in js,
              "el encargo de un video hecho la guarda en el guion")
    comprobar("estructura: (e.estructura === 'clase' && claseAplica(e)) ? 'clase' : undefined" in js,
              "crear solo la manda si es «clase» y se aplica")
    comprobar("if (opcion && !aplica && actual !== 'clase') opcion.disabled = true;" in js
              and "if (nuevo === 'clase' && !claseAplica(c.e)) { pintarLight(); return; }" in js,
              "en un corto o con guion propio, «Clase» sale apagada y no se guarda")
    comprobar("está apagada" in js, "y la pista dice por qué")
    comprobar("function avisoCambioDeEstructura(c)" in js and "reescribe el guion ENTERO" in js
              and "estimacionDe({" in js[js.index("function avisoCambioDeEstructura"):][:1500],
              "en un video con voz, avisa de lo que cuesta cambiarla, con el cotizador")
    aviso = js[js.index("function avisoCambioDeEstructura"):][:2500]
    comprobar("if (!claseAplica(c.e) && c.e.estructura !== 'clase') return null;" in aviso,
              "el aviso no sale donde no se puede cambiar")
    comprobar("params('brief').idioma_salida" in aviso and "params('voz')" in aviso,
              "y su precio usa la voz y el idioma del vídeo")
    volcar = js[js.index("async function volcarEncargoLight"):][:2500]
    comprobar("if (campo.clave === 'estructura' && copia.estructura === 'clase' && !claseAplica(copia)) {"
              in volcar and "      continue;" in volcar, "el autoguardado no manda «Clase» si el vídeo ya no la admite (sin 409 en bucle)")
    comprobar("copia.estructura = '';" in volcar and "repintarBloqueDelEncargo('estructura')" in volcar
              and js.count("function repintarBloqueDelEncargo(") == 1,
              "y pone el selector en «Relato» repintando solo ese bloque")
    comprobar("e.estructura = r.estructura === 'clase' ? 'clase' : '';" in js,
              "«Pasar al Encargo» deja la estructura del guion de la Parrilla (o ninguna)")
    comprobar("Math.floor((Number(segundos) || 0) / 150 + 0.5)" in js,
              "la pantalla redondea igual que el servidor")
    comprobar("'La estructura del guion': 'estructura'" in js, "con su guia")
    comprobar(js.count("function bloqueEstructuraLight(") == 1, "una sola funcion con ese nombre")
    comprobar("estructura" in guias.ORDEN and "estructura" in guias.GUIAS,
              "la guia existe y sale en la lista")
    comprobar("tipo de relato" in guias.como_texto("estructura").lower(),
              "y explica que no es el «Clase» del tipo de relato")
    comprobar("[relato | clase]" not in guias.GUIAS["estructura"]["plantilla"]
              and "Parrilla" in guias.GUIAS["estructura"]["plantilla"],
              "la plantilla no promete una línea de la Parrilla que aún no se lee")
    comprobar("no cambia nada" not in guias.como_texto("estructura"),
              "la guía ya no dice «no cambia nada»: dice que sale apagada")
    with open(os.path.join(RAIZ, "docs", "MANUAL.md"), encoding="utf-8") as fh:
        manual = fh.read()
    trozo = manual[manual.index("**La estructura del guion**"):][:2500]
    comprobar("no cambia\n  nada" not in trozo and "no cambia nada" not in trozo and "apagada" in trozo,
              "y el MANUAL tampoco")


def principal():
    if "--huellas" in sys.argv:
        print(json.dumps(huellas(), indent=2, sort_keys=True))
        return 0
    prueba_sin_clase_byte_a_byte()
    prueba_sin_clase_vacia_y_rara()
    prueba_prompt_de_clase()
    prueba_bloques_y_secciones()
    prueba_redactar_de_verdad_con_doble()
    prueba_crear_el_video()
    prueba_ida_y_vuelta_de_la_firma()
    prueba_capitulos()
    prueba_pista_de_cartelas()
    prueba_pantalla_y_guia()
    print()
    if FALLOS:
        print(f"FALLARON {len(FALLOS)} de {CUENTA[0]} comprobaciones:")
        for texto in FALLOS:
            print(f"  - {texto}")
        return 1
    print(f"FORMATO CLASE OK: las {CUENTA[0]} comprobaciones pasan")
    return 0


if __name__ == "__main__":
    sys.exit(principal())

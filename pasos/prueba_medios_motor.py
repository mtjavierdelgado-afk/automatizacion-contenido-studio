"""Rama medios-motor (23-12-2026): los fallos medios y leves de la revisión
integral que viven en el motor. Sin pagar nada ni salir a la red:

  1] la Parrilla lee las formas corrientes de cada etiqueta, no lee en voz alta
     las notas y no pasa los huecos de la plantilla;
  2] un guion «exacto» que no cabe se dice antes, y si cambia también;
  3] dos planos iguales se dicen ANTES de pagar, un rótulo por plano y la imagen
     hecha con la línea de antes se avisa;
  4] la 2.5D no va en planos con gente, se llame como se llame;
  5] los rótulos con el diseño anterior se dicen, sin mover ninguna firma;
  6] el revisor ve imágenes repetidas y vuelve a mirar si cambia el texto;
  7] la música suelta se apaga al final, la automática no calla en los vídeos
     cortos y la voz sola sale al volumen de los demás;
  8] las cifras de Gráficas valen con su unidad, y «(sigue)» solo con título;
  9] «S/ 1,200» y «5 °C» se dicen con palabras sin tocar lo guardado;
 10] quitar una insertada no bloquea insertar otra;
 11] la revisión de audio no regraba una voz en otro idioma;
 12] un vídeo recién hecho no sale obsoleto por lo que no puede llevar.

    python pasos/prueba_medios_motor.py
"""
import copy
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tokenize
import traceback

CARPETA = tempfile.mkdtemp(prefix="estudio_medios_")
for clave, nombre in (("ESTUDIO_SECRETOS", "secretos"), ("ESTUDIO_PRESETS", "presets.json"),
                      ("ESTUDIO_BANCO_PRESETS", "banco"), ("ESTUDIO_AJUSTES", "ajustes.json"),
                      ("ESTUDIO_PROYECTOS", "proyectos"), ("ESTUDIO_BANCO", "banco_imagenes"),
                      ("ESTUDIO_COSTE_GLOBAL", "coste.jsonl")):
    os.environ[clave] = os.path.join(CARPETA, nombre)
os.environ["ESTUDIO_SIMULAR"] = "1"
for clave in ("JAMENDO_CLIENT_ID", "FREESOUND_API_KEY"):
    os.environ.pop(clave, None)
os.makedirs(os.environ["ESTUDIO_SECRETOS"], exist_ok=True)
os.makedirs(os.environ["ESTUDIO_PROYECTOS"], exist_ok=True)

# el código que se prueba: el de esta carpeta, o el de otra para comprobar que
# esto FALLA sin los arreglos (`ESTUDIO_PRUEBA_RAIZ=/otra/copia`)
RAIZ = os.environ.get("ESTUDIO_PRUEBA_RAIZ") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "pasos"))
sys.path.insert(0, RAIZ)

import camara  # noqa: E402
import cartelas  # noqa: E402
import graficas_carrusel as K  # noqa: E402
import graficas_escribir as E  # noqa: E402
import insertar_planos as I  # noqa: E402
import marcas_tts  # noqa: E402
import medios  # noqa: E402
import p3_guion as P3  # noqa: E402
import p4_voz as P4  # noqa: E402
import p5_revision_audio as P5  # noqa: E402
import p6_assets as P6  # noqa: E402
import p8_render as P8  # noqa: E402
import pronunciacion  # noqa: E402
import prueba_corte_escenas as D6  # noqa: E402
import prueba_pasos_visuales as V  # noqa: E402
import quitar_planos as Q  # noqa: E402
import revisor_imagenes as REV  # noqa: E402
import sonido  # noqa: E402
from nucleo.bitacora import Bitacora  # noqa: E402
from nucleo.estado import Estado  # noqa: E402
from nucleo.proyecto import Proyecto  # noqa: E402
from pasos import parrilla as PA  # noqa: E402

V.CARPETA = os.path.join(CARPETA, "visual")
_cuenta, _fallos = [0], []


def ok(cond, texto):
    _cuenta[0] += 1
    print(f"  {'ok  ' if cond else 'FALLO'} {texto}")
    if not cond:
        _fallos.append(texto)


def igual(a, b, texto):
    ok(a == b, texto if a == b else f"{texto}\n        salió:    {a!r}\n        esperado: {b!r}")


# ------------------------------------------------------------- 1] la Parrilla
GUION = """G01 — Prueba
Uso: exacto
Formato: vertical
Duración: 10 s
CTA: escríbenos
Imágenes: guion

ESCENA 1 (0-5 s)
Visual: una cocina
Voz: «Hola mundo bonito, esta es tu cocina de siempre»

ESCENA 2
Visual (entra con «abre el menú»): un menú
Voz: «Ahora abre el menú y mira todo lo que cabe dentro de él»
"""


def _leer(cambio="", por=""):
    g = PA.leer_guion(GUION.replace(cambio, por) if cambio else GUION)
    return g, PA.encargo_de(g)


def prueba_parrilla():
    print("\n[1] la Parrilla: etiquetas, notas y huecos (C6, C7, C8, D9, F5, F9)")
    bien, _e = _leer()
    voces = [e["voz"] for e in bien["escenas"]]
    for antes, ahora in (("Voz:", "- Voz:"), ("Voz:", "🎙️ Voz:"), ("Voz:", "Voz en off:"),
                         ("Voz:", "Locución:"), ("Voz:", "Voz (susurro):"), ("Voz:", "*Voz:*"),
                         ("Voz:", "1. Voz:"), ("Voz:", "Voz：")):
        g, _ = _leer(antes, ahora)
        igual([e["voz"] for e in g["escenas"]], voces, f"«{ahora}» se lee como la voz")
    for ahora in ("ESCENA DOS", "ESC. 2", "Escena #2", "🎬 ESCENA 2", "Escena 2 [5-10 s]"):
        g, _ = _leer("ESCENA 2", ahora)
        igual([e["n"] for e in g["escenas"]], [1, 2], f"«{ahora}» abre la escena 2")
    for antes, ahora in (("(entra con «abre el menú»):", "[entra con «abre el menú»]:"),
                         ("entra con", "entra cuando"),
                         ("(entra con «abre el menú»): un menú", ": un menú (entra con «abre el menú»)")):
        g, _ = _leer(antes, ahora)
        igual(g["escenas"][1]["entra_con"], ["abre el menú"], f"«{ahora[:28]}…» marca la entrada")
    igual([PA.segundos(t) for t in ("1min30", "1:05:00", "30 s")], [90, 3900, 30], "las duraciones corrientes")

    nota = "Voz: «Hola mundo bonito, esta es tu cocina de siempre»"
    g, e = _leer(nota, nota + "\nMúsica: suave\n(pausa de 1 segundo)\nNota: mirar a cámara")
    ok("suave" not in e["material"] and "pausa" not in e["material"] and "cámara" not in e["material"],
       "la música, las pausas y las notas no se leen en voz alta")
    ok(any("Música: suave" in a and "escena 1" in a for a in e["avisos"]), "y se dice qué no se usa, con su escena")
    g, e = _leer("«Hola mundo bonito, esta es tu cocina de siempre»", "Uno: todo blanco y frío")
    ok("Uno: todo blanco y frío" in e["material"], "«Uno: todo blanco» sin comillas sigue siendo locución")

    g, e = _leer("CTA: escríbenos", "CTA: escríbenos\nTono: [cómo suena]\nObjetivo: [para qué]")
    ok(not any(h in json.dumps(e, ensure_ascii=False) for h in ("[cómo suena]", "[para qué]")),
       "los huecos de la plantilla no llegan al Encargo")
    plantilla = GUION + "\nPARA EL ENCARGO\nLlamadas a la acción: [la del CTA]\n"
    e = PA.encargo_de(PA.leer_guion(plantilla))
    ok("escríbenos" in json.dumps(e, ensure_ascii=False) and "[la del CTA]" not in json.dumps(e, ensure_ascii=False),
       "con la llamada en hueco se usa la de «CTA:»")
    _g, e = _leer("Uso: exacto", "Uso: exacto\nDiagramas: equilibrada")
    igual(e.get("diagramas"), "equilibrada", "«Diagramas: equilibrada» llega al Encargo")
    _g, e = _leer("Uso: exacto", "Uso: exacto\nDiagramas: muchísimos")
    ok(not e.get("diagramas") and any("Diagramas" in a for a in e["avisos"]), "y una que no existe se avisa")
    _g, e = _leer("Imágenes: guion\n", "")
    ok(not any("lo que dice la voz" in a for a in e["avisos"]) and any("lo que dice la voz" in n for n in e["notas"]),
       "«dibujarán lo que dice la voz» es una nota, no un aviso que sale siempre")
    igual([a for a in _leer()[1]["avisos"] if "PARA EL ENCARGO" not in a], [], "un guion bien escrito no avisa de nada más")


# ------------------------------------------------------------- 2] «exacto»
def prueba_exacto():
    print("\n[2] un guion exacto que no cabe (C4)")
    _g, e = _leer("Duración: 10 s", "Duración: 60 s")
    ok(any("alargará" in a and "Duración:" in a for a in e["notas"]), "si le sobra tiempo se dice antes, como nota")
    ok(not any("alargará" in a for a in e["avisos"]), "y no deja «a revisar» el vídeo del piloto")
    voz = " ".join(["palabra"] * 120)
    e = PA.encargo_de({"uso": "exacto", "encargos": [{"material": voz, "duracion_s": 15, "formato": "vertical"}]})
    ok(any("recortará" in a and "Duración:" in a for a in e["avisos"]), "si no cabe, es un aviso: se perderían palabras")
    largo = " ".join(f"palabra{chr(97 + i % 26)}{chr(97 + i // 26)}" for i in range(100))
    igual(P3._cambios_en_el_propio(largo, largo), "", "el guion respetado no avisa")
    ok("100 palabras y ahora 60" in P3._cambios_en_el_propio(largo, " ".join(largo.split()[:60])),
       "un guion recortado se avisa con sus palabras")
    igual(P3._cambios_en_el_propio("mide 3 metros y cuesta poco", "mide tres metros y cuesta poco"), "",
          "escribir una cifra con letras no es cambiarlo")


# -------------------------------------------- 3] los planos: iguales y líneas
def _tanda(pr, es, p, **k):
    """Una tanda con el motor simulado. -> (pagadas, resultado, error)"""
    pagadas = []
    guardado, motor = P6._producir_imagen, medios.motor("imagen_openai/imagen.py")
    generar = motor.generar
    P6._producir_imagen, motor.generar = V._motor_de_mentira(pagadas)
    es.set_params("assets", p)
    es.marcar_ejecutando("assets")
    try:
        r = P6.ejecutar(pr, p, lambda *a, **kw: None, **k)
        es.completar("assets", r["salidas"], r["unidades"])
        return pagadas, r, ""
    except RuntimeError as fallo:
        es.marcar_error("assets", str(fallo))
        return pagadas, None, str(fallo)
    finally:
        P6._producir_imagen, motor.generar = guardado, generar


def _monta(bloques, **mas):
    V.BLOQUES_LOCUCION = bloques
    pr, es = V.preparar_proyecto()
    p = V.parametros("/nada")
    p["unidades"], p["motor_imagen"], p["imagenes_previas"] = {}, "openai", []
    p["estilo"]["referencias"] = [V._lamina(os.path.join(CARPETA, "estilo.png"), 77)]
    # un banco propio y nuevo cada vez: con el de otra pasada no se «pagaría» nada
    p["banco_imagenes"] = tempfile.mkdtemp(prefix="banco_", dir=CARPETA)
    p.update(mas)
    return pr, es, p


def _de_escenas():
    bloques = [(f"B{i + 1:03d}", t) for i, t in enumerate(D6.VOZ_D6)]
    visuales = [{k: v for k, v in x.items() if k != "estado"} for x in copy.deepcopy(D6.VISUALES_D6)]
    return bloques, visuales


def _gv(visuales, **mas):
    return dict({"origen": "parrilla", "planos": [], "aprobado": False, "visuales": visuales,
                 "sin_sorteo": True, "corte_escenas": True}, **mas)


class Ctx:
    """Lo mínimo de `app.contexto` que piden las funciones que se prueban."""
    def __init__(self, pr, es):
        self.proyecto, self.estado, self.id = pr, es, pr.id
        self.bitacora = Bitacora(pr)


def prueba_planos(servidor):
    print("\n[3] iguales, rótulos y líneas cambiadas (C3, C13, C5)")
    bloques, visuales = _de_escenas()
    repetidas = copy.deepcopy(visuales)
    repetidas[-1]["visual"] = list(repetidas[0]["visual"])
    catalogo = {"sets": {"cocina": {"prompt": "a small kitchen", "palabras": {}},
                         "otro": {"prompt": "a hallway", "palabras": {}}},
                "reparto": {}, "componentes": {}, "beats": [], "desde_lineas": True,
                "luz_por_defecto": "", "prompt_por_defecto": "",
                "lineas": [{"visual": v["visual"][0], "set": None if i in (0, len(repetidas) - 1) else "otro",
                            "personajes": []} for i, v in enumerate(repetidas)]}
    pr, es, p = _monta(bloques, imagenes="guion", guion_visual=_gv(repetidas), catalogo=catalogo)
    pagadas, _r, error = _tanda(pr, es, p)
    igual(len(pagadas), 0, "dos planos que saldrían iguales: no se paga ninguna imagen")
    ok("S001" in error and "igual" in error.lower(), f"y se dice cuáles son ({error[:90]})")

    # la imagen hecha con OTRA línea
    pr, es, p = _monta(bloques, imagenes="guion", guion_visual=_gv(visuales))
    pagadas, r, error = _tanda(pr, es, p)
    ok(pagadas and not error, f"las líneas distintas se dibujan ({len(pagadas)}) {error[:80]}")
    import guion_visual as GV                                     # noqa: PLC0415
    planos, _ = GV.casar(GV.normalizar_visuales(visuales), [{"id": a, "texto": b} for a, b in bloques])
    planos = [dict(x) for x in planos]
    planos[2]["visual"] = "UNA NEVERA ABIERTA Y VACÍA en primer plano"
    ctx = Ctx(pr, es)
    limpias = [e["id"] for e in r["plan"]["escenas"] if servidor._obsolescencia(ctx, e)]
    igual(limpias, [], "recién dibujado no se avisa de nada")
    p2 = dict(p, guion_visual=GV.normalizar(_gv(visuales, planos=planos, aprobado=True)))
    pagadas, r, error = _tanda(pr, es, p2)
    igual((pagadas, error), ([], ""), "corregir una línea no vuelve a pagar nada sola")
    avisos = {e["id"]: servidor._obsolescencia(ctx, e) for e in r["plan"]["escenas"]}
    con = [k for k, v in avisos.items() if v.get("linea_cambiada")]
    ok(len(con) == 1 and "NEVERA" in avisos[con[0]]["linea_cambiada"],
       f"y se avisa solo de la imagen hecha con la línea de antes ({con})")

    frases = ["¿Y sabes por qué?", "La luz manda en la cocina.", "Mira el techo blanco.",
              "Cambia la bombilla.", "Deja la encimera libre.", "Quita el fluorescente.",
              "Pinta la pared clara.", "¿Y sabes por qué?", "La cocina cambia.", "Fin."]
    escenas = [{"id": f"S{i + 1:03d}", "narracion": t, "t_in": i * 4.0, "t_out": i * 4.0 + 4, "assets": []}
               for i, t in enumerate(frases)]

    def rotulo(texto):
        return {"cartela": {"plantilla": "tesis", "fondo": "negro", "datos": {"texto": texto}, "ancla": frases[0]}}

    def puestos(unidades):
        copia = copy.deepcopy(escenas)
        P6._marcar_cartelas(copia, [], {"unidades": unidades})
        return {e["id"]: e["cartela"]["datos"]["texto"] for e in copia if e.get("cartela")}
    igual(puestos({"escena:S001": rotulo("UNO")}), {"S001": "UNO"},
          "con la frase repetida, el rótulo sale una vez y en su plano")
    igual(puestos({"escena:S001": rotulo("UNO"), "escena:S008": rotulo("DOS")}), {"S001": "UNO", "S008": "DOS"},
          "y dos rótulos, cada uno en el suyo")


# --------------------------------------------------------- 4] la 2.5D y la gente
def prueba_gente():
    print("\n[4] la 2.5D no va en planos con gente (C9)")
    for t in ("La arquitecta señala el plano", "una pareja en el sofá", "an architect at the desk",
              "a smiling lady by the window", "la clienta mira la muestra", "el cocinero prueba la salsa",
              "un rostro sorprendido", "grandmother cooking", "la abuela en la mesa"):
        ok(camara.tiene_personas({"direccion": t}), f"con gente: {t}")
    for t in ("una sala para toda la familia", "a people-free kitchen", "a designer chair", "una pareja de sillas",
              "the architect's table, empty", "la opción más cara", "clock faces on the wall",
              "ready to welcome guests, nobody there", "a room for the whole family"):
        ok(not camara.tiene_personas({"direccion": t}), f"sin gente: {t}")


# ------------------------------------------------------ 5] el dibujo del rótulo
#: Lo que dibuja una cartela, tal y como estaba al poner `VERSION_DIBUJO`.
DIBUJAN = ("_cuerpo", "_svg", "_escrito", "_text", "_regla", "_fantasma", "_fondo", "_velo",
           "_cifra_encajada", "_icono", "colores_de", "svg_capa", "svg_carta")
HUELLA_DEL_DIBUJO = "97d415bc6ddbefff"


def _huella_del_dibujo():
    import inspect                                                # noqa: PLC0415
    fuera = (tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT)
    trozos = []
    for nombre in DIBUJAN:
        fuente = inspect.getsource(getattr(cartelas, nombre))
        trozos += [t.string for t in tokenize.generate_tokens(io.StringIO(fuente).readline) if t.type not in fuera]
    return hashlib.sha1("\x00".join(trozos).encode("utf-8")).hexdigest()[:16]


def prueba_dibujo(servidor):
    print("\n[5] los rótulos con el diseño anterior (C10)")
    ok(cartelas.dibujo_anterior({"cartela": "capitulo"}), "una portada de capítulo de antes lleva el dibujo viejo")
    ok(not cartelas.dibujo_anterior({"cartela": "tesis"}), "una tesis de antes está igual que hoy")
    nueva = cartelas.con_dibujo({"cartela": "capitulo"})
    ok(not cartelas.dibujo_anterior(nueva), "al rehacerla deja de avisar")
    igual(cartelas.con_dibujo({"cartela": "tesis"}), {"cartela": "tesis"},
          "y las que no han cambiado salen idénticas (su sello no se mueve)")

    pr, es = V.preparar_proyecto()
    carpeta = pr.ruta("pasos", "callouts", "v1", "movimiento")
    os.makedirs(carpeta, exist_ok=True)
    for sid, plantilla in (("S001", "capitulo"), ("S002", "tesis")):
        medios.escribir_json(os.path.join(carpeta, f"{sid}.ficha.json"), {"cartela": plantilla})
    plan = {"escenas": [{"id": "S001", "cartela": {"plantilla": "capitulo", "datos": {}}},
                        {"id": "S002", "cartela": {"plantilla": "tesis", "datos": {}}}, {"id": "S003"}]}
    ctx = Ctx(pr, es)
    pr.version_activa = lambda paso: 1
    es.al_dia = lambda paso: True
    igual(servidor._rotulos_de_antes(ctx, plan), ["S001"], "la pantalla recibe solo el plano que lo lleva")
    es.al_dia = lambda paso: False
    igual(servidor._rotulos_de_antes(ctx, plan), [], "con las capas por rehacer no se dice: ya se rehacen")
    igual(_huella_del_dibujo(), HUELLA_DEL_DIBUJO,
          "el dibujo de las cartelas no ha cambiado sin decirlo (si has cambiado cómo se ve una plantilla, "
          "sube su número en cartelas.VERSION_DIBUJO; en cualquier caso, pon aquí la huella nueva)")


# ------------------------------------------------------------- 6] el revisor
def prueba_revisor():
    print("\n[6] el revisor: repetidas y texto cambiado (C11)")
    from PIL import Image, ImageDraw                              # noqa: PLC0415
    pr = Proyecto.crear(os.environ["ESTUDIO_PROYECTOS"], "revisor")
    rutas = {}
    for sid, x in (("S001", 40), ("S002", 42), ("S003", 200)):
        img = Image.new("RGB", (300, 300), "white")
        ImageDraw.Draw(img).rectangle((x, 60 if x < 100 else 10, x + 80, 260 if x < 100 else 120), fill="black")
        rutas[sid] = pr.ruta(f"{sid}.png")
        img.save(rutas[sid])
    plan = {"escenas": [{"id": s, "narracion": f"frase {s}", "prompt": "x"} for s in rutas]}
    igual(REV.parecidas(plan, rutas), {"S002": "S001"}, "dos vecinas casi iguales se encuentran sin IA")
    editados = {"escenas": [dict(e, editar_base=True) for e in plan["escenas"]]}
    igual(REV.parecidas(editados, rutas), {}, "las que editan la misma base se parecen a propósito")
    vistas = []
    real = REV.cli_claude.ejecutar

    def simulado(instruccion, **_k):
        vistas.append(instruccion)
        return json.dumps({"planos": [
            {"id": "S001", "veredicto": "bien"}, {"id": "S003", "veredicto": "bien"},
            {"id": "S002", "veredicto": "corregir", "gravedad": "alta", "nota": "otro encuadre", "alcance": "sustituye",
             "problemas": [{"tipo": "repetida", "detalle": "igual que la de al lado"}]}]}), {}
    REV.cli_claude.ejecutar = simulado
    try:
        fichas = REV.revisar(pr, plan, rutas, list(rutas))
    finally:
        REV.cli_claude.ejecutar = real
    ok("se parece mucho a S001" in vistas[0], "y se le dice a quien revisa")
    igual((fichas["S002"]["problemas"][0]["tipo"], fichas["S002"]["gravedad"]), ("repetida", "media"),
          "«repetida» existe y nunca es grave: no se rehace (ni se paga) sola")
    REV.apuntar(pr, plan, fichas)
    igual(REV.sin_revisar(pr, rutas, plan=plan), [], "lo ya mirado no se vuelve a mirar")
    plan["escenas"][2]["narracion"] = "otra frase"
    igual(REV.sin_revisar(pr, rutas, plan=plan), ["S003"], "si cambia su frase, sí")
    estado = REV.leer_estado(pr)
    for ficha in estado["revisadas"].values():
        ficha.pop("texto", None)
    REV.guardar_estado(pr, estado)
    igual(REV.sin_revisar(pr, rutas, plan=plan), [], "lo revisado antes de este cambio no se vuelve a pagar")


# --------------------------------------------------------------- 7] el sonido
def _ff(*orden):
    r = subprocess.run([medios.ffmpeg(), "-y", "-hide_banner", *orden], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-400:]
    return r.stderr


def _nivel(ruta, desde, dura=0.4):
    texto = _ff("-ss", str(desde), "-t", str(dura), "-i", ruta, "-vn", "-af", "volumedetect", "-f", "null", "-")
    return float(re.search(r"mean_volume: (\S+)", texto).group(1))


def _lufs(ruta):
    return float(re.findall(r"I:\s+(\S+) LUFS", _ff("-i", ruta, "-vn", "-af", "ebur128", "-f", "null", "-"))[-1])


def prueba_sonido():
    print("\n[7] el sonido del final (C12, C16, C17)")
    base = os.path.join(CARPETA, "son")
    os.makedirs(base, exist_ok=True)
    voz, tema, salida = (os.path.join(base, n) for n in ("voz.wav", "tema.wav", "o.mp4"))
    clips = []
    for i, color in enumerate(("red", "blue")):
        clips.append(os.path.join(base, f"c{i}.mp4"))
        _ff("-f", "lavfi", "-i", f"color=c={color}:s=320x180:r=12:d=5", "-pix_fmt", "yuv420p", clips[-1])
    _ff("-f", "lavfi", "-i", "sine=300:d=10", "-af", "volume=0.05,tremolo=f=4", voz)
    _ff("-f", "lavfi", "-i", "sine=500:d=60", "-af", "volume=0.5", tema)
    P8._concatenar(clips, salida, voz, 0.0, base, duracion=13.0, musica=tema)
    con_tema = _lufs(salida)
    ok(_nivel(salida, 12.5) < _nivel(salida, 11.5) - 6, "la música suelta se apaga al final, no se corta")
    P8._concatenar(clips, salida, voz, 0.0, base, duracion=13.0)
    ok(abs(_lufs(salida) - con_tema) < 3, f"la voz sola sale al volumen de un vídeo con música ({_lufs(salida)} y {con_tema})")

    banco = sonido.banco
    sonido.banco = lambda *partes: os.path.join(base, "banco", *partes)
    try:
        os.makedirs(sonido.banco("musica"), exist_ok=True)
        tramos = [{"fuente": "propio", "id": i, "titulo": i, "duracion": 60, "fraccion": .5} for i in ("aa", "bb")]
        for t in tramos:
            shutil.copy(tema, sonido.banco("musica", sonido._nombre_de(t)))
        for total in (8, 11):
            cama, _ = sonido.construir_cama({"tramos": tramos}, total, os.path.join(base, "cama.wav"))
            ok(_nivel(cama, total - 2) > -40, f"en un vídeo de {total} s la música automática llega al final")
    finally:
        sonido.banco = banco


# -------------------------------------------------------------- 8] Gráficas
def prueba_graficas():
    print("\n[8] Gráficas (C14, C18)")
    ficha = "Diseño de cocinas en Lima. Atendemos a 50 familias al año. 20 años de experiencia. Precio: 1 299"
    for t in ("Ahorra 50%", "Desde S/ 20", "Garantía de 2 años", "Entrega en 15 días", "2x1 hoy",
              "Nueve de cada diez cocinas", "Garantía de dos años", "Solo 48 horas"):
        ok(E.cifras_que_no_estan(t, ficha), f"no está en la ficha: {t}")
    for t in ("20 años de experiencia", "Más de 50 familias", "Los 3 juegos", "S/ 1299", "Veinte años de experiencia"):
        igual(E.cifras_que_no_estan(t, ficha), [], f"vale: {t}")
    igual(E.cifras_que_no_estan("Desde S/ 1,200 y 10% menos", "cuesta 1200 soles, 10 por ciento menos"), [],
          "la misma cifra escrita de otra forma vale")
    laminas, _ = K.partir("Portada\n\n" + "\n".join(f"- punto {i}" for i in range(6)))
    igual([t["titulo"] for tipo, t in laminas if tipo == "lista"], ["", ""], "sin título, la segunda no se llama «(sigue)»")
    laminas, _ = K.partir("Portada\n\nLa lista\n" + "\n".join(f"- punto {i}" for i in range(6)))
    igual([t["titulo"] for tipo, t in laminas if tipo == "lista"], ["La lista", "La lista (sigue)"], "con título, sí")


# ---------------------------------------------------------- 9] «S/» en la voz
def prueba_simbolos():
    print("\n[9] «S/», «US$» y «°C» en la voz (C15)")
    for t, dicho in (("Cuesta S/ 1,200 o US$ 350.", "Cuesta 1,200 soles o 350 dólares."),
                     ("De S/1 a S/ 2.5 millones.", "De 1 sol a 2.5 millones de soles."),
                     ("-5 °C de noche, 21°C de día.", "-5 grados de noche, 21 grados de día."),
                     ("Desde S/ 50, hoy S/ 500.", "Desde 50 soles, hoy 500 soles.")):
        igual(P4.texto_para_voz(t), dicho, f"«{t}» se dice con palabras")
        lista = pronunciacion.con_simbolos([], [marcas_tts.sanear(t)], "es")
        marcas = [{"w": w, "s": i, "e": i + 1} for i, w in enumerate(dicho.split())]
        igual(" ".join(m["w"] for m in pronunciacion.devolver(marcas, lista)), marcas_tts.limpiar(marcas_tts.sanear(t)),
              "  y las marcas vuelven a lo escrito, palabra por palabra")
    igual(marcas_tts.sanear("Cuesta S/ 20"), "Cuesta <spell>S</spell>/ 20",
          "el texto guardado no cambia: una voz ya grabada no sale «sin grabar»")
    igual(pronunciacion.con_simbolos([], ["It costs S/ 20"], "en"), [], "en otro idioma no se toca")
    igual(P4.texto_para_voz("Xbox Series S"), "Équis Box Series <spell>S</spell>", "una S suelta se deletrea como siempre")


# --------------------------------------------- 10] quitar una insertada
def prueba_insertada(servidor):
    print("\n[10] quitar una imagen insertada (ARB1-N1)")
    pr, es, p = _monta([("B001", "La luz de tu cocina decide cómo te sientes cada mañana. Una sola lámpara en el techo crea sombras duras."),
                        ("B002", "La segunda es la luz de tarea, justo encima de la encimera. La tercera es la luz de ambiente, cálida y baja.")])
    _tanda(pr, es, p)
    ctx = Ctx(pr, es)
    plan = P6.plan_actual(pr, "assets", estado=es)
    escena = next(e for e in plan["escenas"] if len(I.palabras_validas(e)) > 3)
    texto, palabra = P6._texto_clave(escena), I.palabras_validas(escena)[2]
    I.insertar(pr.raiz, texto, 0, palabra, escena["id"], que="detalle", direccion="close-up of the worktop", letra="B")
    igual(len(servidor._insertados_sin_aplicar(ctx, plan)), 1, "apuntada y sin dibujar, sí se dice")
    nueva = escena["id"] + "B"
    pagadas, _r, error = _tanda(pr, es, p, unidades=[f"escena:{nueva}"], solo_pedidas=True)
    igual((pagadas, error), ([nueva], ""), "la insertada se dibuja")
    plan = P6.plan_actual(pr, "assets", estado=es)
    b = next(e for e in plan["escenas"] if e["id"] == nueva)
    Q.quitar(pr.raiz, P6._texto_clave(b), "anterior", nueva)
    _tanda(pr, es, p, solo_cortar=True)
    plan = P6.plan_actual(pr, "assets", estado=es)
    ok(nueva not in [e["id"] for e in plan["escenas"]], "se quita")
    igual(servidor._insertados_sin_aplicar(ctx, plan), [], "y no dice «no llegó a dibujarse»: se puede insertar otra")


# --------------------------------------------- 11] la revisión y el idioma
def prueba_idioma():
    print("\n[11] la revisión de audio en otro idioma (ARB1-N2)")
    tomas, real = [], P4.sintetizar_toma
    P4.sintetizar_toma = lambda *a, **k: (tomas.append(1), real(*a, **k))[1]
    try:
        pr = Proyecto.crear(os.environ["ESTUDIO_PROYECTOS"], "ingles")
        es = Estado(pr)
        es.set_params("brief", {"idioma_salida": "en"})
        es.set_params("guion", {"unidades": {"B001": {"texto": "The light decides how you feel every morning."},
                                             "B002": {"texto": "Three layers of light fix it all."}}})
        r = P4.ejecutar(pr, es.params("voz"))
        es.completar("voz", r)
        antes, firma = len(tomas), es.firma("voz")
        r = P5.ejecutar(pr, {})
        igual((len(tomas) - antes, r["controles"]["idioma"]), (0, "en"), "se da por buena la toma: ninguna más que pagar")
        ok(es.firma("voz") == firma and not (es.params("voz") or {}).get("idioma"), "y no se escribe ningún idioma")
    finally:
        P4.sintetizar_toma = real


# --------------------------------------------------- 12] el vídeo recién hecho
def prueba_recien_hecho(servidor):
    print("\n[12] un vídeo recién hecho no sale obsoleto (D13)")
    pr, es = V.preparar_proyecto()
    ctx = Ctx(pr, es)
    firmas = {paso: es.firma(paso) for paso in ("assets", "render")}
    hechas = {"assets": False, "render": False}
    es.al_dia = lambda paso: hechas.get(paso, True)

    def al_dia(tarea):
        return servidor._esta_al_dia(ctx, {"id": tarea})
    igual([al_dia(t) for t in ("plan_cartelas", "banda_sonora", "efectos")], [False] * 3,
          "con el vídeo por hacer, las tres tareas se intentan")
    hechas.update(assets=True, render=True)
    ok(not al_dia("plan_cartelas"), "sin haber pedido nunca los rótulos, siguen pendientes")
    ctx.bitacora.anotar("plan_cartelas", "assets", {"cartelas": 0, "aplicar": True})
    igual([al_dia(t) for t in ("plan_cartelas", "banda_sonora", "efectos")], [True] * 3,
          "hecho sin rótulos y sin claves de música ni efectos: está al día")
    os.environ["JAMENDO_CLIENT_ID"] = "x"
    ok(not al_dia("banda_sonora"), "con la clave puesta, la música que falta sí se puede poner")
    os.environ.pop("JAMENDO_CLIENT_ID")
    igual({paso: es.firma(paso) for paso in firmas}, firmas, "y no se ha movido ninguna firma")


def _con_servidor():
    import app as servidor                                        # noqa: PLC0415
    servidor.fijar_raiz_proyectos(os.environ["ESTUDIO_PROYECTOS"])
    for prueba in (prueba_planos, prueba_dibujo, prueba_insertada, prueba_recien_hecho):
        _correr(prueba, servidor)


def _correr(prueba, *args):
    try:
        prueba(*args)
    except Exception:                                            # noqa: BLE001
        _cuenta[0] += 1
        _fallos.append(f"{prueba.__name__} lanzó un error")
        print(traceback.format_exc())


def main():
    print("MEDIOS Y LEVES DEL MOTOR (23-12-2026)")
    for prueba in (prueba_parrilla, prueba_exacto, prueba_gente, prueba_revisor, prueba_sonido,
                   prueba_graficas, prueba_simbolos, prueba_idioma, _con_servidor):
        _correr(prueba)
    print("\n" + "=" * 70)
    if _fallos:
        print(f"FALLAN {len(_fallos)} de {_cuenta[0]} comprobaciones:")
        for fallo in _fallos:
            print(f"  - {fallo.splitlines()[0]}")
        return 1
    print(f"MEDIOS MOTOR OK: {_cuenta[0]} comprobaciones pasan")
    return 0


if __name__ == "__main__":
    sys.exit(main())

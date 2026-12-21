"""Rama direccion-al-dia: que una imagen no se pague con la idea de otra frase.

La clase de la sala (C6M01, 21-12-2026) pasó de 30 planos a 71 al cambiar a
«Lo que dice la voz». Pasaron tres cosas, y se pagaron 1,86 $ de imágenes que
no iban con la voz:

  - la dirección de cada plano va por id (S015...), los ids se reutilizan con
    el corte nuevo, y 27 planos pintaron la dirección escrita para OTRA frase
    («la primera capa es la luz general» → «las tres capas encendidas y dos
    taburetes para invitados»);
  - la tarea `direccion` se dio por hecha porque UN plano ya tenía dirección,
    así que los 44 planos nuevos salieron con la línea de su bloque repetida;
  - la 2.5D deformó las caras del plano «tres amigos charlando».

Lo que se comprueba, sin pagar nada y sin llamar a Claude:

  1] `direccion_vigente`: sin `direccion_de` (las de antes) se usa igual; con
     la frase de ese plano, también; con la de otra frase, se descarta;
  2] `_direccion_al_dia`: lo de antes sigue igual (un vídeo hecho no vuelve a
     pedir dirección); una dirección de otra frase o un plano nuevo sin imagen
     y sin dirección la vuelven a pedir;
  3] guardar una dirección apunta la frase para la que se escribió, y quitarla
     quita las dos claves;
  4] `camara.tiene_personas` y la 2.5D: fuera en los planos con gente, salvo si
     ese plano la pidió; las negaciones («no people», «nobody») no cuentan.

    python pasos/prueba_direccion_al_dia.py
"""
import os
import tempfile
os.environ.setdefault("ESTUDIO_SIMULAR", "1")
# los presets de mentira, fuera del banco de verdad
_TMP_PRESETS = tempfile.mkdtemp(prefix="estudio_dad_presets_")
os.environ.setdefault("ESTUDIO_PRESETS", os.path.join(_TMP_PRESETS, "presets.json"))
os.environ.setdefault("ESTUDIO_BANCO_PRESETS", os.path.join(_TMP_PRESETS, "banco"))
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "pasos"))
os.environ.setdefault("ESTUDIO_SIMULAR", "1")

import camara  # noqa: E402
import p6_assets as P6  # noqa: E402

_fallos = []
_cuenta = [0]


def ok(condicion, texto):
    _cuenta[0] += 1
    print(("  ok    " if condicion else "  FALLO ") + texto)
    if not condicion:
        _fallos.append(texto)


def seccion(titulo):
    print(f"\n[{titulo}]")


FRASE = "La primera capa es la luz general: ilumina todo el ambiente de forma pareja."
OTRA = "Funciona mejor si es difusa o indirecta,"
VIEJA = "All three layers turned up to full, two extra stools for guests."


def prueba_direccion_vigente():
    seccion("1] direccion_vigente")
    escena = {"id": "S015", "narracion": FRASE}
    ok(P6.direccion_vigente({"direccion": VIEJA}, escena) == VIEJA,
       "sin direccion_de (las de antes) se usa como siempre")
    ok(P6.direccion_vigente({"direccion": VIEJA, "direccion_de": P6.huella_de_frase(escena)},
                            escena) == VIEJA,
       "con la frase de ese plano se usa")
    ok(P6.direccion_vigente({"direccion": VIEJA,
                             "direccion_de": "  la PRIMERA capa es la luz general: ilumina "
                                             "todo el ambiente de forma pareja.  "}, escena) == VIEJA,
       "mayusculas y espacios no la invalidan")
    ok(P6.direccion_vigente({"direccion": VIEJA, "direccion_de": OTRA.lower()}, escena) == "",
       "escrita para OTRA frase: se descarta (no se paga una imagen de otro momento)")
    ok(P6.direccion_vigente({}, escena) == "", "sin direccion: vacia")
    ok(P6.direccion_vigente({"direccion": VIEJA, "direccion_de": OTRA}, {"id": "S1"}) == VIEJA,
       "un plano sin narracion no puede comparar: se usa")


class _EstadoFalso:
    def __init__(self, unidades, producidas):
        self._p = {"unidades": unidades}
        self._prod = producidas
        self.escrito = None

    def params(self, paso):
        return self._p if paso == "assets" else {}

    def firma(self, paso):
        return "f"

    def unidades_producidas(self, paso):
        return list(self._prod)

    def actualizar_params(self, paso, cambios):
        self.escrito = cambios


class _Ctx:
    _n = [0]

    def __init__(self, estado):
        self.estado = estado
        self.proyecto = type("P", (), {"raiz": "/nonexistent"})()
        _Ctx._n[0] += 1
        self.id = f"falso{_Ctx._n[0]}"


def prueba_al_dia():
    seccion("2] _direccion_al_dia y 3] guardar con su frase")
    try:
        import app  # noqa: PLC0415
    except Exception as fallo:   # noqa: BLE001
        print(f"  (se omite: app.py no se puede importar aqui: {fallo})")
        return
    escenas = [{"id": "S015", "narracion": FRASE}, {"id": "S016", "narracion": OTRA}]
    # EL CORTE QUE VA A RODAR, no el plan guardado: el guardado es el de antes
    # (30 planos), el replanificado el de ahora. Es lo que paso en la clase.
    p6m = app.PASOS_MODULOS.p6_assets
    original = (p6m.plan_actual, p6m.planificar)
    p6m.plan_actual = lambda *a, **k: {"escenas": [{"id": "S015", "narracion": FRASE}]}
    p6m.planificar = lambda *a, **k: {"escenas": escenas}
    try:
        hechas = ["escena:S015", "escena:S016"]
        ctx = _Ctx(_EstadoFalso({}, hechas))
        ok(app._direccion_al_dia(ctx) is False, "sin ninguna direccion: no esta al dia (lo de siempre)")

        ctx = _Ctx(_EstadoFalso({"escena:S015": {"direccion": VIEJA}}, hechas))
        ok(app._direccion_al_dia(ctx) is True,
           "video hecho con direccion de antes en un solo plano: sigue al dia (no se repaga)")

        ctx = _Ctx(_EstadoFalso({"escena:S015": {"direccion": VIEJA}}, ["escena:S015"]))
        ok(app._direccion_al_dia(ctx) is False,
           "un plano nuevo sin imagen y sin direccion: se vuelve a pedir (antes repetia su bloque)")

        ctx = _Ctx(_EstadoFalso({"escena:S015": {"direccion": VIEJA, "direccion_de": OTRA.lower()},
                                 "escena:S016": {"direccion": "a soft glow on the wall"}}, hechas))
        ok(app._direccion_al_dia(ctx) is False,
           "una direccion escrita para otra frase: se vuelve a pedir")

        ctx = _Ctx(_EstadoFalso({"escena:S015": {"direccion": VIEJA,
                                                 "direccion_de": P6.huella_de_frase(escenas[0])},
                                 "escena:S016": {"direccion": "a soft glow on the wall"}}, ["escena:S015"]))
        ok(app._direccion_al_dia(ctx) is True, "todas vigentes: al dia")

        # 3] guardar apunta la frase; quitar quita las dos claves
        estado = _EstadoFalso({"escena:S016": {"direccion": "vieja", "direccion_de": "otra",
                                               "cartela": {"texto": "se queda"}}}, hechas)
        ctx = _Ctx(estado)
        app._guardar_direccion_por_unidad(
            ctx, {"S015": "The round frosted flush-mount glows evenly.", "S016": ""}, escenas)
        bloque = estado.escrito["unidades"]
        ok(bloque["escena:S015"].get("direccion_de") == P6.huella_de_frase(escenas[0]),
           "al guardar se apunta la frase para la que se escribio")
        ok("direccion" not in bloque["escena:S016"] and "direccion_de" not in bloque["escena:S016"],
           "al quitarla se quitan la direccion y su frase")
        ok(bloque["escena:S016"].get("cartela") == {"texto": "se queda"},
           "lo demas de la unidad se conserva (fusiona)")
        ctx = _Ctx(_EstadoFalso({"escena:S015": {"direccion": VIEJA}}, ["escena:S015"]))
        p6m.planificar = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("toma ilegible"))
        ok(app._direccion_al_dia(ctx) is True,
           "si no se puede replanificar se mira el plan guardado (lo de antes)")
        p6m.planificar = lambda *a, **k: {"escenas": escenas}

        # 4] (revision) apuntar la frase solo si cambia el texto: regla 1
        estado = _EstadoFalso({"escena:S015": {"direccion": VIEJA}}, hechas)
        app._guardar_direccion_por_unidad(_Ctx(estado), {"S015": VIEJA}, escenas)
        ok("direccion_de" not in estado.escrito["unidades"]["escena:S015"],
           "un plano de antes con el MISMO texto no recibe la frase (no queda obsoleto)")

        # receta: solo lo que falta, sin borrar lo escrito a mano
        estado = _EstadoFalso({"escena:S015": {"direccion": "a mano"}}, ["escena:S015"])
        app._guardar_direccion_por_unidad(_Ctx(estado), {"S016": "The diffused glow of the frosted flush-mount."}, escenas, conservar=True)
        ok(set(estado.escrito["unidades"]) == {"escena:S016"},
           "con conservar solo se escribe lo pedido: la escrita a mano no se toca")
        ok(app._planos_sin_direccion(_Ctx(estado), escenas) == {"S016"},
           "lo que falta es el plano nuevo sin imagen, no el dibujado")

        # (revision 2) una insertada sin imagen no recibe la de Claude
        esc2 = escenas + [{"id": "S004B", "narracion": "x", "insertada": True,
                           "direccion": "lo pedido al insertarla"}]
        ok(app._planos_sin_direccion(_Ctx(_EstadoFalso({"escena:S015": {"direccion": VIEJA}},
                                                       hechas)), esc2) == set(),
           "una imagen insertada sin pintar conserva lo que se pidio al insertarla")

        # (revision 2) el PUT no vuelve a sellar una direccion vieja que nadie toco
        estado = _EstadoFalso({"escena:S015": {"direccion": VIEJA, "direccion_de": OTRA.lower()}}, hechas)
        app._guardar_direccion_por_unidad(_Ctx(estado), {"S015": VIEJA}, escenas)
        ok(estado.escrito["unidades"]["escena:S015"]["direccion_de"] == OTRA.lower(),
           "reenviar la misma direccion no la da por buena para otra frase")

        # partido o que absorbio a otro: compara con su frase de antes
        partido = {"id": "S004", "narracion": "trozo", "narracion_imagen": FRASE}
        ok(P6.huella_de_frase(partido) == P6.huella_de_frase({"narracion": FRASE}),
           "un plano partido se compara con la frase para la que se dibujo")
    finally:
        p6m.plan_actual, p6m.planificar = original


def prueba_personas():
    seccion("4] la 2.5D no va en planos con personas")
    con = [{"prompt": "Three friends chatting in the living room"},
           {"prompt": "a woman reading under the floor lamp"},
           {"personajes": ["Ana"]},
           {"direccion": "Tres amigos charlando en la sala"},
           {"prompt": "a teacher at the whiteboard"}]
    sin = [{"prompt": "An open book on the seat. No hands, no people."},
           {"prompt": "Calm and ready to welcome guests, nobody there"},
           {"prompt": "the bare bulb centred like a portrait, clear glass"},
           {"prompt": "the room glowing warm, no people anywhere"},
           {"prompt": 'empty kitchen. This shot accompanies the narration line: '
                      '"Muchas personas creen que ahorrar es dificil". nobody there'},
           {"prompt": "clock faces on the wall"},
           {}]
    for e in con:
        ok(camara.tiene_personas(e), f"con gente: {e}")
    for e in sin:
        ok(not camara.tiene_personas(e), f"sin gente: {e}")
    video = {"movimiento": "dinamico", "profundidad": True}
    gente = {"prompt": "Three friends chatting"}
    ok(camara.profundidad_con_personas(video, {}, gente)["profundidad"] is False,
       "plano con gente: sin 2.5D aunque el video la tenga")
    ok(camara.profundidad_con_personas(video, {"profundidad": True}, gente)["profundidad"] is True,
       "si ESE plano la pidio en su diapositiva, la lleva")
    ok(camara.profundidad_con_personas(video, {}, {"prompt": "the bare bulb"})["profundidad"] is True,
       "plano sin gente: la 2.5D del video, como antes")
    ok(camara.profundidad_con_personas({"movimiento": "vivo"}, {}, gente)
       == camara.montaje_del_plano({"movimiento": "vivo"}, {}),
       "video sin 2.5D: el montaje del plano no cambia")


def prueba_sin_personas():
    seccion("5] sin_personas: ni en el tipo de plano ni en el prompt")
    import re  # noqa: PLC0415
    import encuadres  # noqa: PLC0415
    gente = re.compile(r"people|person|figures?\b|hands|portrait|their|them\b", re.I)
    con_gente = [c["id"] for c in encuadres.ESCALERA_FOTO_GENERAL if gente.search(c["encuadre"])]
    ok(len(con_gente) >= 10, f"EL FALLO: {len(con_gente)} de 12 cartas de foto meten personas")
    malas = [c["id"] for c in encuadres.ESCALERA_SIN_GENTE
             if gente.search(c["encuadre"].replace("nobody in the frame", "")
                             .replace("empty of people", ""))]
    ok(not malas, f"la escalera sin gente no nombra a nadie {malas}")
    contraluz = encuadres.POR_ID_SIN_GENTE["sg_contraluz"]["encuadre"]
    ok("a lit lamp" in contraluz and "only if it is daytime" in contraluz,
       "el contraluz sin gente no pide una ventana brillante de noche")
    sorteadas = encuadres.repartir([{"id": f"S{i:03d}"} for i in range(1, 200)], sin_gente=True)
    ok(all(c["id"] != "sg_contraluz" for c in sorteadas.values()),
       "sin gente, el contraluz no sale por sorteo")
    ok(encuadres.carta_de("S001", forzada="sg_contraluz", sin_gente=True)["id"] == "sg_contraluz",
       "pero pedido (direccion o a mano) si")
    ok(encuadres.carta_por_direccion("From low: the four fixtures all on") == "sg_bajo",
       "«From low» es a ras de suelo")
    ok(encuadres.carta_por_direccion("the chair stands as a dark outline against the lit wall")
       == "sg_contraluz", "«dark outline against» es un contraluz")
    frase = P6.frase_de_referencia(2, {"papel": "continuidad", "ruta": "x.png", "mismo_set": True,
                                       "sin_personas": True}, "foto")
    if True:
        ok("lighting" not in frase.split("Everything else")[0] and "which lamps are on" in frase,
           "sin personas: el plano anterior no impone su luz, la decide la descripcion")
    escenas = [{"id": f"S{i:03d}"} for i in range(1, 40)]
    antes = {k: v["id"] for k, v in encuadres.repartir(escenas, modo="foto").items()}
    otra = {k: v["id"] for k, v in encuadres.repartir(escenas, modo="foto").items()}
    ok(antes == otra, "sin el ajuste el reparto es el de siempre (determinista)")
    sg = encuadres.repartir(escenas, modo="foto", sin_gente=True,
                            forzadas={"S003": "foto_g_retrato", "S004": "sg_detalle"})
    ok(all(c["id"].startswith("sg_") for c in sg.values()),
       "con sin_gente todas las cartas son sin gente (una forzada con gente no vale)")
    ok(sg["S004"]["id"] == "sg_detalle", "una forzada sin gente si manda")
    familias = [c["familia"] for c in encuadres.repartir(escenas, modo="foto", sin_gente=True).values()]
    ok(all(familias[i] != familias[i + 1] for i in range(len(familias) - 1)),
       "nunca dos familias seguidas (el ritmo de siempre)")
    # el prompt
    p = {"sin_personas": True}
    esc = [{"id": "S001", "narracion": "hola", "personajes": ["ana"]}]
    P6._asignar_cartas(esc, p)            # noqa: SLF001
    ok(esc[0].get("sin_personas") and esc[0]["carta"].startswith("sg_"),
       "_asignar_cartas con sin_personas reparte la escalera sin gente")
    prompt = P6._prompt_visual(esc[0], {}, {"sets": {}, "componentes": {}}, modo="foto")  # noqa: SLF001
    ok(prompt.endswith(P6.SIN_PERSONAS), "el prompt termina prohibiendo personas, manos y caras")
    ok(esc[0]["personajes"] == [] and "ana" not in prompt,
       "el reparto se quita del plano (ni se cita ni se adjunta su hoja)")
    import tempfile  # noqa: PLC0415
    carpeta = tempfile.mkdtemp()
    refs = []
    for nombre in ("cara_bcd0659802.png", "cuerpos_c849561d5f.png", "interior_bcc1b5b028.png"):
        ruta = os.path.join(carpeta, nombre)
        open(ruta, "wb").close()
        refs.append(ruta)
    vistas = []
    original = P6.moodboard.tile_para
    P6.moodboard.tile_para = lambda escena, rutas, cache: vistas.append(list(rutas)) or None
    imagen_original = P6.medios.motor
    P6.medios.motor = lambda *_a, **_k: type("I", (), {"normalizar": staticmethod(lambda r, c: r)})
    try:
        salida = P6._referencias_estilo({"estilo": {"referencias": refs}}, carpeta,  # noqa: SLF001
                                        {"id": "S1", "sin_personas": True})
    finally:
        P6.moodboard.tile_para = original
        P6.medios.motor = imagen_original
    ok(vistas and all("cara_" not in os.path.basename(r) and "cuerpos_" not in os.path.basename(r)
                      for r in vistas[0]),
       "sin personas: la cara y los cuerpos del estilo no se adjuntan")
    ok(salida and salida[0]["ruta"].endswith("interior_bcc1b5b028.png"),
       "queda la lamina del interior")
    ok(P6._laminas_que_van({"estilo": {"referencias": refs}}, {"sin_personas": True})  # noqa: SLF001
       == ["interior_bcc1b5b028.png"], "la simulacion dice las mismas laminas")
    ok(len(P6._laminas_que_van({"estilo": {"referencias": refs}}, {})) == 3,  # noqa: SLF001
       "sin el param van todas, como siempre")
    reglas = P6.medios.motor("reglas/reglas.py")
    bloque = reglas.bloque_prompt("prompt_imagen", modo="foto", contexto="")
    limpio = P6._sin_reglas_de_personas(bloque, reglas, "foto")  # noqa: SLF001
    ok("REAL PEOPLE" in bloque and "REAL PEOPLE" not in limpio and "HANDS ARE" not in limpio,
       "sin personas: fuera las reglas de gente y de manos")
    ok("skin tones" not in limpio and "NO THIRD-PARTY BRANDING" in limpio,
       "y la luz ya no se expone para la piel; las demas reglas siguen")
    frase = (P6.frase_de_referencia(2, {"papel": "continuidad", "mismo_set": True,
                                                "sin_personas": True}, modo="foto"))
    ok("who is in frame" not in frase and "leave every one of them out" in frase,
       "la continuidad de un video sin personas pide dejar fuera a la gente del plano anterior")
    frase = P6.frase_de_referencia(2, {"papel": "continuidad", "mismo_set": True}, modo="foto")
    ok("who is in frame" in frase, "sin el param, la frase de siempre")
    E = P6.encuadres
    casos = {
        "Seen from above, three lamps lie in an evenly spaced row": "sg_picado",
        "Low view across the oak floor: under the frosted flush-mount": "sg_bajo",
        "Wide from the doorway corner: the slim uplighter": "sg_general",
        "Detail at the foot of the uplighter: its round base": "sg_detalle",
        "Sharp in the foreground, a plain white wall switch": "sg_primer_termino",
        "the plant's leaves silhouetted against the window": "sg_contraluz",
        "Overhead the bare bulb glares from the ceiling centre.": "",
        "the round oak side table top, hit hard from above. Behind it": "",
        "One small point of light trying to cover the whole room": "",
        "Detail at the foot of the uplighter; light bounced from above": "sg_detalle",
    }
    for texto, quiere in casos.items():
        ok(E.carta_por_direccion(texto) == quiere, f"la direccion pide {quiere or 'nada'}: {texto[:30]}")
    ok(E.carta_de("S001", [], 0, "sg_picado", sin_gente=True)["id"] == "sg_picado",
       "la carta pedida por la direccion se respeta en la escalera sin gente")
    escenas = [{"id": "S001", "narracion": "a"}, {"id": "S002", "narracion": "b"}]
    pp = {"sin_personas": True, "estilo": {"modo": "foto"}, "unidades": {
        "escena:S001": {"direccion": "Seen from above, the lamps in a row."},
        "escena:S002": {"direccion": "Wide from the doorway corner.", "carta": "sg_detalle"}}}
    P6._asignar_cartas(escenas, pp)  # noqa: SLF001
    ok(escenas[0]["carta"] == "sg_picado", "el plano toma la carta que dice su direccion")
    ok(escenas[1]["carta"] == "sg_detalle", "una carta puesta a mano sigue mandando")
    luz = P6._prompt_completo({"id": "S1", "prompt": "x", "luz": "night, bare bulb", "sin_personas": True,  # noqa: SLF001
                               "direccion": "The bulb is off."}, [], {"modo": "foto"})
    ok("exactly as it says" in luz and "must not drift" not in luz and "bare bulb" not in luz,
       "sin personas y con direccion: del bloque solo la hora, sin sus lamparas")
    ok(P6.hora_de_la_luz("night, soft ceiling light, warm floor lamp") == "night", "la hora: night")
    ok(P6.hora_de_la_luz("late afternoon golden hour sun through the window plus warm lamps in three layers")
       == "late afternoon golden hour sun through the window", "la hora sin las lamparas")
    luz = P6._prompt_completo({"id": "S1", "prompt": "x", "luz": "night, bare bulb"}, [], {"modo": "foto"})  # noqa: SLF001
    ok("must not drift" in luz, "sin el param, la linea de luz de siempre")
    normal = {"id": "S001", "narracion": "hola", "encuadre": "x", "direccion": "The bulb glows warm."}
    ok(not P6._prompt_visual(dict(normal), {}, {"sets": {}, "componentes": {}}).endswith(  # noqa: SLF001
        P6.SIN_PERSONAS), "sin el ajuste el prompt no cambia")


def prueba_marca_otro_sitio():
    """«EN OTRO SITIO:» calla el sitio del tramo y no llega al generador."""
    esc = {"id": "S061", "direccion": "EN OTRO SITIO: A study with a desk lamp.", "sin_personas": True}
    linea = P6._con_direccion("A living room", esc)  # noqa: SLF001
    ok("EN OTRO SITIO" not in linea and "A study with a desk lamp." in linea,
       "sin personas: la marca se quita y queda la descripcion")
    esc.pop("sin_personas")
    ok("EN OTRO SITIO:" in P6._con_direccion("A living room", esc),  # noqa: SLF001
       "sin el ajuste, el prompt de siempre (regla 1)")


def prueba_parrilla_estilo():
    """«Estilo: <nombre>» en el guion elige el estilo del video (y del piloto)."""
    import parrilla as PAR  # noqa: PLC0415
    guion = ("C01 — Prueba\nUso: exacto\nEstilo: Interiores de noche\n\n"
             "ESCENA 1\nVoz: Hola sala.\nVisual: The empty room.\n")
    leido = PAR.leer_guion(guion)
    ok(leido.get("estilo_pedido") == "Interiores de noche", "«Estilo:» se apunta con su nombre")
    ok("estilo_pedido" not in PAR.leer_guion(guion.replace("Estilo: Interiores de noche\n", "")),
       "sin la linea, nada")
    ok("estilo_pedido" not in PAR.leer_guion(guion.replace(
        "Interiores de noche", "… (opcional: el nombre del estilo)")), "la plantilla sin rellenar no cuenta")
    try:
        import app as servidor  # noqa: PLC0415
    except ImportError as fallo:
        print(f"  (omitida la parte del servidor: falta {fallo.name})")
        return
    estilos = [{"id": "pr1", "nombre": "Interiores de día"}, {"id": "pr2", "nombre": "Interiores de noche"},
               {"id": "pr3", "nombre": "Repetido"}, {"id": "pr4", "nombre": "repetido"}]
    elige = lambda texto: servidor._estilo_del_guion({"leido": {"estilo_pedido": texto}}, estilos)  # noqa: E731,SLF001
    ok(elige("interiores DE NOCHE") == "pr2", "por nombre, sin mirar mayusculas")
    ok(elige("Interiores de dia") == "pr1", "ni tildes")
    ok(elige("pr2") == "pr2", "tambien por id")
    ok(elige("Otro") == "", "un nombre que no existe no elige nada")
    ok(elige("Repetido") == "", "dos estilos con el mismo nombre: no se adivina")
    ok(servidor._estilo_del_guion({"leido": {}}, estilos) == "", "sin la linea, nada")  # noqa: SLF001


def prueba_duplicar_en_su_proyecto():
    """«Duplicar» un estilo deja la copia en el proyecto del original."""
    try:
        import app as servidor  # noqa: PLC0415
    except ImportError as fallo:
        print(f"  (omitida: falta {fallo.name})")
        return
    base = tempfile.mkdtemp(prefix="estudio_dad_dup_")
    servidor.fijar_raiz_proyectos(base)
    cid = servidor.CLIENTES.crear(base, "Diseño")["id"]
    original = servidor._presets().guardar("canal", "Interiores", {"origen": {}})  # noqa: SLF001
    servidor.CLIENTES.asignar(base, original["id"], cid)
    copia = servidor.duplicar_preset_light(original["id"], {"nombre": "Interiores de noche"})
    ok(servidor.CLIENTES.cliente_de(base, copia["preset"]["id"]) == cid,
       "la copia del estilo queda en el proyecto del original")
    suelto = servidor._presets().guardar("canal", "Suelto", {"origen": {}})  # noqa: SLF001
    copia2 = servidor.duplicar_preset_light(suelto["id"], {"nombre": "Suelto 2"})
    ok(not servidor.CLIENTES.cliente_de(base, copia2["preset"]["id"]),
       "y la de un estilo sin proyecto sigue sin proyecto")


def prueba_parrilla_personas():
    """«Personas: no» en el guion de la Parrilla llega al video nuevo."""
    import tempfile  # noqa: PLC0415
    import parrilla as PAR  # noqa: PLC0415
    guion = ("C01 — Prueba\nUso: exacto\nFormato: horizontal\nDuración: 60 s\nPersonas: no\n\n"
             "ESCENA 1\nVoz: Hola sala.\nVisual: The empty room.\n")
    enc = PAR.encargo_de(PAR.leer_guion(guion))
    ok(enc.get("sin_personas") is True, "«Personas: no» viaja en el encargo")
    ok("sin_personas" not in PAR.encargo_de(PAR.leer_guion(guion.replace("Personas: no\n", ""))),
       "sin la linea, el encargo no lleva la clave (regla 1)")
    ok("sin_personas" not in PAR.encargo_de(PAR.leer_guion(guion.replace("Personas: no", "Personas: sí"))),
       "«Personas: sí» no elige nada")
    raro = PAR.encargo_de(PAR.leer_guion(guion.replace("Personas: no", "Personas: quizá")))
    ok("sin_personas" not in raro and any("Personas: quizá" in a for a in raro["avisos"]),
       "un valor que no se entiende avisa y no elige")
    try:
        import app as servidor  # noqa: PLC0415
        from nucleo.proyecto import Proyecto  # noqa: PLC0415
        from nucleo.estado import Estado  # noqa: PLC0415
    except ImportError as fallo:
        print(f"  (omitida la parte del servidor: falta {fallo.name})")
        return
    ok(servidor._piloto_opciones(enc).get("sin_personas") is True,  # noqa: SLF001
       "el piloto pasa «sin personas» al crear el video")
    ok("sin_personas" not in servidor._piloto_opciones({}), "y sin ella no pasa nada")  # noqa: SLF001
    base = tempfile.mkdtemp(prefix="estudio_dad_")
    servidor.fijar_raiz_proyectos(base)
    pid = Proyecto.crear(base, "sin personas").id
    Estado(servidor.contexto(pid).proyecto)
    ctx = servidor.contexto(pid)
    servidor._opciones_al_crear(ctx, "", {"sin_personas": True})  # noqa: SLF001
    ok((ctx.estado.params("assets") or {}).get("sin_personas") is True,
       "al crear, «sin personas» queda en el video")
    pid2 = Proyecto.crear(base, "con personas").id
    Estado(servidor.contexto(pid2).proyecto)
    ctx2 = servidor.contexto(pid2)
    servidor._opciones_al_crear(ctx2, "", {})  # noqa: SLF001
    ok("sin_personas" not in (ctx2.estado.params("assets") or {}),
       "sin elegirlo no se escribe nada (regla 1)")


def prueba_cartela_de_otro_corte():
    """Una cartela decidida sobre otro corte no cae por numero en una frase ajena."""
    seccion("cartelas decididas con otro corte (clase C6M01)")
    bloque = ("El problema no es ese foco: es que sea el único. "
              "Al terminar esta clase sabrás planear la luz.")
    escenas = [
        {"id": "S001", "narracion": "Tienes una sala pequeña."},
        {"id": "S002", "narracion": "Las esquinas quedan oscuras."},
        {"id": "S003", "narracion": "El problema no es ese foco: es que sea el único."},
        {"id": "S004", "narracion": "Al terminar esta clase sabrás planear la luz."},
    ]
    ficha = {"plantilla": "tesis", "datos": {"texto": "Es que sea el único"},
             "ancla": bloque}
    p = {"unidades": {"escena:S002": {"cartela": ficha}}}
    por_texto = P6._cartelas_por_texto(p)  # noqa: SLF001
    ok(P6._ancla_ajena(ficha, escenas[1]), "S002 dice otra cosa: el ancla es ajena")  # noqa: SLF001
    puestas = P6._cartelas_por_inicio(escenas, por_texto, {})  # noqa: SLF001
    ok(list(puestas) == ["S003"], f"va donde empieza su texto (S003): {sorted(puestas)}")
    ok(not P6._ancla_ajena({"plantilla": "tesis"}, escenas[1]),  # noqa: SLF001
       "sin ancla (las de antes) se sigue por numero")
    exacta = dict(ficha, ancla=escenas[2]["narracion"])
    ok(not P6._ancla_ajena(exacta, escenas[2]), "con su misma frase no es ajena")  # noqa: SLF001
    ocupado = P6._cartelas_por_inicio(escenas, por_texto, {"S003": exacta})  # noqa: SLF001
    ok("S003" not in ocupado, "no pisa un plano que ya tiene cartela")
    ya = P6._cartelas_por_inicio(escenas, por_texto, {"S001": ficha})  # noqa: SLF001
    ok(not ya, "una cartela ya colocada no se repite")
    nada = P6._cartelas_por_inicio(  # noqa: SLF001
        [{"id": "S009", "narracion": "Otra cosa."}], por_texto, {})
    ok(not nada, "si su texto ya no se dice en ningun plano, no sale")
    # la revision: plano partido, vecino quitado delante y plano corto
    entero = {"id": "S004", "narracion": "Primera parte. Segunda parte."}
    ok(not P6._ancla_ajena({"plantilla": "tesis", "ancla": "Primera parte."}, entero),  # noqa: SLF001
       "plano partido (insertar): su ancla es parte del plano, no ajena")
    ok(not P6._ancla_ajena({"plantilla": "tesis", "ancla": "Quitada. Propia."},  # noqa: SLF001
                           {"id": "S004", "narracion": "Propia."}),
       "vecino quitado delante: sigue en su plano")
    corto = [{"id": "S000", "narracion": "Pero."},
             {"id": "S001", "narracion": "Otra cosa."},
             {"id": "S005", "narracion": "Pero falta algo importante."},
             {"id": "S006", "narracion": "La luz."}]
    larga = {"plantilla": "tesis", "datos": {"texto": "x"},
             "ancla": "Pero falta algo importante. La luz."}
    sitio = P6._cartelas_por_inicio(  # noqa: SLF001
        corto, {P6._texto_clave({"narracion": larga["ancla"]}): larga}, {})  # noqa: SLF001
    ok(list(sitio) == ["S005"], f"un plano corto («Pero.») no se la queda: {sorted(sitio)}")
    import app as servidor  # noqa: PLC0415
    previa = {"plantilla": "tesis", "datos": {"texto": "x"}, "ancla": "La de antes."}
    ok(servidor._ancla_al_guardar(previa, {"plantilla": "tesis", "datos": {"texto": "x"}},  # noqa: SLF001
                                  "Lo de hoy.") == "La de antes.",
       "volver a guardar la misma cartela conserva su ancla")
    ok(servidor._ancla_al_guardar(previa, {"plantilla": "tesis", "datos": {"texto": "y"}},  # noqa: SLF001
                                  "Lo de hoy.") == "Lo de hoy.",
       "una cartela cambiada se ancla a lo que dice hoy el plano")


def main():
    prueba_direccion_vigente()
    prueba_sin_personas()
    prueba_al_dia()
    prueba_personas()
    prueba_marca_otro_sitio()
    prueba_parrilla_personas()
    prueba_parrilla_estilo()
    prueba_duplicar_en_su_proyecto()
    prueba_cartela_de_otro_corte()
    print(f"\n{_cuenta[0]} comprobaciones, {len(_fallos)} fallos")
    sys.exit(1 if _fallos else 0)


if __name__ == "__main__":
    main()

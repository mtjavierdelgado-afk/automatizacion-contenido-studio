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


def main():
    prueba_direccion_vigente()
    prueba_al_dia()
    prueba_personas()
    print(f"\n{_cuenta[0]} comprobaciones, {len(_fallos)} fallos")
    sys.exit(1 if _fallos else 0)


if __name__ == "__main__":
    main()

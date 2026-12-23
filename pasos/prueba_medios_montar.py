"""Montar es gratis con las imágenes que hay (23-12-2026, pedido del dueño).
Sin pagar ni salir a la red, con el motor de imágenes de mentira:

  1] una imagen vieja se dice con su motivo y montar no la cuenta como gasto;
  2] «darla por buena» la vuelve a sellar sin dejar nada por montar, y la que
     tiene una nota sin aplicar se queda fuera;
  3] con la voz regrabada (y solo con ella) se vuelve a cortar gratis antes de
     montar; si a un plano le falta su imagen se para sin tocar la versión de
     ahora; y con una vieja y una que falta se dibuja solo la que falta;
  4] `sin_dibujar` solo vale en la tanda del MP4 y quita todo lo que dibuja;
  5 a 8] lo mismo con personajes, con todo sucio, con una tanda cortada a medias
     y cuando la voz nueva corre la numeración de los planos.

    python pasos/prueba_medios_montar.py
"""
import contextlib
import copy
import glob
import hashlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import prueba_medios_motor as M  # noqa: E402  (prepara las carpetas temporales)
from prueba_medios_motor import CARPETA, P6, V, Ctx, _monta, _tanda  # noqa: E402

import app as servidor  # noqa: E402

BLOQUES = [("B001", "La luz de tu cocina decide cómo te sientes cada mañana. Una sola lámpara en el techo crea sombras duras."),
           ("B002", "La segunda es la luz de tarea, justo encima de la encimera. La tercera es la luz de ambiente, cálida y baja.")]
_cuenta, _fallos = [0], []


def ok(cond, texto):
    _cuenta[0] += 1
    print(f"  {'ok  ' if cond else 'FALLO'} {texto}")
    if not cond:
        _fallos.append(texto)


def igual(a, b, texto):
    ok(a == b, f"{texto}" + ("" if a == b else f" · {a!r} != {b!r}"))


def _pngs(pr):
    carpeta = os.path.join(pr.ruta_paso("assets", pr.version_activa("assets")), "escenas")
    salida = {}
    for ruta in glob.glob(os.path.join(carpeta, "*.png")):
        with open(ruta, "rb") as fh:
            salida[os.path.basename(ruta)[:-4]] = hashlib.sha1(fh.read()).hexdigest()
    return salida


def _dibujado():
    """Un vídeo con sus imágenes hechas y las capas y el montaje sellados."""
    pr, es, p = _monta(BLOQUES)
    pagadas, _r, error = _tanda(pr, es, p)
    igual((bool(pagadas), error), (True, ""), "se parte de un vídeo con sus imágenes")
    uids = [f"escena:{e['id']}" for e in P6.plan_actual(pr, "assets", estado=es)["escenas"]]
    p["unidades"] = {u: {"direccion": "plano medio de la cocina"} for u in uids}
    es.set_params("assets", p)
    es.adoptar("assets")
    for paso in ("callouts", "render"):
        es.completar(paso, {}, {u: {"hecho": paso} for u in uids})
    ok(es.al_dia("assets") and es.al_dia("render"), "todo al día")
    return pr, es, p, uids


def _ensuciar(es, p, uid):
    p["unidades"][uid] = {"direccion": "otra descripción, con la luz de la tarde"}
    es.set_params("assets", p)


def prueba_viejas_y_buenas():
    print("\n[1] una imagen vieja: su motivo y su precio aparte")
    pr, es, p, uids = _dibujado()
    ctx = Ctx(pr, es)
    guardado = servidor._notas_de_imagenes
    servidor._notas_de_imagenes = lambda _c: []
    try:
        igual(servidor._viejas_con_motivo(ctx), [], "con todo al día, ninguna")
        _ensuciar(es, p, uids[0])
        viejas = servidor._viejas_con_motivo(ctx)
        igual([v["id"] for v in viejas], [uids[0].split(":")[1]], "solo la que ha cambiado")
        ok("lo que se oye es lo mismo" in viejas[0]["motivo"], "y dice que su frase no ha cambiado")
        coste = servidor._coste_sin_dibujar(ctx, {"imagenes": 4, "imagenes_por_generar": 1, "usd_por_generar": 0.05,
                                                  "usd_por_imagen": 0.05, "usd_total": 0.2})
        igual((coste["imagenes_por_generar"], coste["usd_por_generar"], coste["usd_total"]), (0, 0.0, 0.0),
              "montar no la cuenta como gasto")
        igual((coste["viejas"]["imagenes"], coste["viejas"]["usd"]), (1, 0.05), "su precio viaja aparte")

        print("\n[2] «darla por buena»")
        es.set_params("callouts", {"unidades": {uids[1]: {"x": 1}}})
        otras = es.unidades_obsoletas("render")
        ok(uids[1] in otras and uids[0] in otras, "con otro plano de verdad por montar")
        servidor._sellar_como_buenas(ctx, [uids[0].split(":")[1]])
        ok(uids[0] not in es.unidades_obsoletas("assets"), "la imagen ya no está vieja")
        ok(uids[1] in es.unidades_obsoletas("render"), "y lo que faltaba por montar sigue faltando")

        servidor._notas_de_imagenes = lambda _c: [{"plano": uids[2].split(":")[1]}]
        _ensuciar(es, p, uids[2])
        viejas = servidor._viejas_con_motivo(ctx)
        ok(viejas and viejas[0]["nota"] and "nota" in viejas[0]["motivo"], "la que tiene una nota sin aplicar lo dice")
    finally:
        servidor._notas_de_imagenes = guardado

    pr, es, p, uids = _dibujado()
    _ensuciar(es, p, uids[0])
    _tanda(pr, es, p, solo_cortar=True)                 # lo que hace «Montar» antes de las capas
    es.completar("callouts", {}, {uids[0]: {"hecho": "otra vez"}})
    es.completar("render", {}, {uids[0]: {"hecho": "otra vez"}})
    ok(es.al_dia("render") and not es.al_dia("assets"), "un vídeo ya montado con la imagen vieja dentro")
    servidor._sellar_como_buenas(Ctx(pr, es), [uids[0].split(":")[1]])
    ok(es.al_dia("assets") and es.al_dia("callouts") and es.al_dia("render"),
       "al darla por buena sigue montado: no hay que montar otra vez")


def _otra_voz(pr, es, bloques=None, cada=1.07):
    """La voz regrabada: las mismas palabras en otros tiempos (o con otro texto)."""
    guardado = V.BLOQUES_LOCUCION
    V.BLOQUES_LOCUCION = bloques or guardado
    try:
        meta, segundos = V.locucion_falsa()
    finally:
        V.BLOQUES_LOCUCION = guardado
    for ficha, claves in [(p, ("s", "e")) for p in meta["palabras"]] + [(b, ("t_in", "t_out")) for b in meta["bloques"]]:
        for clave in claves:
            ficha[clave] = round(ficha[clave] * cada, 3)
    meta["duracion"] = round(segundos * cada, 3)
    V.medios.escribir_json(os.path.join(pr.ruta_trabajo("voz"), "audio_meta.json"), meta)
    es.set_params("voz", {"voz": "prueba", "modo": "continuo", "velocidad": cada})
    es.completar("voz", {"meta": "audio_meta.json", "duracion": meta["duracion"]})


@contextlib.contextmanager
def _con_motor(pr, es):
    """Los pasos de verdad con el motor de imágenes de mentira.
    -> {"pasadas": [opciones], "pagadas": [...]}"""
    visto = {"pasadas": [], "pagadas": []}
    reales = (servidor._correr_paso, P6._producir_imagen, M.medios.motor("imagen_openai/imagen.py").generar,
              servidor._notas_de_imagenes)

    def correr(avisar, ctx, paso, unidades, opciones=None):
        visto["pasadas"].append(sorted(opciones or {}))
        return reales[0](avisar, ctx, paso, unidades, opciones)
    servidor._correr_paso = correr
    servidor._notas_de_imagenes = lambda _c: []
    P6._producir_imagen, M.medios.motor("imagen_openai/imagen.py").generar = V._motor_de_mentira(visto["pagadas"])
    # la app carga su propia copia de p6 (`pasos.p6_assets`): la misma envoltura
    suyo = servidor.modulo_de("assets")
    producir, suyo._producir_imagen = suyo._producir_imagen, P6._producir_imagen
    try:
        yield visto
    finally:
        suyo._producir_imagen = producir
        (servidor._correr_paso, P6._producir_imagen, M.medios.motor("imagen_openai/imagen.py").generar,
         servidor._notas_de_imagenes) = reales


def _nada(*_a, **_k):
    return None


def _coste(ctx):
    return servidor._coste_sin_dibujar(ctx, servidor._coste_previsto(ctx, ["video", "render"]))


def _borrar(pr, plano):
    for carpeta in (pr.ruta_paso("assets", pr.version_activa("assets")), pr.ruta_trabajo("assets", crear=False)):
        ruta = os.path.join(carpeta, "escenas", f"{plano}.png")
        if os.path.exists(ruta):
            os.remove(ruta)


def prueba_cortar():
    print("\n[3] con la voz regrabada, se vuelve a cortar gratis")
    pr, es, p, uids = _dibujado()
    ctx = Ctx(pr, es)
    with _con_motor(pr, es) as visto:
        antes = _pngs(pr)
        servidor._cortar_sin_dibujar(_nada, ctx)
        igual(visto["pasadas"], [], "con la misma voz no hace nada")
        _otra_voz(pr, es)
        ok(servidor._voz_movida(ctx), "la voz nueva pide volver a cortar")
        igual((_coste(ctx)["faltan"], _coste(ctx)["usd_por_generar"]), (0, 0.0), "y se promete gratis")
        servidor._cortar_sin_dibujar(_nada, ctx)
        igual((len(visto["pasadas"]), visto["pagadas"]), (1, []), "corta una vez, sin pagar ninguna imagen")
        igual(_pngs(pr), antes, "y las imágenes son las mismas")
        ok(not servidor._voz_movida(ctx), "el corte ya es el de la voz de ahora")
        igual(es.unidades_obsoletas("assets"), [], "ninguna queda por actualizar")
        # EL FALLO DEL ÁRBITRO: la primera nota en un plano repagaba todas las demás
        servidor._correr_paso(_nada, ctx, "assets", [uids[0]], {})
        igual((len(visto["pagadas"]), servidor._viejas_con_motivo(ctx)), (1, []),
              "rehacer un plano por su nota paga ese y no deja viejos los demás")
        igual(servidor._plan_de_ejecucion(ctx, "assets", {}), None, "ni la tanda siguiente los pide")

    print("\n[3b] la que ya estaba vieja lo sigue estando")
    pr, es, p, uids = _dibujado()
    ctx = Ctx(pr, es)
    with _con_motor(pr, es) as visto:
        # EN EL ORDEN DE VERDAD: primero se pide el cambio, después se regraba la voz
        _ensuciar(es, p, uids[0])
        igual([v["id"] for v in servidor._viejas_con_motivo(ctx)], [uids[0].split(":")[1]], "hay una vieja")
        _otra_voz(pr, es)
        servidor._cortar_sin_dibujar(_nada, ctx)
        igual((es.unidades_obsoletas("assets"), visto["pagadas"]), ([uids[0]], []), "tras cortar, esa y solo esa")
        _otra_voz(pr, es, cada=1.12)
        servidor._cortar_sin_dibujar(_nada, ctx)
        igual(es.unidades_obsoletas("assets"), [uids[0]], "y con otra voz más, también")

    print("\n[3b2] una vieja, otra voz y una que falta (la tanda de «solo las que faltan»)")
    pr, es, p, uids = _dibujado()
    ctx = Ctx(pr, es)
    with _con_motor(pr, es) as visto:
        _ensuciar(es, p, uids[0])
        _otra_voz(pr, es)
        _borrar(pr, uids[1].split(":")[1])
        _f, args = servidor._que_hace("assets", ctx, {"conservar_viejas": True})
        servidor._correr_paso(_nada, ctx, "assets", args[1], args[2])
        igual((len(visto["pagadas"]), es.unidades_obsoletas("assets")), (1, [uids[0]]), "se paga la que falta y la vieja sigue vieja")

    print("\n[3b3] la voz dice otra frase: se dice antes, y después sale en el aviso")
    pr, es, p, uids = _dibujado()
    ctx = Ctx(pr, es)
    with _con_motor(pr, es) as visto:
        otra = [BLOQUES[0], ("B002", "Pide siempre tres presupuestos por escrito antes de firmar nada. Los electricistas serios te visitan primero.")]
        _otra_voz(pr, es, otra)
        antes = _coste(ctx)
        ok(antes["otra_frase"] and not antes["faltan"], f"se dice antes de montar ({antes['otra_frase']})")
        servidor._cortar_sin_dibujar(_nada, ctx)
        viejas = servidor._viejas_con_motivo(ctx)
        igual([v["id"] for v in viejas], antes["otra_frase"], "y después esos, y solo esos, están en el aviso")
        ok(all("otra frase" in v["motivo"] for v in viejas), "con su motivo")
        igual(visto["pagadas"], [], "sin pagar nada")

    print("\n[3c] si la voz nueva pide un plano que no existe, no se toca nada")
    pr, es, p, uids = _dibujado()
    ctx = Ctx(pr, es)
    with _con_motor(pr, es) as visto:
        mas = BLOQUES + [("B003", "La cuarta luz es la natural y entra por la ventana del fondo cada mañana de verano. "
                                  "Colócate siempre a su lado para cocinar y verás todos los colores como son de verdad.")]
        _otra_voz(pr, es, mas)
        version, coste = pr.version_activa("assets"), _coste(ctx)
        ok(coste["faltan"] > 0 and coste["usd_por_generar"] > 0, f"la pantalla lo dice antes, con su precio ({coste['faltan']})")
        try:
            servidor._cortar_sin_dibujar(_nada, ctx)
            ok(False, "se para")
        except RuntimeError as fallo:
            ok("con la voz de ahora" in str(fallo) and "ni se ha pagado nada" in str(fallo), f"se para y lo dice ({fallo})")
        igual((pr.version_activa("assets"), len(P6.plan_actual(pr, "assets", estado=es)["escenas"]), visto["pagadas"]),
              (version, len(uids), []), "sigue activa la versión de antes, entera")
        ok(es.estado_de("assets") != "error", "y las imágenes no se quedan en error")

    print("\n[3d] otro ritmo sin generar: se monta con el corte que hay")
    pr, es, p, uids = _dibujado()
    ctx = Ctx(pr, es)
    with _con_motor(pr, es) as visto:
        es.set_params("assets", dict(es.params("assets"), min_s=1.0, max_s=2.0))
        ok(es.entradas_movidas("assets") and not servidor._voz_movida(ctx), "el ritmo no es la voz")
        igual(_coste(ctx)["faltan"], 0, "no falta ninguna")
        servidor._cortar_sin_dibujar(_nada, ctx)
        igual(visto["pasadas"], [], "y no se vuelve a cortar")
        _borrar(pr, uids[1].split(":")[1])
        dicho = _coste(ctx)
        _f, args = servidor._que_hace("assets", ctx, {"conservar_viejas": True})
        servidor._correr_paso(_nada, ctx, "assets", args[1], args[2])
        igual(len(visto["pagadas"]), dicho["faltan"], "si además falta una, se paga justo lo que se dijo")
        igual(dicho["usd_por_generar"], round(dicho["faltan"] * dicho["usd_por_imagen"], 3), "con su precio")

    print("\n[3e] una vieja y una que falta: cada una por su lado")
    pr, es, p, uids = _dibujado()
    ctx = Ctx(pr, es)
    with _con_motor(pr, es) as visto:
        _ensuciar(es, p, uids[0])
        falta, vieja = uids[1].split(":")[1], uids[0].split(":")[1]
        _borrar(pr, falta)
        coste = _coste(ctx)
        uno = round(coste["usd_por_imagen"], 3)
        igual((coste["faltan"], coste["usd_por_generar"], coste["viejas"]["imagenes"], coste["viejas"]["usd"]),
              (1, uno, 1, uno), "se cuentan y se cobran por separado")
        try:
            servidor._cortar_sin_dibujar(_nada, ctx)
            ok(False, "sin su imagen no se monta")
        except RuntimeError as fallo:
            ok(falta in str(fallo) and "ni se ha pagado nada" in str(fallo), f"sin su imagen se para y lo dice ({fallo})")
        antes = _pngs(pr)[vieja]
        # como la tanda con «conservar_viejas»
        funcion, args = servidor._que_hace("assets", ctx, {"conservar_viejas": True})
        ok(args[1] is None and args[2]["dejar_viejas"], "la tanda no pide ninguna unidad")
        servidor._correr_paso(_nada, ctx, "assets", args[1], args[2])
        igual((len(visto["pagadas"]), falta in _pngs(pr), _pngs(pr)[vieja] == antes), (1, True, True),
              "se dibuja solo la que falta y la vieja no se toca")
        igual([v["id"] for v in servidor._viejas_con_motivo(ctx)], [vieja], "que sigue diciéndose vieja")
        servidor._sellar_como_buenas(ctx, [vieja])
        ok(es.al_dia("assets"), "y al darla por buena no queda nada por poner al día")


def prueba_hoja():
    print("\n[3g] la hoja de un personaje con un cambio pendiente")
    fichas = {"asset:ana": {"tipo": "reparto", "origen": "conservado"}, "asset:mapa": {"tipo": "mapa"},
              "escena:S001": {"origen": "conservado"}, "escena:S002": {"origen": "conservado"},
              "escena:S003": {"origen": "conservado", "obsoleta": True}, "escena:S004": {"origen": "generada"}}
    quedan = P6._sin_lo_viejo(fichas, ["asset:ana", "escena:S001", "escena:S004"], {"S001": "S002", "S002": "S001"},
                              {"escena:S001", "escena:S002", "escena:S003", "escena:S004"})
    igual(sorted(quedan), ["asset:mapa", "escena:S001", "escena:S004"],
          "ni la hoja ni el dibujo viejo (que ahora es S002) ni el de otra frase se dan por hechos")
    pr, es, _p, _uids = _dibujado()
    guardado = es.unidades_cambiadas
    es.unidades_cambiadas = lambda _paso: ["asset:ana"]
    try:
        _f, args = servidor._que_hace("piezas", Ctx(pr, es), {"conservar_viejas": True})
        igual((args[1], args[2]["dejar_viejas"]), (None, ["asset:ana"]), "y la tarea de los personajes lo sabe")
    finally:
        es.unidades_cambiadas = guardado


MARINEROS = ("B001", "La tripulacion navega de noche hacia el puerto. Los marineros miran el muelle con calma antes de llegar.")
CUARTA = ("B003", "La cuarta luz es la natural y entra por la ventana del fondo cada mañana de verano. "
                  "Colócate siempre a su lado para cocinar y verás todos los colores como son de verdad.")


def _con_reparto(bloque=MARINEROS):
    """El vídeo de `_dibujado` con personajes, cada plano atado a su hoja como en la app."""
    guardado = BLOQUES[0]
    BLOQUES[0] = bloque
    try:
        pr, es, _p, uids = _dibujado()
    finally:
        BLOQUES[0] = guardado
    P6.propagar_dependencias(es, P6.plan_actual(pr, "assets", estado=es)["dependencias"])
    es.adoptar("assets")
    return pr, es, uids, Ctx(pr, es)


def _cambiar(es, uid, **datos):
    p = copy.deepcopy(es.params("assets"))
    p.setdefault("unidades", {}).setdefault(uid, {}).update(datos)
    es.set_params("assets", p)
    P6.propagar_dependencias(es, del_propio_paso=False)      # lo que hace PUT /params


def _pasada(ctx, receta):
    """Personajes y planos, como los corre la tanda."""
    for tarea in ("piezas", "assets"):
        _f, args = servidor._que_hace(tarea, ctx, receta)
        servidor._correr_paso(_nada, ctx, "assets", args[1], args[2])


def _redibujar(ctx):
    """«Redibujar» del aviso, como `_correr_cadena`: corta gratis y pide esas."""
    if ctx.estado.entradas_movidas("assets"):
        servidor._cortar_gratis(_nada, ctx)
    _pasada(ctx, {"redibujar_viejas": servidor._que_se_redibuja(ctx)})


def prueba_personajes():
    print("\n[5] con personajes y la voz regrabada a la vez")
    pr, es, uids, ctx = _con_reparto()
    usa = {u: es.params("assets")["unidades"][u].get("assets") or [] for u in uids}
    hoja, voz = "asset:estibadores", [MARINEROS, BLOQUES[1]]
    with _con_motor(pr, es) as visto:
        _otra_voz(pr, es, voz)
        igual(es.unidades_cambiadas("assets"), [], "la voz sola no hace vieja a ninguna")
        servidor._cortar_sin_dibujar(_nada, ctx)
        ok(es.al_dia("assets"), "montar gratis las deja al día")
        _pasada(ctx, {})
        igual(visto["pagadas"], [], "y la tanda siguiente no paga nada")

        _otra_voz(pr, es, voz, cada=1.09)
        _cambiar(es, uids[2], direccion="otra cosa")
        igual(es.unidades_cambiadas("assets"), [uids[2]], "tocar un plano tras la voz no hace viejos los de los personajes")
        servidor._sellar_como_buenas(ctx, [uids[2].split(":")[1]])

        _cambiar(es, hoja, feedback="con gorra roja")
        suyos = [u for u in uids if hoja in usa[u]]
        _otra_voz(pr, es, voz, cada=1.12)
        igual(es.unidades_cambiadas("assets"), sorted([hoja] + suyos), "cambiar un personaje hace viejos sus planos, y nada más")
        servidor._cortar_sin_dibujar(_nada, ctx)
        igual(es.unidades_obsoletas("assets"), sorted([hoja] + suyos), "montar gratis no da por hecho ese cambio")
        coste = _coste(ctx)
        _redibujar(ctx)
        igual((round(coste["viejas"]["usd"] / coste["usd_por_imagen"]), sorted(visto["pagadas"])),
              (len(suyos) + 1, sorted([hoja.split(":")[1]] + [u.split(":")[1] for u in suyos])),
              "redibujar paga lo que decía: el personaje y sus planos")
        ok(es.al_dia("assets"), "y no queda nada viejo")


def prueba_todo_sucio():
    print("\n[6] con la voz nueva sin montar todavía (todo sucio)")
    pr, es, uids, ctx = _con_reparto(BLOQUES[0])
    with _con_motor(pr, es) as visto:
        _cambiar(es, uids[1], direccion="otra cosa")
        _otra_voz(pr, es)
        coste = _coste(ctx)
        igual([v["id"] for v in coste["viejas"]["planos"]], [uids[1].split(":")[1]], "el aviso sigue diciendo cuál es la vieja")
        _redibujar(ctx)
        igual(visto["pagadas"], [uids[1].split(":")[1]], "redibujar paga esa y solo esa")
        ok(es.al_dia("assets"), "y las demás no quedan pendientes de pago")

    pr, es, uids, ctx = _con_reparto(BLOQUES[0])
    with _con_motor(pr, es) as visto:
        _cambiar(es, uids[1], direccion="otra cosa")
        _otra_voz(pr, es)
        servidor._sellar_como_buenas(ctx, [uids[1].split(":")[1]])
        servidor._cortar_sin_dibujar(_nada, ctx)
        _pasada(ctx, {})
        igual((visto["pagadas"], es.al_dia("assets")), ([], True), "darla por buena tampoco deja nada de pago detrás")

    pr, es, uids, ctx = _con_reparto(BLOQUES[0])
    with _con_motor(pr, es) as visto:
        _cambiar(es, uids[1], direccion="otra cosa")
        _otra_voz(pr, es, [BLOQUES[0], BLOQUES[1], CUARTA])
        coste = _coste(ctx)
        _redibujar(ctx)
        igual((len(visto["pagadas"]), es.al_dia("assets")), (coste["imagenes_por_generar"] + coste["viejas"]["imagenes"], True),
              "redibujar con planos que faltan paga las dos cosas que decía")

    pr, es, uids, ctx = _con_reparto(BLOQUES[0])
    with _con_motor(pr, es) as visto:
        _cambiar(es, uids[0], direccion="otra cosa")
        _otra_voz(pr, es)
        servidor._correr_paso(_nada, ctx, "assets", [uids[2]], {})
        igual(es.unidades_obsoletas("assets"), [uids[0]], "rehacer UNA a mano no deja las demás por pagar, ni tapa la vieja")
        igual(visto["pagadas"], [uids[2].split(":")[1]], "y paga una")

    pr, es, uids, ctx = _con_reparto(BLOQUES[0])
    with _con_motor(pr, es):
        servidor._correr_paso(_nada, ctx, "assets", None, {"solo_cortar": True})
        for registro in es._doc["pasos"]["assets"]["unidades"].values():
            registro.pop("propia", None)                     # un vídeo hecho antes de esta versión
        es._guardar()
        _cambiar(es, uids[1], direccion="otra cosa")
        servidor._correr_paso(_nada, ctx, "assets", [uids[2]], {})
        for registro in es._doc["pasos"]["assets"]["unidades"].values():
            registro.pop("propia", None)
        es._guardar()
        _otra_voz(pr, es)
        igual(es.unidades_cambiadas("assets"), [uids[1]], "en un vídeo de antes también se sabe cuál se había cambiado")


def prueba_lo_que_falta():
    print("\n[7] lo que falta, contado entero")
    pr, es, uids, ctx = _con_reparto(BLOQUES[0])
    with _con_motor(pr, es) as visto:
        _otra_voz(pr, es, [BLOQUES[0], BLOQUES[1],
                           ("B003", MARINEROS[1] + " La tripulacion saluda a los estibadores del muelle y amarra el barco despacio.")])
        dice = _coste(ctx)["imagenes_por_generar"]
        _pasada(ctx, {"conservar_viejas": True})
        igual(dice, len(visto["pagadas"]), "un personaje nuevo entra en el precio")

    pr, es, uids, ctx = _con_reparto(BLOQUES[0])
    with _con_motor(pr, es) as visto:
        _otra_voz(pr, es, [BLOQUES[0], BLOQUES[1], CUARTA])
        ok(_coste(ctx)["faltan"] > 0, "la voz más larga pide planos nuevos")
        reales = P6._planos_repetidos

        def corte(*_a, **_k):
            raise RuntimeError("corte de luz")
        P6._planos_repetidos = corte
        try:
            _pasada(ctx, {"conservar_viejas": True})
        except RuntimeError:
            es.limpiar_marca("assets")
        finally:
            P6._planos_repetidos = reales
        pagadas = len(visto["pagadas"])
        coste = _coste(ctx)
        _pasada(ctx, {"conservar_viejas": True})
        igual((pagadas > 0, coste["faltan"], len(visto["pagadas"])), (True, 0, pagadas),
              "lo pagado en una tanda cortada ni se cobra ni se anuncia otra vez")


def prueba_numeros():
    print("\n[8] la voz nueva corre la numeración: lo pedido va con su frase")
    sin_la_primera = [("B001", "Una sola lámpara en el techo crea sombras duras."), BLOQUES[1]]
    frase = "La segunda es la luz de tarea, justo encima de la encimera."
    pr, es, uids, ctx = _con_reparto(BLOQUES[0])
    with _con_motor(pr, es) as visto:
        _cambiar(es, uids[2], feedback="quiero madera", direccion="la encimera de roble", direccion_de=frase.lower())
        es.set_params("callouts", {"unidades": {uids[2]: {"subtitulo_texto": "La SEGUNDA", "subtitulo_ancla": frase}}})
        _otra_voz(pr, es, sin_la_primera)
        servidor._cortar_sin_dibujar(_nada, ctx)
        suyo, otro = (es.params("assets")["unidades"][u] for u in (uids[1], uids[2]))
        igual((suyo.get("feedback"), suyo.get("direccion")), ("quiero madera", "la encimera de roble"),
              "la nota y la descripción pasan de S003 a S002")
        ok(not otro.get("feedback") and otro.get("direccion") != "la encimera de roble", "y S003, que ya es otra frase, no las hereda")
        igual(es.params("callouts")["unidades"][uids[1]].get("subtitulo_texto"), "La SEGUNDA", "la corrección del subtítulo también")
        igual((es.unidades_obsoletas("assets"), visto["pagadas"]), ([uids[1]], []), "sin pagar, y sigue pendiente solo esa")
        _redibujar(ctx)
        igual((visto["pagadas"], es.unidades_declaradas("assets"), es.al_dia("assets")), (["S002"], uids[:3], True),
              "redibujar hace esa y no deja nada pendiente")

    pr, es, uids, ctx = _con_reparto(BLOQUES[0])
    with _con_motor(pr, es) as visto:
        _cambiar(es, uids[2], feedback="quiero madera")
        antes = copy.deepcopy(es.params("assets")["unidades"])
        _otra_voz(pr, es, sin_la_primera + [CUARTA])
        try:
            servidor._cortar_sin_dibujar(_nada, ctx)
            ok(False, "sin una imagen no se monta")
        except RuntimeError:
            igual(es.params("assets")["unidades"], antes, "si no se puede cortar, lo pedido se queda donde estaba")

    for con_frase in (True, False):
        pr, es, uids, ctx = _con_reparto(BLOQUES[0])
        frases = [P6.huella_de_frase(e) for e in P6.plan_actual(pr, "assets", estado=es)["escenas"]]
        with _con_motor(pr, es):
            for n, uid in enumerate(uids):               # como un vídeo de verdad: cada plano con la suya
                _cambiar(es, uid, direccion=f"descripción {n}", **({"direccion_de": frases[n]} if con_frase else {}))
            es.adoptar("assets")
            _cambiar(es, uids[2], direccion="ENCIMERA DE ROBLE")
            _otra_voz(pr, es, [("B001", "La luz de tu cocina decide cómo te sientes cada mañana."), BLOQUES[1]])
            servidor._cortar_sin_dibujar(_nada, ctx)
            igual([es.params("assets")["unidades"][u].get("direccion") for u in uids[:3]],
                  ["descripción 0", "ENCIMERA DE ROBLE", "descripción 3"],
                  "al quitar una frase de en medio, cada descripción va con la suya" + ("" if con_frase else " (vídeos de antes)"))

    luz, techo = "La luz de tu cocina decide cómo te sientes cada mañana.", "Una sola lámpara en el techo crea sombras duras."
    ambiente = "La tercera es la luz de ambiente, cálida y baja."
    guardado = list(BLOQUES)
    BLOQUES[:] = [("B001", f"{luz} {techo}"), ("B002", f"{luz} {ambiente}")]
    try:
        pr, es, uids, ctx = _con_reparto(BLOQUES[0])
    finally:
        BLOQUES[:] = guardado
    with _con_motor(pr, es) as visto:
        _cambiar(es, uids[2], feedback="quiero madera", direccion="ENCIMERA DE ROBLE")
        _otra_voz(pr, es, [("B001", luz), ("B002", f"{luz} {ambiente}")])
        servidor._cortar_sin_dibujar(_nada, ctx)
        suyo = es.params("assets")["unidades"][uids[1]]
        igual((suyo.get("feedback"), suyo.get("direccion"), es.unidades_obsoletas("assets")),
              ("quiero madera", "ENCIMERA DE ROBLE", [uids[1]]), "con una frase repetida, va con su dibujo y no con el primero que la dice")

    pr, es, uids, ctx = _con_reparto(BLOQUES[0])
    with _con_motor(pr, es):
        _cambiar(es, uids[2], feedback="quiero madera")
        _otra_voz(pr, es, sin_la_primera)
        servidor._corte_en_seco(ctx)                          # ya en memoria: lo que se para es el corte
        copias = {P6, servidor.modulo_de("assets")}
        enteros = {m: m._recolocar_escenas for m in copias}

        def parar(*_a, **_k):
            _cambiar(es, uids[0], direccion="guardada mientras cortaba")
            raise RuntimeError("parado")
        for m in copias:
            m._recolocar_escenas = parar
        try:
            servidor._cortar_gratis(_nada, ctx)
        except RuntimeError:
            es.limpiar_marca("assets")
        finally:
            for m, entero in enteros.items():
                m._recolocar_escenas = entero
        ahora = es.params("assets")["unidades"]
        igual((ahora[uids[0]].get("direccion"), ahora[uids[2]].get("feedback")), ("guardada mientras cortaba", "quiero madera"),
              "al parar el corte se deshace la mudanza, no lo guardado entretanto")

    pr, es, uids, ctx = _con_reparto(BLOQUES[0])
    with _con_motor(pr, es) as visto:
        _cambiar(es, uids[2], direccion="ENCIMERA DE ROBLE")
        _otra_voz(pr, es, sin_la_primera)
        servidor._correr_paso(_nada, ctx, "assets", [uids[2]], {"rehacer": True})
        igual((es.params("assets")["unidades"][uids[1]].get("direccion"), es.unidades_obsoletas("assets")),
              ("ENCIMERA DE ROBLE", [uids[1]]), "rehacer un número con otra voz no da por hecho lo pedido para la frase que tenía")

    pr, es, uids, ctx = _con_reparto(BLOQUES[0])
    with _con_motor(pr, es):
        _cambiar(es, uids[3], feedback="con la nota")
        es.adoptar("assets")
        _otra_voz(pr, es, sin_la_primera)
        servidor._correr_assets_de_tanda(_nada, ctx, [uids[0]], {})
        igual([u for u in uids if (es.params("assets")["unidades"].get(u) or {}).get("feedback")], [uids[2]],
              "y la tanda muda cada nota una sola vez")

    for movida in ("voz", "ritmo"):
        pr, es, uids, ctx = _con_reparto()
        with _con_motor(pr, es) as visto:
            _cambiar(es, uids[3], direccion="otra cosa")
            if movida == "voz":
                _otra_voz(pr, es, [MARINEROS, BLOQUES[1]])
            else:
                es.set_params("assets", dict(es.params("assets"), max_s=9.0))
            servidor._sellar_como_buenas(ctx, [uids[3].split(":")[1]])
            servidor._correr_paso(_nada, ctx, "assets", [uids[2]], {})
            pagadas = len(visto["pagadas"])
            _pasada(ctx, {})
            igual((pagadas, len(visto["pagadas"]), es.al_dia("assets")), (1, 1, True),
                  f"darlas por buenas y rehacer una con {movida} pendiente no deja otras por pagar")

    pr, es, uids, ctx = _con_reparto()
    with _con_motor(pr, es) as visto:
        _cambiar(es, "asset:estibadores", feedback="con gorra roja")
        _otra_voz(pr, es, [("B001", f"{luz} {techo}"), BLOQUES[1]])
        coste = _coste(ctx)
        _redibujar(ctx)
        igual((round(coste["viejas"]["usd"] / coste["usd_por_imagen"]), es.al_dia("assets")), (len(visto["pagadas"]), True),
              "la hoja de un personaje que ya no sale ni se cobra ni queda pendiente")

    otra = [BLOQUES[0], ("B002", "Pide siempre tres presupuestos por escrito antes de firmar nada. Los electricistas serios te visitan primero.")]
    for bloques, texto in ((otra, "con otra frase cambiada"), (sin_la_primera, "si la frase de la vieja ya no se dice")):
        pr, es, uids, ctx = _con_reparto(BLOQUES[0])
        with _con_motor(pr, es) as visto:
            _cambiar(es, uids[0], direccion="otra cosa")
            _cambiar(es, uids[1], direccion="otra cosa")
            _otra_voz(pr, es, bloques)
            coste = _coste(ctx)
            _redibujar(ctx)
            igual(round(coste["viejas"]["usd"] / coste["usd_por_imagen"]), len(visto["pagadas"]), f"redibujar cuesta lo que decía {texto}")

    pr, es, _uids, ctx = _con_reparto()
    with _con_motor(pr, es) as visto:
        _cambiar(es, "asset:estibadores", feedback="con gorra roja")
        servidor._sellar_como_buenas(ctx, [v["id"] for v in servidor._viejas_con_motivo(ctx)])
        ok(es.al_dia("assets"), "dar por buenos los planos de un personaje no deja su hoja pendiente")


def prueba_nada_de_mas():
    print("\n[3f] lo que no es un plano viejo no sale en el aviso")
    pr, es, p, uids = _dibujado()
    ctx = Ctx(pr, es)
    hojas, planos = servidor._hojas_de_reparto, servidor._planos_previstos
    try:
        servidor._hojas_de_reparto = lambda _c, _r=frozenset(): (1, 0)
        coste = _coste(ctx)
        igual((coste["faltan"], coste["viejas"]["imagenes"], coste["usd_por_generar"]), (0, 0, 0.0),
              "la hoja de un personaje sin hacer ni falta ni es vieja")
        servidor._hojas_de_reparto = hojas
        servidor._planos_previstos = lambda _c: {"total": 6, "con_imagen": 6, "origen": "el guion visual aprobado"}
        es.set_params("assets", dict(es.params("assets"), min_s=1.5))
        coste = _coste(ctx)
        igual((coste["faltan"], coste["viejas"]["imagenes"]), (6 - len(uids), 0), "líneas «Visual:» nuevas: faltan, no son viejas")
    finally:
        servidor._hojas_de_reparto, servidor._planos_previstos = hojas, planos


def prueba_tanda():
    print("\n[4] `sin_dibujar`, solo en la tanda del MP4")
    from pasos import recetas  # noqa: PLC0415
    quedan = {t["id"] for t in recetas.TAREAS if t["pestana"] in ("video", "render")} \
        - servidor._sin_de_la_tanda({"tanda": "render", "sin_dibujar": True})
    igual(quedan, {"callouts", "banda_sonora", "efectos", "render"}, "solo quedan las capas, el sonido y el MP4")
    igual(servidor._sin_de_la_tanda({"tanda": "render"}), set(), "sin pedirlo, la tanda es la de siempre")
    for tanda in ("video", "voz", ""):
        try:
            servidor._solo_en_la_del_mp4(tanda)
            ok(False, f"en «{tanda}» se rechaza")
        except servidor.ErrorApi:
            ok(True, f"en «{tanda}» se rechaza")


def main():
    for prueba in (prueba_viejas_y_buenas, prueba_cortar, prueba_hoja, prueba_personajes, prueba_todo_sucio,
                   prueba_lo_que_falta, prueba_numeros, prueba_nada_de_mas, prueba_tanda):
        prueba()
    M.shutil.rmtree(CARPETA, ignore_errors=True)
    print(f"\n{_cuenta[0]} comprobaciones, {len(_fallos)} fallos")
    for f in _fallos:
        print("  -", f)
    return 1 if _fallos else 0


if __name__ == "__main__":
    sys.exit(main())

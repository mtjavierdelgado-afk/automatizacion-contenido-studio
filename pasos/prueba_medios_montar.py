"""Montar es gratis con las imágenes que hay (23-12-2026, pedido del dueño).
Sin pagar ni salir a la red, con el motor de imágenes de mentira:

  1] una imagen vieja se dice con su motivo y montar no la cuenta como gasto;
  2] «darla por buena» la vuelve a sellar sin dejar nada por montar, y la que
     tiene una nota sin aplicar se queda fuera;
  3] con la voz cambiada se vuelve a cortar gratis antes de montar, y si a un
     plano le falta su imagen se para y lo dice;
  4] `sin_dibujar` solo vale en la tanda del MP4 y quita todo lo que dibuja.

    python pasos/prueba_medios_montar.py
"""
import glob
import hashlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import prueba_medios_motor as M  # noqa: E402  (prepara las carpetas temporales)
from prueba_medios_motor import CARPETA, P6, Ctx, _monta, _tanda  # noqa: E402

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
                                                  "usd_total": 0.2})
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


def prueba_cortar():
    print("\n[3] con la voz cambiada, se vuelve a cortar gratis")
    pr, es, p, uids = _dibujado()
    ctx, hechos = Ctx(pr, es), []
    real = servidor._correr_paso
    pagadas = []

    def correr(avisar, c, paso, unidades, opciones):
        hechos.append(dict(opciones))
        n, _r, error = _tanda(pr, es, p, unidades=unidades, **opciones)
        pagadas.extend(n)
        if error:
            raise RuntimeError(error)
    servidor._correr_paso = correr
    try:
        antes = _pngs(pr)
        servidor._cortar_sin_dibujar(lambda *a, **k: None, ctx)
        igual(hechos, [], "con el corte al día no hace nada")
        _ensuciar(es, p, uids[0])
        es.set_params("voz", {"velocidad": 1.1})
        ok(es.entradas_movidas("assets"), "la voz nueva pide volver a cortar")
        servidor._cortar_sin_dibujar(lambda *a, **k: None, ctx)
        igual((hechos, pagadas), ([{"solo_cortar": True}], []), "corta sin pagar ninguna imagen")
        igual(_pngs(pr), antes, "y las imágenes son las mismas")
        ok(not es.entradas_movidas("assets") and uids[0] in es.unidades_obsoletas("assets"),
           "la vieja sigue diciéndose vieja")
        version = pr.ruta_paso("assets", pr.version_activa("assets"))
        falta = uids[1].split(":")[1]
        for carpeta in (version, pr.ruta_trabajo("assets", crear=False)):
            ruta = os.path.join(carpeta, "escenas", f"{falta}.png")
            if os.path.exists(ruta):
                os.remove(ruta)
        try:
            servidor._cortar_sin_dibujar(lambda *a, **k: None, ctx)
            ok(False, "sin su imagen no se monta")
        except RuntimeError as fallo:
            ok(falta in str(fallo) and "ni se ha pagado nada" in str(fallo), f"sin su imagen se para y lo dice ({fallo})")
        coste = servidor._coste_sin_dibujar(ctx, {"imagenes_por_generar": 1, "usd_por_generar": 0.05})
        igual((coste["faltan"], coste["imagenes_por_generar"], "viejas" in coste), (1, 1, False),
              "y la pantalla vuelve a decir su precio")
    finally:
        servidor._correr_paso = real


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
    for prueba in (prueba_viejas_y_buenas, prueba_cortar, prueba_tanda):
        prueba()
    M.shutil.rmtree(CARPETA, ignore_errors=True)
    print(f"\n{_cuenta[0]} comprobaciones, {len(_fallos)} fallos")
    for f in _fallos:
        print("  -", f)
    return 1 if _fallos else 0


if __name__ == "__main__":
    sys.exit(main())

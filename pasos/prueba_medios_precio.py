"""Prueba del precio con personajes (rama medios-22dic, prueba real del 23-12-2026).

Un vídeo con dos personajes adjunta sus hojas en cada plano y además las paga:
prometió 0,28 $ y cobró 0,44 $. El precio de un plano sale ahora de cuántas
imágenes adjuntas va a llevar, y si aún no se sabe quién sale se dice el tope.
"""
import json
import os
import sys
import tempfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "pasos"))
CARPETA = tempfile.mkdtemp(prefix="medios_precio_")
os.environ.setdefault("ESTUDIO_SECRETOS", os.path.join(CARPETA, "secretos"))
os.environ.setdefault("ESTUDIO_AJUSTES", os.path.join(CARPETA, "ajustes.json"))
os.environ.setdefault("ESTUDIO_BITACORA_GLOBAL", os.path.join(CARPETA, "bitacora_global.jsonl"))

import app as servidor  # noqa: E402

_cuenta, _fallos = [0], []


def ok(condicion, texto):
    _cuenta[0] += 1
    print(f"  {'ok   ' if condicion else 'FALLO'} {texto}")
    if not condicion:
        _fallos.append(texto)


def cobros(ruta, muestras, sin_desglosar=0):
    """Un registro global con (usd, adjuntas) por imagen, como los del servidor."""
    with open(ruta, "w", encoding="utf-8") as fh:
        for i, (usd, n) in enumerate(muestras):
            coste = {"via": "tokens", "sin_desglosar": sin_desglosar}
            if n:
                coste["entrada_imagen"] = 704 * n
            fh.write(json.dumps({"proveedor": "openai", "operacion": "imagen", "usd": usd,
                                 "unidad": f"escena:S{i:03d}",
                                 "detalle": {"calidad": "low", "modo": "foto", "coste": coste}}) + "\n")


def prueba_precio():
    print("\n[1] El precio sigue a las imágenes adjuntas")
    aj = servidor.AJUSTES
    ruta = os.path.join(CARPETA, "global.jsonl")
    antes, aj.COSTE.RUTA_GLOBAL = aj.COSTE.RUTA_GLOBAL, ruta
    try:
        cobros(ruta, [(0.0217, 1)] * 63 + [(0.0282, 2)] * 96)
        aj._MEDIDO.update(sello=None)
        ok(aj.usd_por_imagen("low", modo="foto") == 0.0282, "sin saber cuántas lleva, la mediana de siempre")
        uno, tres, cuatro = (aj.usd_por_imagen("low", modo="foto", referencias=n) for n in (1, 3, 4))
        ok(abs(tres - 0.0353) < 0.001 and abs(cuatro - 0.0416) < 0.001,
           f"con 3 y con 4 adjuntas, lo que se cobró de verdad: 0,0353 y 0,0416 ({tres}, {cuatro})")
        ok(uno == 0.0282, "y nunca por debajo del precio de antes")
        ok(json.loads(json.dumps(aj.precio_por_imagen("low", modo="foto", referencias=4)))["usd"] == cuatro,
           "y viaja como un número normal")
        cobros(ruta, [(0.03, 0)] * 30)
        aj._MEDIDO.update(sello=None)
        ok(aj.usd_por_imagen("low", modo="foto", referencias=4) == 0.03,
           "una muestra vieja, sin ese dato, no se mueve")
        cobros(ruta, [(0.0282, 5)] * 30, sin_desglosar=2000)
        aj._MEDIDO.update(sello=None)
        ok(aj.usd_por_imagen("low", modo="foto", referencias=4) == 0.0282,
           "ni una con la entrada sin desglosar, que no dice cuántas llevaba")
    finally:
        aj.COSTE.RUTA_GLOBAL = antes
        aj._MEDIDO.update(sello=None)


def prueba_adjuntas():
    print("\n[2] Cuántas lleva un plano de este vídeo")
    escenas = [{"id": "S001", "set": "salon", "personajes": ["padre", "hijos"]},
               {"id": "S002", "set": "salon", "personajes": ["padre", "hijos"]},
               {"id": "S003", "set": "salon", "personajes": ["padre"], "editar_base": True}]
    refs = servidor._referencias_por_plano({"escenas": escenas})
    ok(abs(refs - (3 + 4 + 3) / 3) < 1e-9, f"la lámina, las hojas y el plano de antes ({refs:.2f})")
    p6 = servidor.PASOS_MODULOS.p6_assets
    reales = p6.rutas_de_bases
    p6.rutas_de_bases = lambda *_a: {"salon": "/x/base.png"}
    try:
        refs = servidor._referencias_por_plano({"escenas": escenas}, {}, _Proyecto())
        ok(abs(refs - (4 + 5 + 3) / 3) < 1e-9, f"con la imagen del espacio, una más en los que no la editan ({refs:.2f})")
    finally:
        p6.rutas_de_bases = reales
    ctx = _Ctx({})
    ok(servidor._con_referencias(ctx, {"escenas": [{"id": "S001", "set": "salon"}]}) == {},
       "sin personajes el precio no cambia")
    ok(servidor._con_referencias(ctx, {}) == {}, "ni sin plan")
    ok(servidor._con_referencias(ctx, {"escenas": [{"id": "S001", "personajes": [{}]}]}) == {},
       "y un plan roto no tumba el precio")


def prueba_corte_de_prueba():
    print("\n[2b] El plan del corte de prueba es el de los ajustes de ahora")
    p6, medios = servidor.PASOS_MODULOS.p6_assets, servidor.PASOS_MODULOS.medios
    meta = os.path.join(CARPETA, "audio_meta.json")
    with open(meta, "w", encoding="utf-8") as fh:
        fh.write("{}")

    def planificar(_proyecto, assets):
        quienes = [] if assets.get("sin_personas") else ["padre", "hijos"]
        return {"escenas": [{"id": "S001", "personajes": quienes}],
                "assets": {f"asset:{q}": {"tipo": "reparto", "nombre": q} for q in quienes}}

    guardado = (p6.planificar, p6.plan_actual, medios.salida_de)
    p6.planificar, p6.plan_actual, medios.salida_de = planificar, lambda *_a, **_k: None, lambda *_a, **_k: meta
    servidor._CORTES_DE_PRUEBA.clear()
    try:
        con, sin = _Ctx({"catalogo": {"a": 1}}), _Ctx({"catalogo": {"a": 1}, "sin_personas": True})
        hojas = [servidor._hojas_de_reparto(c)[0] for c in (con, sin, con, sin)]
        ok(hojas == [2, 0, 2, 0], f"marcar y desmarcar «Sin personas» no deja el plan del otro ({hojas})")
        ok("_plan" not in servidor._planos_cortando_la_voz(con), "y el plan no viaja a la pantalla")
    finally:
        p6.planificar, p6.plan_actual, medios.salida_de = guardado
        servidor._CORTES_DE_PRUEBA.clear()


class _Estado:
    def __init__(self, assets):
        self._assets = assets

    def params(self, paso):
        return self._assets if paso == "assets" else {}

    def firma(self, _paso):
        return "f"

    def estado_de(self, _paso):
        return "listo"

    def al_dia(self, _paso):
        return True

    def entradas_movidas(self, _paso):
        return []


class _Proyecto:
    raiz = CARPETA

    @staticmethod
    def version_activa(_paso):
        return None

    @staticmethod
    def ruta_trabajo(_paso, crear=False):
        return ""


class _Ctx:
    id = "precio"
    proyecto = _Proyecto()

    def __init__(self, assets):
        self.estado = _Estado(assets)


def prueba_cotizador():
    print("\n[3] Lo que se dice antes de pulsar")
    p6, aj = servidor.PASOS_MODULOS.p6_assets, servidor.AJUSTES
    hay = {}
    dobles = {(servidor, "_corte_de_prueba"): lambda _c: {"_plan": hay.get("plan")},
              (servidor, "_planos_previstos"): lambda _c: {"total": 10, "con_imagen": 10, "origen": "x"},
              (servidor, "_unidades_que_rehara"): lambda _c, _m="pendientes": frozenset(),
              (servidor, "_imagenes_ya_generadas"): lambda *_a: 0,
              (servidor, "imagenes_en_otra_calidad"): lambda *_a: None,
              (p6, "plan_actual"): lambda *_a, **_k: None,
              (aj, "precio_por_imagen"): lambda _c, tamano="", modo=None, referencias=None: {
                  "usd": round(0.0282 + ((referencias or 2) - 2) * 0.0068, 4), "fuente": "prueba"}}
    guardado = {k: getattr(*k) for k in dobles}
    for (donde, nombre), doble in dobles.items():
        setattr(donde, nombre, doble)
    try:
        def coste(assets, plan=None):
            hay["plan"] = plan
            return servidor._coste_previsto(_Ctx(assets), ["video"])

        gente = {"escenas": [{"id": f"S{i:03d}", "set": "salon", "personajes": ["padre", "hijos"]}
                             for i in range(1, 11)],
                 "assets": {"asset:padre": {"tipo": "reparto", "nombre": "padre"},
                            "asset:hijos": {"tipo": "reparto", "nombre": "hijos"}}}
        c = coste({"catalogo": {"reparto": {"padre": {}, "hijos": {}}}}, gente)
        ok(c["hojas_reparto"] == 2 and c["imagenes_por_generar"] == 12,
           f"las hojas de los personajes se cuentan antes de la primera tanda ({c['imagenes_por_generar']})")
        ok(0.435 <= c["usd_por_generar"] <= 0.435 * 1.2,
           f"y el precio cubre lo que se cobró de verdad, 0,435 $ ({c['usd_por_generar']})")
        ok("usd_con_personajes" not in c, "sabiendo quién sale no hace falta un tope")
        c = coste({})
        ok(c["usd_por_generar"] == 0.282 and c.get("usd_con_personajes", 0) >= 0.435,
           f"sin saber quién sale: 0,28 $, y {c.get('usd_con_personajes')} con dos personajes")
        ok("usd_con_personajes" not in coste({"sin_personas": True}), "un vídeo «Sin personas» no lo dice")
    finally:
        for (donde, nombre), real in guardado.items():
            setattr(donde, nombre, real)


def prueba_tope_del_piloto():
    print("\n[4] El tope del piloto cuenta con que salga gente si aún no se sabe")
    guardado = {n: getattr(servidor, n) for n in ("_coste_previsto", "_piloto_usd_portada_pendiente", "_piloto_gastado")}
    servidor._piloto_usd_portada_pendiente = lambda *_a: 0.0
    servidor._piloto_gastado = lambda _c: 0.0

    def para(coste, tope):
        servidor._coste_previsto = lambda *_a: coste
        try:
            servidor._piloto_tope_antes_de_dibujar(None, "", "", {"tope_usd": tope})
            return ""
        except servidor._PilotoPara as fallo:
            return str(fallo)

    try:
        coste = {"usd_por_generar": 0.28, "usd_con_personajes": 0.50}
        ok("0,50 $ si salen personajes" in para(coste, 0.40), "0,28 $ que pueden ser 0,50 $: con tope de 0,40 $ se para y lo dice")
        ok(not para(coste, 0.60), "con tope de 0,60 $ sigue")
        ok(not para({"usd_por_generar": 0.28}, 0.40), "y sabiendo que no sale nadie, también")
    finally:
        for nombre, real in guardado.items():
            setattr(servidor, nombre, real)


def prueba_lineas_de_la_parrilla():
    """D17 y D18 (23-12-2026): 5 líneas «Visual:», 30 s, y se cotizaban 15 imágenes."""
    print("\n[5] Sin guion aún, se cuentan las líneas «Visual:» de la Parrilla")
    p6 = servidor.PASOS_MODULOS.p6_assets
    escenas = [{"voz": f"Frase {i}.", "visual": [f"Plano {i}"]} for i in range(5)]
    params = {"imagenes": "guion", "min_s": 1.5, "max_s": 5,
              "guion_visual": {"origen": "parrilla", "planos": [], "aprobado": False, "visuales": escenas}}
    bloques = []
    dobles = {(servidor, "_bloques_del_guion"): lambda _c: bloques,
              (servidor, "_planos_cortando_la_voz"): lambda _c: None,
              (servidor.PASOS_MODULOS.comun, "leer_salida"): lambda *_a, **_k: {"duracion_objetivo_s": 30},
              (p6, "plan_actual"): lambda *_a, **_k: None}
    guardado = {k: getattr(*k) for k in dobles}
    for (donde, nombre), doble in dobles.items():
        setattr(donde, nombre, doble)
    try:
        hay = servidor._planos_previstos(_Ctx(params))
        ok(hay["con_imagen"] == 5, f"5 líneas son 5 imágenes, no las 15 de la duración ({hay})")
        voz = servidor._planos_previstos(_Ctx(dict(params, imagenes="voz")))
        ok(voz["con_imagen"] == 15, f"si las imágenes siguen la voz, la cuenta de siempre ({voz['con_imagen']})")
        claude = dict(params, guion_visual=dict(params["guion_visual"], origen="claude"))
        ok(servidor._planos_previstos(_Ctx(claude))["con_imagen"] == 15, "sin líneas de la Parrilla, también")
        bloques.append({"id": "B01", "texto": "Otra cosa que no casa."})
        ok(servidor._lineas_de_la_parrilla(_Ctx(params)) == 0, "con el guion escrito ya no se adelanta nada")
    finally:
        for (donde, nombre), real in guardado.items():
            setattr(donde, nombre, real)


def main():
    prueba_precio()
    prueba_adjuntas()
    prueba_corte_de_prueba()
    prueba_cotizador()
    prueba_tope_del_piloto()
    prueba_lineas_de_la_parrilla()
    print()
    if _fallos:
        print(f"FALLAN {len(_fallos)} de {_cuenta[0]} comprobaciones: " + "; ".join(_fallos))
        return 1
    print(f"MEDIOS PRECIO OK: {_cuenta[0]} comprobaciones pasan")
    return 0


if __name__ == "__main__":
    sys.exit(main())

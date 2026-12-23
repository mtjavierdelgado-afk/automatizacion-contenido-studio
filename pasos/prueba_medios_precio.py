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


def cobros(ruta, muestras):
    """Un registro global con (usd, adjuntas) por imagen, como los del servidor."""
    with open(ruta, "w", encoding="utf-8") as fh:
        for i, (usd, n) in enumerate(muestras):
            coste = {"via": "tokens"}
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
        uno, cuatro = (aj.usd_por_imagen("low", modo="foto", referencias=n) for n in (1, 4))
        ok(abs(uno - 0.0217) < 0.001 and abs(cuatro - 0.0416) < 0.001,
           f"con 1 y con 4 adjuntas, lo que se cobró de verdad: 0,0217 y 0,0416 ({uno}, {cuatro})")
        ok(json.loads(json.dumps(aj.precio_por_imagen("low", modo="foto", referencias=4)))["usd"] == cuatro,
           "y viaja como un número normal")
        cobros(ruta, [(0.03, 0)] * 30)
        aj._MEDIDO.update(sello=None)
        ok(aj.usd_por_imagen("low", modo="foto", referencias=4) == 0.03,
           "una muestra vieja, sin ese dato, no se mueve")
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
    ok(servidor._con_referencias({"escenas": [{"id": "S001", "set": "salon"}]}) == {},
       "sin personajes el precio no cambia")
    ok(servidor._con_referencias({}) == {} and servidor._con_referencias(None) == {}, "ni sin plan")


class _Estado:
    def __init__(self, assets):
        self._assets = assets

    def params(self, paso):
        return self._assets if paso == "assets" else {}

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
    dobles = {(servidor, "_planos_cortando_la_voz"): lambda _c: {"total": 10, "con_imagen": 10, "origen": "x"},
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
            servidor._PLAN_DE_PRUEBA.clear()
            if plan:
                servidor._PLAN_DE_PRUEBA[CARPETA] = plan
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
           f"sin saber quién sale: 0,28 $, y hasta {c.get('usd_con_personajes')} si salen personajes")
        ok("usd_con_personajes" not in coste({"sin_personas": True}), "un vídeo «Sin personas» no lo dice")
    finally:
        for (donde, nombre), real in guardado.items():
            setattr(donde, nombre, real)
        servidor._PLAN_DE_PRUEBA.clear()


def main():
    prueba_precio()
    prueba_adjuntas()
    prueba_cotizador()
    print()
    if _fallos:
        print(f"FALLAN {len(_fallos)} de {_cuenta[0]} comprobaciones: " + "; ".join(_fallos))
        return 1
    print(f"MEDIOS PRECIO OK: {_cuenta[0]} comprobaciones pasan")
    return 0


if __name__ == "__main__":
    sys.exit(main())

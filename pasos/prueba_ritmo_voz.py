"""Pruebas de la velocidad «energica» y de la voz de la muestra (`ritmo_voz`).

Sin red y sin gastar: la toma es sintetica, con tonos donde hay palabra.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pasos import cadencia, p4_voz, ritmo_voz            # noqa: E402

BIEN, MAL = [], []
SR = 44100


def ok(cosa, que):
    (BIEN if cosa else MAL).append(que)
    print(("  ok    " if cosa else "  FALLO ") + que)


def lanza(fn):
    try:
        fn()
    except Exception:                                       # noqa: BLE001
        return True
    return False


def toma(palabras_s, huecos):
    """Un wav con un tono por palabra y silencio de verdad en los huecos."""
    piezas, marcas, t = [np.zeros(int(.1 * SR))], [], .1
    for i, hueco in enumerate(huecos + [.1]):
        n = int(palabras_s * SR)
        piezas += [.3 * np.sin(2 * np.pi * 220 * np.arange(n) / SR), np.zeros(int(hueco * SR))]
        marcas.append({"w": f"palabra{i}", "s": round(t, 3), "e": round(t + palabras_s, 3)})
        t += palabras_s + hueco
    pcm = (np.concatenate(piezas) * 32767).astype("<i2").tobytes()
    return p4_voz.motor.wav_desde_pcm(pcm), len(pcm) / (SR * 2), marcas


def suena(wav, segundo):
    x = np.frombuffer(p4_voz.motor._pcm_de_wav(wav), dtype="<i2") / 32768.0
    i = int(segundo * SR)
    return float(np.sqrt(np.mean(x[max(0, i - 200):i + 200] ** 2))) > .05


def probar_mandos():
    cfg = p4_voz.resolver_params({"modelo": "sonic-3.6", "velocidad": "energica",
                                  "emociones": ["determination"], "voz_id": "x"})
    ok(cfg["generation_config"] == {"speed": 1.25, "emotion": "determined"},
       "a Cartesia le llega la muestra: speed 1.25 y «determined»")
    ok(cfg["controles_por"] == "generation_config", "sonic-3.6 usa generation_config")
    ok(cfg["experimental_controls"] == {"speed": "fast"},
       "sonic-2 no recibe ni una velocidad ni una emocion que no conoce")
    ok(p4_voz.resolver_params({"voz_id": "x"})["modelo"] == "sonic-3.5",
       "el modelo de quien no lo fijo sigue siendo el de siempre")
    ok(lanza(lambda: p4_voz.normalizar_velocidad("rapidisima"))
       and lanza(lambda: p4_voz.normalizar_emociones(["furia"])),
       "lo que no existe se sigue rechazando")
    ok("energica" not in p4_voz.VELOCIDADES and "determination" not in p4_voz.EMOCIONES,
       "«describir la voz» no las propone: se eligen a mano")
    normal, rapida = cadencia.cadencia_escrita("es"), cadencia.cadencia_de("es", "energica")[0]
    ok(rapida > normal, "el guion cuenta con que habla mas rapido")


def probar_ritmo():
    huecos = [.1, .8, .1, 1.0, .1, .1, .7]
    texto = " ".join(f"palabra{i}" for i in range(8))
    original = toma(.3, huecos)
    wav, dura, marcas = ritmo_voz.aplicar(original, texto, {"velocidad": "energica"}, p4_voz.motor)
    ok(dura < original[1] - 1.5, f"los silencios largos se recortan ({original[1]:.2f} -> {dura:.2f} s)")
    ok(all(b["s"] - a["e"] < .28 for a, b in zip(marcas, marcas[1:])),
       "ningun hueco pasa del cuarto de segundo")
    ok([m["w"] for m in marcas] == [m["w"] for m in original[2]], "no se pierde ni una palabra")
    ok(all(suena(wav, (m["s"] + m["e"]) / 2) for m in marcas)
       and not any(suena(wav, (a["e"] + b["s"]) / 2) for a, b in zip(marcas, marcas[1:])
                   if b["s"] - a["e"] > .15),
       "cada marca cae sobre su palabra y cada hueco sobre silencio")
    ok(abs(len(p4_voz.motor._pcm_de_wav(wav)) / (SR * 2) - dura) < .001,
       "la duracion que se dice es la del audio")

    con_pausa = texto.replace("palabra3 ", 'palabra3 <break time="900ms"/> ')
    _w, _d, m = ritmo_voz.aplicar(original, con_pausa, {"velocidad": "energica"}, p4_voz.motor)
    ok(m[4]["s"] - m[3]["e"] > .7, "la pausa que pide el guion con <break> se respeta")
    ok(m[2]["s"] - m[1]["e"] < .28, "y los demas silencios se recortan igual")

    # Cartesia une dos parejas de palabras y el guion lleva rayas sueltas
    w0, d0, m0 = original
    unidas = ([dict(m0[0], w="palabra0palabra1", e=m0[1]["e"]), m0[2],
               m0[3]] + m0[4:])
    raro = con_pausa.replace("palabra1 ", "palabra1 — … — ")
    _w, _d, m = ritmo_voz.aplicar((w0, d0, unidas), raro, {"velocidad": "energica"}, p4_voz.motor)
    ok(m[3]["s"] - m[2]["e"] > .7, "y tambien si las marcas y el guion no cuentan igual")

    # con diez veces mas texto que audio el ritmo no se dispara
    _w, d2, _m = ritmo_voz.aplicar(original, "x" * 2000, {"velocidad": "energica"}, p4_voz.motor)
    ok(d2 / dura < 1.35, "el estiron tiene tope")


def probar_que_no_rompe():
    original = toma(.3, [.8, .8])
    for velocidad in ("fastest", "normal", None, 0.5):
        ok(ritmo_voz.aplicar(original, "a b c", {"velocidad": velocidad}, p4_voz.motor) is original,
           f"con velocidad {velocidad!r} la toma sale identica")
    avisos, antes = [], ritmo_voz._estirar

    def rota(*_a):
        raise RuntimeError("sin ffmpeg")
    def parado(*_a):
        raise RuntimeError("Cancelado")
    ritmo_voz._estirar = rota
    try:
        ok(ritmo_voz.aplicar(original, "a b c", {"velocidad": "energica"}, p4_voz.motor, parado)
           == original, "«Parar» en ese momento no pierde una toma que ya esta cobrada")
        salida = ritmo_voz.aplicar(original, "a b c", {"velocidad": "energica"}, p4_voz.motor,
                                   lambda _v, m="": avisos.append(m))
    finally:
        ritmo_voz._estirar = antes
    ok(salida == original and avisos and "AVISO" in avisos[0],
       "si el ajuste falla, la toma pagada se conserva y se dice")


def probar_la_cadencia_no_se_contagia():
    de_antes = cadencia.estadisticas.historial
    ficha = lambda vel, val: {"tamano": 200, "idioma": "es", "detalle": {   # noqa: E731
        "cadencia_palabras_s": val, "velocidad": vel, "voz_id": "x"}}
    try:
        cadencia.estadisticas.historial = lambda *_a, **_k: [ficha("normal", 1.9)] * 3
        base = cadencia.cadencia_medida("es", "x")
        cadencia.estadisticas.historial = lambda *_a, **_k: (
            [ficha("normal", 1.9)] * 3 + [ficha("energica", 3.4)] * 9)
        ok(cadencia.cadencia_medida("es", "x") == base == 1.9,
           "las tomas a ritmo igualado no cambian lo que se estima a otras velocidades")
    finally:
        cadencia.estadisticas.historial = de_antes


class _Estado:
    def __init__(self, params):
        self.datos = params

    def params(self, paso):
        return self.datos.get(paso) or {}

    def actualizar_params(self, paso, valores):
        self.datos.setdefault(paso, {}).update(valores)


def probar_un_video_con_esta_voz():
    """24-12-2026: guardar la voz de un video daba 400 (el modelo se miraba como
    si fuera de Claude) y un corto nacia con el doble de pausa que su estilo."""
    import tempfile
    from types import SimpleNamespace as N
    carpeta = tempfile.mkdtemp(prefix="ritmo_voz_")
    for clave, nombre in (("ESTUDIO_SECRETOS", "secretos"), ("ESTUDIO_AJUSTES", "ajustes.json"),
                          ("ESTUDIO_BITACORA_GLOBAL", "bitacora.jsonl")):
        os.environ[clave] = os.path.join(carpeta, nombre)
    import app as servidor

    def ctx(voz):
        return N(estado=_Estado({"voz": voz, "assets": {"max_s": 9}}), bitacora=N(anotar=lambda *_a: None),
                 proyecto=N(config={}, guardar_config=lambda: None))
    ok(not lanza(lambda: servidor._validar_params("voz", {"modelo": "sonic-3.6"}, ctx({}))),
       "un video puede guardar el modelo de voz sonic-3.6")
    ok(lanza(lambda: servidor._validar_params("voz", {"modelo": "opus"}, ctx({}))),
       "un modelo que no es de voz se rechaza en la voz")
    ok(lanza(lambda: servidor._validar_params("guion", {"modelo": "sonic-3.6"}, ctx({}))),
       "y en el guion se siguen exigiendo los de Claude")

    def aire(voz):
        c = ctx(voz)
        servidor._montaje_al_crear(c, {"duracion_objetivo_s": 30},
                                   {"montaje": None, "transiciones": None, "ritmo": None})
        return c.estado.params("voz").get("hueco_minimo")
    ok(aire({"velocidad": "energica", "hueco_minimo": 0.35}) == 0.35,
       "un corto con la voz energica conserva las pausas de su estilo")
    ok(aire({"velocidad": "fastest", "hueco_minimo": 1.0}) == 0.7
       and aire({"velocidad": "fastest", "hueco_minimo": 0.35}) == 0.7,
       "con las demas velocidades, el aire del ritmo rapido, como siempre")


if __name__ == "__main__":
    for prueba in (probar_mandos, probar_ritmo, probar_que_no_rompe,
                   probar_la_cadencia_no_se_contagia, probar_un_video_con_esta_voz):
        print(f"\n[ritmo_voz] {prueba.__name__}")
        prueba()
    print(f"\n{len(BIEN) + len(MAL)} comprobaciones, {len(MAL)} fallos")
    sys.exit(1 if MAL else 0)

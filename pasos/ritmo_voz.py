"""EL RITMO PAREJO de la velocidad «energica»: la toma, a unos 18 caracteres/s.

POR QUE EXISTE. El dueño eligio (23-12-2026) para todas sus marcas la voz de la
clase de luz: sonic-3.6, speed 1.25, «determined» y, DESPUES de la sintesis, los
silencios recortados y el ritmo igualado. Los mandos de Cartesia solos no la
reproducen: la misma peticion sale unas veces a 15 caracteres/s y otras a 18.

QUE HACE, sobre la toma ya grabada (no vuelve a llamar a nadie):
  1. ningun silencio de dentro dura mas de HUECO_MAX_S, salvo las pausas que el
     guion pide con <break>;
  2. el ritmo se acerca a CARACTERES_S estirando o apretando el tiempo sin tocar
     el tono (rubberband; atempo si ese ffmpeg no lo trae).
Las marcas de palabra se mudan con el audio: el montaje se corta contra ellas.

NUNCA LANZA. La toma ya esta pagada: si algo falla sale tal cual llego, y se dice.
"""
import re
import subprocess

import numpy as np

try:
    from . import marcas_tts, medios
except ImportError:  # ejecutado con la carpeta pasos directamente en sys.path
    import marcas_tts
    import medios

#: La velocidad que lo activa. Las demas no pasan por aqui.
VELOCIDAD = "energica"
CARACTERES_S = 18.0
HUECO_MAX_S = 0.24
#: Cuanto se deja mover el tiempo: mas alla se oye el estiron.
TEMPO_MIN, TEMPO_MAX = 0.94, 1.24
#: Nivel (RMS en 20 ms, de 0 a 1) por debajo del cual hay silencio.
UMBRAL = 0.006
_FUNDIDO = 200                       # muestras a cada lado de un empalme
_BREAK = re.compile(r"<break\b[^>]*>", re.I)


def _pausas_escritas(texto):
    """Cuantas palabras se han dicho antes de cada <break> del texto."""
    trozos = _BREAK.split(str(texto or ""))
    cuenta, salida = 0, []
    for trozo in trozos[:-1]:
        cuenta += len(marcas_tts.limpiar(trozo).split())
        salida.append(cuenta)
    return salida


def _que_se_queda(x, sr, protegidos):
    """Mascara de muestras que se quedan, con los silencios largos recortados."""
    ventana = max(1, int(sr * 0.02))
    # sumas acumuladas y no np.convolve: una toma de diez minutos son 26 millones
    suma = np.concatenate(([0.0], np.cumsum(np.square(x, dtype=np.float64))))
    i = np.arange(len(x))
    a = np.maximum(0, i - ventana // 2)
    b = np.minimum(len(x), i + ventana // 2 + 1)
    callado = (suma[b] - suma[a]) / ventana < UMBRAL ** 2
    bordes = np.flatnonzero(np.diff(np.concatenate(([0], callado.astype(np.int8), [0]))))
    queda = np.ones(len(x), bool)
    lado = int(HUECO_MAX_S * sr / 2)
    for desde, hasta in bordes.reshape(-1, 2):
        if hasta - desde <= 2 * lado:
            continue
        if any(ini < hasta / sr and fin > desde / sr for ini, fin in protegidos):
            continue
        queda[desde + lado:hasta - lado] = False
    return queda


def _estirar(pcm, sr, tempo):
    """El mismo audio, `tempo` veces mas rapido y con su tono."""
    fallo = ""
    for filtro in (f"rubberband=tempo={tempo:.5f}:formant=preserved:pitchq=quality",
                   f"atempo={tempo:.5f}"):
        hecho = subprocess.run(
            [medios.ffmpeg(), "-v", "error", "-f", "s16le", "-ar", str(sr), "-ac", "1",
             "-i", "pipe:0", "-af", filtro, "-f", "s16le", "-ar", str(sr), "-ac", "1",
             "pipe:1"], input=pcm, capture_output=True, timeout=300)
        esperado = len(pcm) / tempo
        if hecho.returncode == 0 and abs(len(hecho.stdout) - esperado) < 0.03 * esperado + sr:
            return hecho.stdout[:len(hecho.stdout) & ~1]
        fallo = hecho.stderr.decode("utf-8", "replace")[:200]
    raise RuntimeError(f"ffmpeg no ha podido igualar el ritmo: {fallo}")


def igualar(pcm, sr, palabras, texto):
    """(pcm nuevo, palabras con sus tiempos nuevos). Lanza si algo no cuadra."""
    crudo = np.frombuffer(pcm[:len(pcm) & ~1], dtype="<i2")
    x = crudo.astype(np.float32) / 32768.0
    # el hueco de cada <break>, de la palabra de antes a la de despues; con una
    # de margen, porque Cartesia a veces une o parte una palabra
    protegidos = []
    for n in _pausas_escritas(texto):
        cerca = [(palabras[i - 1]["e"], palabras[i]["s"])
                 for i in (n - 1, n, n + 1) if 0 < i < len(palabras)]
        if cerca:
            protegidos.append(max(cerca, key=lambda h: h[1] - h[0]))
    queda = _que_se_queda(x, sr, protegidos)
    if not queda.any():
        raise RuntimeError("la toma no tiene voz")
    y = x.copy()
    for q in np.flatnonzero(np.diff(queda.astype(np.int8))):
        if queda[q]:
            n = min(_FUNDIDO, q + 1)
            y[q - n + 1:q + 1] *= np.linspace(1, 0, n)
        else:
            n = min(_FUNDIDO, len(y) - q - 1)
            y[q + 1:q + 1 + n] *= np.linspace(0, 1, n)
    corto = y[queda]
    en_pausas = sum(max(0.0, fin - ini) for ini, fin in protegidos)
    hablado_s = max(0.1, len(corto) / sr - en_pausas)
    ritmo = len(marcas_tts.limpiar(texto)) / hablado_s
    tempo = float(np.clip((CARACTERES_S / max(1.0, ritmo)) ** 0.85, TEMPO_MIN, TEMPO_MAX))
    nuevo = _estirar(np.clip(np.round(corto * 32768.0), -32768, 32767)
                     .astype("<i2").tobytes(), sr, tempo)
    cuanto = (len(nuevo) / 2) / len(corto)
    reloj = np.concatenate(([0], np.cumsum(queda))) * (cuanto / sr)

    def mudar(segundo):
        return round(float(reloj[min(len(x), max(0, int(float(segundo) * sr)))]), 3)
    return nuevo, [dict(p, s=mudar(p["s"]), e=mudar(p["e"])) for p in palabras]


def aplicar(toma, texto, cfg, motor, avisar=None):
    """La toma (wav, duracion, palabras), igualada si la velocidad es «energica»."""
    if str((cfg or {}).get("velocidad") or "") != VELOCIDAD:
        return toma
    wav, duracion, palabras = toma
    try:
        pcm, nuevas = igualar(motor._pcm_de_wav(wav), motor.SR, palabras, texto)
        return motor.wav_desde_pcm(pcm), len(pcm) / (motor.SR * 2), nuevas
    except Exception as fallo:                              # noqa: BLE001
        if callable(avisar):
            avisar(0.99, f"AVISO: la voz sale sin el ritmo igualado ({fallo})")
        return wav, duracion, palabras

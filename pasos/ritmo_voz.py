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


def _letras(texto):
    """Cuantas letras y cifras lleva: lo unico que cuentan igual guion y marcas."""
    return sum(1 for c in str(texto or "") if c.isalnum())


def _huecos_escritos(texto, palabras):
    """[(fin, inicio)] en segundos: el hueco de cada <break> del texto.

    POR LETRAS Y NO POR PALABRAS: Cartesia a veces une o parte una palabra, y una
    raya suelta cuenta como palabra en el guion y no en las marcas. Contando
    palabras el desvio se acumula y se recortaba la pausa que tocaba respetar.
    """
    trozos = _BREAK.split(str(texto or ""))
    if len(trozos) < 2 or len(palabras) < 2:
        return []
    dichas = np.cumsum([_letras(p["w"]) for p in palabras])
    escritas, huecos = 0, []
    for trozo in trozos[:-1]:
        escritas += _letras(marcas_tts.limpiar(trozo))
        i = int(np.argmin(np.abs(dichas - escritas)))
        # la de al lado tambien: una cifra puede volver escrita de otra forma
        cerca = [(palabras[j]["e"], palabras[j + 1]["s"])
                 for j in (i - 1, i, i + 1) if 0 <= j < len(palabras) - 1]
        if escritas and cerca:
            huecos.append(max(cerca, key=lambda h: h[1] - h[0]))
    return huecos


def _lo_que_sobra(crudo, sr, protegidos):
    """[(desde, hasta)] en muestras: el centro de cada silencio demasiado largo.

    El nivel se mide en pasos de 5 ms, no muestra a muestra: en una toma de
    quince minutos son 40 millones y se iban 2 GB de memoria.
    """
    paso = max(1, int(sr * 0.005))
    n = len(crudo) // paso
    if not n:
        return []
    energia = np.empty(n)
    for i in range(0, n, 20000):
        trozo = crudo[i * paso:min(n, i + 20000) * paso].reshape(-1, paso)
        energia[i:i + len(trozo)] = np.mean(np.square(trozo / 32768.0), axis=1)
    media = np.convolve(energia, np.ones(4) / 4, "same")      # 20 ms
    callado = media < UMBRAL ** 2
    bordes = np.flatnonzero(np.diff(np.concatenate(([0], callado.astype(np.int8), [0]))))
    lado, sobra = int(HUECO_MAX_S * sr / 2), []
    for desde, hasta in bordes.reshape(-1, 2) * paso:
        if hasta - desde > 2 * lado and not any(
                ini < hasta / sr and fin > desde / sr for ini, fin in protegidos):
            sobra.append((int(desde) + lado, int(hasta) - lado))
    return sobra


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
    protegidos = _huecos_escritos(texto, palabras)
    sobra = _lo_que_sobra(crudo, sr, protegidos)
    trozos, desde = [], 0
    for ini, fin in sobra + [(len(crudo), len(crudo))]:
        trozo = crudo[desde:ini].astype(np.float32)
        n = min(_FUNDIDO, len(trozo) // 2)
        if n and desde:
            trozo[:n] *= np.linspace(0, 1, n)
        if n and ini < len(crudo):
            trozo[-n:] *= np.linspace(1, 0, n)
        trozos.append(np.round(trozo).astype("<i2"))
        desde = fin
    corto = np.concatenate(trozos)
    en_pausas = sum(max(0.0, fin - ini) for ini, fin in protegidos)
    hablado_s = max(0.1, len(corto) / sr - en_pausas)
    ritmo = len(marcas_tts.limpiar(texto)) / hablado_s
    tempo = float(np.clip((CARACTERES_S / max(1.0, ritmo)) ** 0.85, TEMPO_MIN, TEMPO_MAX))
    nuevo = _estirar(corto.tobytes(), sr, tempo)
    cuanto = (len(nuevo) / 2) / len(corto)

    def mudar(segundo):
        t = min(len(crudo), max(0.0, float(segundo) * sr))
        quitado = sum(min(t, fin) - ini for ini, fin in sobra if ini < t)
        return round((t - quitado) * cuanto / sr, 3)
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
            try:
                avisar(0.99, f"AVISO: la voz sale sin el ritmo igualado ({fallo})")
            except Exception:                               # noqa: BLE001
                # `avisar` lanza si se ha pulsado «Parar». Aqui no: la toma ya
                # esta cobrada y tiene que volver para que se apunte su gasto; el
                # siguiente aviso para igual.
                pass
        return wav, duracion, palabras

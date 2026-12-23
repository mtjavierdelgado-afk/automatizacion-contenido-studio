"""Subir a YouTube cuando hay cupo y que salga a su hora (rama youtube-madrugada).

YouTube limita cuántos vídeos al día se suben por Upload-Post, y ese cupo lo
comparten TODOS sus clientes (docs.upload-post.com/guides/youtube-upload-limit,
leído el 22-12-2026). Se renueva a medianoche del Pacífico: las 3:00 de Lima (las
2:00 con su horario de verano). Un Short programado a las 17:00 llegaba con el
cupo agotado: salía de madrugada al día siguiente, o no salía.

Aquí se separan las dos horas: CUÁNDO SE SUBE (`scheduled_date`, justo tras la
renovación) y CUÁNDO SE VE (`youtube_publish_at`: YouTube lo guarda en privado y
lo hace público solo). No asegura el cupo: Upload-Post lo reparte por orden de
llegada y no lo vende.

ESTUDIO_YOUTUBE_MADRUGADA=0 lo apaga: todo vuelve a subirse a su hora.
"""
import datetime as dt
import os
from zoneinfo import ZoneInfo

PACIFICO = ZoneInfo("America/Los_Angeles")
UTC = dt.timezone.utc
#: Minutos tras la renovación: Upload-Post aconseja desde las 08:15 UTC
MARGEN_RENOVACION_MIN = 15
#: Lo que tiene que quedar entre subirlo y su hora (YouTube lo procesa)
MARGEN_SALIDA_MIN = 30

NOTA = ("se sube antes, con el cupo de YouTube recién renovado, y se hace público a su hora")
NOTA_SIN_COMENTARIO = ("sin el primer comentario: YouTube no los admite mientras el vídeo es "
                       "privado")


def activo():
    return (os.environ.get("ESTUDIO_YOUTUBE_MADRUGADA") or "1").strip().lower() not in ("0", "no", "false")


def renovacion_antes_de(momento):
    """La última renovación del cupo (con su margen) que cabe antes de `momento`."""
    tope = momento - dt.timedelta(minutes=MARGEN_SALIDA_MIN)
    dia = tope.astimezone(PACIFICO).date()
    for atras in (0, 1):
        d = dia - dt.timedelta(days=atras)
        sube = dt.datetime(d.year, d.month, d.day, 0, MARGEN_RENOVACION_MIN, tzinfo=PACIFICO)
        if sube <= tope:
            return sube
    return None


def plan(cuando, ahora, zona, privacidad="public"):
    """-> {"sube": «AAAA-MM-DDTHH:MM:SS» en `zona` o None (ya), "publish_at": UTC},
    o None si se sube a su hora, como siempre.

    `cuando` y `ahora` van sin zona, en la hora de `zona`. Si entre ahora y su
    hora no se renueva el cupo, se sube YA: cuanto antes, más probable que quede."""
    if not activo() or privacidad != "public" or cuando is None:
        return None
    tz = ZoneInfo(zona)
    sale, hoy = cuando.replace(tzinfo=tz), ahora.replace(tzinfo=tz)
    if sale - hoy < dt.timedelta(minutes=MARGEN_SALIDA_MIN):
        return None
    sube = renovacion_antes_de(sale)
    if sube is None or sube <= hoy + dt.timedelta(minutes=2):
        sube = None
    return {"sube": sube.astimezone(tz).strftime("%Y-%m-%dT%H:%M:%S") if sube else None,
            "publish_at": sale.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")}

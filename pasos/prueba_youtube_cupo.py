"""YouTube se sube con el cupo recién renovado y sale a su hora (youtube_cupo).
Sin red y sin pagar: con el Upload-Post simulado y el reloj movido a mano.

    python pasos/prueba_youtube_cupo.py
"""
import datetime as dt
import json
import os
import sys
import tempfile

CARPETA = tempfile.mkdtemp(prefix="estudio_cupo_")
for clave, nombre in (("ESTUDIO_SECRETOS", "secretos"), ("ESTUDIO_AJUSTES", "ajustes.json"),
                      ("ESTUDIO_PROYECTOS", "proyectos")):
    os.environ[clave] = os.path.join(CARPETA, nombre)
os.environ["ESTUDIO_SIMULAR"] = "1"
os.environ.pop("ESTUDIO_YOUTUBE_MADRUGADA", None)
os.makedirs(os.environ["ESTUDIO_SECRETOS"], exist_ok=True)
os.makedirs(os.environ["ESTUDIO_PROYECTOS"], exist_ok=True)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import publicar as PUB  # noqa: E402
import youtube_cupo as YC  # noqa: E402

RAIZ = os.environ["ESTUDIO_PROYECTOS"]
_cuenta, _fallos = [0], []


def ok(cond, texto):
    _cuenta[0] += 1
    print(f"  {'ok  ' if cond else 'FALLO'} {texto}")
    if not cond:
        _fallos.append(texto)


def igual(a, b, texto):
    ok(a == b, texto if a == b else f"{texto}\n        salió:    {a!r}\n        esperado: {b!r}")


def lima(texto):
    return dt.datetime.fromisoformat(texto)


def prueba_plan():
    print("\n[1] a qué hora se sube")
    z = PUB.ZONA
    igual(YC.plan(lima("2026-12-24T17:00"), lima("2026-12-23T21:00"), z),
          {"sube": "2026-12-24T03:15:00", "publish_at": "2026-12-24T22:00:00Z"},
          "de un día para otro: a las 3:15 de Lima, y sale a las 17:00")
    igual(YC.plan(lima("2027-07-10T17:00"), lima("2027-07-09T21:00"), z)["sube"],
          "2027-07-10T02:15:00", "con el horario de verano del Pacífico, a las 2:15")
    igual(YC.plan(lima("2026-12-24T17:00"), lima("2026-12-24T10:00"), z),
          {"sube": None, "publish_at": "2026-12-24T22:00:00Z"},
          "para hoy mismo: se sube ya, sin esperar a la tarde")
    igual(YC.plan(lima("2026-12-24T03:20"), lima("2026-12-22T21:00"), z)["sube"],
          "2026-12-23T03:15:00", "si sale a las 3:20 no da tiempo ese día: la madrugada de antes")
    igual(YC.plan(lima("2026-12-24T10:20"), lima("2026-12-24T10:00"), z), None,
          "a 20 minutos de su hora, como siempre")
    igual(YC.plan(lima("2026-12-24T17:00"), lima("2026-12-23T21:00"), z, "unlisted"), None,
          "uno oculto no se toca: YouTube lo haría público")
    os.environ["ESTUDIO_YOUTUBE_MADRUGADA"] = "0"
    igual(YC.plan(lima("2026-12-24T17:00"), lima("2026-12-23T21:00"), z), None, "se puede apagar")
    del os.environ["ESTUDIO_YOUTUBE_MADRUGADA"]


def subidas():
    with open(PUB.cliente(RAIZ).ruta, encoding="utf-8") as fh:
        return {tuple(s["redes"]): s for s in json.load(fh)["subidas"]}


def adelantar(lote):
    """Como si ya fuera la hora de subirlo."""
    ruta = PUB.cliente(RAIZ).ruta
    with open(ruta, encoding="utf-8") as fh:
        datos = json.load(fh)
    if datos["trabajos"][lote].get("cuando_utc"):
        datos["trabajos"][lote]["cuando_utc"] = "2020-01-01T00:00:00+00:00"
    with open(ruta, "w", encoding="utf-8") as fh:
        json.dump(datos, fh)
    return datos


def cambiar(pid, red, **campos):
    datos = PUB._leer_video(RAIZ, pid)
    for e in datos["envios"]:
        if e["red"] == red:
            e.update(campos)
    PUB._escribir(PUB._ruta_video(RAIZ, pid), datos)


def envio(pid, red="youtube"):
    return [e for e in PUB._leer_video(RAIZ, pid)["envios"] if e["red"] == red][-1]


def preguntar(lote, veces=2):
    for _ in range(veces):
        PUB._ULTIMA_CONSULTA.clear()
        PUB.refrescar(RAIZ, lote=lote)


def programar(pid, redes, horas=30):
    mp4 = os.path.join(CARPETA, pid + ".mp4")
    with open(mp4, "wb") as fh:
        fh.write(b"0" * 64)
    info = {"pid": pid, "nombre": "Baño pequeño", "mp4": mp4, "mp4_huella": "h1", "montado": True,
            "formato": "vertical", "duracion_s": 25, "cliente": "c1"}
    datos = PUB._leer_video(RAIZ, pid)
    datos["textos"] = {r: {"titulo": "Baño pequeño", "descripcion": "Tres trucos",
                           "primer_comentario": "¿Y el tuyo?"} for r in redes}
    PUB._escribir(PUB._ruta_video(RAIZ, pid), datos)
    ajustes = dict(PUB.ajustes_de(RAIZ, "c1"), perfil="marca")
    cuando = (PUB.ahora_lima() + dt.timedelta(hours=horas)).strftime("%Y-%m-%dT%H:%M")
    PUB.enviar(RAIZ, info, ajustes, {"redes": redes, "modo": "programar", "cuando": cuando,
                                     "confirmado": True}, en_hilo=False)
    return cuando + ":00", info, ajustes


def prueba_envio():
    print("\n[2] lo que se manda y cómo va quedando")
    cli = PUB.cliente(RAIZ)
    cli.crear_perfil("marca")
    cli.enlace_conectar("marca")
    cuando, info, ajustes = programar("v1", ["youtube", "facebook", "instagram"])
    s = subidas()
    igual(sorted(s), [("facebook",), ("instagram",), ("youtube",)], "YouTube va en su propia subida")
    yt = s[("youtube",)]
    ok(yt["cuando"] < cuando and yt["cuando"][11:16] in ("03:15", "02:15"), "que sale de madrugada")
    ok(yt["campos"]["youtube_publish_at"].endswith("Z"), "con su hora de publicación en YouTube")
    ok("youtube_first_comment" not in yt["campos"], "y sin primer comentario")
    igual((s[("facebook",)]["cuando"], s[("instagram",)]["cuando"]), (cuando, cuando),
          "Facebook e Instagram siguen a su hora")
    ok("youtube_publish_at" not in s[("facebook",)]["campos"], "(y sin nada de YouTube)")
    ok("facebook_first_comment" in s[("facebook",)]["campos"], "(y con su primer comentario)")
    e = envio("v1")
    igual((e["estado"], e["cuando"]), ("programado", cuando), "en el Studio se ve a la hora a la que sale")
    ok("primer comentario" in e["nota"], "y la nota dice que va sin el primer comentario")
    igual(PUB.programados_cambiados(PUB._leer_video(RAIZ, "v1"), ajustes, info), [],
          "quitar el comentario no se toma por un cambio de texto")

    antes = json.dumps(PUB._leer_video(RAIZ, "v1"), sort_keys=True)
    preguntar(e["lote"])
    igual(json.dumps(PUB._leer_video(RAIZ, "v1"), sort_keys=True), antes, "antes de subirse no se pregunta")
    adelantar(e["lote"])
    cambiar("v1", "youtube", sube="2020-01-01T03:15:00")
    suyo, borrados = type(cli).cancelar, []
    type(cli).cancelar = lambda self, job_id: borrados.append(job_id) or {"ok": True}
    try:
        PUB.cancelar(RAIZ, "v1", e["id"])
    except PUB.ErrorPublicar:
        pass
    finally:
        type(cli).cancelar = suyo
    igual((borrados, envio("v1")["estado"]), ([], "programado"),
          "si ya tocaba subirlo, «cancelar» pregunta antes y no lo da por cancelado")
    preguntar(e["lote"], 1)
    igual(envio("v1")["estado"], "programado", "mientras se sube, sigue programado")
    preguntar(e["lote"])
    e = envio("v1")
    igual((e["estado"], e["subido"], bool(e["url"])), ("programado", True, True),
          "subido en privado: programado y con enlace, no «publicado»")
    try:
        PUB.cancelar(RAIZ, "v1", e["id"])
        ok(False, "cancelarlo ya no se puede")
    except PUB.ErrorPublicar as fallo:
        ok("YouTube Studio" in str(fallo), "cancelarlo dice que se hace en YouTube Studio")
    cambiar("v1", "youtube", cuando="2026-01-01T17:00:00")
    preguntar(e["lote"], 1)
    igual(envio("v1")["estado"], "publicado", "a su hora, publicado")


def prueba_fallo():
    print("\n[3] si aun así no hay cupo, se sabe de madrugada")
    programar("v2", ["youtube"])
    e = envio("v2")
    datos = adelantar(e["lote"])
    datos["fallar"] = {"youtube": "YouTube's daily upload limit has been reached"}
    with open(PUB.cliente(RAIZ).ruta, "w", encoding="utf-8") as fh:
        json.dump(datos, fh)
    cambiar("v2", "youtube", sube="2020-01-01T03:15:00")
    preguntar(e["lote"])
    e = envio("v2")
    ok(e["estado"] == "fallido" and "daily upload limit" in e["error"], "fallido, con su motivo, antes de su hora")
    datos["fallar"] = {}
    with open(PUB.cliente(RAIZ).ruta, "w", encoding="utf-8") as fh:
        json.dump(datos, fh)


def prueba_ya():
    print("\n[4] para dentro de un rato: se sube ya")
    real = PUB.YC.plan
    PUB.YC.plan = lambda *a, **k: dict(real(*a, **k), sube=None)
    try:
        programar("v3", ["youtube"], horas=3)
    finally:
        PUB.YC.plan = real
    e = envio("v3")
    igual((e["estado"], e["job_id"]), ("programado", ""), "sigue programado, sin trabajo en espera")
    preguntar(e["lote"])
    igual((envio("v3")["estado"], envio("v3")["subido"]), ("programado", True), "y queda subido hasta su hora")


def prueba_ya_con_trabajo():
    print("\n[4b] subido ya y con número de trabajo: ni se cancela a ciegas ni se deja de mirar")
    programar("v5", ["youtube"])
    e = envio("v5")
    cambiar("v5", "youtube", sube="", estado="programado", job_id=e["job_id"] or "t5")
    cli, borrados = type(PUB.cliente(RAIZ)), []
    antes = cli.cancelar, cli.estado
    cli.cancelar = lambda self, job_id: borrados.append(job_id) or {"ok": True}
    cli.estado = lambda self, request_id=None, job_id=None: {
        "estado": "completed", "job_id": "", "mensaje": "",
        "redes": {"youtube": {"estado": "publicado", "url": "https://youtu.be/x", "error": "", "texto": ""}}}
    try:
        PUB.cancelar(RAIZ, "v5", e["id"])
        ok(False, "tenía que decir que ya está en YouTube")
    except PUB.ErrorPublicar as fallo:
        ok("YouTube Studio" in str(fallo), "dice que se borra en YouTube Studio")
    finally:
        cli.cancelar, cli.estado = antes
    igual((borrados, envio("v5")["subido"]), ([], True), "y no lo da por cancelado")


def prueba_motivo():
    print("\n[5] el motivo del fallo no se pierde")
    r = PUB.UP.ClienteUploadPost._resultados([{"platform": "youtube", "success": False,
                                               "error_message": "limit reached"}])
    igual(r["youtube"]["error"], "limit reached", "se lee también de «error_message»")
    lee = PUB.UP.ClienteUploadPost._resultados
    cupo = {"platform": "youtube", "success": False, "error_code": "youtube_project_daily_upload_limit",
            "error_message": "YouTube's daily upload limit has been reached"}
    r = lee([cupo])["youtube"]
    ok(r["estado"] == "fallido" and "no es tu canal" in r["error"], "sin cupo: fallido, dicho en español")
    r = lee([dict(cupo, retry_at="2026-12-26T08:20:00Z", status="failed")])["youtube"]
    igual((r["estado"], r["error"]), ("procesando", ""), "si Upload-Post lo sube luego, no es un fallo")
    for raro in ("rescheduled", "deferred", "error"):
        r = lee([dict(cupo, retry_at="2026-12-26T08:20:00Z", status=raro)])["youtube"]
        igual((r["estado"], bool(r.get("vuelve"))), ("procesando", True), f"diga lo que diga el estado ({raro})")
    igual(lee([dict(cupo, status="rate_limited")])["youtube"]["estado"], "fallido", "y sin hora, fallido")
    http = PUB.UP.ClienteUploadPost("clave-de-prueba")
    def falla(*_a, **_k):
        raise PUB.UP.ErrorUploadPost("límite", 429, {k: v for k, v in dict(
            cupo, retry_at="2026-12-26T08:20:00Z").items() if k != "platform"})
    http._pedir = falla
    r = http.estado(job_id="x")["redes"]["youtube"]
    igual((r["estado"], bool(r.get("vuelve"))), ("procesando", True), "también dicho en un HTTP 429")
    def falla_por_red(*_a, **_k):
        raise PUB.UP.ErrorUploadPost("límite", 429, {"success": False, "results": {"youtube": dict(
            cupo, retry_at="2026-12-26T08:20:00Z")}})
    http._pedir = falla_por_red
    igual(http.estado(job_id="x")["redes"]["youtube"]["estado"], "procesando", "y con la fila de YouTube dentro")
    def falla_otra(*_a, **_k):
        raise PUB.UP.ErrorUploadPost("sin cupo del plan", 429, {"message": "monthly limit"})
    http._pedir = falla_otra
    try:
        http.estado(job_id="x")
        ok(False, "otro 429 sigue siendo un error")
    except PUB.UP.ErrorUploadPost:
        ok(True, "otro 429 sigue siendo un error")
    r = lee([dict(cupo, platform="tiktok")])["tiktok"]
    ok("cupo" not in r["error"], "solo en YouTube")
    igual(lee([{"platform": "youtube", "success": True, "retry_at": "x"}])["youtube"]["estado"], "publicado",
          "lo que salió, salió")

    print("\n[6] Upload-Post lo sube solo más tarde: no se manda dos veces")
    programar("v4", ["youtube"])
    e = envio("v4")
    cambiar("v4", "youtube", sube="2020-01-01T03:15:00", cuando="2026-01-01T17:00:00")
    cli = type(PUB.cliente(RAIZ))
    suyo = cli.estado
    cli.estado = lambda self, request_id=None, job_id=None: {
        "estado": "failed", "job_id": "", "mensaje": "",
        "redes": lee([dict(cupo, retry_at="2026-12-26T08:20:00Z")])}
    try:
        preguntar(e["lote"], 1)
    finally:
        cli.estado = suyo
    e = envio("v4")
    igual((e["estado"], e["error"]), ("publicando", ""), "sigue vivo: el Studio no deja mandarlo otra vez")
    ok(e["vuelve"], "queda apuntado que vuelve")
    ok("26/12 a las 03:20" in e["nota"] and "dos veces" in e["nota"], f"y dice cuándo lo sube ({e['nota']})")


if __name__ == "__main__":
    for prueba in (prueba_plan, prueba_envio, prueba_fallo, prueba_ya, prueba_ya_con_trabajo, prueba_motivo):
        prueba()
    print(f"\n{_cuenta[0]} comprobaciones, {len(_fallos)} fallos")
    sys.exit(1 if _fallos else 0)

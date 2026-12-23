"""Rama medios-publicar (23-12-2026): los fallos medios y leves de Publicar y de
la seguridad que salen del servidor (informe B de la revisión integral). Sin
pagar nada ni salir a la red: Upload-Post es el simulado y Claude, un doble.

    python pasos/prueba_medios_publicar.py
"""
import json
import os
import sys
import tempfile
import traceback

CARPETA = tempfile.mkdtemp(prefix="estudio_medios_publicar_")
for clave, nombre in (("ESTUDIO_SECRETOS", "secretos"), ("ESTUDIO_PRESETS", "presets.json"),
                      ("ESTUDIO_BANCO_PRESETS", "banco"), ("ESTUDIO_AJUSTES", "ajustes.json"),
                      ("ESTUDIO_PROYECTOS", "proyectos"), ("ESTUDIO_BANCO", "banco_imagenes"),
                      ("ESTUDIO_BITACORA_GLOBAL", "bitacora.jsonl"),
                      ("ESTUDIO_UPLOADPOST_SIMULADO", "uploadpost.json")):
    os.environ[clave] = os.path.join(CARPETA, nombre)
os.environ["ESTUDIO_SIMULAR"] = "1"
for _c in ("ESTUDIO_SECRETOS", "ESTUDIO_PROYECTOS"):
    os.makedirs(os.environ[_c], exist_ok=True)

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "pasos"))

import ajustes as AJ  # noqa: E402
import aprobacion as APR  # noqa: E402
import graficas_carrusel as GC  # noqa: E402
import publicar as P  # noqa: E402
import publicar_redes as PR  # noqa: E402
import vidiq as VQ  # noqa: E402

RAIZ_P = os.environ["ESTUDIO_PROYECTOS"]
INFO = {"pid": "fiesta", "nombre": "Fiesta retro", "formato": "vertical", "duracion_s": 40.0,
        "tamano": 5_000_000, "mp4": "", "mp4_huella": "h1", "guion": [{"id": "B001", "texto": "Una consola."}], "capitulos": [],
        "titulo_seo": "", "descripcion_seo": ""}
_cuenta, _fallos = [0], []


def ok(cond, texto):
    _cuenta[0] += 1
    print(f"  {'ok  ' if cond else 'FALLO'} {texto}")
    if not cond:
        _fallos.append(texto)


def igual(a, b, texto):
    ok(a == b, texto if a == b else f"{texto}\n        salió:    {a!r}\n        esperado: {b!r}")


def falla(fn, codigo, trozo, texto):
    """`fn` lanza ErrorPublicar con ese código y ese trozo en su mensaje."""
    try:
        fn()
    except P.ErrorPublicar as fallo:
        ok(fallo.codigo == codigo and trozo in str(fallo), f"{texto} ({fallo.codigo}: {str(fallo)[:90]})")
    else:
        ok(False, f"{texto} (no dio ningún error)")


def _video(pid):
    ruta = os.path.join(CARPETA, f"{pid}.mp4")
    with open(ruta, "wb") as fh:
        fh.write(b"0" * 2000)
    return dict(INFO, pid=pid, mp4=ruta, montado=True)


def _subidas():
    try:
        with open(os.environ["ESTUDIO_UPLOADPOST_SIMULADO"], encoding="utf-8") as fh:
            return len(json.load(fh)["subidas"])
    except (OSError, KeyError):
        return 0


# ------------------------------------------------------------ B13: ficha dañada
def prueba_ficha_danada():
    print("\n[B13] una ficha de envíos que no se puede leer no es «sin envíos»")
    info = _video("danado")
    P.guardar_ficha(RAIZ_P, "danado", {"textos": {"tiktok": {"descripcion": "Hola"}}})
    ruta = P._ruta_video(RAIZ_P, "danado")
    for basura in ('{"envios": [', "[]"):
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(basura)
        antes = _subidas()
        falla(lambda: P.enviar(RAIZ_P, info, dict(P.AJUSTES_DEFECTO, perfil="studio_m"),
                               {"redes": ["tiktok"], "modo": "ahora", "confirmado": True}, en_hilo=False),
              503, "dañada", f"no deja publicar otra vez ({basura!r})")
        igual(_subidas(), antes, "y no sube nada")
        with open(ruta, encoding="utf-8") as fh:
            igual(fh.read(), basura, "ni pisa el fichero")
    P.guardar_ficha(RAIZ_P, "sano", {"textos": {"tiktok": {"descripcion": "Hola"}}})
    c = P.cola(RAIZ_P, [{"pid": p, "nombre": p, "montado": True} for p in ("danado", "sano")])
    igual({v["pid"]: v["ilegible"] for v in c["listos"]}, {"danado": True, "sano": False},
          "los demás vídeos siguen en la cola, y el dañado sale señalado")

    import app as servidor                                        # noqa: PLC0415
    ok(servidor._auto_envios("nadie", estricto=True) == [], "el piloto: un vídeo que no existe no tiene envíos")
    servidor.fijar_raiz_proyectos(RAIZ_P)
    igual(servidor._auto_envios("danado"), [], "(quien solo mira sigue viendo una lista vacía)")
    try:
        servidor._auto_envios("danado", estricto=True)
        paso = "sin error"
    except Exception as fallo:                                    # noqa: BLE001
        paso = getattr(fallo, "codigo", None)
    ok(paso == 503, f"y quien decide se entera ({paso})")


# --------------------------------------------- B4: a mano mientras Claude escribe
def prueba_a_mano_mientras_escribe():
    print("\n[B4] lo escrito a mano mientras Claude redacta se queda")
    info = _video("amano")
    P.guardar_ficha(RAIZ_P, "amano", {"textos": {"tiktok": {"descripcion": "Lo de antes"},
                                                 "instagram": {"descripcion": "Lo de antes"}}})
    original = P._textos_simulados

    def mientras(_info, _redes, raiz=None):
        P.guardar_ficha(RAIZ_P, "amano", {"textos": {"tiktok": {"descripcion": "ESCRITO A MANO"}}})
        return (json.dumps({"tiktok": {"descripcion": "De Claude", "hashtags": ["casa"]},
                            "instagram": {"descripcion": "De Claude IG"}}), {"_coste_anotado": True})
    P._textos_simulados = mientras
    try:
        P.lanzar_textos(RAIZ_P, info, ["tiktok", "instagram"], P.AJUSTES_DEFECTO, en_hilo=False)
    finally:
        P._textos_simulados = original
    d = P._leer_video(RAIZ_P, "amano")
    igual(d["textos"]["tiktok"]["descripcion"], "ESCRITO A MANO", "la descripción escrita a mano no se pisa")
    igual(d["textos"]["tiktok"]["hashtags"], ["casa"], "lo que no se tocó sí llega de Claude")
    igual(d["textos"]["instagram"]["descripcion"], "De Claude IG", "y la otra red, entera")
    ok(d["editado"], "y queda como editado: un «Reescribir» pregunta antes")


# --------------------------------------------- B3: reintentar con una red resuelta
def prueba_reintentar():
    print("\n[B3] reintentar no publica una red ya quitada o subida a mano")
    cli = P.cliente(RAIZ_P)
    cli.crear_perfil("studio_m")
    cli.enlace_conectar("studio_m", ["tiktok", "instagram"])
    ajustes = dict(P.AJUSTES_DEFECTO, perfil="studio_m")

    def preparar(pid):
        info = _video(pid)
        P.guardar_ficha(RAIZ_P, pid, {"textos": {r: {"descripcion": "Hola"} for r in ("tiktok", "instagram")}})
        # como si Upload-Post no hubiera contestado: el envío es UNO con las dos redes
        P._escribir(P._ruta_video(RAIZ_P, pid), dict(P._leer_video(RAIZ_P, pid), envios=[
            {"id": f"{r}_{pid}", "red": r, "lote": f"lote_{pid}", "estado": "comprobar", "modo": "ahora",
             "cuando": P._iso_lima(), "creado": P._iso_lima(), "mp4_huella": "h1"}
            for r in ("tiktok", "instagram")]))
        return info
    info = preparar("quitada")
    P.cancelar(RAIZ_P, "quitada", "instagram_quitada")
    antes = _subidas()
    falla(lambda: P.reintentar(RAIZ_P, info, ajustes, "tiktok_quitada", en_hilo=False), 409, "Instagram",
          "con Instagram quitada de la lista, no se reintenta y dice por qué")
    igual(_subidas(), antes, "y no sale nada")
    P.cancelar(RAIZ_P, "quitada", "tiktok_quitada")
    igual({e["estado"] for e in P._leer_video(RAIZ_P, "quitada")["envios"]}, {"cancelado"},
          "queda la salida que dice el mensaje: quitarla de la lista")

    info = preparar("amano2")
    d = P._leer_video(RAIZ_P, "amano2")
    d["envios"].append({"id": "m1", "red": "instagram", "lote": "otro", "estado": "a_mano", "cuando": P._iso_lima()})
    P._escribir(P._ruta_video(RAIZ_P, "amano2"), d)
    falla(lambda: P.reintentar(RAIZ_P, info, ajustes, "tiktok_amano2", en_hilo=False), 409, "Instagram",
          "ni con Instagram apuntada como subida a mano")
    info = preparar("limpia")
    antes = _subidas()
    P.reintentar(RAIZ_P, info, ajustes, "tiktok_limpia", en_hilo=False)
    igual(_subidas(), antes + 1, "con las dos sin confirmar, sí se reintenta (una subida)")


# ------------------------------------------------------- E6b: dos veces esperando
def prueba_pendiente_dos_veces():
    print("\n[E6b] no se deja esperando el OK dos veces la misma red")
    info = _video("dosveces")
    ajustes = dict(P.AJUSTES_DEFECTO, perfil="studio_m")
    P.guardar_ficha(RAIZ_P, "dosveces", {"textos": {"tiktok": {"descripcion": "Hola"}}})
    manana = (P.ahora_lima() + P.dt.timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
    cuerpo = {"redes": ["tiktok"], "modo": "pendiente", "cuando": manana, "confirmado": True}
    P.enviar(RAIZ_P, info, ajustes, cuerpo, en_hilo=False)
    falla(lambda: P.enviar(RAIZ_P, info, ajustes, dict(cuerpo, repetir=True), en_hilo=False), 409, "esperando tu OK",
          "la segunda vez lo dice, también con «repetir»")
    envios = P._leer_video(RAIZ_P, "dosveces")["envios"]
    igual(len(envios), 1, "y no se apunta otro")
    P.cancelar(RAIZ_P, "dosveces", envios[0]["id"])
    P.enviar(RAIZ_P, info, ajustes, cuerpo, en_hilo=False)
    ok(True, "cancelado el primero, ya se puede")


# --------------------------------------------- B7, E3b: lo que cabe en cada red
def prueba_limites():
    print("\n[B7, E3b] los límites, contados como cada red, sin comerse el final")
    igual([P.medida("x", t) for t in ("hola", "👍", "👨‍👩‍👧", "日本")], [4, 2, 2, 4], "X: un emoji o una letra china valen 2")
    igual(P.medida("threads", "a👍"), 5, "Threads: un emoji vale sus bytes")
    igual(P.medida("instagram", "a👍"), 2, "las demás, por caracteres")
    larga = "palabra " * 80
    c = P.componer("x", {"descripcion": larga, "hashtags": ["casa", "deco"]}, P.AJUSTES_DEFECTO, INFO)
    ok(P.medida("x", c["texto"]) <= P.LIMITES["x"], "lo que sale cabe")
    ok(c["texto"].rstrip().endswith("#deco") and "…" in c["texto"], "se recorta la descripción: los hashtags se quedan")
    ok(c["usados"] > P.LIMITES["x"] and any("corta" in a for a in c["avisos"]), "y la ficha lo avisa")
    corto = P.componer("x", {"descripcion": "Hola", "hashtags": ["casa"]}, P.AJUSTES_DEFECTO, INFO)
    ok("…" not in corto["texto"] and not any("pasa de" in a for a in corto["avisos"]), "un texto que cabe no se toca")
    _video("largo")
    P.guardar_ficha(RAIZ_P, "largo", {"textos": {"x": {"descripcion": larga}}})
    igual(P._leer_video(RAIZ_P, "largo")["textos"]["x"]["descripcion"].strip(), larga.strip(),
          "lo escrito se guarda entero aunque pase del límite")
    falla(lambda: P.guardar_ficha(RAIZ_P, "largo", {"textos": {"x": {"descripcion": "a" * 10001}}}), 400, "acórtalo",
          "y uno enorme se dice en vez de cortarse")


# ------------------------------------------------- B5, B6: lo que dice Upload-Post
class _Contesta:
    def __init__(self, respuesta):
        self.respuesta = respuesta

    def estado(self, **_quien):
        return dict(self.respuesta)


def prueba_refrescar():
    print("\n[B5, B6] lo que se sabe de cada red al preguntar por el envío")
    P.RESPIRO_CONSULTA_S = 0
    real = P.cliente

    def preguntar(pid, estados, respuesta):
        _video(pid)
        P.guardar_ficha(RAIZ_P, pid, {"redes": ["tiktok"]})
        P._escribir(P._ruta_video(RAIZ_P, pid), dict(P._leer_video(RAIZ_P, pid), envios=[
            {"id": f"{r}1", "red": r, "lote": f"lt_{pid}", "estado": e, "modo": "ahora", "job_id": "j1",
             "cuando": P._iso_lima(), "creado": P._iso_lima()} for r, e in estados.items()]))
        P.cliente = lambda *_a: _Contesta(respuesta)
        try:
            P.refrescar(RAIZ_P, lote=f"lt_{pid}")
        finally:
            P.cliente = real
        return {e["red"]: e["estado"] for e in P._leer_video(RAIZ_P, pid)["envios"]}
    tt = {"estado": "publicado", "url": "https://t/1", "error": ""}
    igual(preguntar("callada", {"tiktok": "publicando", "instagram": "publicando"},
                    {"estado": "completed", "job_id": "j1", "redes": {"tiktok": tt}}),
          {"tiktok": "publicado", "instagram": "comprobar"},
          "si no dice nada de una red, esa queda «sin confirmar», no publicada")
    igual(preguntar("quitada2", {"tiktok": "publicando", "instagram": "cancelado"},
                    {"estado": "in_progress", "job_id": "j1", "redes": {
                        "instagram": {"estado": "publicando", "url": "", "error": ""}}})["instagram"], "cancelado",
          "la que se quitó de la lista no vuelve sola")


# -------------------------------------------------- B14, B15, B16 y los menores
def prueba_sueltos():
    print("\n[B14, B15, B16, E11b, E15b] los demás avisos")
    campos = PR.campos("bluesky", "Hello", "", {}, P.AJUSTES_DEFECTO, dict(INFO, idioma_traducido="en"), False)[0]
    igual(campos.get("bluesky_langs"), "en", "Bluesky lleva el idioma de una copia traducida")
    igual(PR.campos("bluesky", "Hola", "", {}, P.AJUSTES_DEFECTO, INFO, False)[0].get("bluesky_langs"), "es",
          "y español en las demás")
    ok("límite de subidas" in P.UP._mensaje_de({}, 429, True) and "límite de subidas" not in P.UP._mensaje_de({}, 429),
       "«has llegado al límite del mes» solo al subir; al consultar, que pide ir más despacio")

    apuntado = []
    guardado = (VQ._apuntar, VQ.simulado, VQ._llamar)
    VQ._apuntar = lambda *a, **k: apuntado.append((a[1:3], k))
    VQ.simulado = lambda: False
    try:
        VQ._llamar = lambda *_a, **_k: ("esto no es JSON", {})
        VQ._titulo(RAIZ_P, "fiesta", {"palabra": "baño", "titulo": "T", "nombre": "N", "guion": "G"}, None)
        igual(len(apuntado), 1, "una nota de vidIQ que no se entiende se apunta como gastada")
        VQ._llamar = lambda *_a, **_k: (_ for _ in ()).throw(VQ.ErrorVidiq("sin clave"))
        VQ._titulo(RAIZ_P, "fiesta", {"palabra": "baño", "titulo": "T", "nombre": "N", "guion": "G"}, None)
        igual(len(apuntado), 1, "y si vidIQ ni se llegó a usar, no")
    finally:
        VQ._apuntar, VQ.simulado, VQ._llamar = guardado

    r = APR.crear(RAIZ_P, "fiesta", fecha="2099-10-17T19:00:33")
    igual(APR.de_token(RAIZ_P, r["token"])["fecha"],
          "2099-10-17T19:00", "el enlace del cliente guarda la fecha elegida")
    try:
        APR.crear(RAIZ_P, "fiesta", fecha="mañana")
        ok(False, "una fecha rara se rechaza")
    except APR.ErrorAprobacion:
        ok(True, "una fecha rara se rechaza")
    for valor, trozo in (("muchas", "va en número"), (9999, "va de 0 a 200")):
        try:
            AJ.guardar({"revisor_max_imagenes": valor})
            ok(False, f"«{valor}» no vale")
        except ValueError as fallo:
            ok("Imágenes como mucho por tanda" in str(fallo) and trozo in str(fallo) and "revisor_" not in str(fallo),
               f"el error del revisor dice el nombre de la pantalla: {fallo}")


def prueba_numero_del_punto():
    print("\n[E19b] cada lámina «Punto» lleva su número")
    def doc(*numeros):
        return {"laminas": [{"tipo": "portada", "capas": []}] + [
            {"tipo": "punto", "capas": [{"rol": "numero", "txt": n}]} for n in numeros]}

    def numeros(d):
        return [lam["capas"][0]["txt"] for lam in d["laminas"][1:]]
    d = doc("01", "02", "01")
    GC._numerar_punto(d, 3)
    igual(numeros(d), ["01", "02", "03"], "una al final lleva el siguiente (salía «01»)")
    d = doc("01", "01", "02")
    GC._numerar_punto(d, 2)
    igual(numeros(d), ["01", "02", "03"], "una en medio corre las de detrás")
    d = doc("01", "01", "A")
    GC._numerar_punto(d, 2)
    igual(numeros(d), ["01", "02", "A"], "y un número escrito a mano se queda")


def main():
    print("PUBLICAR Y SEGURIDAD: LOS MEDIOS Y LEVES DEL 22-12-2026")
    for prueba in (prueba_ficha_danada, prueba_a_mano_mientras_escribe, prueba_reintentar,
                   prueba_pendiente_dos_veces, prueba_limites, prueba_refrescar, prueba_sueltos, prueba_numero_del_punto):
        try:
            prueba()
        except Exception:                                    # noqa: BLE001
            _fallos.append(f"{prueba.__name__} lanzó un error")
            print(traceback.format_exc())
    print("\n" + "=" * 70)
    if _fallos:
        print(f"FALLAN {len(_fallos)} de {_cuenta[0]} comprobaciones:")
        for fallo in _fallos:
            print(f"  - {fallo.splitlines()[0]}")
        return 1
    print(f"MEDIOS PUBLICAR OK: {_cuenta[0]} comprobaciones pasan")
    return 0


if __name__ == "__main__":
    sys.exit(main())

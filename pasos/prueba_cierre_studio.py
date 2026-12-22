"""Rama cierre-studio (22-12-2026), sin pagar nada ni salir a la red:

  1] «Estructura: clase» en la cabecera de un guion de la Parrilla llega al
     encargo; donde no haría nada (exacto, 2 minutos o menos) no viaja y se
     avisa; y sin la línea, el encargo es el de siempre;
  2] UNA sola clave de YouTube: puesta en «Analizar cuentas» o en «YouTube
     (búsquedas SEO)», la usan los dos; ninguna se copia y la pantalla solo ve
     sus cuatro últimos caracteres.

    python pasos/prueba_cierre_studio.py
"""
import json
import os
import shutil
import sys
import tempfile

CARPETA = tempfile.mkdtemp(prefix="estudio_cierre_")
os.environ["ESTUDIO_SECRETOS"] = os.path.join(CARPETA, "secretos")
os.environ["ESTUDIO_SIMULAR"] = "1"
os.environ.pop("YOUTUBE_API_KEY", None)
os.makedirs(os.environ["ESTUDIO_SECRETOS"], exist_ok=True)

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "pasos"))

import claves as C  # noqa: E402
import cuentas_ajenas as CA  # noqa: E402
import p3_guion as P3  # noqa: E402
import parrilla as PAR  # noqa: E402
import publicar as P  # noqa: E402

_cuenta, _fallos = [0], []


def ok(cond, texto):
    _cuenta[0] += 1
    print(f"  {'ok  ' if cond else 'FALLO'} {texto}")
    if not cond:
        _fallos.append(texto)


GUION = ("C01 — Calcular el IGV\nUso: adaptar\nFormato: horizontal\nDuración: 300 s\nCTA: suscríbete\n"
         "Estructura: clase\n\nESCENA 1\nVisual: una calculadora\nVoz: «Hoy aprendes a calcular el IGV.»\n")


def prueba_estructura():
    print("\n[1] «Estructura: clase» en la Parrilla")

    def enc(viejo="", nuevo=""):
        return PAR.encargo_de(PAR.leer_guion(GUION.replace(viejo, nuevo) if viejo else GUION))

    def avisa(e):
        return any("Estructura:" in a for a in e["avisos"])

    e = enc()
    ok(e.get("estructura") == "clase" and not avisa(e), "viaja en el encargo, sin avisos")
    ok(enc("Estructura: clase", "ESTRUCTURA: «Clase».").get("estructura") == "clase",
       "sin importar mayúsculas, comillas ni el punto")
    sin = enc("Estructura: clase\n", "")
    ok("estructura" not in sin and not avisa(sin), "sin la línea, el encargo no la lleva")
    for valor in ("relato", "", "relato | clase (deja uno)", "… (opcional: «clase» si enseña algo)"):
        e = enc("Estructura: clase", f"Estructura: {valor}")
        ok(e == sin, f"«{valor}» no elige nada: el encargo es el de siempre")
    e = enc("Estructura: clase", "Estructura: novela")
    ok("estructura" not in e and any("novela" in a for a in e["avisos"]), "un valor raro no se aplica y se dice")
    e = enc("Uso: adaptar", "Uso: exacto")
    ok("estructura" not in e and any("Uso: exacto" in a and "Estructura" in a for a in e["avisos"]),
       "con «Uso: exacto» no viaja y se dice por qué")
    e = enc("300 s", "120 s")
    ok("estructura" not in e and any("2 minutos o menos" in a for a in e["avisos"]), "en 2 minutos, tampoco")
    ok(enc("300 s", "121 s").get("estructura") == "clase", "a partir de ahí, sí")
    ok(enc("300 s", "la elijo en el Encargo").get("estructura") == "clase",
       "sin duración se trata como largo, igual que el guion")
    ok(PAR.CLASE_DESDE_S == P3.DURACION_CORTA_S, "y el tope es el mismo que el del guion")
    ok("estructura" not in enc("Estructura: clase", "Tipo de relato: clase"),
       "«Tipo de relato: clase» es otra cosa y no la elige")


def prueba_clave_youtube():
    print("\n[2] una sola clave de YouTube")
    una, otra = "AIzaSyUNACLAVE00000001111", "AIzaSyOTRACLAVE0000002222"
    ok(P.clave_youtube() == "" and not CA.claves_publicas()["youtube"]["puesta"]
       and not C.resumen()["youtube"]["puesta"], "sin ninguna, nadie dice que esté")
    CA.guardar_claves({"youtube_clave": una})
    r = C.resumen()["youtube"]
    ok(P.clave_youtube() == una, "puesta en «Analizar cuentas», la usan las búsquedas")
    ok(r["puesta"] and r["prestada"] and r["cola"] == "…1111", f"y su casilla lo dice ({r})")
    ok(not CA.claves_publicas()["youtube"]["prestada"], "en su sitio no sale como prestada")
    ok(C._leer_json(C.FICHERO, {}).get("youtube", {}).get("clave", "") == "", "sin copiarse al otro almacén")
    C.guardar({"youtube": {"clave": otra}})
    ok(P.clave_youtube() == otra and CA._clave_youtube(CA._claves()) == una,
       "con las dos puestas, cada una manda en su sitio")
    CA.guardar_claves({"youtube_clave": ""})
    y = CA.claves_publicas()["youtube"]
    ok(y == {"puesta": True, "cola": "…2222", "prestada": True}, "al quitar la de cuentas, usa la de las búsquedas")
    CA.guardar_claves({"tope_usd": 4})
    ok(CA._claves().get("youtube_clave") == "", "y guardar otra cosa no la copia")
    via = CA.plan(CARPETA, "youtube", "canal")["vias"][0]
    ok(via["lista"] and not via["motivo"], "la vía gratis de YouTube sale lista")
    ficha = next(f for f in CA.probar_conexiones() if f["proveedor"] == "lectura_youtube")
    ok(ficha["estado"] == "ok", "y «Probar todas las claves» la prueba")
    todo = json.dumps([C.resumen(), CA.claves_publicas()])
    ok(una not in todo and otra not in todo, "la clave entera no sale en ninguna ficha")
    C.guardar({"youtube": {"clave": ""}})
    ok(P.clave_youtube() == "" and not CA.claves_publicas()["youtube"]["puesta"],
       "«Quitar» donde está la quita de los dos sitios")


def main():
    try:
        prueba_estructura()
        prueba_clave_youtube()
    finally:
        shutil.rmtree(CARPETA, ignore_errors=True)
    print(f"\n{_cuenta[0]} comprobaciones, {len(_fallos)} fallos")
    sys.exit(1 if _fallos else 0)


if __name__ == "__main__":
    main()

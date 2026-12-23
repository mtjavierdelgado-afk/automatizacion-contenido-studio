"""Rama medios-pantallas (23-12-2026): lo de servidor de los fallos medios y
leves de las pantallas. Sin pagar nada ni salir a la red:

  1] dos pestañas del mismo guion: cada una guarda solo SUS bloques;
  2] el texto de un guion de la Parrilla que cambió en otro sitio no se pisa;
  3] guardar un guion cuyo código ya está avisa antes de duplicarlo;
  4] al parar el piloto a mano, la tarjeta dice lo gastado;
  5] el minuto de dictado y las láminas de un estilo, para que la pantalla no
     los invente.

    python pasos/prueba_medios_pantallas.py
"""
import os
import sys
import tempfile
import traceback

CARPETA = tempfile.mkdtemp(prefix="estudio_medios_pantallas_")
for clave, nombre in (("ESTUDIO_SECRETOS", "secretos"), ("ESTUDIO_PRESETS", "presets.json"),
                      ("ESTUDIO_BANCO_PRESETS", "banco"), ("ESTUDIO_AJUSTES", "ajustes.json"),
                      ("ESTUDIO_PROYECTOS", "proyectos"), ("ESTUDIO_BANCO", "banco_imagenes")):
    os.environ[clave] = os.path.join(CARPETA, nombre)
os.environ["ESTUDIO_SIMULAR"] = "1"
os.makedirs(os.environ["ESTUDIO_SECRETOS"], exist_ok=True)
os.makedirs(os.environ["ESTUDIO_PROYECTOS"], exist_ok=True)

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "pasos"))

from fastapi.testclient import TestClient  # noqa: E402

import app as servidor  # noqa: E402
from nucleo.proyecto import Proyecto  # noqa: E402

_cuenta, _fallos = [0], []


def ok(cond, texto):
    _cuenta[0] += 1
    print(f"  {'ok  ' if cond else 'FALLO'} {texto}")
    if not cond:
        _fallos.append(texto)


def igual(a, b, texto):
    ok(a == b, texto if a == b else f"{texto}\n        esperado {b!r}\n        y salió  {a!r}")


GUION = ("{0} — Un baño pequeño\nUso: adaptar\nFormato: vertical\nDuración: 30 s\nCTA: Escríbenos\n\n"
         "ESCENA 1\nVoz: «Tu baño parece pequeño.»\n")


def prueba_bloques(web):
    print("\n[1] dos pestañas del mismo guion")
    pid = Proyecto.crear(servidor.raiz_proyectos(), "dos pestañas").id
    ruta = f"/api/proyectos/{pid}/pasos/guion/params"

    def manda(cambios, **mas):
        return web.put(ruta, json=dict({"params": {}, "bloques_cambiados": cambios}, **mas))

    def guardados():
        return servidor.contexto(pid).estado.params("guion").get("bloques")
    ok(manda({"B01": {"texto": "lo de la primera"}}).status_code == 200, "la primera pestaña guarda su bloque")
    ok(manda({"B02": {"texto": "lo de la segunda"}}).status_code == 200, "la segunda, el suyo")
    igual(guardados(), {"B01": {"texto": "lo de la primera"}, "B02": {"texto": "lo de la segunda"}},
          "y están los dos")
    manda({"B01": None})
    igual(guardados(), {"B02": {"texto": "lo de la segunda"}}, "null quita la corrección de ese bloque y nada más")
    igual(manda({"B02": "texto suelto"}).status_code, 400, "algo que no es una entrada no entra")
    igual(guardados(), {"B02": {"texto": "lo de la segunda"}}, "ni estropea lo que había")


def prueba_parrilla(web):
    cid = web.post("/api/clientes", json={"nombre": "Casa Clara"}).json()["cliente"]["id"]
    ruta = f"/api/parrilla/proyectos/{cid}/guiones"
    r = web.post(ruta, json={"texto": GUION.format("A01"), "avisar_repetidos": True})
    igual(r.status_code, 201, "el primero entra sin preguntar")
    gid = r.json()["guiones"][0]

    print("\n[2] un guion que cambió en otro sitio")
    leido = web.get(f"{ruta}/{gid}").json()["texto"]
    web.put(f"{ruta}/{gid}", json={"texto": leido.replace("pequeño.", "enorme."), "texto_antes": leido})
    r = web.put(f"{ruta}/{gid}", json={"texto": leido.replace("Tu baño", "Mi baño"), "texto_antes": leido})
    igual((r.status_code, r.json().get("cambio_fuera")), (409, True), "la segunda pestaña no pisa a la primera: pregunta")
    ok("enorme." in web.get(f"{ruta}/{gid}").json()["texto"], "y lo de la primera sigue")
    r = web.put(f"{ruta}/{gid}", json={"texto": leido.replace("Tu baño", "Mi baño")})
    ok(r.status_code == 200 and "Mi baño" in r.json()["texto"], "si se confirma (sin `texto_antes`), se guarda")
    igual(web.put(f"{ruta}/{gid}", json={"estado": "publicado"}).status_code, 200, "cambiar el estado no pregunta nada")

    print("\n[3] un guion que ya está")
    cuantos = lambda: sum(len(m["guiones"]) for m in web.get(  # noqa: E731
        f"/api/parrilla/proyectos/{cid}").json()["matrices"])
    antes = cuantos()
    r = web.post(ruta, json={"texto": GUION.format("A01"), "avisar_repetidos": True})
    igual((r.status_code, r.json().get("repetidos")), (409, ["A01"]), "con un código que ya está, avisa y dice cuál")
    igual(cuantos(), antes, "y no guarda nada")
    igual(web.post(ruta, json={"texto": GUION.format("A01")}).status_code, 201, "confirmado, entra la copia")
    igual(web.post(ruta, json={"texto": GUION.format("A02"), "avisar_repetidos": True}).status_code, 201,
          "y uno distinto entra sin preguntar")


def prueba_piloto():
    print("\n[4] lo gastado al parar el piloto")
    P = servidor._piloto()
    raiz = servidor.raiz_proyectos()
    pid = Proyecto.crear(raiz, "parado a mano").id
    ficha = {"estado": "trabajando", "pid": pid, "etapa": "imagenes"}

    class Doble:                                              # noqa: B903
        """Las fichas del piloto, en memoria."""
        def __getattr__(self, nombre):
            return getattr(P, nombre)

        def leer(self, _raiz, _vid):
            return dict(ficha)

        def cambiar(self, _raiz, _vid, **cambios):
            ficha.update(cambios)
            return dict(ficha)
    ctx = servidor.contexto(pid)
    reales = servidor._piloto, servidor._piloto_gastado, ctx.gestor.lanzar, ctx.gestor.esperar
    servidor._piloto = lambda: Doble()
    servidor._piloto_gastado = lambda _ctx: 0.0167
    ctx.gestor.lanzar = lambda *a, **k: "t1"
    ctx.gestor.esperar = lambda _t: {"estado": "cancelado"}
    try:
        servidor._piloto_correr(raiz, "v1")
        igual((ficha["estado"], ficha.get("coste_usd")), ("cancelado", 0.017), "parado a mano dice lo que ya se pagó")
    finally:
        servidor._piloto, servidor._piloto_gastado, ctx.gestor.lanzar, ctx.gestor.esperar = reales


def prueba_cifras(web):
    print("\n[5] cifras que la pantalla no inventa")
    igual(web.get("/api/ajustes").json().get("usd_minuto_dictado"), 0.003, "el minuto de dictado sale del servidor")
    real = servidor.COSTE.tarifas
    servidor.COSTE.tarifas = lambda: {"openai": {"usd_por_minuto_dictado": 0.01}}
    try:
        igual(servidor._usd_minuto_dictado(), 0.01, "y de tarifas.json si está ahí")
    finally:
        servidor.COSTE.tarifas = real
    presets = servidor._presets()
    real = presets.listar
    presets.listar = lambda: {"presets": {"canal": [
        {"id": "e1", "nombre": "Con", "datos": {"estilo": {"referencias": ["a", "b", "c"]}}},
        {"id": "e2", "nombre": "Sin", "datos": {}}]}}
    try:
        estilos = web.get("/api/parrilla/proyectos").json()["estilos"]
        igual([(e["id"], e["laminas"]) for e in estilos], [("e1", 3), ("e2", 0)],
              "el diálogo del piloto sabe cuántas láminas tiene cada estilo")
    finally:
        presets.listar = real


def main():
    print("MEDIOS Y LEVES DE LAS PANTALLAS (23-12-2026)")
    servidor.fijar_raiz_proyectos(os.environ["ESTUDIO_PROYECTOS"])
    web = TestClient(servidor.app)
    for prueba in (lambda: prueba_bloques(web), lambda: prueba_parrilla(web), prueba_piloto,
                   lambda: prueba_cifras(web)):
        try:
            prueba()
        except Exception:                                    # noqa: BLE001
            _fallos.append("una prueba lanzó un error")
            print(traceback.format_exc())
    print("\n" + "=" * 70)
    if _fallos:
        print(f"FALLAN {len(_fallos)} de {_cuenta[0]} comprobaciones:")
        for fallo in _fallos:
            print(f"  - {fallo.splitlines()[0]}")
        return 1
    print(f"MEDIOS PANTALLAS OK: {_cuenta[0]} comprobaciones pasan")
    return 0


if __name__ == "__main__":
    sys.exit(main())

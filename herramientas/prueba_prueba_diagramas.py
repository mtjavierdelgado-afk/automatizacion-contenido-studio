#!/usr/bin/env python3
"""PRUEBA DE `asvs probar diagramas` (herramientas/prueba_diagramas_real.py), gratis.

La prueba real gasta ~1 $ y solo se puede lanzar en el servidor. Esto la corre
entera contra un Studio FALSO (un servidor HTTP en este proceso con un vídeo de
prueba en disco) y mira que:

  1. las comprobaciones puras cuentan bien (las cifras del guion, el tope de
     «Equilibrado» con los planos que se dibujan, el juicio de Claude);
  2. con un vídeo bueno sale APROBADA y crea el vídeo con «Diagramas:
     equilibrada», calidad baja, documental e imágenes que siguen la voz;
  3. con un vídeo malo (un diagrama fuera de su tramo, un gráfico pagado,
     una imagen pagada dos veces) lo canta;
  4. si lo previsto pasa del tope, para ANTES de lanzar la tanda;
  5. si no hay ningún estilo de dibujo, para sin crear nada.

Sin Claude (el juez va apagado) y sin dinero.

    python herramientas/prueba_prueba_diagramas.py
"""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "herramientas"))
sys.path.insert(0, RAIZ)

import prueba_diagramas_real as PD  # noqa: E402

_ok = 0
_fallos = []


def ok(condicion, que):
    global _ok
    if condicion:
        _ok += 1
        print(f"  ok   {que}")
    else:
        _fallos.append(que)
        print(f"      FALLO: {que}")


GUION = [
    {"id": "B001", "texto": "En EstadoPlay alquilamos consolas para tus fiestas en Lima."},
    {"id": "B002", "texto": "Una hora de PS5 cuesta 12 soles y una de simulador, 25 soles."},
    {"id": "B003", "texto": "El 35 % de nuestros clientes reserva por WhatsApp."},
    {"id": "B004", "texto": "Primero eliges la consola, luego la hora y al final pagas."},
]

GRAFICO = {"tipo": "grafico", "palabras": ["12 soles"],
           "config": {"clase": "barras", "titulo": "Precio por hora", "unidad": "S/",
                      "datos": [{"etiqueta": "PS5", "valor": 12, "cita": "PS5 cuesta 12 soles"},
                                {"etiqueta": "Simulador", "valor": 25, "cita": "simulador, 25 soles"}]}}

DIAGRAMA = "a clean explanatory diagram filling the frame: simple flat shapes"


class Mundo:
    def __init__(self, proyectos, bueno=True, prevision=0.8, estilos=None):
        self.proyectos = proyectos
        self.bueno = bueno
        self.prevision = prevision
        self.estilos = estilos if estilos is not None else [
            {"id": "foto1", "nombre": "Foto", "tipo": "canal",
             "datos": {"estilo": {"modo": "foto", "referencias": ["a.png"]}}},
            {"id": "dib1", "nombre": "Dibujo", "tipo": "canal",
             "datos": {"estilo": {"referencias": ["b.png"]}}}]
        self.peticiones = []
        self.salud = 200
        self.revisor = "manual"
        self.claves = [{"proveedor": x, "estado": "ok"} for x in ("openai", "cartesia", "claude")]
        self.olvidar = set()          # tandas cuyo trabajo el Studio «olvida» (reinicio)
        self.dejar_a_medias = False   # y si al olvidarlo quedan tareas pendientes
        self.otro_grafico = False     # un gráfico en el catálogo que ningún plano lleva
        self.colgar = set()           # tandas cuyo trabajo sigue «ejecutando» para siempre
        self.pid = "vid_diag"
        self.params = {}
        self.hechas = set()
        self.coste = 0.0

    # el vídeo en disco, como lo deja el Studio tras cada tanda
    def hacer(self, tanda):
        raiz = os.path.join(self.proyectos, self.pid)
        def activa(paso):
            os.makedirs(os.path.join(raiz, "pasos", paso, "v1"), exist_ok=True)
            with open(os.path.join(raiz, "pasos", paso, "activa.json"), "w") as fh:
                json.dump({"activa": 1}, fh)
            return os.path.join(raiz, "pasos", paso, "v1")
        if tanda == "guion":
            with open(os.path.join(activa("guion"), "guion.json"), "w", encoding="utf-8") as fh:
                json.dump({"bloques_detalle": GUION}, fh, ensure_ascii=False)
        elif tanda == "video":
            carpeta = activa("assets")
            os.makedirs(os.path.join(carpeta, "escenas"), exist_ok=True)
            os.makedirs(os.path.join(carpeta, "assets", "componentes"), exist_ok=True)
            self.params["catalogo"] = {
                "reparto": {}, "sets": {"sala": {}}, "beats": [], "diagramas": "equilibrada",
                "explicativos": [{"desde": "B004", "hasta": "B004", "bloques": ["B004"]}],
                "componentes": dict({"grafico_precios": GRAFICO},
                                    **({"grafico_otro": GRAFICO} if self.otro_grafico else {}))}
            escenas = []
            for i in range(1, 13):
                sid = f"S{i:03d}"
                bloque = ["B001", "B002", "B003", "B004"][min(3, (i - 1) // 3)]
                e = {"id": sid, "origen": {"bloque": bloque}, "carta": "medio"}
                ficha = {"origen": "generada", "prompt": "a room"}
                if sid == "S005":
                    e["componente"] = "grafico_precios"
                    ficha = {"origen": "componente", "coste": 0.0, "prompt": ""}
                if sid == "S011":
                    e["carta"] = "diagrama"
                    ficha["prompt"] = DIAGRAMA
                if not self.bueno and sid == "S002":
                    e["carta"] = "diagrama"                         # FUERA de su tramo
                escenas.append(e)
                with open(os.path.join(carpeta, "escenas", f"{sid}.json"), "w") as fh:
                    json.dump(ficha, fh)
                open(os.path.join(carpeta, "escenas", f"{sid}.png"), "wb").close()
            open(os.path.join(carpeta, "assets", "componentes", "grafico_precios.png"), "wb").close()
            with open(os.path.join(carpeta, "plan.json"), "w") as fh:
                json.dump({"escenas": escenas}, fh)
        elif tanda == "render":
            mp4 = os.path.join(activa("render"), "video.mp4")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=64x64:d=40",
                            "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", "40", "-shortest",
                            "-c:v", "libx264", "-c:a", "aac", mp4], check=False)
        self.hechas.add(tanda)
        self.coste += {"guion": 0.0, "voz": 0.02, "video": 0.6, "render": 0.0}[tanda]

    def eventos(self):
        unidades = [f"escena:S{i:03d}" for i in range(1, 13) if i != 5]
        if not self.bueno:
            unidades += ["escena:S005", "escena:S003"]               # gráfico pagado y una repetida
        return [{"unidad": u} for u in unidades]


def servidor(mundo):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _r(self, codigo, datos):
            cuerpo = json.dumps(datos).encode()
            self.send_response(codigo)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def _cuerpo(self):
            largo = int(self.headers.get("Content-Length") or 0)
            return json.loads(self.rfile.read(largo) or b"{}")

        def do_GET(self):
            ruta = self.path
            mundo.peticiones.append(("GET", ruta))
            p = f"/api/proyectos/{mundo.pid}"
            if ruta == "/api/salud":
                return self._r(mundo.salud, {"ok": mundo.salud == 200})
            if ruta == "/api/ajustes":
                return self._r(200, {"ajustes": {"revisor_modo": mundo.revisor}})
            if ruta == "/api/presets-light":
                return self._r(200, {"presets": mundo.estilos})
            if ruta.startswith("/api/trabajos?"):
                return self._r(200, {"trabajos": []})
            m = re.match(r"^/api/trabajos/(\w+)$", ruta)
            if m:
                if m.group(1)[1:] in mundo.olvidar:
                    return self._r(404, {"detail": "no existe"})
                if m.group(1)[1:] in mundo.colgar:
                    return self._r(200, {"estado": "ejecutando", "progreso": 0.5})
                return self._r(200, {"estado": "listo"})
            if ruta == p + "/diagramas":
                return self._r(200, {"modo": mundo.params.get("diagramas") or ""})
            m = re.match(r"^" + p + r"/generar\?tanda=(\w+)", ruta)
            if m:
                tanda = m.group(1)
                if tanda in mundo.hechas and not (tanda in mundo.olvidar and mundo.dejar_a_medias):
                    return self._r(200, {"tareas": 0})
                return self._r(200, {"tareas": 1, "coste": {"usd_por_generar":
                                                            mundo.prevision if tanda == "video" else 0.02}})
            if ruta == p + "/coste":
                return self._r(200, {"total_usd": mundo.coste})
            if ruta == p + "/pasos/assets":
                return self._r(200, {"params": mundo.params})
            if ruta.startswith(p + "/coste/eventos"):
                return self._r(200, {"eventos": mundo.eventos()})
            if ruta == p + "/repaso":
                return self._r(200, {"notas": []})
            return self._r(404, {"detail": ruta})

        def do_POST(self):
            cuerpo = self._cuerpo()
            mundo.peticiones.append(("POST", self.path, cuerpo))
            if self.path == "/api/claves/probar":
                return self._r(200, {"pruebas": mundo.claves})
            m = re.match(r"^/api/presets-light/(\w+)/video$", self.path)
            if m:
                mundo.params.update({"diagramas": (cuerpo.get("opciones") or {}).get("diagramas")})
                return self._r(201, {"proyecto": {"id": mundo.pid}})
            if self.path == f"/api/proyectos/{mundo.pid}/generar":
                mundo.hacer(cuerpo["tanda"])
                return self._r(202, {"trabajo_id": "t" + cuerpo["tanda"]})
            return self._r(404, {"detail": self.path})

        def do_PUT(self):
            cuerpo = self._cuerpo()
            mundo.peticiones.append(("PUT", self.path, cuerpo))
            if self.path.endswith("/pasos/assets/params"):
                mundo.params.update(cuerpo.get("params") or {})
                return self._r(200, {})
            return self._r(404, {"detail": self.path})

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def correr(mundo, *extra, juez=None):
    srv = servidor(mundo)
    os.environ["ESTUDIO_PROYECTOS"] = mundo.proyectos
    viejo = sys.argv
    sys.argv = ["prueba_diagramas_real.py", "--api", f"http://127.0.0.1:{srv.server_address[1]}",
                *([] if juez else ["--sin-juez"]), *extra]
    viejo_juez = PD.PR._juez
    if juez:
        PD.PR._juez = juez
    salida = io.StringIO()
    try:
        with redirect_stdout(salida):
            codigo = PD.main()
    finally:
        sys.argv = viejo
        PD.PR._juez = viejo_juez
        srv.shutdown()
    return codigo, salida.getvalue()


def prueba_puras():
    print("\n[1. las comprobaciones puras]")
    ok(PD.cifras_en_texto("cuesta 12 soles, la otra veinticinco y el treinta y cinco por ciento")
       == {12: True, 25: True, 35: True}, "las cifras con dígitos y con letras")
    ok(PD.cifras_en_texto("cuesta 120 soles y 2500")[12] is False, "«120» no es «12»")
    plan = {"escenas": [{"id": f"S{i:02d}", "origen": {"bloque": "B1" if i < 18 else "B2"},
                         "carta": "diagrama" if i in (18, 19) else "medio"} for i in range(1, 21)]
            + [{"id": "C1", "cartela": {"plantilla": "cifra"}, "origen": {"bloque": "B2"}},
               {"id": "G1", "componente": "g", "origen": {"bloque": "B1"}}]}
    cat = {"explicativos": [{"bloques": ["B2"]}], "componentes": {"g": GRAFICO}}
    a = PD.analizar(plan, cat)
    ok(len(a["dibujables"]) == 20 and a["tope"] == 3,
       f"el tope cuenta solo los planos que se dibujan (20 → 3; sale {a['tope']})")
    ok(a["diagramas"] == ["S18", "S19"] and not a["fuera"], "los diagramas, dentro de su tramo")
    ok(a["graficos_en_planos"] == {"G1": "g"}, "el plano del gráfico")
    ok(a["cartelas_en_tramo"] == ["C1"], "y la cartela que cayó en el tramo")
    plan["escenas"][0]["carta"] = "diagrama"
    ok(PD.analizar(plan, cat)["fuera"] == ["S01"], "un diagrama fuera de su tramo se ve")
    ok(PD.juicio({"correcto": "Sí"}, "correcto") == "si" and PD.juicio({}, "x") == "?",
       "el juicio de Claude se lee")


def prueba_buena():
    print("\n[2. un vídeo bueno]")
    temporal = tempfile.mkdtemp(prefix="probar_diag_")
    try:
        mundo = Mundo(os.path.join(temporal, "proyectos"))
        codigo, salida = correr(mundo)
        ok(codigo == 0 and "PRUEBA DE LOS DIAGRAMAS APROBADA" in salida,
           "sale APROBADA" + ("" if codigo == 0 else "\n" + salida[-1500:]))
        creado = next((c for m, r, *c in mundo.peticiones if m == "POST" and r.endswith("/video")), [{}])[0]
        op = creado.get("opciones") or {}
        ok(op.get("diagramas") == "equilibrada" and op.get("tipo_relato") == {"modo": "documental"}
           and op.get("imagenes") == "voz", "crea el vídeo con Diagramas: equilibrada, documental y voz")
        ok(re.search(r"/api/presets-light/dib1/video", str(mundo.peticiones)) is not None,
           "con el estilo de DIBUJO, no el de foto")
        ok(mundo.params.get("calidad") == "low", "en calidad baja")
        lanzadas = [c[0]["tanda"] for m, r, *c in mundo.peticiones if m == "POST" and r.endswith("/generar")]
        ok(lanzadas == ["guion", "voz", "video", "render"], f"las cuatro tandas, en orden ({lanzadas})")
        ok("S005 lleva el gráfico «grafico_precios» y no se pagó ninguna imagen" in salida,
           "ve el gráfico sin pagar")
        ok("sale el plano «diagrama» en un tramo que explica" in salida, "ve el diagrama en su tramo")
        informes = os.listdir(os.path.join(mundo.proyectos, "_sistema", "pruebas_reales"))
        ok(any(n.startswith("diagramas_") for n in informes) and "en_curso_diagramas.json" not in informes,
           "deja su informe y borra el estado a medias")
    finally:
        shutil.rmtree(temporal, ignore_errors=True)


def prueba_mala():
    print("\n[3. un vídeo malo]")
    temporal = tempfile.mkdtemp(prefix="probar_diag_")
    try:
        mundo = Mundo(os.path.join(temporal, "proyectos"), bueno=False)
        codigo, salida = correr(mundo)
        ok(codigo == 1 and "CON FALLOS" in salida, "sale CON FALLOS")
        ok("✗ ningún plano «diagrama» fuera de los tramos que explican" in salida,
           "canta el diagrama fuera de su tramo")
        ok("✗ S005 lleva el gráfico" in salida, "canta el gráfico pagado")
        ok("✗ cada imagen se pagó UNA vez" in salida, "canta la imagen pagada dos veces")
    finally:
        shutil.rmtree(temporal, ignore_errors=True)


def prueba_tope():
    print("\n[4. el tope]")
    temporal = tempfile.mkdtemp(prefix="probar_diag_")
    try:
        mundo = Mundo(os.path.join(temporal, "proyectos"), prevision=3.0)
        codigo, salida = correr(mundo)
        ok(codigo == 1 and "PARADA POR EL TOPE antes de «video»" in salida, "para por el tope")
        ok("video" not in mundo.hechas, "y NO lanza la tanda de imágenes")
    finally:
        shutil.rmtree(temporal, ignore_errors=True)


def prueba_sin_dibujo():
    print("\n[5. sin estilo de dibujo]")
    temporal = tempfile.mkdtemp(prefix="probar_diag_")
    try:
        mundo = Mundo(os.path.join(temporal, "proyectos"), estilos=[
            {"id": "foto1", "tipo": "canal", "datos": {"estilo": {"modo": "foto", "referencias": ["a"]}}}])
        codigo, salida = correr(mundo)
        ok(codigo == 1 and "hay un estilo de DIBUJO" in salida, "para y lo dice")
        ok(not any(m == "POST" and r.endswith("/video") for m, r, *_ in mundo.peticiones),
           "sin crear ningún vídeo")
    finally:
        shutil.rmtree(temporal, ignore_errors=True)


def prueba_retomar():
    print("\n[6. cortes y retomar sin volver a pagar]")
    temporal = tempfile.mkdtemp(prefix="probar_diag_")
    try:
        proyectos = os.path.join(temporal, "proyectos")
        estado = os.path.join(proyectos, "_sistema", "pruebas_reales", "en_curso_diagramas.json")
        # el Studio se reinicia a mitad de las imágenes y quedan algunas por hacer
        mundo = Mundo(proyectos)
        mundo.olvidar, mundo.dejar_a_medias = {"video"}, True
        codigo, salida = correr(mundo)
        ok(codigo == 2 and "se cortó al reiniciarse el Studio" in salida and os.path.isfile(estado),
           "un reinicio a mitad de tanda deja la prueba a medias, con su estado")
        # al volver a escribir el comando, con el Studio caído: no se borra nada
        mundo.salud = 503
        codigo, salida = correr(mundo, "--seguir")
        ok(codigo == 2 and os.path.isfile(estado), "con el Studio caído al retomar, el estado se conserva")
        # y con el Studio de vuelta: se relanza SOLO lo pendiente, en el mismo vídeo
        mundo.salud, mundo.olvidar, mundo.dejar_a_medias = 200, set(), False
        mundo.hechas.discard("video")
        antes = len([1 for m, r, *_ in mundo.peticiones if m == "POST" and r.endswith("/video")])
        codigo, salida = correr(mundo, "--seguir")
        creados = len([1 for m, r, *_ in mundo.peticiones if m == "POST" and r.endswith("/video")])
        ok(codigo == 0 and "RETOMANDO" in salida and creados == antes == 1,
           "retoma el MISMO vídeo, sin crear otro" + ("" if codigo == 0 else "\n" + salida[-1200:]))
        ok(not os.path.isfile(estado), "y al terminar borra el estado")
        ok(salida.count("el vídeo lleva «Diagramas: equilibrada»") == 1,
           "sin repetir líneas del informe al retomar")
    finally:
        shutil.rmtree(temporal, ignore_errors=True)


def prueba_colgada():
    print("\n[6b. una tanda que tarda más del plazo]")
    temporal = tempfile.mkdtemp(prefix="probar_diag_")
    viejo = PD.PR.Api.trabajo
    try:
        proyectos = os.path.join(temporal, "proyectos")
        estado = os.path.join(proyectos, "_sistema", "pruebas_reales", "en_curso_diagramas.json")
        mundo = Mundo(proyectos)
        mundo.colgar = {"video"}
        # un plazo de 0 s, para no esperar una hora de verdad
        PD.PR.Api.trabajo = lambda self, tid, limite_s=3600, etiqueta="": viejo(
            self, tid, 0 if tid == "tvideo" else limite_s, etiqueta)
        codigo, salida = correr(mundo)
        guardado = json.load(open(estado)) if os.path.isfile(estado) else {}
        ok(codigo == 2 and "sigue en marcha" in salida
           and ((guardado.get("tandas") or {}).get("video") or {}).get("tid") == "tvideo",
           "pausa y conserva el trabajo para seguir esperándolo")
        PD.PR.Api.trabajo = viejo
        mundo.colgar = set()
        codigo, salida = correr(mundo, "--seguir")
        lanzadas = [c[0]["tanda"] for m, r, *c in mundo.peticiones if m == "POST" and r.endswith("/generar")]
        ok(codigo == 0 and lanzadas.count("video") == 1, "al retomar lo espera sin relanzarlo")
    finally:
        PD.PR.Api.trabajo = viejo
        shutil.rmtree(temporal, ignore_errors=True)


def prueba_claves_y_revisor():
    print("\n[7. varias cuentas de Claude, el revisor y un estilo de foto]")
    temporal = tempfile.mkdtemp(prefix="probar_diag_")
    try:
        mundo = Mundo(os.path.join(temporal, "proyectos"))
        mundo.claves = [{"proveedor": "openai", "estado": "ok"}, {"proveedor": "cartesia", "estado": "ok"},
                        {"proveedor": "claude", "estado": "ok"},
                        {"proveedor": "claude", "estado": "cupo", "mensaje": "respaldo agotado"}]
        codigo, salida = correr(mundo)
        ok(codigo == 0, "con una cuenta de Claude buena y la de respaldo agotada, sigue")
        mundo = Mundo(os.path.join(temporal, "p2"))
        mundo.revisor = "automatico"
        codigo, salida = correr(mundo)
        ok(codigo == 1 and "no se lanza" in salida and not mundo.hechas,
           "con el revisor en automático para ANTES de pagar nada")
        mundo = Mundo(os.path.join(temporal, "p3"))
        mundo.revisor = "automatico"
        codigo, _s = correr(mundo, "--con-revisor")
        ok(codigo == 0 and "video" in mundo.hechas, "y con --con-revisor sigue")
        mundo = Mundo(os.path.join(temporal, "p4"))
        codigo, salida = correr(mundo, "--estilo", "foto1")
        ok(codigo == 1 and not mundo.hechas, "un estilo de foto pedido a mano no vale: no paga nada")
    finally:
        shutil.rmtree(temporal, ignore_errors=True)


def prueba_juez():
    print("\n[8. el juez]")
    temporal = tempfile.mkdtemp(prefix="probar_diag_")
    try:
        preguntas = []

        def juez(instruccion, cwd):
            preguntas.append(instruccion)
            if "gráfico de clase" in instruccion:
                return {"correcto": "si", "por_que": "se leen 12 y 25"}
            return {"diagrama": "no", "por_que": "es una foto de una sala"}
        mundo = Mundo(os.path.join(temporal, "proyectos"))
        mundo.otro_grafico = True
        codigo, salida = correr(mundo, juez=juez)
        graficos = [p for p in preguntas if "gráfico de clase «barras»" in p]
        ok(len(graficos) == 1 and "grafico_precios" in graficos[0],
           "pregunta solo por el gráfico que lleva un plano (no por el que no se dibujó)")
        ok("falta la imagen del gráfico" not in salida, "sin falso fallo por el gráfico sin plano")
        ok("! S011: Claude ve un diagrama" in salida and codigo == 0,
           "si el generador no dibujó un esquema, es un aviso, no un fallo")
    finally:
        shutil.rmtree(temporal, ignore_errors=True)


def main():
    print("PRUEBA DE asvs probar diagramas")
    prueba_puras()
    prueba_buena()
    prueba_mala()
    prueba_tope()
    prueba_sin_dibujo()
    prueba_retomar()
    prueba_colgada()
    prueba_claves_y_revisor()
    prueba_juez()
    print("\n" + "=" * 70)
    if _fallos:
        print(f"FALLAN {len(_fallos)} de {_ok + len(_fallos)} comprobaciones:")
        for f in _fallos:
            print(f"  - {f.splitlines()[0]}")
        return 1
    print(f"PROBAR DIAGRAMAS OK: {_ok} comprobaciones pasan")
    return 0


if __name__ == "__main__":
    sys.exit(main())

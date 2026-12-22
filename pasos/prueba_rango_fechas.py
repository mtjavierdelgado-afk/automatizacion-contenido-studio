"""Prueba de RANGO-FECHAS: un periodo «del … al …» en Publicar → Resultados, y la
retencion de Meta tambien en la vuelta automatica de las cifras.

Sin red, sin claves y sin pedir nada a nadie:

  1. `rango_fechas`: los dias de siempre, un desde/hasta con los dos dias
     incluidos (hora de Lima), al reves, sin hasta, mal escrito, mas de un ano;
  2. `resultados` y `lo_que_funciono` con un periodo de fechas: entra lo
     publicado esos dias y nada mas; sin fechas, todo como antes;
  3. `palabras_y_ganchos` por la ruta, con fechas;
  4. la vuelta automatica: con token de Meta pide la retencion de los mismos
     posts (sin gastar del cupo de Upload-Post); sin token, no la pide.

    python pasos/prueba_rango_fechas.py
"""
import datetime as dt
import os
import shutil
import sys
import tempfile
import time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "pasos"))

CARPETA = tempfile.mkdtemp(prefix="rango_fechas_prueba_")
os.environ["ESTUDIO_SECRETOS"] = os.path.join(CARPETA, "secretos")
os.environ["ESTUDIO_BITACORA_GLOBAL"] = os.path.join(CARPETA, "bitacora_global.jsonl")
for var in ("UPLOADPOST_API_KEY", "ESTUDIO_UPLOADPOST_SIMULADO", "ESTUDIO_SIMULAR"):
    os.environ.pop(var, None)

import publicar as P  # noqa: E402
import publicar_auto as A  # noqa: E402

_ok = 0
_fallos = []


def ok(condicion, texto):
    global _ok
    if condicion:
        _ok += 1
        print(f"  ok   {texto}")
    else:
        _fallos.append(texto)
        print(f"  FALLO {texto}")


def igual(obtenido, esperado, texto):
    ok(obtenido == esperado, f"{texto} (sale {obtenido!r}, se esperaba {esperado!r})")


def lanza(fn, texto, codigo=400):
    try:
        fn()
    except P.ErrorPublicar as fallo:
        igual(fallo.codigo, codigo, f"{texto}: «{fallo}»")
        return
    ok(False, f"{texto}: no dio error")


def prueba_rango():
    print("\n[1] rango_fechas")
    inicio, fin, dias, rango = P.rango_fechas(30)
    ok(fin is None and rango is None and dias == 30, "sin fechas: los últimos 30 días, como antes")
    ok(abs((P.ahora_lima() - inicio).total_seconds() - 30 * 86400) < 5, "desde hace 30 días")
    igual(P.rango_fechas("raro")[2], 30, "unos días mal escritos: 30, como antes")
    igual(P.rango_fechas(9999)[2], 365, "y como mucho 365")
    igual(P.rango_fechas(7, "", "2026-01-01")[3], None, "un «hasta» sin «desde» no cambia nada")

    inicio, fin, dias, rango = P.rango_fechas(30, "2026-12-01", "2026-12-15")
    igual(P._iso_lima(inicio), "2026-12-01T00:00:00", "empieza el día 1 a medianoche de Lima")
    igual(P._iso_lima(fin), "2026-12-16T00:00:00", "y acaba al terminar el 15 (el 15 entra)")
    igual(dias, 15, "15 días")
    igual(rango, {"desde": "2026-12-01", "hasta": "2026-12-15"}, "y lo devuelve para la pantalla")
    igual(inicio.utcoffset(), dt.timedelta(hours=-5), "en hora de Lima")

    _i, _f, dias, rango = P.rango_fechas(30, "2026-12-15", "2026-12-01")
    igual((rango["desde"], rango["hasta"], dias), ("2026-12-01", "2026-12-15", 15),
          "al revés se da la vuelta")
    _i, _f, dias, rango = P.rango_fechas(30, "2026-12-05", "2026-12-05")
    igual(dias, 1, "un solo día")
    _i, fin, _d, rango = P.rango_fechas(30, "2026-11-01")
    igual(rango["hasta"], P.ahora_lima().date().isoformat(), "sin «hasta», hasta hoy")
    lanza(lambda: P.rango_fechas(30, "01/12/2026"), "una fecha mal escrita es un 400")
    lanza(lambda: P.rango_fechas(30, "2026-12-01", "2026-13-40"), "y un «hasta» imposible también")
    lanza(lambda: P.rango_fechas(30, "20261201"), "sin guiones tampoco (Python lo aceptaría)")
    lanza(lambda: P.rango_fechas(30, "2026-W49-1"), "ni una semana ISO")
    lanza(lambda: P.rango_fechas(30, "2024-01-01", "2026-01-01"), "más de un año es un 400")
    _i, _f, dias, _r = P.rango_fechas(30, "2024-01-01", "2024-12-31")
    igual(dias, 366, "un año bisiesto entero sí cabe")


def _sembrar(raiz):
    """Un vídeo con envíos en fechas conocidas (hora de Lima)."""
    filas = [("tiktok", "2026-11-30T23:59", 1),       # justo antes del periodo
             ("tiktok", "2026-12-01T00:00", 10),      # el primer minuto: entra
             ("instagram", "2026-12-07T19:00", 100),
             ("facebook", "2026-12-15T23:59", 1000),  # el último minuto: entra
             ("youtube", "2026-12-16T00:00", 10000),  # el día siguiente: fuera
             ("tiktok", "2026-12-10T10:00", None)]    # sin cifras todavía
    envios = []
    for i, (red, cuando, vistas) in enumerate(filas):
        m = {"vistas": vistas, "me_gusta": 1} if vistas is not None else {}
        envios.append({"id": f"e{i}", "red": red, "estado": "publicado", "cuando": cuando,
                       "post_id": f"p{i}", "metricas": m})
    P._escribir(P._ruta_video(raiz, "rf"), {"envios": envios, "textos": {}, "redes": []})
    return [{"pid": "rf", "nombre": "RF", "cliente": ""}]


def prueba_resultados():
    print("\n[2] resultados y lo que mejor funcionó con fechas")
    raiz = os.path.join(CARPETA, "proyectos")
    videos = _sembrar(raiz)
    res = P.resultados(raiz, videos, "", desde="2026-12-01", hasta="2026-12-15")
    igual(res["total"]["posts"], 4, "entran los 4 publicados del 1 al 15 (el sin cifras también cuenta)")
    igual(res["total"]["vistas"], 1110, "con sus vistas: 10 + 100 + 1000, sin el del 30-11 ni el del 16-12")
    igual(res["rango"], {"desde": "2026-12-01", "hasta": "2026-12-15"}, "dice el periodo")
    igual((res["desde"], res["dias"]), ("2026-12-01", 15), "y su inicio y sus días")
    igual(res["por_red"]["youtube"]["posts"], 0, "el del 16 a medianoche no entra")
    igual(res["sin_cifras"], 1, "el que aún no tiene cifras se cuenta aparte")
    solo_uno = P.resultados(raiz, videos, "", desde="2026-11-30", hasta="2026-11-30")
    igual((solo_uno["total"]["posts"], solo_uno["total"]["vistas"]), (1, 1), "un solo día: el 30-11")
    sin = P.resultados(raiz, videos, "", dias=30)
    igual(sin["rango"], None, "sin fechas no hay rango")
    # sin fechas, la cuenta de siempre: lo publicado desde hace 30 días hasta ahora
    inicio30 = P.rango_fechas(30)[0]
    a_mano = [e for e in P._leer_video(raiz, "rf")["envios"]
              if (P._leer_momento(e["cuando"]) or inicio30 - dt.timedelta(1)) >= inicio30]
    igual(sin["total"]["posts"], len(a_mano), "y salen los últimos 30 días como siempre (contados a mano)")
    igual(sin["dias"], 30, "con sus 30 días")
    lanza(lambda: P.resultados(raiz, videos, "", desde="ayer"), "una fecha rara en resultados: 400")

    lq = P.lo_que_funciono(raiz, videos, None, desde="2026-12-01", hasta="2026-12-15")
    igual([p["metricas"]["vistas"] for p in lq["posts"]], [1000, 100, 10],
          "lo que mejor funcionó: solo lo de esos días, de más a menos")
    igual(lq["rango"], {"desde": "2026-12-01", "hasta": "2026-12-15"}, "con su periodo")
    lq_red = P.lo_que_funciono(raiz, videos, None, red="instagram", desde="2026-12-01", hasta="2026-12-15")
    igual([p["red"] for p in lq_red["posts"]], ["instagram"], "y el filtro por red sigue")
    igual(P.lo_que_funciono(raiz, videos, None, dias=30)["rango"], None, "sin fechas, como antes")
    return raiz, videos


def prueba_ruta_palabras(raiz, videos):
    print("\n[3] palabras y ganchos con fechas")
    import publicar_informe as I
    inicio, fin, _d, _r = P.rango_fechas(30, "2026-12-01", "2026-12-15")
    r = I.palabras_y_ganchos(raiz, videos, None, desde=inicio, hasta=fin)
    ok(isinstance(r, dict) and "palabras" in r and "ganchos" in r, "acepta el periodo de fechas")
    # la ruta: que app.py pase las fechas (se mira el código, sin arrancar el Studio)
    fuente = open(os.path.join(RAIZ, "app.py"), encoding="utf-8").read()
    trozo = fuente[fuente.index("def publicar_palabras_y_ganchos"):][:1400]
    ok("rango_fechas" in trozo and "desde=inicio" in trozo, "la ruta de palabras usa el periodo de fechas")
    for ruta in ("def publicar_resultados", "def publicar_lo_que_funciono"):
        trozo = fuente[fuente.index(ruta):][:1400]
        ok("desde=desde" in trozo and "hasta=hasta" in trozo and "_por_publicar" in trozo,
           f"{ruta[4:]} pasa desde/hasta y convierte el error en un 400")


def prueba_vuelta_meta():
    print("\n[4] la vuelta automática pide también la retención a Meta")
    raiz = os.path.join(CARPETA, "vuelta")
    os.makedirs(P.carpeta(raiz), exist_ok=True)
    llamadas = {"meta": [], "upload": 0}
    guardado = {n: getattr(P, n) for n in ("estado_clave", "leer_guardadas", "actualizar_metricas",
                                          "actualizar_seguidores", "medir_meta", "_meta_activo")}
    guardado_a = {n: getattr(A, n) for n in ("_publicados", "_proyectos_con_cuentas")}
    try:
        P.estado_clave = lambda: {"puesta": True}
        P.leer_guardadas = lambda raiz_, pids, dias=35: {"actualizados": 0, "errores": []}

        def actualizar(raiz_, lista, **kw):
            llamadas["upload"] += 1
            return {"consultados": 1, "actualizados": 1, "errores": []}
        P.actualizar_metricas = actualizar
        P.actualizar_seguidores = lambda raiz_, cid: None

        def medir_meta(raiz_, pids, forzar=False, hasta=None, solo=None):
            llamadas["meta"].append((list(pids), forzar, hasta))
            return {"leidos": 2, "actualizados": 2, "pendientes": 0, "errores": []}
        P.medir_meta = medir_meta
        # más publicados que los que entran en la vuelta: el último no se pide
        lotes = [(f"2026-12-{20 - i:02d}", f"l{i}", [f"a{i}"]) for i in range(A.POSTS[0])]
        A._publicados = lambda raiz_: lotes + [("2026-11-01", "lv", ["viejo"])]
        A._proyectos_con_cuentas = lambda raiz_: []
        A.ESPACIO_S, espacio = 0, A.ESPACIO_S
        A.guardar(raiz, {"posts": A.POSTS[0]})
        conf = A.leer(raiz)
        conf_posts = conf.get("posts")

        P._meta_activo = lambda: True
        A._correr(raiz, "manual")
        ultima = A.leer(raiz).get("ultima") or {}
        ok(len(llamadas["meta"]) == 1, f"con token de Meta se le pregunta una vez ({len(llamadas['meta'])})")
        if llamadas["meta"]:
            pids, forzar, hasta = llamadas["meta"][0]
            esperados = sorted({p for _m, _l, lista in A._publicados(raiz)[:int(conf_posts)] for p in lista})
            igual(pids, esperados, "por los mismos posts de la vuelta (no todos los de siempre)")
            ok("viejo" not in pids, "el que no entra en la vuelta no se le pide a Meta")
            igual(forzar, False, "sin forzar: lo leído hace poco no se vuelve a pedir")
            ok(hasta is not None and 0 < hasta - time.time() <= A.TOPE_META_VUELTA_S + 1,
               f"con su tope de tiempo (unos {A.TOPE_META_VUELTA_S:.0f} s)")
        igual(ultima.get("meta"), 2, "la vuelta apunta cuántos actualizó Meta")
        ok(llamadas["upload"] >= 1, "y las cifras de Upload-Post siguen pidiéndose")

        llamadas["meta"].clear()
        P._meta_activo = lambda: False
        A._correr(raiz, "manual")
        igual(llamadas["meta"], [], "sin token de Meta no se le pregunta")
        igual((A.leer(raiz).get("ultima") or {}).get("meta"), 0, "y apunta 0")

        P._meta_activo = lambda: True
        P.medir_meta = lambda *a, **k: {"ocupado": True, "leidos": 0, "actualizados": 0,
                                        "pendientes": 0, "errores": []}
        A._correr(raiz, "manual")
        errores = [A._texto_aviso(e) for e in (A.leer(raiz).get("ultima") or {}).get("errores") or []]
        ok(any("Meta" in e for e in errores), f"si alguien ya la está pidiendo, lo dice y sigue: {errores}")

        def rompe(*a, **k):
            raise RuntimeError("se cayó")
        P.medir_meta = rompe
        A._correr(raiz, "manual")
        ultima = A.leer(raiz).get("ultima") or {}
        errores = [A._texto_aviso(e) for e in ultima.get("errores") or []]
        ok(any(e.startswith("Meta:") for e in errores), f"un fallo de Meta no tumba la vuelta: {errores}")
        ok(ultima.get("fin"), "y la vuelta termina")
        A.ESPACIO_S = espacio
    finally:
        for n, v in guardado.items():
            setattr(P, n, v)
        for n, v in guardado_a.items():
            setattr(A, n, v)


def prueba_pantalla():
    print("\n[5] la pantalla")
    js = open(os.path.join(RAIZ, "web", "app.js"), encoding="utf-8").read()
    ok("function mandosFechasResultados" in js and "'Fechas'" in js, "el botón «Fechas» y sus dos calendarios")
    ok("periodoResultadosClave() " in js or "periodoResultadosClave()" in js,
       "una respuesta de otro periodo no se pinta encima (clave del periodo)")
    carga = js[js.index("const rango = PUB.rangoResultados;"):][:3000]
    pyg = carga[carga.index("if (pedido === PUB.proyectoResultados) {"):][:400]
    ok("clavePeriodo === periodoResultadosClave()" in pyg.split("PUB.palabrasGanchos =")[0],
       "palabras y ganchos de otro periodo tampoco se pintan encima")
    ok("...periodo" in carga, "resultados y lo que mejor funcionó piden con el periodo")
    ok("rangoResultados: null" in js, "sin fechas al abrir: 30 días, como siempre")
    css = open(os.path.join(RAIZ, "web", "estilo.css"), encoding="utf-8").read()
    ok(".fechas-resultados" in css and ".fecha-resultados" in css, "y su estilo")


def main():
    prueba_rango()
    raiz, videos = prueba_resultados()
    prueba_ruta_palabras(raiz, videos)
    prueba_vuelta_meta()
    prueba_pantalla()
    shutil.rmtree(CARPETA, ignore_errors=True)
    print("\n" + "=" * 70)
    if _fallos:
        print(f"RANGO FECHAS CON FALLOS: {len(_fallos)} de {_ok + len(_fallos)} comprobaciones")
        for fallo in _fallos:
            print(f"  - {fallo}")
        return 1
    print(f"RANGO FECHAS OK: {_ok} comprobaciones pasan")
    return 0


if __name__ == "__main__":
    sys.exit(main())

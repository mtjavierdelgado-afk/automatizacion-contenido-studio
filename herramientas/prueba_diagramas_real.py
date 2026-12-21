#!/usr/bin/env python3
"""LA PRUEBA REAL DE LOS DIAGRAMAS (rama probar-diagramas, 03-12-2026).

    asvs probar diagramas              (en la consola del VPS, como root)
    asvs probar diagramas --estilo ID  con ese estilo (si no, uno de dibujo)
    asvs probar diagramas --tope 1.5   tope de gasto en dólares (1,50 por defecto)

Comprueba con UN vídeo de verdad, sin que tengas que tocar nada, lo que hacen
los «Diagramas por contenido» (rama diagramas-por-contenido, unida el 05-11):

  - que las cifras del guion salen en un GRÁFICO dibujado por el Studio, exacto
    y gratis (ninguna imagen pagada para ese plano);
  - que el plano «diagrama» sale donde la voz EXPLICA algo y no al azar, y no
    más de lo que permite «Equilibrado» (1 de cada 8 planos);
  - que lo gastado cuadra con lo prometido, cada imagen se paga una vez y el
    vídeo se monta;
  - y, con tu cuenta de Claude mirando las imágenes (sin dinero), que el
    gráfico se lee y dice las cifras del guion, y que el plano «diagrama»
    parece un esquema.

Crea un vídeo nuevo de 40 s en calidad baja con un estilo de DIBUJO (en foto el
diagrama por contenido no cambia los planos todavía), «Prueba diagramas
<fecha>», que se queda en tu Studio para que lo veas. No toca tus vídeos ni
Configuración. Gasta ~1-1,10 $ (unas 20 imágenes a ~0,047 $, la del gráfico
gratis, y unos céntimos de voz); si lo previsto pasa del tope, para y lo dice.

SI LA CONSOLA SE CORTA no pasa nada: corre aparte del terminal y guarda su
estado tras cada paso (<proyectos>/_sistema/pruebas_reales/en_curso_diagramas.json).
Volver a escribir `asvs probar diagramas` la enseña o la RETOMA sin volver a pagar.

El informe sale en la consola y en
<proyectos>/_sistema/pruebas_reales/diagramas_<fecha>.json.
"""
import argparse
import datetime
import json
import math
import os
import re
import sys
import time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "herramientas"))

import prueba_real as PR  # noqa: E402

MATERIAL = (
    "En EstadoPlay alquilamos consolas y simuladores para fiestas y eventos en Lima.\n\n"
    "Una hora de PS5 cuesta 12 soles y una hora de simulador de carreras cuesta 25 soles.\n\n"
    "El 35 % de nuestros clientes reserva por WhatsApp.\n\n"
    "Reservar es fácil: primero eliges la consola, luego la hora y al final pagas.")

INDICACIONES = ("Usa las cifras tal cual, escritas con números: 12 soles, 25 soles y 35 %. "
                "Explica el paso a paso de la reserva. Cercano y claro.")

#: las cifras del material: cada una con las formas en que el guion puede
#: decirla. Comprobacion INDEPENDIENTE de pasos/diagramas.py a proposito: si
#: aquella fallara, esta no aprobaria con ella.
CIFRAS = {12: ("12", "doce"), 25: ("25", "veinticinco"), 35: ("35", "treinta y cinco")}

MODO = "equilibrada"
UNO_DE_CADA = 8
SEGUNDOS = 40
TOPE = 1.5


# ------------------------------------------------- lo que se comprueba (puro)
def _llano(texto):
    import unicodedata                                            # noqa: PLC0415
    texto = unicodedata.normalize("NFKD", str(texto or ""))
    return " ".join("".join(c for c in texto if not unicodedata.combining(c)).lower().split())


def cifras_en_texto(texto):
    """{valor: si el guion la dice} con dígitos (palabra entera) o con letras."""
    llano = _llano(texto)
    salida = {}
    for valor, formas in CIFRAS.items():
        salida[valor] = any(re.search(r"(?<![0-9a-z])" + re.escape(f) + r"(?![0-9a-z])", llano)
                            for f in formas)
    return salida


def es_grafico(ficha):
    return (isinstance(ficha, dict) and ficha.get("tipo") == "grafico"
            and bool((ficha.get("config") or {}).get("clase")))


def analizar(plan, catalogo):
    """Lo que dice el plan de imágenes de los diagramas. -> dict

    - dibujables: planos que se dibujan (ni cartela, ni continuación de un plano
      largo, ni componente) — la misma cuenta que usa `diagramas.tope_de`;
    - graficos_en_planos: {sid: nombre} de los planos con un gráfico con cifras;
    - diagramas: sids con la carta «diagrama»; fuera: los que no están en un
      tramo que explica;
    - candidatos: planos dibujables dentro de un tramo que explica;
    - cartelas_en_tramo: si algún plano de esos tramos acabó en cartela.
    """
    escenas = [e for e in (plan or {}).get("escenas") or [] if isinstance(e, dict)]
    comps = (catalogo or {}).get("componentes") or {}
    tramos = set()
    for t in (catalogo or {}).get("explicativos") or []:
        tramos.update(str(b) for b in t.get("bloques") or [])
    dibujables, graficos, diagramas, fuera, candidatos, cartelas = [], {}, [], [], [], []
    for e in escenas:
        sid = e.get("id")
        bloque = str((e.get("origen") or {}).get("bloque") or "")
        if es_grafico(comps.get(e.get("componente") or "")):
            graficos[sid] = e["componente"]
        if e.get("cartela"):
            if bloque in tramos:
                cartelas.append(sid)
            continue
        if e.get("sigue_a") or e.get("componente"):
            continue
        dibujables.append(sid)
        if bloque in tramos:
            candidatos.append(sid)
        if e.get("carta") == "diagrama":
            diagramas.append(sid)
            if bloque not in tramos:
                fuera.append(sid)
    tope = max(1, math.ceil(len(dibujables) / UNO_DE_CADA)) if dibujables else 0
    return {"dibujables": dibujables, "graficos_en_planos": graficos, "diagramas": diagramas,
            "fuera": fuera, "candidatos": candidatos, "cartelas_en_tramo": cartelas,
            "tope": tope, "tramos": sorted(tramos)}


def juicio(veredicto, campo):
    """'si' | 'parcial' | 'no' | '?' de lo que contestó el juez."""
    valor = _llano((veredicto or {}).get(campo))
    if valor in ("si", "sí", "yes", "true"):
        return "si"
    if valor in ("parcial", "partial"):
        return "parcial"
    if valor in ("no", "false"):
        return "no"
    return "?"


# ------------------------------------------------------------- lo que se lee
def _leer_json(ruta, defecto=None):
    try:
        with open(ruta, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return defecto


def _bloques(raiz):
    doc = _leer_json(os.path.join(raiz, "pasos", "guion", f"v{PR._activa(raiz, 'guion')}",  # noqa: SLF001
                                  "guion.json"), {}) or {}
    crudos = (doc.get("bloques_detalle") or doc.get("guion") or doc.get("bloques") or []) \
        if isinstance(doc, dict) else doc
    return [{"id": str(b.get("id") or "").strip(), "texto": str(b.get("texto") or "").strip()}
            for b in crudos or [] if isinstance(b, dict) and str(b.get("texto") or "").strip()]


def _carpeta_assets(raiz):
    return os.path.join(raiz, "pasos", "assets", f"v{PR._activa(raiz, 'assets')}")  # noqa: SLF001


def _elegir_estilo(api, pedido):
    """Uno de DIBUJO: en foto el diagrama por contenido no cambia las cartas."""
    _c, lista = api.get("/api/presets-light")
    estilos = [p for p in (lista or {}).get("presets") or [] if p.get("tipo", "canal") == "canal"]
    def de_dibujo(p):
        return (((p.get("datos") or {}).get("estilo") or {}).get("modo") or "ilustracion") != "foto"
    if pedido:
        # uno de FOTO no vale: en foto el diagrama por contenido no cambia
        # ningún plano, y la prueba pagaría para dar fallos que no lo son
        return next((p for p in estilos if p.get("id") == pedido and de_dibujo(p)), None)
    dibujo = [p for p in estilos
              if (((p.get("datos") or {}).get("estilo") or {}).get("modo") or "ilustracion") != "foto"
              and (((p.get("datos") or {}).get("estilo") or {}).get("referencias"))]
    return dibujo[0] if dibujo else None


def _cerrar(informe, proyectos, inicio, datos):
    minutos = (time.time() - inicio) / 60
    veredicto = "APROBADA" if not informe.fallos else "CON FALLOS"
    print(f"\nPRUEBA DE LOS DIAGRAMAS {veredicto}: {informe.fallos} fallo(s), {informe.avisos} "
          f"aviso(s), {minutos:.0f} min, gastado {datos.get('gastado_usd', 0):.2f} $")
    if datos.get("proyecto"):
        print(f"El vídeo de prueba se queda en tu Studio: «{datos.get('nombre') or datos['proyecto']}».")
    carpeta = PR._carpeta_informes(proyectos)                    # noqa: SLF001
    try:
        os.makedirs(carpeta, exist_ok=True)
        ruta = os.path.join(carpeta, "diagramas_" + datetime.datetime.now().strftime("%Y-%m-%d_%H%M") + ".json")
        with open(ruta, "w", encoding="utf-8") as fh:
            json.dump({"veredicto": veredicto, "fallos": informe.fallos, "avisos": informe.avisos,
                       "minutos": round(minutos, 1), "lineas": informe.lineas, **datos},
                      fh, ensure_ascii=False, indent=1)
        print(f"Informe guardado en {ruta}")
    except OSError as fallo:
        print(f"(no se ha podido guardar el informe: {fallo})")
    return 0 if not informe.fallos else 1


def _diagnostico(raiz):
    """Por qué no hay gráfico o tramos: Claude vuelve a leer SOLO los
    diagramas (membresía, ninguna imagen, nada se guarda) y se miran los avisos
    del código. -> (ficha, error)"""
    try:
        from pasos import catalogo_visual                        # noqa: PLC0415
        return catalogo_visual.proponer_diagramas(_bloques(raiz), MODO, cwd=raiz), ""
    except Exception as fallo:                                    # noqa: BLE001
        return {}, str(fallo)


# ---------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="La prueba real de los diagramas por contenido")
    ap.add_argument("--api", default=f"http://127.0.0.1:{os.environ.get('PUERTO', '8110')}")
    ap.add_argument("--estilo", default="", help="id del estilo (si no, el primero de dibujo)")
    ap.add_argument("--tope", type=float, default=TOPE)
    ap.add_argument("--seguir", action="store_true")
    ap.add_argument("--con-revisor", action="store_true",
                    help="seguir aunque el revisor de imágenes esté en automático (puede gastar más)")
    # PARA PROBAR ESTA PRUEBA en local, con motores simulados o un servidor falso
    ap.add_argument("--sin-claves", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--sin-juez", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args()
    api = PR.Api(args.api)
    proyectos = os.environ.get("ESTUDIO_PROYECTOS") or os.path.join(RAIZ, "proyectos")
    os.makedirs(PR._carpeta_informes(proyectos), exist_ok=True)   # noqa: SLF001
    ruta_estado = os.path.join(PR._carpeta_informes(proyectos), "en_curso_diagramas.json")  # noqa: SLF001

    est = _leer_json(ruta_estado) if args.seguir else None
    if est:
        print("RETOMANDO la prueba de los diagramas donde se cortó (lo hecho no se repite ni se "
              "paga otra vez)")
    else:
        est = {"inicio": time.time(), "proyecto": "", "nombre": "", "estilo": "", "hechas": [],
               "lineas": [], "tandas": {}, "tope": args.tope}
        print(f"LA PRUEBA REAL DE LOS DIAGRAMAS (un vídeo de {SEGUNDOS} s, tope {args.tope:.2f} $; "
              "no toca tus vídeos)")
    tope = float(est.get("tope") or args.tope)

    def guardar():
        est["lineas"] = informe.lineas
        temporal = ruta_estado + ".tmp"
        try:
            with open(temporal, "w", encoding="utf-8") as fh:
                json.dump(est, fh, ensure_ascii=False)
            os.replace(temporal, ruta_estado)
        except OSError:
            pass

    informe = PR.Informe(guardar)
    informe.cargar(est.get("lineas"), set(est.get("hechas") or []))
    inicio = float(est.get("inicio") or time.time())

    def hecha(parte):
        if parte not in est["hechas"]:
            est["hechas"].append(parte)
        guardar()

    def gastado():
        """Lo gastado en el vídeo de prueba. None si el Studio no lo dice:
        entonces NO se lanza nada (un 0 a ciegas se saltaría el tope)."""
        if not est.get("proyecto"):
            return 0.0
        codigo, c = api.get(f"/api/proyectos/{est['proyecto']}/coste")
        if codigo != 200:
            return None
        return float((c or {}).get("total_usd") or 0)

    def pausar(que, detalle=""):
        """Un corte que NO es un fallo del Studio (no contesta, se reinició): se
        deja el estado guardado para retomar sin volver a pagar, y se dice."""
        informe.apunta("aviso", que, detalle)
        print("\nLA PRUEBA SE QUEDA A MEDIAS (no se ha borrado nada ni se pagará otra vez lo hecho). "
              "Para seguirla, vuelve a escribir:  asvs probar diagramas")
        guardar()
        return 2

    def cerrar(extra=None):
        datos = {"proyecto": est.get("proyecto"), "nombre": est.get("nombre"),
                 "estilo": est.get("estilo"), "gastado_usd": round(gastado() or 0.0, 3),
                 "tiempos_s": est.get("tiempos_s") or {}, **(extra or {})}
        codigo = _cerrar(informe, proyectos, inicio, datos)
        try:
            os.remove(ruta_estado)
        except OSError:
            pass
        return codigo

    # 1. EL SERVIDOR Y LAS CLAVES (siempre: es gratis)
    PR.seccion("1. El servidor y las claves")
    informe.parte = "claves"
    informe.lineas = [l for l in informe.lineas if l.get("parte") != "claves"]
    codigo, _s = api.get("/api/salud")
    if codigo != 200:
        # sin el Studio no se ha hecho nada: si había una prueba a medias, se
        # conserva para retomarla (cerrar() la borraría y se volvería a pagar)
        if est.get("proyecto"):
            return pausar("el Studio no contesta", f"HTTP {codigo}")
        informe.apunta("fallo", "el Studio contesta", f"HTTP {codigo}")
        return cerrar()
    informe.apunta("ok", "el Studio contesta")
    _c, claves = api.post("/api/claves/probar", {"claude": True})
    # varias fichas «claude» cuando hay cuentas de respaldo: vale con que una funcione
    por_proveedor = {}
    for p in (claves or {}).get("pruebas") or []:
        por_proveedor.setdefault(p.get("proveedor"), []).append(p)
    malas = []
    for proveedor in ("openai", "cartesia", "claude"):
        fichas = por_proveedor.get(proveedor) or [{}]
        buena = any(f.get("estado") == "ok" for f in fichas)
        informe.comprueba(buena, f"clave de {proveedor}",
                          "; ".join(f"{f.get('estado')}: {f.get('mensaje')}" for f in fichas),
                          solo_aviso=args.sin_claves)
        if not buena:
            malas.append(proveedor)
    if malas and not args.sin_claves:
        if est.get("proyecto"):
            return pausar(f"sin la clave de {', '.join(malas)} no se puede seguir")
        informe.apunta("fallo", "sin las claves de OpenAI, Cartesia y Claude no se puede seguir")
        return cerrar()
    # EL REVISOR DE IMÁGENES: en automático rehace planos DENTRO de la tanda y
    # eso no entra en lo previsto, así que el tope no lo vería a tiempo. No se
    # toca (es tu Configuración): se para ANTES de pagar nada, salvo que lo pidas
    _c, ajustes = api.get("/api/ajustes")
    revisor = ((ajustes or {}).get("ajustes") or {}).get("revisor_modo") or "manual"
    est["revisor"] = revisor
    if revisor != "manual":
        if not args.con_revisor and "tanda:video" not in est["hechas"]:
            informe.apunta("fallo", f"el revisor de imágenes está en «{revisor}»: no se lanza",
                           "puede rehacer planos y pasar del tope sin avisar. Ponlo en «manual» "
                           "en Configuración mientras dura la prueba, o lánzala con "
                           "asvs probar diagramas --con-revisor")
            if est.get("proyecto"):
                guardar()
                return 2
            return cerrar()
        informe.apunta("aviso", f"el revisor de imágenes está en «{revisor}»",
                       "puede rehacer planos dentro de la tanda; se descuenta de lo comparado")

    # 2. EL VÍDEO DE PRUEBA
    PR.seccion("2. El vídeo de prueba")
    informe.parte = "crear"
    if not est.get("proyecto"):
        estilo = _elegir_estilo(api, args.estilo)
        if not informe.comprueba(bool(estilo), "hay un estilo de DIBUJO con el que hacerlo",
                                 "crea o elige uno de dibujo (ilustración), con su estilo gráfico hecho"
                                 if not args.estilo else
                                 f"no hay ningún estilo de dibujo «{args.estilo}» (uno de foto no vale)"):
            return cerrar()
        nombre = "Prueba diagramas " + datetime.datetime.now().strftime("%Y-%m-%d %H.%M")
        codigo, creado = api.post(f"/api/presets-light/{estilo['id']}/video", {
            "nombre": nombre, "duracion_objetivo_s": SEGUNDOS, "material": MATERIAL,
            "indicaciones": INDICACIONES,
            # LO QUE SE PRUEBA, y nada que pare la prueba a pedir aprobación:
            # documental (sin imagen base) y las imágenes siguen la voz
            "opciones": {"diagramas": MODO, "tipo_relato": {"modo": "documental"},
                         "imagenes": "voz"}})
        pid = ((creado or {}).get("proyecto") or {}).get("id") or ""
        if not informe.comprueba(codigo == 201 and bool(pid),
                                 f"se crea «{nombre}» con el estilo «{estilo.get('nombre')}»",
                                 f"HTTP {codigo}: {creado}"):
            return cerrar()
        est.update({"proyecto": pid, "nombre": nombre, "estilo": estilo.get("id")})
        guardar()
    if "crear" not in est["hechas"]:
        # CALIDAD BAJA antes de generar nada (no mueve ninguna firma: aún no hay
        # ninguna). Fuera del bloque de crear: si el proceso murió entre crear y
        # esto, al retomar se vuelve a poner
        codigo, _r = api.put(f"/api/proyectos/{est['proyecto']}/pasos/assets/params",
                             {"params": {"calidad": "low"}})
        if not informe.comprueba(codigo == 200, "en calidad baja", f"HTTP {codigo}: no se lanza nada"):
            return pausar("no se ha podido poner la calidad baja") if codigo == 0 else cerrar()
        hecha("crear")
    pid = est["proyecto"]
    raiz = os.path.join(proyectos, pid)
    # LO QUE SE PRUEBA, puesto: si no, se para ANTES de pagar ninguna tanda
    informe.parte = "modo"
    informe.lineas = [l for l in informe.lineas if l.get("parte") != "modo"]
    _c, ficha = api.get(f"/api/proyectos/{pid}/diagramas")
    if not informe.comprueba((ficha or {}).get("modo") == MODO, f"el vídeo lleva «Diagramas: {MODO}»",
                             f"lleva «{(ficha or {}).get('modo')}»: no se lanza nada"):
        return cerrar()

    # 3. LAS TANDAS, de una en una, con el tope antes de cada una
    for tanda, limite in (("guion", 900), ("voz", 900), ("video", 3600), ("render", 2400)):
        parte = f"tanda:{tanda}"
        if parte in est["hechas"]:
            continue
        PR.seccion(f"3. La tanda «{tanda}»")
        informe.parte = parte
        informe.lineas = [l for l in informe.lineas if l.get("parte") != parte]
        t = est["tandas"].get(tanda) or {}
        if t.get("tid"):
            print(f"     (estaba en marcha antes del corte: se sigue su trabajo {t['tid']})", flush=True)
            fin = api.trabajo(t["tid"], limite, tanda)
        else:
            if not api.libre(pid, 3600):
                informe.apunta("fallo", f"«{tanda}»: el vídeo sigue ocupado tras una hora")
                return cerrar()
            # REGLA 2 (una tanda de imágenes a la vez): la cumple el propio
            # Studio con su fila de dibujar (`_TURNO_IMAGENES`): si el piloto
            # dibuja otro vídeo, esta tanda espera su turno dentro del trabajo
            codigo, plan = api.get(f"/api/proyectos/{pid}/generar?tanda={tanda}&modo=pendientes")
            ya = gastado()
            if codigo != 200 or ya is None:
                return pausar(f"el Studio no dice lo que costará «{tanda}» ni lo gastado: no se lanza",
                              f"HTTP {codigo}")
            if (plan or {}).get("tareas") == 0:
                informe.apunta("ok", f"«{tanda}» ya estaba al día")
                hecha(parte)
                continue
            prometido = float((((plan or {}).get("coste") or {}).get("usd_por_generar")) or 0)
            if ya + prometido > tope:
                informe.apunta("fallo", f"PARADA POR EL TOPE antes de «{tanda}»",
                               f"gastado {ya:.2f} $ + {prometido:.2f} $ previstos pasaría de {tope:.2f} $")
                return cerrar()
            t = {"prometido": prometido, "antes": ya, "t0": time.time()}
            codigo, lanzada = api.post(f"/api/proyectos/{pid}/generar", {"tanda": tanda, "modo": "pendientes"})
            tid = (lanzada or {}).get("trabajo_id") or ((lanzada or {}).get("trabajo") or {}).get("id")
            if codigo == 0:
                # SIN RESPUESTA: quizá se lanzó. Al retomar, `api.libre` espera a
                # ese trabajo y el plan dice si queda algo (no se paga dos veces)
                est["tandas"][tanda] = t
                return pausar(f"«{tanda}»: el Studio no contestó al lanzarla")
            if not informe.comprueba(codigo == 202 and bool(tid), f"se lanza «{tanda}»",
                                     f"HTTP {codigo}: {lanzada}"):
                return cerrar()
            t["tid"] = tid
            est["tandas"][tanda] = t
            guardar()
            fin = api.trabajo(tid, limite, tanda)
        if fin.get("estado") == "desconocido":
            # el Studio se reinició y olvidó el trabajo: manda lo que diga el plan
            api.libre(pid)
            codigo, plan = api.get(f"/api/proyectos/{pid}/generar?tanda={tanda}&modo=pendientes")
            if codigo == 200 and (plan or {}).get("tareas") == 0:
                fin = {"estado": "listo"}
            else:
                # a medias: la próxima vez se relanza SOLO lo pendiente (lo ya
                # dibujado no se vuelve a pagar); lo gastado antes sigue contando
                t.pop("tid", None)
                est["tandas"][tanda] = t
                return pausar(f"«{tanda}» se cortó al reiniciarse el Studio")
        if fin.get("estado") == "colgado":
            # TARDA MÁS DEL PLAZO (p. ej. esperando turno detrás del piloto): el
            # trabajo sigue vivo; se conserva su tid y al retomar se le espera
            return pausar(f"«{tanda}» tarda más de {limite // 60} min y sigue en marcha",
                          "vuelve a escribir el comando más tarde para seguir esperándola")
        segundos = round(time.time() - float(t.get("t0") or time.time()))
        est.setdefault("tiempos_s", {})[tanda] = segundos
        if not informe.comprueba(fin.get("estado") == "listo", f"«{tanda}» termina bien ({segundos} s)",
                                 f"{fin.get('estado')}: {fin.get('error') or fin.get('mensaje')}"):
            return cerrar()
        despues = gastado() or 0.0
        gasto = despues - float(t.get("antes") or 0)
        prometido = float(t.get("prometido") or 0)
        if prometido or gasto > 0.01:
            informe.comprueba(gasto <= prometido * 1.35 + 0.05,
                              f"«{tanda}»: gastado {gasto:.3f} $ frente a {prometido:.3f} $ prometidos",
                              "se ha gastado bastante más de lo que se dijo antes de pulsar"
                              + (" (el revisor automático pudo rehacer planos)" if revisor != "manual" else ""),
                              solo_aviso=revisor != "manual")
        hecha(parte)

    # 4. LO QUE HA SALIDO (solo lee; se repite entera al retomar)
    informe.parte = "salida"
    informe.lineas = [l for l in informe.lineas if l.get("parte") != "salida"]
    PR.seccion("4. El guion y el catálogo")
    bloques = _bloques(raiz)
    texto_guion = "\n".join(b["texto"] for b in bloques)
    dichas = cifras_en_texto(texto_guion)
    informe.comprueba(bool(bloques), f"hay guion ({len(bloques)} bloques)", "sin guion.json")
    informe.comprueba(all(dichas.values()), "el guion dice las tres cifras (12, 25 y 35)",
                      f"faltan: {[v for v, d in dichas.items() if not d]} (Claude las cambió: "
                      "sin cifras no hay gráfico que probar)", solo_aviso=True)
    _c, assets = api.get(f"/api/proyectos/{pid}/pasos/assets")
    catalogo = ((assets or {}).get("params") or {}).get("catalogo") or {}
    graficos_cat = {n: c for n, c in (catalogo.get("componentes") or {}).items() if es_grafico(c)}
    informe.comprueba(catalogo.get("diagramas") == MODO,
                      f"el reparto de sitios se dedujo con «Diagramas: {MODO}»",
                      f"se dedujo con «{catalogo.get('diagramas') or 'nada'}»")
    diagnostico = None

    def diagnosticar():
        nonlocal diagnostico
        if diagnostico is None:
            print("     … preguntando a Claude solo por los diagramas, para ver por qué "
                  "(membresía, sin dinero; no cambia el vídeo)", flush=True)
            diagnostico = _diagnostico(raiz)
        return diagnostico

    explicativos = catalogo.get("explicativos") or []
    if explicativos:
        informe.apunta("ok", f"Claude marcó {len(explicativos)} tramo(s) que explican",
                       "")
    else:
        ficha_d, error = diagnosticar()
        informe.apunta("aviso", "Claude no marcó ningún tramo que explique",
                       error or f"al volver a preguntar marca {len(ficha_d.get('explicativos') or [])}; "
                       f"avisos del código: {(ficha_d.get('avisos') or [])[:3]}")
    if graficos_cat:
        informe.apunta("ok", f"hay {len(graficos_cat)} gráfico(s) con cifras en el catálogo",
                       "")
        for nombre, g in graficos_cat.items():
            for dato in (g.get("config") or {}).get("datos") or []:
                valor = dato.get("valor")
                entero = int(valor) if isinstance(valor, (int, float)) and float(valor).is_integer() else None
                dicha = (entero in CIFRAS and dichas.get(entero)) or (
                    entero is not None and re.search(r"(?<![0-9])" + str(entero) + r"(?![0-9])", texto_guion))
                informe.comprueba(bool(dicha), f"«{nombre}»: la cifra {valor} está en el guion",
                                  "el gráfico lleva una cifra que el guion no dice")
    elif all(dichas.values()):
        ficha_d, error = diagnosticar()
        descartes = [a for a in ficha_d.get("avisos") or [] if "grafico" in a]
        if error:
            informe.apunta("aviso", "no hay gráfico y no se ha podido preguntar por qué", error)
        elif any(re.search(r"la cifra (\d+)(?:\.0)? no esta escrita", a)
                 and int(re.search(r"la cifra (\d+)", a).group(1)) in CIFRAS for a in descartes):
            # descartó una de LAS cifras del guion (12, 25 o 35): eso sí es el código
            informe.apunta("fallo", "el guion dice las cifras pero el código descartó el gráfico",
                           "; ".join(descartes[:3]))
        else:
            informe.apunta("aviso", "el guion dice las cifras pero Claude no propuso gráfico",
                           f"al volver a preguntar propone {len(ficha_d.get('componentes') or {})}; "
                           f"avisos: {descartes[:2]}")

    PR.seccion("5. El plan de imágenes")
    plan, _x = {}, ""
    carpeta = _carpeta_assets(raiz)
    plan = _leer_json(os.path.join(carpeta, "plan.json"), {}) or {}
    a = analizar(plan, catalogo)
    informe.comprueba(bool(plan.get("escenas")), f"hay plan de imágenes ({len(plan.get('escenas') or [])} planos)",
                      "sin plan.json")
    # EL GRÁFICO EN SU PLANO, sin pagar
    _c, ev = api.get(f"/api/proyectos/{pid}/coste/eventos?proveedor=openai&limite=1000")
    pagadas = [e.get("unidad") for e in (ev or {}).get("eventos") or [] if e.get("unidad")]
    if graficos_cat:
        if a["graficos_en_planos"]:
            for sid, nombre in a["graficos_en_planos"].items():
                informe.comprueba(f"escena:{sid}" not in pagadas,
                                  f"{sid} lleva el gráfico «{nombre}» y no se pagó ninguna imagen",
                                  "se pagó una imagen para un plano que es un gráfico")
                ficha_plano = _leer_json(os.path.join(carpeta, "escenas", f"{sid}.json"), {}) or {}
                informe.comprueba(ficha_plano.get("origen") == "componente"
                                  and os.path.isfile(os.path.join(carpeta, "escenas", f"{sid}.png")),
                                  f"{sid}: su imagen es la del gráfico",
                                  f"origen «{ficha_plano.get('origen')}»")
        elif a["cartelas_en_tramo"]:
            informe.apunta("aviso", "el gráfico no salió: su plano acabó en cartela",
                           f"cartelas: {a['cartelas_en_tramo'][:4]}")
        else:
            informe.apunta("fallo", "hay gráfico en el catálogo pero ningún plano lo lleva",
                           "la voz de ningún plano dice sus cifras, o se perdió al cortar")
    # EL DIAGRAMA POR CONTENIDO
    informe.comprueba(not a["fuera"], "ningún plano «diagrama» fuera de los tramos que explican",
                      f"fuera: {a['fuera']} (con el ajuste puesto no deberían salir al azar)")
    informe.comprueba(len(a["diagramas"]) <= a["tope"] + 1,
                      f"{len(a['diagramas'])} plano(s) «diagrama» de {len(a['dibujables'])} que se "
                      f"dibujan (tope {a['tope']})", "más de lo que permite «Equilibrado»")
    if a["candidatos"]:
        informe.comprueba(bool(a["diagramas"]), "sale el plano «diagrama» en un tramo que explica",
                          f"había {len(a['candidatos'])} plano(s) en esos tramos y ninguno lo lleva")
    elif explicativos:
        informe.apunta("aviso", "los tramos que explican no tienen planos que dibujar",
                       "todos acabaron en cartela o en gráfico")
    for sid in a["diagramas"]:
        ficha_plano = _leer_json(os.path.join(carpeta, "escenas", f"{sid}.json"), {}) or {}
        informe.comprueba("explanatory diagram" in str(ficha_plano.get("prompt") or ""),
                          f"{sid}: lo que se pidió dibujar es un diagrama",
                          "el prompt no lleva el encuadre del diagrama")
    # CADA IMAGEN, UNA VEZ (menos lo que rehizo el revisor automático)
    _c, rep = api.get(f"/api/proyectos/{pid}/repaso")
    del_revisor = {f"escena:{n.get('plano')}" for n in (rep or {}).get("notas") or []
                   if n.get("autor") == "revisor" and n.get("plano")}
    repetidas = sorted({u for u in pagadas if pagadas.count(u) > 1 and u not in del_revisor})
    informe.comprueba(not repetidas, f"cada imagen se pagó UNA vez ({len(pagadas)} imágenes)",
                      f"pagadas dos veces: {repetidas[:6]}")
    rehechos_diagrama = sorted({u.split(':', 1)[1] for u in del_revisor} & set(a["diagramas"]))
    if rehechos_diagrama:
        informe.apunta("aviso", "el revisor automático rehízo algún plano «diagrama»",
                       ", ".join(rehechos_diagrama))

    PR.seccion("6. El vídeo")
    mp4 = os.path.join(raiz, "pasos", "render", f"v{PR._activa(raiz, 'render')}", "video.mp4")  # noqa: SLF001
    duracion, pistas = PR._ffprobe(mp4)                           # noqa: SLF001
    informe.comprueba(os.path.isfile(mp4), "el MP4 existe", mp4)
    informe.comprueba("audio" in pistas and "video" in pistas, "con imagen y sonido", f"pistas: {pistas}")
    informe.comprueba(SEGUNDOS * 0.5 <= duracion <= SEGUNDOS * 2.2,
                      f"y dura {duracion:.1f} s (pedidos {SEGUNDOS})", "fuera de lo razonable")
    total = gastado() or 0.0
    informe.comprueba(total <= tope, f"en total, {total:.2f} $ (tope {tope:.2f} $)", "pasó del tope")

    PR.seccion("7. Claude mira las imágenes (membresía, sin dinero)")
    juicios = {}
    if args.sin_juez:
        informe.apunta("aviso", "sin juez (modo de prueba)")
    else:
        # solo los que lleva algún plano: el Studio dibuja únicamente esos
        for nombre in sorted(set(a["graficos_en_planos"].values())):
            g = graficos_cat.get(nombre) or {}
            png = os.path.join(carpeta, "assets", "componentes", f"{nombre}.png")
            if not os.path.isfile(png):
                informe.apunta("fallo", f"«{nombre}»: falta la imagen del gráfico", png)
                continue
            config = g.get("config") or {}
            esperado = ", ".join(f"{d.get('etiqueta')}: {d.get('valor')}" for d in config.get("datos") or [])
            forma = {"barras": "las barras miden en proporción a sus cifras",
                     "comparacion": "las dos barras miden en proporción a sus cifras",
                     "proporcion": "el anillo se llena en ese porcentaje",
                     "antes_despues": "las dos columnas miden en proporción a sus cifras"}.get(
                         config.get("clase"), "la forma corresponde a las cifras")
            try:
                v = PR._juez(                                       # noqa: SLF001
                    f"Lee esta imagen con la herramienta Read: {png}\nEs un gráfico de clase "
                    f"«{config.get('clase')}» que debe mostrar: {esperado} (unidad «{config.get('unidad') or ''}»). "
                    f"Mira: 1) si las cifras se leen bien y son ESAS; 2) si {forma}; 3) si los textos "
                    "caben sin cortarse. Devuelve SOLO "
                    '{"correcto": "si" | "parcial" | "no", "por_que": "<una frase>"}', raiz)
            except Exception as fallo:                              # noqa: BLE001
                v = {"correcto": "?", "por_que": f"no se pudo preguntar a Claude: {fallo}"}
            juicios[f"grafico:{nombre}"] = v
            j = juicio(v, "correcto")
            informe.comprueba(j == "si", f"«{nombre}»: Claude ve el gráfico correcto",
                              f"{j}: {(v or {}).get('por_que')}", solo_aviso=j in ("parcial", "?"))
        for sid in a["diagramas"]:
            png = os.path.join(carpeta, "escenas", f"{sid}.png")
            if not os.path.isfile(png):
                continue
            try:
                v = PR._juez(                                       # noqa: SLF001
                    f"Lee esta imagen con la herramienta Read: {png}\n¿Es un ESQUEMA o diagrama "
                    "que explica algo (formas simples, flechas, rótulos), y no una escena o una "
                    'foto normal? Devuelve SOLO {"diagrama": "si" | "parcial" | "no", '
                    '"por_que": "<una frase>"}', raiz)
            except Exception as fallo:                              # noqa: BLE001
                v = {"diagrama": "?", "por_que": f"no se pudo preguntar a Claude: {fallo}"}
            juicios[f"diagrama:{sid}"] = v
            j = juicio(v, "diagrama")
            # lo que dibuja el generador no es el código: aviso, no fallo
            informe.comprueba(j == "si", f"{sid}: Claude ve un diagrama",
                              f"{j}: {(v or {}).get('por_que')}", solo_aviso=True)
    return cerrar({"analisis": {k: v for k, v in a.items() if k != "dibujables"},
                   "graficos": list(graficos_cat), "juicios": juicios,
                   "revisor": est.get("revisor")})


if __name__ == "__main__":
    sys.exit(main())

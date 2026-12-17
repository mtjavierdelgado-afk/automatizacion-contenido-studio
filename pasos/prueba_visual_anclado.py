"""«Entra con»: una imagen que entra justo cuando la voz dice unas palabras
(rama visual-anclado, plan auditado del 12-11-2026, empezada el 02-12).

En la Parrilla:

    Visual (entra con «abre el menú»): el menú de ajustes abierto

y en el editor del guion visual, el campo «Entra con». Sin ninguna marca, todo
sale como siempre: el mismo corte, los mismos prompts y las mismas firmas.

Lo que se comprueba, sin pagar nada y sin llamar a Claude:

  1] el «entra con»: de 2 a 8 palabras; las comillas no cuentan;
  2] buscarlo en la voz: sin tildes ni mayúsculas, palabras enteras, y las
     cifras en número o en letra («paso 3» = «paso tres»);
  3] EL CORTE: la imagen empieza en esas palabras; las demás del bloque se
     reparten lo que queda; la primera del bloque alarga la anterior; la
     primera del vídeo, el que no está, el que va hacia atrás y el que deja un
     plano de menos de 1 s se ignoran con aviso; con más líneas que palabras
     caen antes las que no tienen marca; SIN MARCAS, el corte de siempre;
  4] la Parrilla: «Visual (entra con «…»):» se lee, viaja al Encargo y avisa
     de lo que no casa (y de «Uso: adaptar»);
  5] casar con el guion: la marca viaja a su plano; si solo sale en un bloque,
     manda ese bloque; si no está en la voz, no se aprueba sola;
  6] EL DINERO: con las mismas líneas, añadir marcas no cambia ningún prompt
     (las imágenes salen del banco: 0 $);
  7] el servidor: la ficha avisa, guardar una marca mala da 400 y en un
     bloque con imágenes insertadas a mano da 409.
  8] un vídeo largo (5 min, 6 marcas, «Uso: exacto», escenas que cruzan
     bloques): cada marca entra en sus palabras; una cifra que la voz dirá
     con letras se avisa, y el piloto («seguir») se queda con las líneas de la
     Parrilla sin esa marca en vez de pedirle a Claude otro guion visual.

    python pasos/prueba_visual_anclado.py
"""
import copy
import json
import os
import shutil
import sys
import tempfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "pasos"))
os.environ.setdefault("ESTUDIO_SIMULAR", "1")

from nucleo.estado import Estado  # noqa: E402
from nucleo.proyecto import Proyecto  # noqa: E402

import guion_visual as G  # noqa: E402
import medios  # noqa: E402
import parrilla as P  # noqa: E402

_fallos = []
_cuenta = [0]


def ok(condicion, texto):
    _cuenta[0] += 1
    if condicion:
        print(f"  ok   {texto}")
    else:
        _fallos.append(texto)
        print(f"  FALLO {texto}")


def igual(obtenido, esperado, texto):
    ok(obtenido == esperado, texto if obtenido == esperado
       else f"{texto}\n         obtenido {obtenido!r}\n         esperado {esperado!r}")


def seccion(titulo):
    print(f"\n[{titulo}]")


# ------------------------------------------------------------ la voz de prueba

BLOQUES = [
    ("B001", "Hoy vamos a configurar tu cuenta paso a paso sin perder tiempo."),
    ("B002", "Primero abre el menú de ajustes y luego pulsa en guardar para terminar el paso 3 ya."),
    ("B003", "Listo, con eso tu cuenta queda configurada y lista para usar hoy."),
]


def _marcas():
    """Las palabras de la voz con su reloj: medio segundo cada una, y un
    segundo de silencio entre bloques (como `p4_voz`)."""
    palabras, bloque_de, t = [], [], 0.0
    for bid, texto in BLOQUES:
        for w in texto.split():
            palabras.append({"w": w, "s": round(t, 3), "e": round(t + 0.4, 3)})
            bloque_de.append(bid)
            t += 0.5
        t += 1.0
    return palabras, bloque_de


def _textos(segs):
    return [" ".join(w["w"] for w in s[2]) for s in segs]


LINEAS = [
    {"bloque": "B001", "visual": "A person in front of a laptop"},
    {"bloque": "B002", "visual": "The home screen of the app"},
    {"bloque": "B002", "visual": "The settings menu open"},
    {"bloque": "B002", "visual": "The save button highlighted"},
    {"bloque": "B003", "visual": "The finished profile page"},
]


def _con(*marcas):
    """Las líneas con estos «entra con» (por posición; "" sin marca)."""
    salida = copy.deepcopy(LINEAS)
    for linea, marca in zip(salida, marcas):
        if marca:
            linea["entra_con"] = marca
    return G.normalizar({"planos": salida, "aprobado": True})["planos"]


# ------------------------------------------------------------ 1] y 2]

def prueba_la_marca():
    seccion("1] el «entra con»")
    igual(G.normalizar_entra_con("  «abre  el menú» "), "abre el menú", "sin comillas ni espacios de más")
    igual(G.normalizar_entra_con(""), "", "vacío es sin marca")
    igual(G.normalizar_entra_con(None), "", "None es sin marca")
    for malo in ("menú", "uno dos tres cuatro cinco seis siete ocho nueve"):
        try:
            G.normalizar_entra_con(malo)
            ok(False, f"«{malo}» se rechaza")
        except ValueError as fallo:
            ok("de 2 a 8 palabras" in str(fallo), f"«{malo[:20]}…» se rechaza: de 2 a 8 palabras")
    try:
        G.normalizar({"planos": [{"bloque": "B001", "visual": "x", "entra_con": "menú"}]})
        ok(False, "un plano guardado con una marca de una palabra da error")
    except ValueError:
        ok(True, "un plano guardado con una marca de una palabra da error (400 en la API)")
    try:
        G.normalizar_entra_con(" ".join(["supercalifragilistico"] * 7))
        ok(False, "una marca de más de 120 letras se rechaza")
    except ValueError as fallo:
        ok("demasiado largo" in str(fallo), "una marca de más de 120 letras se rechaza (no se corta a media palabra)")
    plano = G.normalizar({"planos": [{"bloque": "B001", "visual": "x", "entra_con": "abre el menú"}]})["planos"][0]
    igual(plano.get("entra_con"), "abre el menú", "y una buena se guarda en su plano")
    sin = G.normalizar({"planos": [{"bloque": "B001", "visual": "x"}]})["planos"][0]
    ok("entra_con" not in sin, "sin marca, el plano no lleva la clave (regla 1)")

    seccion("2] buscarlo en la voz")
    voz = "Primero abre el Menú de ajustes y luego pulsa en guardar para terminar el paso 3.".split()
    igual(G.buscar_ancla(voz, "abre el menu"), 1, "sin tildes ni mayúsculas")
    igual(G.buscar_ancla(voz, "paso tres"), 14, "«paso tres» casa con «paso 3»")
    igual(G.buscar_ancla("es el paso tres".split(), "paso 3"), 2, "y al revés")
    igual(G.buscar_ancla(voz, "pulsa guardar"), -1, "palabras SEGUIDAS: con una en medio no casa")
    igual(G.buscar_ancla(voz, "el menú", desde=3), -1, "busca solo después de «desde»")
    igual(G.buscar_ancla(voz, "guard para"), -1, "palabras enteras: «guard» no es «guardar»")
    igual(G.buscar_ancla("terminar el paso 3.".split(), "paso 3"), 2, "el punto pegado no estorba")


# ------------------------------------------------------------ 3]

def prueba_el_corte():
    seccion("3] el corte")
    palabras, bloque_de = _marcas()
    sin_marcas = G.normalizar({"planos": copy.deepcopy(LINEAS), "aprobado": True})["planos"]
    segs0, lineas0, avisos0 = G.segmentos(palabras, bloque_de, sin_marcas)
    igual(_textos(segs0), [
        "Hoy vamos a configurar tu cuenta paso a paso sin perder tiempo.",
        "Primero abre el menú de",
        "ajustes y luego pulsa en guardar",
        "para terminar el paso 3 ya.",
        "Listo, con eso tu cuenta queda configurada y lista para usar hoy."],
        "sin marcas, el reparto a partes iguales de siempre")
    igual(avisos0, [], "y sin avisos")

    segs, lineas, avisos = G.segmentos(palabras, bloque_de, _con("", "", "abre el menú", "pulsa en guardar"))
    ok(not _textos(segs)[2].startswith("abre el menú") and any("menos de 1 s" in a for a in avisos),
       "una marca que dejaría «Primero» solo (0,4 s) se ignora y lo dice")
    igual(_textos(segs)[3].split()[:3], ["pulsa", "en", "guardar"],
          "«pulsa en guardar» sí entra justo en esas palabras")

    segs, lineas, avisos = G.segmentos(palabras, bloque_de, _con("", "", "de ajustes y", "pulsa en guardar"))
    igual(_textos(segs)[1:4], ["Primero abre el menú", "de ajustes y luego", "pulsa en guardar para terminar el paso 3 ya."],
          "dos marcas: cada imagen empieza en sus palabras")
    igual([l["visual"] for l in lineas], [l["visual"] for l in LINEAS], "y cada trozo con su línea, en orden")
    igual(avisos, [], "sin avisos")

    segs, lineas, avisos = G.segmentos(palabras, bloque_de, _con("", "", "", "paso tres"))
    igual(_textos(segs)[1:4], ["Primero abre el menú de ajustes y", "luego pulsa en guardar para terminar el",
                              "paso 3 ya."],
          "una marca sola: las de antes se reparten lo que queda hasta ella (y «tres» casa con «3»)")

    segs, lineas, avisos = G.segmentos(palabras, bloque_de, _con("", "abre el menú"))
    igual(_textos(segs)[0].split()[-2:], ["tiempo.", "Primero"],
          "la primera imagen de un bloque con marca: la anterior sigue hasta esas palabras")
    igual(_textos(segs)[1].split()[:3], ["abre", "el", "menú"], "y la marcada empieza ahí")

    segs, lineas, avisos = G.segmentos(palabras, bloque_de, _con("vamos a configurar"))
    igual(_textos(segs)[0].split()[0], "Hoy", "la primera imagen del vídeo empieza al principio")
    ok(any("primera imagen del vídeo" in a for a in avisos), "y se avisa de que su marca no cuenta")

    segs, lineas, avisos = G.segmentos(palabras, bloque_de, _con("", "", "cierra la app"))
    igual(_textos(segs), _textos(segs0), "una marca que no está en la voz: el reparto de siempre")
    ok(any("no está en la voz" in a for a in avisos), "y se avisa")

    segs, lineas, avisos = G.segmentos(palabras, bloque_de, _con("", "", "pulsa en guardar", "abre el menú"))
    igual(_textos(segs)[3].split()[:1] != ["abre"], True, "una marca hacia atrás no se usa")
    ok(any("no está en la voz" in a or "va antes" in a for a in avisos), "y se avisa")

    tardia = G.normalizar({"planos": copy.deepcopy(LINEAS[:2]) + [
        {"bloque": "B002", "visual": "x", "entra_con": "paso tres"},
        {"bloque": "B002", "visual": "y"}, {"bloque": "B002", "visual": "z"}]})["planos"]
    segs, lineas, avisos = G.segmentos(palabras, bloque_de, tardia)
    cortos = [round(s[1] - s[0], 2) for s in segs if s[1] - s[0] < 1.0]
    ok(not cortos and any("menos de 1 s" in a for a in avisos),
       f"una marca tardía que aplastaría a las de detrás (<1 s) se ignora ({cortos})")

    pocas = [{"w": w, "s": i * 0.5, "e": i * 0.5 + 0.4} for i, w in enumerate("abre el menú ya".split())]
    tres = G.normalizar({"planos": [{"bloque": "B009", "visual": "a"}, {"bloque": "B009", "visual": "b",
                                                                        "entra_con": "el menú"},
                                    {"bloque": "B009", "visual": "c"}, {"bloque": "B009", "visual": "d"},
                                    {"bloque": "B009", "visual": "e"}]})["planos"]
    segs, lineas, avisos = G.segmentos(pocas, ["B009"] * 4, tres)
    igual(len(segs), 4, "más líneas que palabras: se quedan tantas como palabras")
    ok("b" in [l["visual"] for l in lineas], "y la que tiene marca no es de las que caen")
    ok(any("se quedan" in a for a in avisos), "y se avisa")

    # el «pendiente»: un bloque sin líneas antes de la primera va con ella
    dos = G.normalizar({"planos": [{"bloque": "B002", "visual": "a"},
                                   {"bloque": "B002", "visual": "b", "entra_con": "pulsa en guardar"}]})["planos"]
    segs, lineas, avisos = G.segmentos(palabras, bloque_de, dos)
    igual(_textos(segs)[0].split()[0], "Hoy", "el bloque del principio sin líneas va con el primer plano")
    igual(_textos(segs)[1].split()[:3], ["pulsa", "en", "guardar"], "y la marca sigue mandando")
    ok(sum(len(s[2]) for s in segs) == len(palabras), "ninguna palabra se pierde ni se repite")


# ------------------------------------------------------------ 4] y 5]

GUION = """GUION 1 — Configurar la cuenta
Duración: 30 s
Uso: exacto
Formato: vertical
Imágenes: guion

ESCENA 1
Visual: una persona frente al ordenador
Voz: «Hoy vamos a configurar tu cuenta paso a paso sin perder tiempo.»

ESCENA 2
Visual: la pantalla de inicio
Visual (entra con «abre el menú»): el menú de ajustes abierto
Visual (entra con "pulsa en guardar"): el botón guardar
Voz: «Primero abre el menú de ajustes y luego pulsa en guardar para terminar el paso 3 ya.»

ESCENA 3
Visual: la página del perfil terminada
Voz: «Listo, con eso tu cuenta queda configurada y lista para usar hoy.»
"""


def prueba_la_parrilla():
    seccion("4] la Parrilla")
    g = P.leer_guion(GUION)
    escenas = g["escenas"]
    igual(escenas[1]["visual"], ["la pantalla de inicio", "el menú de ajustes abierto", "el botón guardar"],
          "«Visual (entra con …):» es una línea Visual más")
    igual(escenas[1]["entra_con"], ["", "abre el menú", "pulsa en guardar"],
          "y su marca va al lado, con «» o con \"\"")
    enc = P.encargo_de(g)
    igual(enc["visuales"][1].get("entra_con"), ["", "abre el menú", "pulsa en guardar"], "viaja al Encargo")
    ok("entra_con" not in enc["visuales"][0], "una escena sin marcas no lleva la clave (regla 1)")
    ok(not any("entra con" in a or "no está en su" in a for a in enc["avisos"]), "si casan, sin avisos")
    sin = P.encargo_de(P.leer_guion(GUION.replace("Visual (entra con «abre el menú»): ", "Visual: ")
                                    .replace('Visual (entra con "pulsa en guardar"): ', "Visual: ")))
    ok(all("entra_con" not in v for v in sin["visuales"]), "un guion sin marcas, como siempre")
    malo = P.encargo_de(P.leer_guion(GUION.replace("«abre el menú»", "«cierra la app»")))
    ok(any("«cierra la app» no está en su «Voz:»" in a for a in malo["avisos"]),
       "una marca que no está en la voz de su escena se avisa al pasar al Encargo")
    corta = P.encargo_de(P.leer_guion(GUION.replace("«abre el menú»", "«menú»")))
    ok(any("de 2 a 8 palabras" in a for a in corta["avisos"]), "una de una palabra se avisa")
    sin_guion = P.encargo_de(P.leer_guion(GUION.replace("Imágenes: guion\n", "")))
    ok(any("solo cuenta con «Imágenes: guion»" in a for a in sin_guion["avisos"]),
       "sin «Imágenes: guion», avisa de que las marcas no hacen nada")
    adaptar = P.encargo_de(P.leer_guion(GUION.replace("Uso: exacto", "Uso: adaptar")))
    ok(any("Uso: adaptar" in a for a in adaptar["avisos"]),
       "con «Uso: adaptar» avisa de que Claude puede reescribir esas palabras")
    limpio = G.normalizar_visuales([{"voz": "x", "visual": ["a", "b"], "entra_con": ["", "menú"]}])
    ok("entra_con" not in limpio[0], "una marca mala en las escenas guardadas se queda sin marca (no rompe)")

    seccion("5] casar con el guion")
    bloques = [{"id": b, "texto": t} for b, t in BLOQUES]
    planos, avisos = G.casar(enc["visuales"], bloques)
    igual([p.get("entra_con", "") for p in planos], ["", "", "abre el menú", "pulsa en guardar", ""],
          "cada marca va a su plano")
    igual(avisos, [], "sin avisos")
    base = {"imagenes": "guion", "guion_visual": {"origen": "parrilla", "planos": [],
                                                  "visuales": enc["visuales"]}}
    planos_ef, origen = G.efectivo(base, bloques)
    igual(origen, "parrilla", "con todas casando, la Parrilla vale sola")
    malos = G.normalizar_visuales([dict(v) for v in enc["visuales"]])
    malos[1]["entra_con"] = ["", "abre la puerta", ""]
    planos, avisos = G.casar(malos, bloques)
    ok(any("no está en la voz de B002" in a for a in avisos), "una marca que no está en la voz se avisa")
    igual(G.efectivo({**base, "guion_visual": {**base["guion_visual"], "visuales": malos}}, bloques),
          (None, ""), "y entonces no se aprueba sola: el piloto se para antes de pagar")
    # una escena cuya voz se reparte en dos bloques: la línea marcada (y las de
    # detrás) va con el bloque donde está su marca; las de antes, con el suyo
    partida = G.normalizar_visuales([{"voz": BLOQUES[1][1] + " " + BLOQUES[2][1],
                                      "visual": ["a", "b", "c"], "entra_con": ["", "queda configurada", ""]}])
    planos, avisos = G.casar(partida, bloques)
    igual([p["bloque"] for p in planos], ["B002", "B003", "B003"],
          "una escena que cruza dos bloques: cada línea marcada va con el bloque de su marca")
    igual(avisos, [], "y entonces casa limpia")
    # la voz de la escena se parece a B001, pero la marca solo está en B003
    raro = [{"voz": "configurar tu cuenta", "visual": ["x"], "entra_con": ["queda configurada"]}]
    planos, _a = G.casar(G.normalizar_visuales(raro), bloques)
    igual(planos[0]["bloque"], "B003", "si la marca solo sale en un bloque, manda ese bloque")


# ------------------------------------------------------------ 6] el dinero

def _locucion():
    palabras, _b = _marcas()
    bloques, i = [], 0
    for bid, texto in BLOQUES:
        n = len(texto.split())
        bloques.append({"id": bid, "texto": texto, "narracion": texto,
                        "t_in": palabras[i]["s"], "t_out": palabras[i + n - 1]["e"], "palabras": n})
        i += n
    total = palabras[-1]["e"]
    return {"bloques": bloques, "palabras": palabras, "duracion": total,
            "transcript": " ".join(t for _b, t in BLOQUES),
            "secciones": [{"id": "SB001", "bloques": [b for b, _t in BLOQUES], "t_in": 0.0, "t_out": total}]}, total


def _proyecto(carpeta):
    proyecto = Proyecto.crear(carpeta, "Prueba visual-anclado")
    estado = Estado(proyecto)
    for paso in ("ingesta", "brief"):
        medios.escribir_json(os.path.join(proyecto.ruta_trabajo(paso), f"{paso}.json"), {})
        estado.set_params(paso, {"texto": "tutorial"} if paso == "ingesta" else {})
        estado.completar(paso, {})
    medios.escribir_json(os.path.join(proyecto.ruta_trabajo("guion"), "guion.json"),
                         {"guion": [{"id": b, "texto": t} for b, t in BLOQUES]})
    estado.set_params("guion", {"idioma": "es"})
    estado.completar("guion", {"guion": "guion.json"})
    meta, segundos = _locucion()
    medios.escribir_json(os.path.join(proyecto.ruta_trabajo("voz"), "audio_meta.json"), meta)
    estado.set_params("voz", {"voz": "prueba"})
    estado.completar("voz", {"meta": "audio_meta.json", "duracion": segundos})
    return proyecto


CATALOGO = {
    "sets": {"escritorio": {"descripcion": "a tidy home office desk with a laptop", "luz": "soft daylight",
                            "palabras": ["cuenta"], "rotulo": ""}},
    "reparto": {},
    "beats": [{"desde": "B001", "hasta": "B003", "set": "escritorio", "personajes": [], "tono": "neutro",
               "accion": "setting up an account", "palabras": []}],
}


def _params(planos):
    return {"calidad": "low", "min_s": 2.0, "max_s": 6.0, "semilla": 7, "imagenes": "guion",
            "guion_visual": {"origen": "manual", "aprobado": True, "planos": planos},
            "catalogo": copy.deepcopy(CATALOGO),
            "estilo": {"prompt": "flat vector illustration", "referencias": []}}


def prueba_el_dinero(carpeta):
    seccion("6] el dinero: añadir marcas no cambia ningún prompt (0 $)")
    import p6_assets as P6                                        # noqa: PLC0415
    proyecto = _proyecto(os.path.join(carpeta, "video"))
    sin = P6.planificar(proyecto, _params(copy.deepcopy(LINEAS)))
    con_lineas = copy.deepcopy(LINEAS)
    con_lineas[2]["entra_con"] = "de ajustes y"
    con_lineas[3]["entra_con"] = "pulsa en guardar"
    con = P6.planificar(proyecto, _params(con_lineas))
    a = [(e["id"], e.get("prompt")) for e in sin["escenas"] if e.get("prompt")]
    b = [(e["id"], e.get("prompt")) for e in con["escenas"] if e.get("prompt")]
    igual(len(a), 5, "un plano por línea")
    igual(b, a, "los mismos planos con los mismos prompts: sus imágenes salen del banco, sin pagar")
    narr = {e["id"]: e.get("narracion") for e in con["escenas"]}
    ok(str(narr.get(a[3][0]) or "").startswith("pulsa en guardar"),
       f"y el plano de «pulsa en guardar» empieza ahí ({narr.get(a[3][0])!r})")
    # EL CASO DE VERDAD: un vídeo con su plan ya hecho al que se le pone la marca
    # después (el plan anterior se hereda: cámaras y encuadres por narración)
    medios.escribir_json(os.path.join(proyecto.ruta_trabajo("assets", crear=True), "plan.json"), sin)
    con2 = P6.planificar(proyecto, _params(con_lineas))
    igual([(e["id"], e.get("prompt")) for e in con2["escenas"] if e.get("prompt")], a,
          "con el plan de antes ya hecho, añadir las marcas tampoco cambia ningún prompt")
    igual([e.get("encuadre") for e in con2["escenas"]], [e.get("encuadre") for e in sin["escenas"]],
          "ni ningún encuadre")
    os.remove(os.path.join(proyecto.ruta_trabajo("assets"), "plan.json"))
    # DOS SITIOS: la marca de la primera línea de B003 alarga el plano de B002
    # hasta dentro de B003, donde manda otro tramo del catálogo
    dos_sitios = copy.deepcopy(CATALOGO)
    dos_sitios["sets"]["perfil"] = {"descripcion": "a phone screen with a profile page", "luz": "screen glow",
                                    "palabras": ["listo"], "rotulo": ""}
    dos_sitios["beats"] = [dict(dos_sitios["beats"][0], hasta="B002"),
                           {"desde": "B003", "hasta": "B003", "set": "perfil", "personajes": [],
                            "tono": "neutro", "accion": "done", "palabras": []}]
    for fijo in (False, True):
        extra = {"espacio_fijo": {"sitio": "despacho", "descripcion": "a tidy home office"}} if fijo else {}
        p_sin = dict(_params(copy.deepcopy(LINEAS)), catalogo=copy.deepcopy(dos_sitios), **extra)
        lineas_con = copy.deepcopy(LINEAS)
        lineas_con[4]["entra_con"] = "con eso tu cuenta"
        p_con = dict(_params(lineas_con), catalogo=copy.deepcopy(dos_sitios), **extra)
        x = [(e["id"], e.get("prompt"), e.get("set")) for e in P6.planificar(proyecto, p_sin)["escenas"]]
        y = [(e["id"], e.get("prompt"), e.get("set")) for e in P6.planificar(proyecto, p_con)["escenas"]]
        igual(y, x, f"con dos sitios{' y espacio fijo' if fijo else ''}, alargar un plano hasta el otro "
                    f"tramo no le cambia el sitio ni el prompt")
    otra = P6.planificar(proyecto, _params(copy.deepcopy(LINEAS)))
    igual([(e["id"], e.get("prompt"), e.get("narracion")) for e in otra["escenas"]],
          [(e["id"], e.get("prompt"), e.get("narracion")) for e in sin["escenas"]],
          "sin marcas, el plan sale igual que siempre (regla 1)")


# ------------------------------------------------------------ 7] el servidor

def prueba_el_servidor():
    seccion("7] el servidor")
    try:
        import app as servidor                                    # noqa: PLC0415
    except ImportError as fallo:
        print(f"  (omitida: falta {fallo.name} en este entorno; en el servidor sí corre)")
        return
    base = tempfile.mkdtemp(prefix="estudio_va_")
    servidor.fijar_raiz_proyectos(base)
    bloques = [{"id": b, "texto": t} for b, t in BLOQUES]
    real = servidor._bloques_del_guion
    servidor._bloques_del_guion = lambda _ctx: bloques
    try:
        pid = Proyecto.crear(base, "visual anclado").id
        Estado(servidor.contexto(pid).proyecto)
        ctx = servidor.contexto(pid)
        ctx.estado.actualizar_params("assets", {"imagenes": "guion"})
        firma = ctx.estado.firma("assets")
        f = servidor._ficha_guion_visual(ctx)
        igual(f.get("entra_con_sin_casar"), [], "sin marcas, la ficha no avisa de nada")
        igual(ctx.estado.firma("assets"), firma, "y leerla no escribe nada (regla 1)")
        planos = copy.deepcopy(LINEAS)
        planos[2]["entra_con"] = "abre la puerta"
        f = servidor.guardar_guion_visual(pid, {"planos": planos})
        igual([x["entra_con"] for x in f["entra_con_sin_casar"]], ["abre la puerta"],
              "una marca guardada que no está en la voz sale en la ficha")
        planos[2]["entra_con"] = "menú"
        try:
            servidor.guardar_guion_visual(pid, {"planos": planos})
            ok(False, "una marca de una palabra se rechaza")
        except servidor.ErrorApi as fallo:
            igual(fallo.codigo if hasattr(fallo, "codigo") else getattr(fallo, "status_code", 400), 400,
                  "una marca de una palabra se rechaza con 400")
        # una imagen insertada a mano en el bloque B002
        with open(os.path.join(ctx.proyecto.raiz, "planos_insertados.json"), "w", encoding="utf-8") as fh:
            json.dump({"insertados": [{"texto": "y luego pulsa en guardar para", "n": 0, "palabra": 2,
                                       "id": "S003", "que": "x", "direccion": "x"}]}, fh)
        ok("B002" in servidor._bloques_con_retoques(ctx), "se sabe qué bloque tiene una imagen insertada")
        # en modo voz las marcas no mueven ningún corte: no hay nada que proteger
        ctx.estado.actualizar_params("assets", {"imagenes": "voz"})
        en_voz = copy.deepcopy(planos)
        en_voz[2]["entra_con"] = "de ajustes y"
        f = servidor.guardar_guion_visual(pid, {"planos": en_voz})
        ok(f["guion_visual"]["planos"][2].get("entra_con") == "de ajustes y",
           "en modo voz, cambiar una marca de un bloque retocado se guarda (no mueve nada)")
        en_voz[2]["entra_con"] = "abre la puerta"
        servidor.guardar_guion_visual(pid, {"planos": en_voz})
        ctx.estado.actualizar_params("assets", {"imagenes": "guion"})
        planos[2]["entra_con"] = "de ajustes y"
        try:
            servidor.guardar_guion_visual(pid, {"planos": planos})
            ok(False, "cambiar la marca de un bloque con imágenes insertadas se para")
        except servidor.ErrorApi as fallo:
            ok("insertadas o quitadas" in str(fallo), "cambiar la marca de un bloque con imágenes insertadas da 409")
        # la marca de la PRIMERA línea de B003 alarga el plano de B002 (el retocado)
        con_b3 = copy.deepcopy(planos)
        con_b3[2]["entra_con"] = "abre la puerta"
        con_b3[4]["entra_con"] = "con eso tu cuenta"
        try:
            servidor.guardar_guion_visual(pid, {"planos": con_b3})
            ok(False, "una marca que alarga el plano retocado del bloque de antes se para")
        except servidor.ErrorApi as fallo:
            ok("B002" in str(fallo), "una marca que alarga el plano retocado del bloque de antes también da 409")
        planos[2].pop("entra_con")
        try:
            servidor.guardar_guion_visual(pid, {"planos": planos})
            ok(False, "quitar la marca de ese bloque también se para")
        except servidor.ErrorApi as fallo:
            ok("insertadas o quitadas" in str(fallo), "quitarla también se para (movería el corte igual)")
        planos[2]["entra_con"] = "abre la puerta"
        planos[4]["visual"] = "The finished profile page, smiling"
        f = servidor.guardar_guion_visual(pid, {"planos": planos})
        ok(f["guion_visual"]["planos"][4]["visual"].endswith("smiling"),
           "con sus marcas como estaban, tocar otro bloque sí se guarda")
        # EL GUION VISUAL DE LA PARRILLA, aún sin guardar a mano: guardar la
        # propuesta tal cual no cambia ningún corte, así que no da 409
        pid2 = Proyecto.crear(base, "visual anclado parrilla").id
        Estado(servidor.contexto(pid2).proyecto)
        ctx2 = servidor.contexto(pid2)
        enc = P.encargo_de(P.leer_guion(GUION))
        servidor._opciones_al_crear(ctx2, "", {"imagenes": "guion", "visuales": enc["visuales"]})
        with open(os.path.join(ctx2.proyecto.raiz, "planos_insertados.json"), "w", encoding="utf-8") as fh:
            json.dump({"insertados": [{"texto": "y luego pulsa en guardar para", "n": 0, "palabra": 2,
                                       "id": "S003", "que": "x", "direccion": "x"}]}, fh)
        f2 = servidor._ficha_guion_visual(ctx2)
        ok(f2["aprobado_solo"], "las líneas de la Parrilla con marcas que casan valen solas")
        f2 = servidor.guardar_guion_visual(pid2, {"planos": f2["propuesta"]})
        ok(len(f2["guion_visual"]["planos"]) == 5,
           "guardar la propuesta de la Parrilla tal cual no da 409 (no cambia ningún corte)")
        sin_marcas = [{k: v for k, v in pl.items() if k not in ("entra_con", "id")} for pl in f2["propuesta"] or
                      f2["guion_visual"]["planos"]]
        try:
            servidor.guardar_guion_visual(pid2, {"planos": sin_marcas})
            ok(False, "quitar las marcas de la Parrilla en un bloque retocado se para")
        except servidor.ErrorApi as fallo:
            ok("insertadas o quitadas" in str(fallo), "y quitarle las marcas en un bloque retocado sí da 409")
    finally:
        servidor._bloques_del_guion = real
        shutil.rmtree(base, ignore_errors=True)


# ------------------------------------------------------------ 8] un vídeo largo y el piloto

#: Las escenas de un vídeo de 5 minutos: cada voz con su vocabulario (como un
#: guion de verdad) y frases de unas 12 palabras.
_TEMAS = ["cocina", "salon", "terraza", "bano", "dormitorio", "pasillo", "jardin", "garaje", "oficina", "patio",
          "entrada", "comedor", "estudio", "desvan", "sotano", "balcon", "lavanderia", "biblioteca", "taller", "piscina"]
_ANCLAS = {3: "abre el horno ahora", 7: "mira la encimera blanca", 11: "pulsa el interruptor rojo",
           15: "el paso doce empieza", 18: "cierra la puerta corredera", 19: "guarda los platos limpios"}


def _voz_larga(n, tema):
    relleno = [f"{tema}{c}" for c in ("amplio", "claro", "nuevo", "limpio", "bonito", "comodo", "abierto", "sereno")]
    frases = []
    for f in range(3):
        palabras = [relleno[(n + f + j) % len(relleno)] for j in range(12)]
        if f == 1 and n in _ANCLAS:
            palabras[4:4] = _ANCLAS[n].split()
        frases.append(" ".join(palabras) + ".")
    return " ".join(frases)


def _guion_largo(cambios=None):
    lineas = ["GUION 9 — Recorrido largo", "Duración: 5 min", "Uso: exacto", "Formato: horizontal",
              "Imágenes: guion", ""]
    voces = []
    for n, tema in enumerate(_TEMAS, 1):
        voz = _voz_larga(n, tema)
        voces.append(voz)
        lineas += [f"ESCENA {n}", f"Visual: plano general del {tema}", f"Visual: un detalle del {tema}"]
        if n in _ANCLAS:
            lineas.append(f"Visual (entra con «{(cambios or {}).get(n, _ANCLAS[n])}»): lo que nombra la voz")
        lineas += [f"Voz: «{voz}»", ""]
    return "\n".join(lineas), voces


def _bloques_exacto(voces, cambiar=None):
    """Lo que hace el redactor con «Uso: exacto»: bloques de ~25 palabras que
    cortan en final de frase (no de escena), con sus anotaciones de voz."""
    frases = " ".join(voces).replace(". ", ".\n").split("\n")
    bloques, actual = [], []
    for f in frases:
        actual += f.split()
        if len(actual) >= 24:
            bloques.append(actual)
            actual = []
    if actual:
        bloques.append(actual)
    salida = []
    for k, palabras in enumerate(bloques, 1):
        texto = " ".join(palabras[:6]) + ' <break time="300ms"/> ' + " ".join(palabras[6:])
        for viejo, nuevo in (cambiar or {}).items():
            texto = texto.replace(viejo, nuevo)
        salida.append({"id": f"B{k:03d}", "texto": texto})
    return salida


def _reloj_de(bloques):
    palabras, bloque_de, t = [], [], 0.0
    for b in bloques:
        for w in b["texto"].replace('<break time="300ms"/>', " ").split():
            palabras.append({"w": w, "s": round(t, 3), "e": round(t + 0.33, 3)})
            bloque_de.append(b["id"])
            t += 0.4
        t += 0.3
    return palabras, bloque_de, t


def prueba_un_video_largo():
    seccion("8] un vídeo largo (5 min, 6 marcas) con «Uso: exacto»")
    texto, voces = _guion_largo()
    enc = P.encargo_de(P.leer_guion(texto))
    ok(not any("entra con" in a or "no está en su" in a for a in enc["avisos"]), "la Parrilla no avisa de nada")
    visuales = G.normalizar_visuales(enc["visuales"])
    bloques = _bloques_exacto(voces)
    palabras, bloque_de, total = _reloj_de(bloques)
    ok(total > 120, f"el vídeo pasa de 120 s ({total:.0f} s, {len(palabras)} palabras, {len(bloques)} bloques)")
    params = {"imagenes": "guion", "guion_visual": {"origen": "parrilla", "planos": [], "visuales": visuales,
                                                   "sin_sorteo": True}}
    planos, origen = G.efectivo(params, bloques)
    igual(origen, "parrilla", "las líneas de la Parrilla valen solas aunque las escenas crucen bloques")
    igual(len(planos or []), 46, "un plano por línea (20 escenas × 2 + 6 marcadas), lejos de MAX_PLANOS")
    biblio = [pl["bloque"] for pl in planos or [] if "biblioteca" in pl["visual"] or
              pl.get("entra_con") == _ANCLAS[18]]
    igual(biblio, ["B026", "B026", "B027"],
          "una escena que empieza en un bloque y tiene la marca en el siguiente: lo de antes de la marca va "
          "con el bloque donde empieza su voz (si no, quedaba de menos de 1 s y la marca se perdía)")
    sin_marcas = [{k: v for k, v in e.items() if k != "entra_con"} for e in visuales]
    igual([pl["bloque"] for pl in G.casar(sin_marcas, bloques)[0] if "biblioteca" in pl["visual"]],
          ["B027", "B027"], "sin marcas, cada escena con su bloque de siempre (regla 1)")
    segs, lineas, avisos = G.segmentos(palabras, bloque_de, planos)
    igual(avisos, [], "el corte no avisa de nada")
    igual(len(segs), 46, "y salen todos los planos")
    entradas = {l["entra_con"]: " ".join(w["w"] for w in s[2][:4]) for s, l in zip(segs, lineas)
                if l.get("entra_con")}
    igual(sorted(entradas.items()), sorted((a, a) for a in _ANCLAS.values()),
          "cada una de las 6 imágenes marcadas empieza justo en sus palabras")
    ok(min(s[1] - s[0] for s in segs) >= G.MIN_TROZO_S, "ningún plano dura menos de 1 s")
    igual(sum(len(s[2]) for s in segs), len(palabras), "ninguna palabra se pierde ni se repite")
    # LA PRIMERA IMAGEN DE CADA ESCENA CON MARCA ENTRA CUANDO EMPIEZA SU VOZ
    # (árbitro, 17-12): repartida a partes iguales en el bloque donde empieza
    # la escena, entraba varios segundos antes, con la voz de la escena de antes
    inicio_voz, k = [], 0
    for v in voces:
        inicio_voz.append(palabras[k]["s"])
        k += len(v.split())
    primeras = {}
    for s, l in zip(segs, lineas):
        n = next((i for i, e in enumerate(visuales) if l["visual"] in e["visual"]), None)
        primeras.setdefault(n, s[0])
    desfases = {n + 1: round(primeras[n] - inicio_voz[n], 2) for n in primeras if (n + 1) in _ANCLAS}
    igual(desfases, {n: 0.0 for n in _ANCLAS},
          "la primera imagen de cada escena con marca empieza justo con su voz (ni antes ni después)")
    ok(not any("entra_voz" in pl and pl.get("entra_con") for pl in planos),
       "la marca interna no se mezcla con las del dueño")
    igual(sum(1 for pl in planos if pl.get("entra_con")), 6, "y las del dueño siguen siendo 6")

    seccion("8a] la marca interna: el dueño quita sus marcas, mueve o reordena")
    # EL DUEÑO QUITA TODAS SUS MARCAS EN EL EDITOR (que copia los planos tal
    # cual, con la interna): el corte vuelve a ser el de siempre
    sin_dueno = [{k: v for k, v in pl.items() if k != "entra_con"} for pl in planos]
    ok(any(pl.get("entra_voz") for pl in sin_dueno), "(el editor devolvería las internas)")
    sin_nada = [{k: v for k, v in pl.items() if k != "entra_voz"} for pl in sin_dueno]
    igual([(a, b) for a, b, _p in G.segmentos(palabras, bloque_de, sin_dueno)[0]],
          [(a, b) for a, b, _p in G.segmentos(palabras, bloque_de, sin_nada)[0]],
          "sin ninguna marca del dueño, las internas no mueven el corte")
    ok(not any(pl.get("entra_voz") for pl in G.normalizar({"planos": sin_dueno})["planos"]),
       "y al guardar se quitan")
    # una interna cuya siguiente marca es otra interna (su escena perdió la marca) no vale
    huerfana = copy.deepcopy(planos)
    k_voz = [i for i, pl in enumerate(huerfana) if pl.get("entra_voz")]
    siguiente = next(i for i in range(k_voz[0] + 1, len(huerfana)) if huerfana[i].get("entra_con"))
    huerfana[siguiente].pop("entra_con")
    validas = G.internas_validas(huerfana)
    ok(not validas[k_voz[0]].get("entra_voz") and all(validas[i].get("entra_voz") for i in k_voz[1:]
                                                       if huerfana[i].get("entra_voz")),
       "una interna cuya escena ya no tiene marca se ignora; las demás siguen")
    # MOVER O REORDENAR en el editor: la interna no viaja con su plano
    igual(G.internas_que_siguen(planos, copy.deepcopy(planos)), copy.deepcopy(planos),
          "guardar tal cual conserva las internas")
    i0 = k_voz[0]
    movido = copy.deepcopy(planos)
    movido[i0]["bloque"] = planos[i0 - 1]["bloque"] if planos[i0 - 1]["bloque"] != planos[i0]["bloque"] else "B001"
    ok(not G.internas_que_siguen(planos, movido)[i0].get("entra_voz"), "moverla de bloque la quita")
    reordenado = copy.deepcopy(planos)
    reordenado[i0], reordenado[i0 + 1] = reordenado[i0 + 1], reordenado[i0]
    ok(not any(pl.get("entra_voz") and pl["visual"] == planos[i0]["visual"]
               for pl in G.internas_que_siguen(planos, reordenado)), "reordenar su escena la quita")
    retocado = copy.deepcopy(planos)
    retocado[i0]["visual"] += " (retocado)"
    retocado[i0 - 1]["visual"] += " (retocado)"
    igual(G.internas_que_siguen(planos, retocado)[i0].get("entra_voz"), planos[i0]["entra_voz"],
          "retocar la descripción de su línea o de la de antes NO la quita (árbitro, 3.ª vuelta)")
    cuatro = [{"bloque": "B001", "visual": "a"}, {"bloque": "B002", "visual": "b"},
              {"bloque": "B002", "visual": "c", "entra_voz": "vamos al patio"},
              {"bloque": "B002", "visual": "d", "entra_con": "las plantas"}]
    sin_b = copy.deepcopy(cuatro[:1] + cuatro[2:])
    ok(not G.internas_que_siguen(cuatro, sin_b)[1].get("entra_voz"), "borrar el plano de delante en su bloque la quita")
    otro_delante = copy.deepcopy(cuatro[:2] + [{"bloque": "B002", "visual": "nuevo"}] + cuatro[2:])
    ok(not G.internas_que_siguen(cuatro, otro_delante)[3].get("entra_voz"), "meter uno delante en su bloque la quita")
    escrita = copy.deepcopy(planos)
    escrita[0]["entra_voz"] = "una cosa inventada"
    ok(not G.internas_que_siguen(planos, escrita)[0].get("entra_voz"), "una escrita de fuera no se acepta")

    seccion("8a] la marca interna, con poco sitio o con frases repetidas")
    # UNA MARCA DEL DUEÑO QUE TAMBIÉN SALE EN LA VOZ DE LA ESCENA DE ANTES, en
    # el mismo bloque: entra en la de SU escena, detrás de la interna, y la
    # Parrilla avisa de que sale dos veces (árbitro, 4.ª vuelta)
    voz_a = ("uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce abre el horno "
             "ahora quince dieciseis diecisiete dieciocho diecinueve veinte")
    voz_b = "vamos con el paso segundo de la receta ahora mismo y luego abre el horno ahora para terminar bien la cena"
    b_dos = [{"id": "B001", "texto": "intro de todo el video con muchas palabras aqui mismo y mas"},
             {"id": "B002", "texto": voz_a + " " + voz_b}]
    vis_dos = [{"voz": b_dos[0]["texto"], "visual": ["i1"]}, {"voz": voz_a, "visual": ["a1", "a2"]},
               {"voz": voz_b, "visual": ["b1", "b2", "b3"], "entra_con": ["", "", "abre el horno ahora"]}]
    pl_d, _a = G.casar(G.normalizar_visuales(vis_dos), b_dos)
    pal_d, bd_d, _t = _reloj_de(b_dos)
    sg, ln, av = G.segmentos(pal_d, bd_d, [dict(p, id=f"V{i}") for i, p in enumerate(pl_d)])
    empieza = {l["visual"]: " ".join(w["w"] for w in s_[2][:6]) for s_, l in zip(sg, ln)}
    igual((empieza["b1"], empieza["b3"]), ("vamos con el paso segundo de", "abre el horno ahora para terminar"),
          "una marca que sale también en la escena de antes entra en la de SU escena")
    ok(empieza["a2"].split()[0] != "abre", "y la escena de antes no se queda sin su trozo")
    g_dos = P.leer_guion("GUION 1 — x\nDuración: 30 s\nUso: exacto\nImágenes: guion\n\nESCENA 1\nVisual: i\n"
                         f"Voz: «hola»\n\nESCENA 2\nVisual: a\nVoz: «{voz_a}»\n\nESCENA 3\nVisual: b\n"
                         f"Visual (entra con «abre el horno ahora»): c\nVoz: «{voz_b}»\n")
    ok(any("sale 2 veces en la voz del vídeo" in a for a in P.encargo_de(g_dos)["avisos"]),
       "la Parrilla avisa de una marca que sale más de una vez en la voz (pide alargarla)")
    ok(not any("veces en la voz" in a for a in P.encargo_de(P.leer_guion(GUION))["avisos"]),
       "y no avisa si sale una sola vez")
    # Y SI SU ESCENA EMPIEZA SOLO 2 PALABRAS ANTES DE LA MARCA (la interna no
    # cabe): la marca sigue entrando en la de SU escena, sin perderse ni avisar
    # (árbitro, 5.ª vuelta)
    rel = lambda p_, n: " ".join(f"{p_}{i}" for i in range(n))      # noqa: E731
    voz_a5 = rel("a", 10) + " abre el horno ahora " + rel("a", 10)
    voz_b5 = "vamos ya abre el horno ahora " + rel("b", 12)
    b_cinco = [{"id": "B001", "texto": rel("i", 12)}, {"id": "B002", "texto": voz_a5 + " " + voz_b5}]
    pl_5, _a = G.casar(G.normalizar_visuales([
        {"voz": rel("i", 12), "visual": ["i1"]}, {"voz": voz_a5, "visual": ["a1", "a2"]},
        {"voz": voz_b5, "visual": ["b1", "b2", "b3"], "entra_con": ["", "", "abre el horno ahora"]}]), b_cinco)
    pal_5, bd_5, _t = _reloj_de(b_cinco)
    sg, ln, av = G.segmentos(pal_5, bd_5, [dict(p, id=f"V{i}") for i, p in enumerate(pl_5)])
    b3 = next(" ".join(w["w"] for w in s_[2][:5]) for s_, l in zip(sg, ln) if l["visual"] == "b3")
    igual((b3, av), ("abre el horno ahora b0", []),
          "con la escena empezando 2 palabras antes de una marca repetida, la marca entra en SU escena y no se pierde")
    # LA ESCENA EMPIEZA CON SOLO 3 PALABRAS AL FINAL DE UN BLOQUE: también se encuentra
    b_tres = [{"id": "B001", "texto": "intro uno dos tres cuatro cinco seis siete ocho nueve diez once doce pon la mesa"},
              {"id": "B002", "texto": "con platos blancos y luego sirve la sopa caliente para todos los invitados hoy"}]
    vis_tres = G.normalizar_visuales([
        {"voz": "intro uno dos tres cuatro cinco seis siete ocho nueve diez once doce", "visual": ["x"]},
        {"voz": "pon la mesa con platos blancos y luego sirve la sopa caliente para todos los invitados hoy",
         "visual": ["a", "b"], "entra_con": ["", "sirve la sopa caliente"]}])
    pl_t, _a = G.casar(vis_tres, b_tres)
    igual([(p["bloque"], p.get("entra_voz", "")) for p in pl_t][1:2], [("B001", "pon la mesa")],
          "una escena que empieza con 3 palabras al final de un bloque se encuentra (apertura corta)")
    pal_t, bd_t, _t = _reloj_de(b_tres)
    sg, ln, av = G.segmentos(pal_t, bd_t, [dict(p, id=f"V{i}") for i, p in enumerate(pl_t)])
    igual([" ".join(w["w"] for w in s_[2][:3]) for s_ in sg][1:], ["pon la mesa", "sirve la sopa"],
          "y su primera imagen entra justo ahí")
    # CLAUDE REESCRIBIÓ LA APERTURA y coincide con otra cosa de un bloque anterior:
    # sin palabras de la escena detrás, ese bloque no se la lleva
    b_otra = [{"id": "B001", "texto": "hola amigos hoy vamos a cocinar algo rico mira el jardin ahora porque las "
                                      "rosas florecen pronto"},
              {"id": "B002", "texto": "observa el jardin que esta limpio y abre la puerta verde para salir"}]
    vis_otra = G.normalizar_visuales([
        {"voz": "hola amigos hoy vamos a cocinar algo rico", "visual": ["x"]},
        {"voz": "mira el jardin ahora que esta limpio y abre la puerta verde para salir", "visual": ["a", "b"],
         "entra_con": ["", "abre la puerta verde"]}])
    pl_o, _a = G.casar(vis_otra, b_otra)
    igual([(p["bloque"], p.get("entra_voz", "")) for p in pl_o][1:], [("B002", ""), ("B002", "")],
          "una apertura que coincide con otra frase de un bloque anterior no se lleva las líneas allí")
    # DOS ESCENAS DEL MISMO BLOQUE QUE EMPIEZAN IGUAL: la interna de la segunda
    # no se engancha en la primera (árbitro, 3.ª vuelta)
    b_igual = [{"id": "B001", "texto": "hola y bienvenidos a casa"},
               {"id": "B002", "texto": "ahora mira esto con calma porque la cocina es amplia y luminosa "
                                       "ahora mira esto con calma porque el salon tiene una ventana grande "
                                       "que da al jardin y abre la puerta de cristal para salir"}]
    vis_igual = G.normalizar_visuales([
        {"voz": "hola y bienvenidos a casa", "visual": ["x"]},
        {"voz": "ahora mira esto con calma porque la cocina es amplia y luminosa", "visual": ["a", "b"]},
        {"voz": "ahora mira esto con calma porque el salon tiene una ventana grande que da al jardin y "
                "abre la puerta de cristal para salir", "visual": ["c", "d"],
         "entra_con": ["", "abre la puerta de cristal"]}])
    pl_ig, _a = G.casar(vis_igual, b_igual)
    pal_i, bd_i, _t = _reloj_de(b_igual)
    sg, ln, av = G.segmentos(pal_i, bd_i, [dict(p, id=f"V{i}") for i, p in enumerate(pl_ig)])
    empieza = {l["visual"]: " ".join(w["w"] for w in s_[2][:8]) for s_, l in zip(sg, ln)}
    igual(empieza["c"], "ahora mira esto con calma porque el salon",
          "dos escenas del mismo bloque que empiezan igual: la segunda entra en SU principio")
    igual(av, [], "sin avisos")
    # B1: la escena 1 y el principio de la 2 («vamos al patio», 3 palabras);
    # B2: el resto de la 2 con su marca. Con 2 líneas antes de la marca, B1
    # no tiene sitio (3 palabras < 6): no se mueven y nada baja de 1 s
    b_poco = [{"id": "B001", "texto": "uno dos tres cuatro cinco seis siete ocho nueve diez once doce "
                                      "vamos al patio"},
              {"id": "B002", "texto": "a ver las plantas que crecen junto al muro alto y luego "
                                      "riega las macetas grandes con calma hasta el final"}]
    vis_poco = G.normalizar_visuales([
        {"voz": "uno dos tres cuatro cinco seis siete ocho nueve diez once doce", "visual": ["a", "b"]},
        {"voz": "vamos al patio a ver las plantas que crecen junto al muro alto y luego riega las "
                "macetas grandes con calma hasta el final", "visual": ["c", "d", "e"],
         "entra_con": ["", "", "riega las macetas"]}])
    pl_poco, av_poco = G.casar(vis_poco, b_poco)
    igual([p["bloque"] for p in pl_poco], ["B001", "B001", "B002", "B002", "B002"],
          "si el bloque donde empieza la escena no tiene palabras para sus líneas, no se mueven")
    pal_p, bd_p, _t = _reloj_de(b_poco)
    sg, ln, av = G.segmentos(pal_p, bd_p, [dict(p, id=f"V{i}") for i, p in enumerate(pl_poco)])
    ok(min(s[1] - s[0] for s in sg) >= G.MIN_TROZO_S and len(sg) == 5, "y ningún plano baja de 1 s ni se pierde")
    # la frase con la que empieza la escena sale también en un bloque anterior
    # a la última línea puesta: se busca hacia atrás desde la marca, no ahí
    b_rep = [{"id": "B001", "texto": "mira el jardin ahora con calma porque hoy toca"},
             {"id": "B002", "texto": "podar los rosales viejos del fondo y luego mira el jardin ahora"},
             {"id": "B003", "texto": "que esta limpio y abre la puerta verde para salir al camino largo"}]
    vis_rep = G.normalizar_visuales([
        {"voz": "mira el jardin ahora con calma porque hoy toca podar los rosales viejos del fondo y luego",
         "visual": ["a", "b"]},
        {"voz": "mira el jardin ahora que esta limpio y abre la puerta verde para salir",
         "visual": ["c", "d"], "entra_con": ["", "abre la puerta verde"]}])
    pl_rep, _a = G.casar(vis_rep, b_rep)
    igual([(p["bloque"], p.get("entra_voz", "")) for p in pl_rep][2:],
          [("B002", "mira el jardin ahora"), ("B003", "")],
          "una frase de entrada repetida en un bloque anterior no se lleva la escena hacia atrás")

    seccion("8b] lo que Claude toca aun con «Uso: exacto»: cifras con letras")
    texto150, voces150 = _guion_largo({7: "mira los 150 azulejos"})
    texto150 = texto150.replace("mira la encimera blanca", "mira los 150 azulejos")
    enc150 = P.encargo_de(P.leer_guion(texto150))
    ok(any("«mira los 150 azulejos» lleva una cifra" in a for a in enc150["avisos"]),
       "una marca con una cifra de más de 20 se avisa al pasar al Encargo")
    ok(not any("lleva una cifra" in a for a in enc["avisos"]), "«el paso doce» (hasta 20) no se avisa")
    for marca, avisa in (("el 15%", True), ("mide 1,5 metros", True), ("el 3er paso", True),
                         ("cuesta S/ 20", True), ("el 2do piso", True), ("el paso 3 ya", False),
                         ("son 3 no 4", False), ("los 2 da igual", False)):
        g = P.leer_guion("GUION 1 — x\nDuración: 30 s\nUso: exacto\nImágenes: guion\n\nESCENA 1\nVisual: a\n"
                         f"Voz: «hola»\n\nESCENA 2\nVisual: b\nVisual (entra con «{marca}»): c\n"
                         f"Voz: «hoy {marca} y listo»\n")
        igual(any("lleva una cifra" in a for a in P.encargo_de(g)["avisos"]), avisa,
              f"«{marca}» {'se avisa' if avisa else 'no se avisa'} (decimales, ordinales, %, S/)")
    vis150 = G.normalizar_visuales(enc150["visuales"])
    voces150 = [v.replace("mira la encimera blanca", "mira los 150 azulejos") for v in voces]
    b150 = _bloques_exacto(voces150, {"150": "ciento cincuenta"})
    p150 = {"imagenes": "guion", "guion_visual": {"origen": "parrilla", "planos": [], "visuales": vis150,
                                                 "sin_sorteo": True}}
    igual(G.efectivo(p150, b150), (None, ""), "si la voz la dice con letras, no se aprueba sola (lo ve el dueño)")
    rescate, quitadas = G.parrilla_sin_anclas_malas(p150, b150)
    igual(quitadas, ["mira los 150 azulejos"], "el piloto quita solo esa marca")
    igual(len(rescate or []), 46, "y se queda con TODAS las líneas de la Parrilla")
    igual(sum(1 for pl in rescate or [] if pl.get("entra_con")), 5, "con las otras 5 marcas")
    igual(G.parrilla_sin_anclas_malas(params, bloques), (None, []), "con todo casando, el rescate no hace nada")
    sin = {"imagenes": "guion", "guion_visual": {"origen": "parrilla", "planos": [],
                                                "visuales": [{k: v for k, v in e.items() if k != "entra_con"}
                                                             for e in visuales]}}
    igual(G.parrilla_sin_anclas_malas(sin, bloques), (None, []), "sin marcas, tampoco")
    muchas = G.normalizar_visuales([{"voz": "hola a todos y bienvenidos", "visual": [f"l{i}" for i in range(401)],
                                     "entra_con": [""] * 400 + ["esto no esta"]}])
    p_muchas = {"imagenes": "guion", "guion_visual": {"origen": "parrilla", "planos": [], "visuales": muchas}}
    igual(G.parrilla_sin_anclas_malas(p_muchas, [{"id": "B001", "texto": "hola a todos y bienvenidos"}]),
          (None, []), "con más de MAX_PLANOS líneas el rescate no hace nada (no se podrían guardar)")
    pl_c, av_c, mar_c = G._casar(vis150, b150)
    igual(G.casar(vis150, b150), (pl_c, av_c + mar_c),
          "casar da los mismos avisos que antes: los de las marcas, al final")
    igual(len(mar_c), 1, "y los de las marcas se saben aparte, sin contar avisos")
    p_voz = dict(p150, imagenes="voz")
    igual(G.parrilla_sin_anclas_malas(p_voz, b150), (None, []), "ni en modo voz")
    return vis150, b150


def prueba_el_piloto(vis150, b150):
    seccion("8c] «Hacer el vídeo completo» (piloto, «seguir») con esa marca")
    try:
        import app as servidor                                    # noqa: PLC0415
    except ImportError as fallo:
        print(f"  (omitida: falta {fallo.name} en este entorno; en el servidor sí corre)")
        return
    base = tempfile.mkdtemp(prefix="estudio_va_piloto_")
    servidor.fijar_raiz_proyectos(base)
    piloto = servidor._piloto()
    reales = (servidor._bloques_del_guion, servidor._correr_proponer_gv, piloto.apuntar_revision)
    llamadas, notas = [], []
    servidor._bloques_del_guion = lambda _ctx: b150
    servidor._correr_proponer_gv = lambda *a, **k: llamadas.append(1)
    piloto.apuntar_revision = lambda raiz, vid, que, donde="", tipo="": notas.append((que, tipo))
    try:
        pid = Proyecto.crear(base, "visual anclado piloto").id
        Estado(servidor.contexto(pid).proyecto)
        ctx = servidor.contexto(pid)
        servidor._opciones_al_crear(ctx, "", {"imagenes": "guion", "visuales": vis150})
        servidor._piloto_vistos_buenos(lambda *a, **k: None, ctx, base, "X01", "seguir")
        gv = G.normalizar((ctx.estado.params("assets") or {}).get("guion_visual"))
        igual(llamadas, [], "no le pide a Claude otro guion visual")
        igual((gv.get("origen"), gv.get("aprobado"), len(gv.get("planos") or [])), ("parrilla", True, 46),
              "se queda con las 46 líneas de la Parrilla, aprobadas")
        igual([pl["entra_con"] for pl in gv["planos"] if pl.get("entra_con")],
              [a for n, a in sorted(_ANCLAS.items()) if n != 7], "con las 5 marcas que sí casan")
        ok(any("mira los 150 azulejos" in q for q, _t in notas), "y deja para revisar la marca que quitó")
        planos_ef, origen = G.efectivo(ctx.estado.params("assets"), b150)
        igual((origen, len(planos_ef or [])), ("aprobado", 46), "y p6 ya puede cortar con ellas")
        ok(sum(1 for pl in gv["planos"] if pl.get("entra_voz")) > 0,
           "y la marca interna se guarda con ellas (el corte de después es el mismo)")

        # MIENTRAS SE ESPERABA EL CERROJO, OTRO DEJÓ UN GUION VISUAL QUE VALE:
        # ni rescate ni Claude, se aprueba ese
        pid2 = Proyecto.crear(base, "visual anclado piloto 2").id
        Estado(servidor.contexto(pid2).proyecto)
        ctx2 = servidor.contexto(pid2)
        servidor._opciones_al_crear(ctx2, "", {"imagenes": "guion", "visuales": vis150})
        del notas[:]
        real_cerrojo = servidor._cerrojo_de_cadena
        otro = [{"bloque": "B001", "visual": "lo que dejó otro"}]

        def cerrojo_tardio(p):
            actual = G.normalizar((ctx2.estado.params("assets") or {}).get("guion_visual"))
            if not actual.get("planos"):
                ctx2.estado.actualizar_params("assets", {"guion_visual": dict(actual, origen="manual",
                                                                              planos=otro)})
            return real_cerrojo(p)
        servidor._cerrojo_de_cadena = cerrojo_tardio
        try:
            servidor._piloto_vistos_buenos(lambda *a, **k: None, ctx2, base, "X02", "seguir")
        finally:
            servidor._cerrojo_de_cadena = real_cerrojo
        gv2 = G.normalizar((ctx2.estado.params("assets") or {}).get("guion_visual"))
        igual(llamadas, [], "si otro dejó un guion visual que vale mientras tanto, no se llama a Claude")
        igual(([pl["visual"] for pl in gv2["planos"]], gv2["aprobado"]), (["lo que dejó otro"], True),
              "ni se pisa con el rescate: se aprueba el que había")
        ok(not any("marca(s)" in q for q, _t in notas), "y no dice que quitó marcas que no quitó")

        # GUARDAR A MANO con el plano de la interna reordenado: se quita
        f = servidor._ficha_guion_visual(ctx)
        actuales = f["guion_visual"]["planos"]
        k = next(i for i, pl in enumerate(actuales) if pl.get("entra_voz"))
        cambiados = copy.deepcopy(actuales)
        cambiados[k], cambiados[k + 1] = cambiados[k + 1], cambiados[k]
        f = servidor.guardar_guion_visual(pid, {"planos": cambiados})
        ok(not any(pl.get("entra_voz") and pl["visual"] == actuales[k]["visual"]
                   for pl in f["guion_visual"]["planos"]),
           "al guardar a mano con su plano reordenado, la interna se quita")
        sin = [{kk: v for kk, v in pl.items() if kk != "entra_con"} for pl in actuales]
        f = servidor.guardar_guion_visual(pid, {"planos": sin})
        ok(not any(pl.get("entra_voz") for pl in f["guion_visual"]["planos"]),
           "y al quitar todas las marcas del dueño no queda ninguna interna guardada")
        # RETOCAR EL TEXTO de la línea con interna en un bloque con imágenes
        # insertadas a mano: ni se pierde la interna ni da 409 (no se tocó ninguna marca)
        pid3 = Proyecto.crear(base, "visual anclado retocar").id
        Estado(servidor.contexto(pid3).proyecto)
        ctx3 = servidor.contexto(pid3)
        servidor._bloques_del_guion = lambda _ctx: b150
        servidor._opciones_al_crear(ctx3, "", {"imagenes": "guion", "visuales": vis150})
        f3 = servidor._ficha_guion_visual(ctx3)
        prop = f3["propuesta"]
        k3 = next(i for i, pl in enumerate(prop) if pl.get("entra_voz"))
        with open(os.path.join(ctx3.proyecto.raiz, "planos_insertados.json"), "w", encoding="utf-8") as fh:
            json.dump({"insertados": [{"texto": "x", "n": 0, "palabra": 0, "id": "S001", "que": "x",
                                       "direccion": "x", "bloque": prop[k3]["bloque"]}]}, fh)
        real_ret = servidor._bloques_con_retoques
        servidor._bloques_con_retoques = lambda _ctx: {prop[k3]["bloque"], prop[k3 - 1]["bloque"]}
        try:
            retoque = copy.deepcopy(prop)
            retoque[k3]["visual"] += " con mejor luz"
            f3 = servidor.guardar_guion_visual(pid3, {"planos": retoque})
            igual(f3["guion_visual"]["planos"][k3].get("entra_voz"), prop[k3]["entra_voz"],
                  "retocar el texto de su línea en el editor conserva la interna")
            ok(True, "y no da 409 en un bloque con imágenes insertadas a mano")
        except servidor.ErrorApi as fallo:
            ok(False, f"retocar el texto no debería dar 409 ({fallo})")
        finally:
            servidor._bloques_con_retoques = real_ret
        # la marca interna cuenta para proteger los bloques retocados a mano
        con_voz = [{"bloque": "B002", "visual": "a", "entra_voz": "vamos al patio"}]
        sin_voz = [{"bloque": "B002", "visual": "a"}]
        igual(servidor._bloques_con_entra_cambiado(con_voz, sin_voz), {"B002"},
              "quitar la marca interna mueve el corte de su bloque (y se protege igual)")
        igual(servidor._bloques_con_entra_cambiado(con_voz, copy.deepcopy(con_voz)), set(),
              "y guardarla tal cual no mueve nada")
        con_marca = con_voz + [{"bloque": "B002", "visual": "b", "entra_con": "las plantas"}]
        igual(G.normalizar({"planos": con_marca})["planos"][0].get("entra_voz"), "vamos al patio",
              "con marcas del dueño, se guarda con el plano (el editor la devuelve tal cual)")
    finally:
        servidor._bloques_del_guion, servidor._correr_proponer_gv, piloto.apuntar_revision = reales
        shutil.rmtree(base, ignore_errors=True)


def main():
    print("PRUEBA DE «ENTRA CON» (visual-anclado)")
    carpeta = tempfile.mkdtemp(prefix="visual_anclado_")
    try:
        prueba_la_marca()
        prueba_el_corte()
        prueba_la_parrilla()
        prueba_el_dinero(carpeta)
        prueba_el_servidor()
        prueba_el_piloto(*prueba_un_video_largo())
    finally:
        shutil.rmtree(carpeta, ignore_errors=True)
    print()
    if _fallos:
        print(f"VISUAL ANCLADO: FALLAN {len(_fallos)} de {_cuenta[0]} comprobaciones")
        for texto in _fallos:
            print(f"  - {texto.splitlines()[0]}")
        return 1
    print(f"VISUAL ANCLADO OK: {_cuenta[0]} comprobaciones pasan")
    return 0


if __name__ == "__main__":
    sys.exit(main())

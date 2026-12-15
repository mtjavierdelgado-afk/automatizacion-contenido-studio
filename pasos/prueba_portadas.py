"""Prueba de las portadas disenadas (rama `portadas`): el motor de grafismo y
las plantillas, sin red, sin CLI de verdad y sin gastar nada.

  - grafismo: cada elemento sale como SVG valido, lo que viene de fuera se
    limpia (tipos, campos, numeros, colores), los textos se escapan y caben;
  - portadas: las veintiuna plantillas en los cuatro formatos dan un SVG que
    se puede leer, cambiar de plantilla conserva textos y fondo, el diseno se
    guarda de forma atomica y una ruta de fondo no sale de su carpeta;
  - Claude: las propuestas se validan (una plantilla inventada no entra) y un
    CLI doble devuelve tres disenos completos;
  - el render: una portada sale como PNG del tamano pedido;
  - la IA: los dos prompts (fondo sin texto, portada con el texto exacto).

    python pasos/prueba_portadas.py
"""
import json
import os
import re
import shutil
import sys
import tempfile
import xml.dom.minidom

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

CARPETA = tempfile.mkdtemp(prefix="portadas_prueba_")
os.environ["ESTUDIO_SECRETOS"] = os.path.join(CARPETA, "secretos")
os.environ["ESTUDIO_FUENTES_GRAFISMO"] = os.path.join(CARPETA, "fuentes")
os.environ["ESTUDIO_SIN_DESCARGAS"] = "1"

import cli_claude  # noqa: E402
import grafismo  # noqa: E402
import portadas  # noqa: E402

FALLOS = []
OK = [0]


def ok(condicion, texto):
    if condicion:
        OK[0] += 1
        print(f"  ok   {texto}")
    else:
        FALLOS.append(texto)
        print(f"  FALLO {texto}")


def seccion(titulo):
    print(f"\n[{titulo}]")


def svg_legible(svg):
    try:
        xml.dom.minidom.parseString(svg.encode("utf-8"))
        return True
    except Exception as fallo:                              # noqa: BLE001
        print("    ", str(fallo)[:200])
        return False


def prueba_grafismo():
    seccion("1] grafismo: cada elemento, limpio y legible")
    for tipo in grafismo.ELEMENTOS:
        el = {"tipo": tipo, "texto": "Ñandú & <ácido>", "x": 0.5, "y": 0.5, "x2": 0.8, "y2": 0.7}
        frag = grafismo.elemento(el, 1080, 1920)
        ok(frag and svg_legible(f'<svg xmlns="http://www.w3.org/2000/svg">{frag}</svg>'),
           f"«{tipo}» sale como SVG legible")
    frag = grafismo.elemento({"tipo": "texto", "texto": "a<b>&c"}, 1080, 1920)
    ok("&lt;B&gt;&amp;C" in frag, "el texto se escapa (no se cuela marcado)")
    ok(grafismo.elemento({"tipo": "inventado"}, 100, 100) == "", "un tipo que no existe no pinta nada")
    ok(grafismo.elemento({"tipo": "texto", "texto": "x", "oculto": True}, 100, 100) == "",
       "un elemento oculto no pinta nada")
    limpios = grafismo.limpiar_elementos([
        {"tipo": "texto", "texto": "x" * 500, "x": "nan", "tam": 99, "color": "red",
         "onload": "alert(1)", "estilos": ["contorno"] * 40},
        {"tipo": "script"}, "no soy un dict"] + [{"tipo": "icono"}] * 40)
    ok(len(limpios) <= grafismo.MAX_ELEMENTOS, f"como mucho {grafismo.MAX_ELEMENTOS} elementos")
    ok(limpios[0]["tipo"] == "texto" and "onload" not in limpios[0] and len(limpios[0]["texto"]) <= 160,
       "los campos que no existen se quitan y los textos se acortan")
    ok("x" not in limpios[0], "un número que no es número (nan) no entra")
    frag = grafismo.elemento(limpios[0], 1080, 1920)
    ok('fill="#ffffff"' in frag, "un color que no es #rrggbb cae al de por defecto")
    largo = grafismo.elemento({"tipo": "texto", "texto": "UNA FRASE MUY MUY LARGA QUE NO CABE NI DE BROMA",
                               "tam": 0.3, "ancho": 0.5, "lineas": 2}, 1080, 1920)
    ok(largo.count("<text ") <= 2 * 3, "un título largo se parte y se encoge, no se sale")
    ok(grafismo.contraste_de("#ffff00") == "#111111" and grafismo.contraste_de("#000080") == "#ffffff",
       "el texto sobre un color elige negro o blanco, el que se lee")
    estado = grafismo.fuentes_estado()
    ok(any(f["id"] == "sistema" and f["lista"] for f in estado), "la fuente del sistema siempre está")
    ok(grafismo.asegurar_fuentes() == {}, "sin red (ESTUDIO_SIN_DESCARGAS) no se baja nada y no falla")
    ok(grafismo.css_fuentes(["anton"]) == "", "sin la fuente bajada no se incrusta nada (cae al respaldo)")
    # una fuente «bajada» de mentira no se incrusta si no es TrueType: no la baja
    # nadie de verdad aqui, pero `ruta_fuente` exige que pese algo
    os.makedirs(grafismo.carpeta_fuentes(), exist_ok=True)
    with open(os.path.join(grafismo.carpeta_fuentes(), "Anton-Regular.ttf"), "wb") as fh:
        fh.write(b"\x00\x01\x00\x00" + b"0" * 2000)
    ok("@font-face" in grafismo.css_fuentes(["anton"]), "con la fuente en su carpeta, va dentro del SVG")
    os.remove(os.path.join(grafismo.carpeta_fuentes(), "Anton-Regular.ttf"))


def prueba_plantillas():
    seccion("2] portadas: todas las plantillas en todos los formatos")
    textos = {"titulo": "Fiesta épica", "izquierda": "Diseño", "derecha": "Función", "numero": "5",
              "etiqueta": "S/ 99", "insignia": "VS", "antetitulo": "Lo que se ve", "pie": "S/ 150"}
    malos = []
    for pid in portadas.PLANTILLAS:
        for fmt in portadas.FORMATOS:
            d = portadas.de_plantilla(pid, textos, "gamer", "anton", fmt)
            svg, W, H = portadas.componer(d, [])
            if not (d["elementos"] and svg_legible(svg) and (W, H) == portadas.FORMATOS[fmt]):
                malos.append(f"{pid}/{fmt}")
    ok(not malos, f"las {len(portadas.PLANTILLAS)} plantillas × {len(portadas.FORMATOS)} formatos "
       f"dan un SVG legible con elementos ({malos[:5]})")
    ok(len(portadas.PLANTILLAS) >= 20, f"hay al menos veinte plantillas ({len(portadas.PLANTILLAS)})")
    d = portadas.de_plantilla("versus", {"izquierda": "Diseño", "derecha": "Función"}, "calido", "bebas", "9:16",
                              fondo={"tipo": "plano", "planos": ["S001", "S004"]})
    otro = portadas.de_plantilla("top", None, "oferta", "anton", "16:9", base=d)
    ok(otro["textos"].get("izquierda") == "Diseño" and otro["fondo"]["planos"] == ["S001", "S004"],
       "cambiar de plantilla conserva lo escrito y el fondo elegido")
    ok(otro["fondo"]["disposicion"] == "uno" and d["fondo"]["disposicion"] == "diagonal",
       "cada plantilla pone su disposición del fondo (versus parte en diagonal)")
    raro = portadas.normalizar({"plantilla": "no", "formato": "3:2", "paleta": "x", "fuente": "comic sans",
                                "fondo": {"tipo": "../../etc", "imagen": "../secreto.png", "planos": ["S1;rm"]},
                                "efectos": {"contraste": 99}, "textos": {"titulo": "x" * 300, "otro": "y"}})
    ok(raro["plantilla"] == "titular" and raro["formato"] == "9:16" and raro["fuente"] == "anton",
       "lo que no existe cae a lo de por defecto")
    ok("imagen" not in raro["fondo"] and raro["fondo"]["planos"] == [] and raro["fondo"]["tipo"] == "fotograma",
       "un fondo con rutas raras no entra")
    ok(raro["efectos"]["contraste"] == 1.8 and len(raro["textos"]["titulo"]) == 80 and "otro" not in raro["textos"],
       "los efectos se acotan y los textos se recortan")
    puesto = portadas.aplicar_textos(d, {"izquierda": "Bonito"})
    ok(any(e.get("rol") == "izquierda" and e.get("texto") == "Bonito" for e in puesto["elementos"]),
       "cambiar un texto lo pone en su elemento sin rehacer el diseño")
    try:
        portadas.ruta_fondo(CARPETA, "../../etc/passwd")
        ok(False, "una ruta de fondo con .. tenía que fallar")
    except ValueError:
        ok(True, "una ruta de fondo no sale de su carpeta")
    try:
        portadas.ruta_diseno(CARPETA, "../x")
        ok(False, "un vídeo con .. tenía que fallar")
    except ValueError:
        ok(True, "el diseño de un vídeo con nombre raro no se escribe")
    guardado = portadas.guardar(CARPETA, "video1", d)
    ok(portadas.leer(CARPETA, "video1") == guardado, "el diseño se guarda y se lee igual")
    ok(not [f for f in os.listdir(portadas.carpeta(CARPETA)) if f.endswith(".tmp")],
       "sin temporales a medias")
    with open(portadas.ruta_diseno(CARPETA, "video2"), "w") as fh:
        fh.write("{roto")
    ok(portadas.leer(CARPETA, "video2") is None, "un diseño ilegible es como no tenerlo")
    largo = "x" * 60
    nombre = portadas.nombre_fondo(largo, b"png de prueba")
    ok(len(nombre) < 40 and portadas.es_fondo_de(largo, nombre) and not portadas.es_fondo_de("otro", nombre),
       f"el nombre de un fondo es corto aunque el id sea de 60, y dice de qué vídeo es ({len(nombre)})")
    ruta = portadas.ruta_fondo(CARPETA, nombre)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "wb") as fh:
        fh.write(b"x")
    ok(portadas.fondos_de(CARPETA, largo) == [nombre] and portadas.fondos_de(CARPETA, "otro") == [],
       "los fondos ya hechos de un vídeo se listan (y los de otro no)")
    portadas.guardar(CARPETA, "y" * 120, d)
    ok(portadas.leer(CARPETA, "y" * 120) is not None, "un vídeo de id largo (de antes) también guarda su diseño")
    a_mano = portadas.normalizar(d)
    a_mano["elementos"].append({"tipo": "icono", "icono": "fuego", "x": 0.1, "y": 0.1,
                                "color": portadas.PALETAS["calido"]["acento"]})
    a_mano["elementos"][0]["oculto"] = True
    otro = portadas.cambiar_estilo(a_mano, paleta="oferta", fuente="bangers", formato="1:1")
    ok(len(otro["elementos"]) == len(a_mano["elementos"]) and otro["elementos"][0].get("oculto")
       and otro["formato"] == "1:1", "cambiar paleta, letra o formato deja lo hecho a mano (añadido y escondido)")
    ok(otro["elementos"][-1]["color"] == portadas.PALETAS["oferta"]["acento"] and otro["paleta"] == "oferta",
       "y los colores de la paleta vieja pasan a los de la nueva")
    # (el texto pequeño de arriba va a propósito en otra letra, de contraste)
    ok(all(e.get("fuente") in (None, "bangers") for e in otro["elementos"]
           if e["tipo"] == "texto" and e.get("rol") != "antetitulo"),
       "y la letra, a la nueva")
    cat = portadas.catalogo()
    ok(len(cat["plantillas"]) == len(portadas.PLANTILLAS) and cat["formatos"]["9:16"]["zonas"],
       "el catálogo lleva las plantillas y las zonas que tapa cada red")


def prueba_claude():
    seccion("3] Claude propone (con un CLI doble)")
    original = cli_claude.ejecutar
    pedidos = []

    def doble(instruccion, **_k):
        pedidos.append(instruccion)
        return json.dumps({"propuestas": [
            {"plantilla": "versus", "paleta": "gamer", "fuente": "anton",
             "textos": {"izquierda": "PS5", "derecha": "XBOX"}, "por_que": "compara"},
            {"plantilla": "inventada", "textos": {}},
            {"plantilla": "oferta", "paleta": "nada", "fuente": "nada", "textos": {"titulo": "TODO EL DÍA",
                                                                                 "etiqueta": "S/ 99"}},
            {"plantilla": "pregunta", "textos": {"titulo": "¿CUÁNTO CUESTA?"}}]}), {}
    try:
        cli_claude.ejecutar = doble
        props = portadas.proponer({"titulo": "Alquiler de consolas", "resumen": "fiestas en Lima"}, "9:16")
        ok(len(props) == 3, f"tres propuestas (la de la plantilla inventada se descarta) ({len(props)})")
        ok(props[0]["diseno"]["textos"]["izquierda"] == "PS5" and props[1]["diseno"]["paleta"] == "gamer",
           "cada propuesta es un diseño completo; lo que no existe cae a lo de por defecto")
        ok("versus" in pedidos[0] and "fiestas en Lima" in pedidos[0], "a Claude le llegan las plantillas y el guion")

        def vacio(instruccion, **_k):
            return '{"propuestas": []}', {}
        cli_claude.ejecutar = vacio
        try:
            portadas.proponer({"titulo": "x"}, "9:16")
            ok(False, "sin ninguna propuesta válida tenía que lanzar")
        except RuntimeError:
            ok(True, "sin ninguna propuesta que se pueda usar, lo dice")
    finally:
        cli_claude.ejecutar = original


def prueba_render():
    seccion("4] el render (navegador sin cabeza)")
    try:
        import medios                                       # noqa: F401
        medios.edge()
    except Exception as fallo:                              # noqa: BLE001
        print(f"  (sin navegador: {fallo}; se omite)")
        return
    from PIL import Image
    fondo = os.path.join(CARPETA, "fondo.png")
    Image.new("RGB", (640, 480), (200, 120, 60)).save(fondo)
    d = portadas.de_plantilla("versus", {"izquierda": "Diseño", "derecha": "Función"}, "calido", "anton", "9:16")
    destino = os.path.join(CARPETA, "vista.png")
    portadas.renderizar(d, [fondo, fondo], destino, ancho_vista=270)
    with Image.open(destino) as im:
        ok(im.size == (270, 480), f"la vista sale del tamaño pedido ({im.size})")
        abajo = im.convert("RGB").getpixel((135, 470))
        ok(abajo != (255, 255, 255), f"sin franja blanca abajo (recortada) ({abajo})")
    destino = os.path.join(CARPETA, "final.png")
    d = portadas.de_plantilla("titular", {"titulo": "Hola"}, "gamer", "anton", "16:9")
    portadas.renderizar(d, [fondo], destino)
    with Image.open(destino) as im:
        ok(im.size == (1280, 720), f"la portada de 16:9 sale a 1280×720 ({im.size})")


def prueba_ia():
    seccion("5] las dos opciones con IA (el prompt se ve y se puede cambiar)")
    d = portadas.de_plantilla("versus", {"izquierda": "Diseño", "derecha": "Función"}, "calido", "anton", "9:16")
    fondo = portadas.prompt_final("fondo", "", d, {"resumen": "cocina con islas de madera"})
    ok("SIN texto" in fondo and "cocina" in fondo, "el fondo con IA se pide SIN texto y con el tema del vídeo")
    entera = portadas.prompt_final("portada", "", d, {"resumen": "cocina"})
    ok("«Diseño»" in entera and "«Función»" in entera and "tildes" in entera,
       "la portada entera con IA lleva el texto exacto, con tildes")
    propio = portadas.prompt_final("fondo", "Una isla de cocina de roble al atardecer", d, {})
    ok(propio.startswith("Una isla de cocina de roble") and "SIN texto" in propio,
       "un prompt escrito a mano se respeta, y las reglas del final van siempre")
    ok(len(portadas.prompt_final("fondo", "x" * 9000, d, {})) < 1800, "un prompt enorme se recorta")
    ok(set(portadas.TAMANO_IA) == set(portadas.FORMATOS), "cada formato tiene su tamaño de imagen")
    ideas = portadas.leer_ideas_ia({"ideas": [{"titulo": "Sala", "prompt": "una sala llena de pantallas y niños jugando"},
                                              {"titulo": "corta", "prompt": "x"}, "basura",
                                              {"prompt": "unas manos con un mando de consola en primer plano"}]})
    ok(len(ideas) == 2 and ideas[1]["titulo"] == "Idea", f"las ideas de Claude se validan ({len(ideas)})")
    instruccion = portadas.instruccion_ideas_ia({"guion": "palabra " * 3000 + "FINAL"}, d)
    ok("ideas DISTINTAS de imagen" in instruccion and "«Diseño»" in instruccion,
       "a Claude le llegan los textos de la portada y el guion")


def prueba_capas_limpias():
    seccion("6] portadas-2: la imagen limpia y las tres capas")
    for pid in portadas.PLANTILLAS:
        d = portadas.de_plantilla(pid, {}, "gamer", "anton", "9:16")
        if d["efectos"] or any(e.get("rol") == "look" and not e.get("oculto") for e in d["elementos"]):
            ok(False, f"la plantilla {pid} mete efectos en la foto")
            break
    else:
        ok(True, "ninguna de las 21 plantillas toca la foto al elegirla")
    oferta = portadas.de_plantilla("oferta", {}, "gamer", "anton", "9:16")
    ok(oferta["look"] and any(e.get("rol") == "look" and e.get("oculto") for e in oferta["elementos"]),
       "su look (efectos y rayos) queda como opción, escondido")
    titular = portadas.de_plantilla("titular", {"titulo": "HOLA"}, "gamer", "anton", "9:16")
    con_ante = portadas.aplicar_textos(titular, {"antetitulo": "SOLO HOY"})
    ok(any(e.get("rol") == "antetitulo" and e.get("texto") == "SOLO HOY" for e in con_ante["elementos"]),
       "el texto pequeño de arriba sale al escribirlo aunque estuviera vacío al elegir la plantilla")
    ok(grafismo.elemento({"tipo": "texto", "texto": "", "x": 0.5, "y": 0.2}, 1080, 1920) == "",
       "vacío no pinta nada")
    titular["elementos"].append({"tipo": "icono", "icono": "fuego", "x": 0.2, "y": 0.8, "propio": True,
                                 "orig": {"x": 0.2, "y": 0.8, "orig": {"x": 9}}})
    titular["efectos"] = {"contraste": 1.3}
    otra = portadas.de_plantilla("versus", None, "gamer", "anton", "9:16", base=titular)
    propios = [e for e in otra["elementos"] if e.get("propio")]
    ok(len(propios) == 1 and propios[0]["tipo"] == "icono", "cambiar de plantilla conserva lo añadido a mano")
    ok(otra["efectos"] == {"contraste": 1.3}, "y los ajustes de imagen que puso la persona")
    ok("orig" not in (propios[0].get("orig") or {}), "un «orig» no lleva otro dentro")
    ok(all(e.get("orig") for e in otra["elementos"]), "cada elemento recuerda cómo nació (Restablecer)")
    ok("ninguna" in portadas.PALETAS and portadas.catalogo().get("capas"), "hay «Sin paleta» y la pantalla explica cada capa")
    ida = portadas.cambiar_estilo(otra, paleta="ninguna")
    vuelta = portadas.cambiar_estilo(ida, paleta="gamer")
    ok([e.get("acento") for e in vuelta["elementos"]] == [e.get("acento") for e in otra["elementos"]],
       "pasar a «Sin paleta» y volver no pierde el color del resaltado")
    ok([e.get("orig", {}).get("color") for e in ida["elementos"]] != [e.get("orig", {}).get("color") for e in otra["elementos"]],
       "y «Restablecer» devuelve los colores de la paleta que está puesta")
    campos = ("color", "contorno", "acento", "color_texto")
    rotas = []
    for plantilla in portadas.PLANTILLAS:
        for paleta in portadas.PALETAS:
            d = portadas.de_plantilla(plantilla, {}, paleta, "anton", "9:16")
            v = portadas.cambiar_estilo(portadas.cambiar_estilo(d, paleta="ninguna"), paleta=paleta)
            colores = lambda x: [[e.get(c) for c in campos] + [(e.get("orig") or {}).get(c) for c in campos]
                                 for e in x["elementos"]]
            if colores(d) != colores(v):
                rotas.append(f"{plantilla}/{paleta}")
    ok(not rotas, f"ida y vuelta por «Sin paleta» deja TODOS los colores como estaban, en las 21 × 8 ({rotas[:4]})")
    ok(all("oculto" not in (e.get("orig") or {}) for e in oferta["elementos"]),
       "«Restablecer» no vuelve a esconder los rayos que se enseñaron")


def prueba_una_imagen():
    """portadas-una-imagen (15-12): lo que vio el dueño en el piloto con A31-2 y
    A123 — la portada partida con la MISMA foto en las dos mitades y el círculo
    rojo encima de la X en «Error común»."""
    seccion("7] una sola foto no se parte y la X va sin círculo")
    err = portadas.de_plantilla("error", {"titulo": "NO PINTES ASÍ"}, "impacto", "anton", "9:16")
    tipos = [e.get("tipo") for e in err["elementos"]]
    ok("icono" in tipos and "circulo" not in tipos, f"«Error común»: la X sin el círculo rojo ({tipos})")
    for fmt in ("9:16", "16:9"):
        ok(portadas.disposicion_de("antes_despues", fmt) != "uno" and portadas.disposicion_de("error", fmt) == "uno",
           f"disposicion_de distingue partidas y de una imagen ({fmt})")
    ad = portadas.de_plantilla("antes_despues", {"titulo": "LA PUERTA TE ROBA ESPACIO", "izquierda": "CHICO",
                                                 "derecha": "AMPLIO"}, "calido", "anton", "9:16",
                               fondo={"tipo": "ia", "imagen": "x.png"})
    una = portadas.a_una_imagen(ad)
    textos = [e.get("texto") for e in una["elementos"] if e.get("tipo") in ("texto", "etiqueta")]
    ok(una["plantilla"] == "titular" and una["fondo"]["disposicion"] == "uno",
       f"una partida pasa a Titular de una imagen ({una['plantilla']}, {una['fondo']['disposicion']})")
    ok("LA PUERTA TE ROBA ESPACIO" in textos and "CHICO" not in textos and "AMPLIO" not in textos,
       f"conserva el título y quita las etiquetas de las mitades ({textos})")
    ok(una["fondo"].get("imagen") == "x.png" and una["paleta"] == "calido", "conserva el fondo y la paleta")
    ok(portadas.a_una_imagen(err) == portadas.normalizar(err), "una plantilla de una imagen no cambia")
    mito = portadas.de_plantilla("mito", {"izquierda": "MITO", "derecha": "REALIDAD"}, "gamer", "anton", "9:16")
    ok(portadas.normalizar(portadas.a_una_imagen(mito))["textos"].get("titulo") == "MITO REALIDAD",
       "sin título, junta los dos textos")
    vs = portadas.de_plantilla("versus", {"izquierda": "DISEÑO", "derecha": "FUNCIÓN"}, "gamer", "anton", "9:16")
    ok(portadas.a_una_imagen(vs)["textos"].get("titulo") == "DISEÑO VS FUNCIÓN", "«Versus» pasa a «DISEÑO VS FUNCIÓN»")
    cat = {p["id"]: p.get("disposicion") for p in portadas.catalogo()["plantillas"]}
    ok(cat.get("antes_despues") != "uno" and cat.get("titular") == "uno" and cat.get("error") == "uno",
       "el catálogo dice qué plantillas parten el fondo (para «Crear esta portada»)")
    fondo = os.path.join(CARPETA, "una.png")
    from PIL import Image
    Image.new("RGB", (64, 48), (10, 20, 30)).save(fondo)
    vs1 = portadas._fondo_svg(vs, [fondo], 1080, 1920, "u")
    vs2 = portadas._fondo_svg(vs, [fondo, fondo], 1080, 1920, "d")
    ok(vs1.count("<image") == 1 and vs2.count("<image") == 1 and "<rect" not in vs2,
       f"«Versus» con una foto (o la misma dos veces) no se parte ({vs1.count('<image')}, {vs2.count('<image')})")
    # antes/después con UNA foto: el antes nítido y el después, esa foto borrosa
    ad1 = portadas._fondo_svg(ad, [fondo], 1080, 1920, "a")
    uris = re.findall(r'href="(data:[^"]+)"', ad1)
    ok(len(uris) == 2 and uris[0] != uris[1] and uris[1].startswith("data:image/jpeg"),
       f"antes/después con una foto: dos mitades, la segunda borrosa ({len(uris)})")
    otro = os.path.join(CARPETA, "otra.png")
    Image.new("RGB", (64, 48), (200, 150, 90)).save(otro)
    dos = re.findall(r'href="(data:[^"]+)"', portadas._fondo_svg(ad, [fondo, otro], 1080, 1920, "t"))
    ok(len(dos) == 2 and dos[1] == grafismo.data_uri(otro), "con dos fotos distintas, partida y sin desenfocar")
    sor = portadas.de_plantilla("antes_sorpresa", {"titulo": "MIRA EL CAMBIO"}, "calido", "anton", "9:16")
    dos_s = re.findall(r'href="(data:[^"]+)"', portadas._fondo_svg(sor, [fondo, otro], 1080, 1920, "s"))
    ok(len(dos_s) == 2 and dos_s[1] != grafismo.data_uri(otro), "«Antes / ¿Después?» desenfoca el después también con dos fotos")
    # el piloto: antes/después -> «Antes / ¿Después?»; versus -> Titular
    p1 = portadas.para_una_imagen(ad)
    t1 = [e.get("texto") for e in p1["elementos"]]
    ok(p1["plantilla"] == "antes_sorpresa" and "¿AMPLIO?" in t1 and "LA PUERTA TE ROBA ESPACIO" in t1,
       f"para_una_imagen: antes/después pasa a «Antes / ¿Después?» con su título ({t1})")
    ok(any(e.get("tipo") == "icono" and e.get("icono") == "pregunta" for e in p1["elementos"]),
       "«Antes / ¿Después?» lleva la interrogación")
    ok(portadas.para_una_imagen(vs)["plantilla"] == "titular", "para_una_imagen: «Versus» pasa a Titular")
    ok(portadas.para_una_imagen(err) == portadas.normalizar(err), "para_una_imagen: una de una imagen no cambia")
    ok(portadas.para_una_imagen(p1) == portadas.normalizar(p1), "para_una_imagen: «Antes / ¿Después?» no cambia")


def main():
    try:
        prueba_grafismo()
        prueba_plantillas()
        prueba_claude()
        prueba_render()
        prueba_ia()
        prueba_capas_limpias()
        prueba_una_imagen()
    finally:
        shutil.rmtree(CARPETA, ignore_errors=True)
    print()
    if FALLOS:
        print(f"PRUEBA PORTADAS CON FALLOS: {len(FALLOS)}")
        for fallo in FALLOS:
            print(f"  - {fallo}")
        return 1
    print(f"PRUEBA PORTADAS OK: {OK[0]} comprobaciones pasan")
    return 0


if __name__ == "__main__":
    sys.exit(main())

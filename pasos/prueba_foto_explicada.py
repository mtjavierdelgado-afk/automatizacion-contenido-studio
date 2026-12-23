"""
LA FOTO EXPLICADA (rama foto-explicada, 22-12-2026).

En un vídeo de foto, los planos cuya voz dice una medida pueden llevar encima,
dibujado por código y gratis, una cota con su cifra, el arco de una puerta,
una zona marcada o una flecha. Claude dice dónde; ninguna foto se rehace.

Lo que se comprueba, en memoria y sin el CLI ni pagar nada:

  1. LAS MEDIDAS que dice una voz: en letra, en cifra, con decimales, pegadas
     a su unidad y con «metros cuadrados»; sin unidad no hay medida.
  2. LOS CANDIDATOS: solo planos que se dibujan y dicen una medida, con tope.
  3. LEER LA PROPUESTA: una cota con una cifra que la voz no dice se tira;
     cada trazo lleva su huella, `rol: explica` y `en: foto`.
  4. LA VENTANA: la de la foto explicada es LA MISMA que la del montaje de un
     plano quieto (p7 + camara), y foto -> cuadro -> foto vuelve al sitio.
  5. AL CUADRO: no se dibuja si el plano se mueve, si la foto cambió, si se
     sale de lo que se ve o si cae en el subtítulo; y lo dice.
  6. EL DIBUJO: cota, arco y zona salen; se quedan hasta el final del plano
     sin acortar a los demás; no se ofrecen en «añadir».
  7. LAS RUTAS (app.py): enseñar no escribe; aplicar pone el plano quieto y
     conserva la Marca y lo puesto a mano; no pisa un movimiento elegido ni
     una foto cambiada; quitar la última medida devuelve el movimiento; y
     nada de esto toca los params de las imágenes (regla 1).

    python pasos/prueba_foto_explicada.py
"""
import copy
import os
import sys
import tempfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "pasos"))
sys.path.insert(0, os.path.join(RAIZ, "motores", "render_video"))

import camara  # noqa: E402
import elementos_video as EV  # noqa: E402
import foto_explicada as FE  # noqa: E402
import grafismo  # noqa: E402

_ok = 0
_fallos = []


def ok(condicion, texto):
    global _ok
    if condicion:
        _ok += 1
        print(f"  ok   {texto}")
    else:
        _fallos.append(texto)
        print(f"      FALLO: {texto}")


def igual(obtenido, esperado, texto):
    ok(obtenido == esperado, texto if obtenido == esperado
       else f"{texto}\n             esperado {esperado!r}\n             obtenido {obtenido!r}")


def seccion(titulo):
    print(f"\n{titulo}")


LIENZO = (1536, 1024)
SALIDA = (1920, 1080)
ASPECTO = SALIDA[0] / SALIDA[1]


def _png(ruta, color=(120, 110, 100)):
    from PIL import Image                                       # noqa: PLC0415
    Image.new("RGB", LIENZO, color).save(ruta)
    return ruta


def prueba_medidas():
    seccion("1] las medidas que dice la voz")
    igual(FE.medidas_de("El pasillo pide ochenta centímetros de paso."), [(80.0, "cm")],
          "«ochenta centímetros» en letra")
    igual(FE.medidas_de("La puerta mide 90 cm y la mesa 1,20 m."), [(90.0, "cm"), (1.2, "m")],
          "«90 cm» y «1,20 m» con decimales")
    igual(FE.medidas_de("Son 12 metros cuadrados."), [(12.0, "m²")], "«metros cuadrados» es m²")
    igual(FE.medidas_de("Deja 80cm libres y 1.200 mm de fondo."), [(80.0, "cm"), (1200.0, "mm")],
          "pegada a su unidad, y el punto de los miles")
    igual(FE.medidas_de("Tres sillas y dos lámparas, 2026 fue un buen año."), [],
          "un número sin unidad no es una medida")
    igual(FE.medidas_de(""), [], "sin voz, nada")


ESCENAS = [
    {"id": "S001", "t_in": 0.0, "t_out": 3.0, "narracion": "Tu sala pequeña puede crecer."},
    {"id": "S002", "t_in": 3.0, "t_out": 7.0, "narracion": "El pasillo pide ochenta centímetros de paso."},
    {"id": "S003", "t_in": 7.0, "t_out": 10.0, "narracion": "Y la puerta abre hacia dentro."},
    {"id": "S004", "t_in": 10.0, "t_out": 13.0, "narracion": "Son 12 metros cuadrados", "cartela": {"plantilla": "x"}},
    {"id": "S005", "t_in": 13.0, "t_out": 16.0, "narracion": "La mesa de 1,20 m entra justa."},
]


def prueba_candidatos():
    seccion("2] los candidatos")
    igual(FE.candidatos(ESCENAS), ["S002", "S005"], "los que dicen una medida, sin la cartela")
    igual(FE.candidatos(ESCENAS, maximo=1), ["S002"], "con tope")
    igual(FE.candidatos(ESCENAS, pedidos=["S005", "S001"]), ["S005"],
          "con planos pedidos, solo esos y si dicen una medida")
    igual(FE.candidatos(ESCENAS, no_aplica=["S002"]), ["S005"], "no en los que no aplican")
    igual(FE.candidatos(ESCENAS, excluir=["S002"]), ["S005"],
          "los que ya llevan medidas se saltan: volver a proponer llega a los siguientes")
    igual(FE.candidatos(ESCENAS, excluir=["S002"], pedidos=["S002"]), ["S002"], "salvo que se pidan")
    igual(FE.candidatos(ESCENAS, maximo=1, validos={"S005"}), ["S005"],
          "un plano sin foto no se come el hueco del tope")


def prueba_leer():
    seccion("3] leer la propuesta de Claude")
    huellas = {"S002": "aaaa", "S003": "bbbb", "S005": "cccc"}
    datos = {"planos": {
        "S002": [{"tipo": "cota", "texto": "80 cm", "x": 0.3, "y": 0.6, "x2": 0.6, "y2": 0.6, "palabra": 4},
                 {"tipo": "cota", "texto": "95 cm", "x": 0.3, "y": 0.7, "x2": 0.6, "y2": 0.7},
                 {"tipo": "zona", "texto": "paso libre", "x": 0.6, "y": 0.4, "x2": 0.3, "y2": 0.8},
                 {"tipo": "zona", "texto": "2 m de paso", "x": 0.3, "y": 0.4, "x2": 0.6, "y2": 0.8}],
        "S003": [{"tipo": "arco", "x": 0.4, "y": 0.7, "x2": 0.6, "y2": 0.7, "sentido": "antihorario"},
                 {"tipo": "cota", "texto": "80 cm", "x": 0.2, "y": 0.5, "x2": 0.5, "y2": 0.5}],
        "S005": [{"tipo": "cota", "texto": "1,20 m", "x": 0.2, "y": 0.5, "x2": 0.21, "y2": 0.5},
                 {"tipo": "flecha", "x": 0.2, "y": 0.2, "x2": 1.4, "y2": 0.5},
                 {"tipo": "texto", "texto": "OJO", "x": 0.5, "y": 0.5}],
        "S009": [{"tipo": "cota", "texto": "80 cm", "x": 0.2, "y": 0.5, "x2": 0.6, "y2": 0.5}],
    }}
    propuesta, descartes = FE.leer(datos, ESCENAS, huellas)
    s2 = propuesta.get("S002") or []
    igual([(t["tipo"], t.get("texto")) for t in s2], [("cota", "80 cm"), ("zona", "paso libre")],
          "en S002: la cota que dice la voz y la zona sin cifra; «95 cm» y «2 m» fuera")
    ok(all(t["rol"] == "explica" and t["en"] == "foto" and t["huella"] == "aaaa" for t in s2),
       "cada trazo lleva rol, coordenadas de foto y la huella de la foto propuesta")
    igual((s2[1]["x"], s2[1]["x2"]), (0.3, 0.6), "la zona se ordena de esquina a esquina")
    igual(s2[0].get("palabra"), 4, "y la palabra en la que sale")
    s3 = propuesta.get("S003") or []
    igual([t["tipo"] for t in s3], ["arco", "cota"],
          "en S003, el arco y la cota de la medida del plano vecino")
    igual(s3[0].get("curva"), -1.0, "«antihorario» es curva -1")
    ok("S005" not in propuesta, "una cota de un dedo, una flecha fuera de la foto y un texto: nada")
    ok("S009" not in propuesta, "un plano que no existe se ignora")
    ok(any("95 cm" in d["por_que"] for d in descartes), "el descarte de «95 cm» se dice")
    igual(FE.razones({"planos": {}, "por_que": {"S003": " la puerta\n no se ve ", "S099": "x", "S002": ""}},
                     ["S003", "S002"]), {"S003": "la puerta no se ve"},
          "el porqué de un plano vacío se lee, solo de los pedidos y sin saltos")
    igual(FE.razones({"planos": {}, "por_que": "suelto"}, ["S003"]), {}, "un porqué que no es por plano no se usa")
    ok("PUNTO MEDIO" in FE.INSTRUCCION and "SI puede cruzar" in FE.INSTRUCCION,
       "la instrucción deja cruzar la franja con la línea y protege solo la cifra (como al_cuadro)")
    muchos = {"planos": {"S002": [dict(datos["planos"]["S002"][0]) for _ in range(5)]}}
    igual(len(FE.leer(muchos, ESCENAS, huellas)[0]["S002"]), FE.MAX_POR_PLANO,
          f"como mucho {FE.MAX_POR_PLANO} por plano")
    igual(FE.leer(datos, ESCENAS, {})[0], {}, "sin la huella de su foto, nada")
    letra = {"planos": {"S002": [{"tipo": "zona", "texto": "noventa cm", "x": 0.3, "y": 0.4, "x2": 0.6, "y2": 0.8},
                                 {"tipo": "zona", "texto": "zona 2", "x": 0.3, "y": 0.4, "x2": 0.6, "y2": 0.8},
                                 {"tipo": "zona", "texto": "ochenta cm", "x": 0.3, "y": 0.4, "x2": 0.6, "y2": 0.8}]}}
    igual([t.get("texto") for t in FE.leer(letra, ESCENAS, huellas)[0].get("S002", [])], ["ochenta cm"],
          "una zona con una cifra en letra que no dice la voz, fuera; la que sí, dentro")
    buenos, malos = FE.validar_guardados(
        [dict(s2[0]), dict(s2[0], texto="95 cm"), dict(s2[0], x=7.0), {"tipo": "texto", "texto": "x"}],
        ESCENAS, "S002")
    ok(len(buenos) == 1 and len(malos) == 3,
       "lo que llega de la pantalla para guardarse se vuelve a mirar (cifra y coordenadas)")


def prueba_ventana():
    seccion("4] la ventana es la del montaje")
    import movimiento                                             # noqa: PLC0415
    import p7_callouts as p7                                      # noqa: PLC0415
    vacia = tempfile.mkdtemp(prefix="fe_mov_")
    for escena in (ESCENAS[1], dict(ESCENAS[1], zoom={"centro": [0.8, 0.3], "de": 1.0, "a": 1.1})):
        entrada = movimiento.calcular({"escenas": [escena]}, vacia, vacia, vacia, 2)[0]
        del_plano = camara.montaje_del_plano({}, {"movimiento": "quieto"})
        entrada["trayecto"] = camara.trayecto_de(escena, 3, del_plano, semilla=7, base=entrada)
        de_p7 = p7.ventana_en(entrada, 0.5, LIENZO, ASPECTO)
        nuestra = FE.ventana(escena, vacia, LIENZO, ASPECTO)
        ok(all(abs(a - b) < 1e-6 for a, b in zip(de_p7, nuestra)),
           f"centro {entrada['centro']}: la misma ventana que el montaje quieto ({[round(v) for v in nuestra]})")
        ok(all(abs(a - b) < 1e-6 for a, b in zip(p7.ventana_en(entrada, 0.0, LIENZO, ASPECTO),
                                                  p7.ventana_en(entrada, 1.0, LIENZO, ASPECTO))),
           "y quieta de verdad: igual al principio que al final")
    caja = FE.ventana(ESCENAS[1], vacia, LIENZO, ASPECTO)
    fx, fy = FE.a_foto(0.25, 0.75, caja, LIENZO)
    cx, cy = FE.a_cuadro(fx, fy, caja, LIENZO)
    ok(abs(cx - 0.25) < 1e-9 and abs(cy - 0.75) < 1e-9, "cuadro -> foto -> cuadro vuelve al mismo punto")
    import p7_callouts                                            # noqa: PLC0415
    px, py = p7_callouts.punto_en_plano({"t_in": 0, "t_out": 4, "trayecto": camara._trayecto_quieto(  # noqa: SLF001
        4.0, {"centro": [0.5, 0.5]})}, 0.5, 0.25, 0.75, LIENZO, ASPECTO)
    cx, cy = FE.a_cuadro(px, py, caja, LIENZO)
    ok(abs(cx - 0.25) < 1e-6 and abs(cy - 0.75) < 1e-6, "y es la inversa de `punto_en_plano` de p7")


def prueba_al_cuadro():
    seccion("5] al cuadro, y cuándo no se dibuja")
    carpeta = tempfile.mkdtemp(prefix="fe_png_")
    png = _png(os.path.join(carpeta, "S002.png"))
    mov = FE.mov_quieto(ESCENAS[1])
    caja = FE.ventana_de_mov(mov, LIENZO, ASPECTO)
    ax, ay = FE.a_foto(0.3, 0.4, caja, LIENZO)
    bx, by = FE.a_foto(0.7, 0.4, caja, LIENZO)
    cota = {"tipo": "cota", "texto": "80 cm", "x": ax, "y": ay, "x2": bx, "y2": by,
            "rol": "explica", "en": "foto", "huella": FE.huella(png)}
    mano = {"tipo": "texto", "texto": "OJO", "x": 0.5, "y": 0.2}
    listos, avisos = FE.al_cuadro([mano, cota], mov, LIENZO, ASPECTO, png, True, (0.8, 0.97), SALIDA)
    igual(avisos, [], "un plano quieto con su foto: sin avisos")
    igual(listos[0], mano, "lo puesto a mano pasa tal cual")
    ok(abs(listos[1]["x"] - 0.3) < 1e-3 and abs(listos[1]["x2"] - 0.7) < 1e-3 and abs(listos[1]["y"] - 0.4) < 1e-3,
       "la cota cae en el cuadro donde se vio en la foto")
    ok("en" not in listos[1] and "huella" not in listos[1], "y ya sin `en` ni `huella`")
    listos, avisos = FE.al_cuadro([mano, cota], mov, LIENZO, ASPECTO, png, False, None, SALIDA)
    ok(listos == [mano] and any("se mueve" in a for a in avisos), "si el plano se mueve, no se dibuja y se dice")
    _png(png, (10, 200, 10))
    listos, avisos = FE.al_cuadro([cota], mov, LIENZO, ASPECTO, png, True, None, SALIDA)
    ok(listos == [] and any("foto cambió" in a for a in avisos), "si la foto cambió, no se dibuja y se dice")
    cota["huella"] = FE.huella(png)
    fuera = dict(cota, x=0.0, x2=0.02)
    ok(any("fuera" in a for a in FE.al_cuadro([fuera], mov, LIENZO, ASPECTO, png, True, None, SALIDA)[1]),
       "fuera de lo que se ve: no se dibuja")
    abajo = dict(cota, y=FE.a_foto(0.5, 0.9, caja, LIENZO)[1], y2=FE.a_foto(0.5, 0.9, caja, LIENZO)[1])
    ok(any("subtítulo" in a for a in FE.al_cuadro([abajo], mov, LIENZO, ASPECTO, png, True, (0.8, 0.97), SALIDA)[1]),
       "encima del subtítulo: no se dibuja")
    import p7_callouts as p7v                                     # noqa: PLC0415
    vertical = (1080, 1920)
    banda_v = FE.banda_de(p7v.banda_subtitulo(vertical, {}), vertical)
    ok(banda_v and 0.4 < banda_v[0] < banda_v[1] < 0.8,
       f"en vertical el subtítulo va a media altura {tuple(round(x, 2) for x in banda_v or ())}")
    lienzo_v = (1024, 1536)
    mov_v = FE.mov_quieto(ESCENAS[1])
    caja_v = FE.ventana_de_mov(mov_v, lienzo_v, vertical[0] / vertical[1])
    medio_y = (banda_v[0] + banda_v[1]) / 2
    pa, pb = FE.a_foto(0.2, medio_y, caja_v, lienzo_v), FE.a_foto(0.8, medio_y, caja_v, lienzo_v)
    en_banda = dict(cota, x=pa[0], y=pa[1], x2=pb[0], y2=pb[1], huella="")
    ok(not FE.al_cuadro([en_banda], mov_v, lienzo_v, vertical[0] / vertical[1], "", True, banda_v, vertical)[0],
       "y una cota a esa altura se descarta")
    pa, pb = FE.a_foto(0.2, 0.3, caja_v, lienzo_v), FE.a_foto(0.8, 0.95, caja_v, lienzo_v)
    zona_grande = {"tipo": "zona", "x": pa[0], "y": pa[1], "x2": pb[0], "y2": pb[1], "rol": "explica", "en": "foto"}
    ok(FE.al_cuadro([zona_grande], mov_v, lienzo_v, vertical[0] / vertical[1], "", True, banda_v, vertical)[0],
       "pero una zona sin rótulo que pasa por debajo, no")
    copia = FE.copia_con_rejilla(carpeta, "S002", png, caja, LIENZO, (0.8, 0.95))
    ok(os.path.isfile(os.path.join(carpeta, copia)), "la copia para Claude lleva la franja del subtítulo")
    igual(FE.al_cuadro([mano], mov, LIENZO, ASPECTO, png, False, None, SALIDA), ([mano], []),
          "un plano sin medidas sale tal cual, se mueva o no")
    import p7_callouts as p7                                      # noqa: PLC0415
    entrada = dict(mov)
    los, _av = p7._trazos_al_cuadro([cota], entrada, {"movimiento": "quieto"}, ESCENAS[1], png,  # noqa: SLF001
                                    LIENZO, ASPECTO, {"suelo": 1040}, SALIDA)
    igual(len(los), 1, "p7 dibuja la medida en un plano quieto")
    los, av = p7._trazos_al_cuadro([cota], dict(entrada, profundidad={"mapa": "x"}), {"movimiento": "quieto"},  # noqa: SLF001
                                   ESCENAS[1], png, LIENZO, ASPECTO, {"suelo": 1040}, SALIDA)
    ok(los == [] and av, "pero no con 2,5D: la imagen se mueve debajo")
    los, av = p7._trazos_al_cuadro([cota], entrada, {"movimiento": "vivo"}, ESCENAS[1], png,  # noqa: SLF001
                                   LIENZO, ASPECTO, {"suelo": 1040}, SALIDA)
    ok(los == [] and av, "ni con el plano en «vivo»")


def prueba_dibujo():
    seccion("6] el dibujo")
    for el in ({"tipo": "cota", "texto": "80 cm", "x": 0.3, "y": 0.4, "x2": 0.7, "y2": 0.4},
               {"tipo": "arco", "x": 0.4, "y": 0.7, "x2": 0.6, "y2": 0.7, "curva": -1},
               {"tipo": "zona", "texto": "paso libre", "x": 0.3, "y": 0.3, "x2": 0.6, "y2": 0.6}):
        svg = grafismo.elemento(el, *SALIDA)
        ok(svg.startswith("<") and (el.get("texto") or "") in svg and "nan" not in svg.lower(),
           f"{el['tipo']}: sale ({len(svg)} letras)")
    limpio = EV.limpiar([{"tipo": "cota", "texto": "80 cm", "x": 0.3, "y": 0.4, "x2": 0.7, "y2": 0.4,
                          "rol": "explica", "en": "foto", "huella": "abc", "palabra": 3, "dura": 30}])
    igual((limpio[0]["rol"], limpio[0]["en"], limpio[0]["huella"], limpio[0]["palabra"]),
          ("explica", "foto", "abc", 3), "guardarla conserva rol, `en`, huella y palabra")
    ok("cota" not in EV.TIPOS and "zona" not in EV.TIPOS and "arco" not in EV.TIPOS,
       "no se ofrecen en «añadir elemento»: las pone «📐 Medidas»")
    escena = {"id": "S002", "t_in": 3.0, "t_out": 9.0, "narracion": "uno dos tres cuatro",
              "marcas": [[3.0, 3.4], [4.0, 4.4], [5.0, 5.4], [6.0, 6.4]]}
    els = [{"tipo": "texto", "texto": "A", "palabra": 0},
           {"tipo": "cota", "texto": "80 cm", "palabra": 1, "rol": "explica", "x": 0.3, "y": 0.4, "x2": 0.7, "y2": 0.4},
           {"tipo": "texto", "texto": "B", "palabra": 3}]
    t = EV.momentos(EV.limpiar(els), escena, 6.0)
    igual(t[1], (1.0, 5.96), "la medida entra en su palabra y se queda hasta el final del plano")
    igual(t[0], (0.0, 1.6), "y no acorta al elemento de antes")
    ok("dibuja" not in EV.fragmento(escena, [els[1]], SALIDA, {}, 6.0) and "opacity" in EV.fragmento(
        escena, [els[1]], SALIDA, {}, 6.0), "entra apareciendo, sin «pop»")
    ok("montserrat" in grafismo.fuentes_de([els[1]]), "la cifra va en Montserrat")


def prueba_rutas():
    seccion("7] las rutas (app.py)")
    try:
        import app as servidor                                    # noqa: PLC0415
    except ImportError as fallo:
        print(f"  (omitida: falta {fallo.name} en este entorno; en el servidor sí corre)")
        return
    from nucleo import Estado, Proyecto                           # noqa: PLC0415
    base = tempfile.mkdtemp(prefix="estudio_fe_")
    servidor.fijar_raiz_proyectos(base)
    escenas = [dict(e) for e in ESCENAS]
    escenas[1]["linea_gv"] = {"visual": "x", "marca": "no"}
    plan = {"formato": "horizontal", "escenas": escenas, "generacion": list(LIENZO), "resolucion": list(SALIDA)}
    carpeta = os.path.join(base, "_fotos", "v1", "escenas")
    os.makedirs(carpeta)
    fotos = {e["id"]: _png(os.path.join(carpeta, f"{e['id']}.png")) for e in escenas}
    reales = (servidor._escenas_del_video, servidor._es_vertical, servidor._imagenes_de_planos,
              servidor._es_video_de_foto, FE.proponer)
    p6 = servidor.PASOS_MODULOS.p6_assets
    plan_real = p6.plan_actual
    p6.plan_actual = lambda *_a, **_k: plan
    servidor._escenas_del_video = lambda _ctx: (plan, escenas)
    servidor._es_vertical = lambda _ctx, _plan: False
    servidor._imagenes_de_planos = lambda _ctx, _plan: dict(fotos)
    servidor._es_video_de_foto = lambda _ctx: True
    try:
        pid = Proyecto.crear(base, "explicada").id
        Estado(servidor.contexto(pid).proyecto)
        ctx = servidor.contexto(pid)
        assets_antes = copy.deepcopy(ctx.estado.params("assets"))
        antes = copy.deepcopy(ctx.estado.params("callouts"))
        leido = servidor.leer_explicadas(pid)
        igual(leido["candidatos"], ["S002", "S005"], "enseña los planos que dicen una medida")
        igual(leido["planos"]["S002"]["medidas"], ["80 cm"], "con lo que dicen")
        igual(ctx.estado.params("callouts"), antes, "enseñarlo no escribe nada (regla 1)")

        # proponer, con Claude doblado: la copia con rejilla y la huella
        vistos = {}

        def falso(raiz, fichas, cwd=None):
            vistos["fichas"] = fichas
            return {"planos": {"S002": [{"tipo": "cota", "texto": "80 cm", "x": 0.3, "y": 0.45,
                                         "x2": 0.6, "y2": 0.45, "palabra": 4}]}}
        FE.proponer = falso
        rid = servidor.proponer_explicadas(pid, {})["id"]
        import time                                               # noqa: PLC0415
        for _ in range(100):
            ficha = servidor.leer_propuesta_explicadas(pid, rid)
            if ficha["estado"] != "pensando":
                break
            time.sleep(0.05)
        igual(ficha["estado"], "listo", "la propuesta termina")
        ok(os.path.isfile(os.path.join(ctx.proyecto.raiz, vistos["fichas"][0]["imagen"])),
           "Claude mira una copia con rejilla dentro del proyecto")
        ok(vistos["fichas"][0]["imagen"].startswith(FE.CARPETA + "/"), "en su carpeta, fuera de las versiones")
        trazos = ficha["propuesta"]["S002"]
        igual(trazos[0]["huella"], FE.huella(fotos["S002"]), "cada trazo con la huella de la foto que vio")
        igual(ctx.estado.params("callouts"), antes, "proponer no guarda nada")

        mano = {"tipo": "texto", "texto": "OJO", "x": 0.5, "y": 0.2}
        servidor.cambiar_elementos_de_plano(pid, "S005", {"elementos": [mano]})
        r = servidor.aplicar_explicadas(pid, {"planos": {"S002": trazos}})
        bloque = ctx.estado.params("callouts")["unidades"]["escena:S002"]
        igual(r["cambiados"], ["S002"], "aplicar cambia ese plano")
        igual([e["tipo"] for e in bloque["elementos"]], ["icono", "cota"], "conserva la cruz de la «Marca:»")
        igual((bloque.get("montaje"), bloque.get("quieto_por")), ({"movimiento": "quieto"}, "explica"),
              "y deja el plano quieto, apuntando que lo puso la medida")
        r2 = servidor.aplicar_explicadas(pid, {"planos": {"S002": trazos}})
        igual(r2["cambiados"], [], "aplicar lo mismo otra vez no escribe nada")

        cota5 = dict(trazos[0], huella=FE.huella(fotos["S005"]), texto="1,2 m")
        servidor.aplicar_explicadas(pid, {"planos": {"S005": [cota5]}})
        b5 = ctx.estado.params("callouts")["unidades"]["escena:S005"]
        igual([e["tipo"] for e in b5["elementos"]], ["texto", "cota"], "lo puesto a mano en otro plano se queda")

        servidor.cambiar_montaje_de_plano(pid, "S005", {"movimiento": "vivo"})
        b5 = ctx.estado.params("callouts")["unidades"]["escena:S005"]
        ok("quieto_por" not in b5 and b5["montaje"] == {"movimiento": "vivo"},
           "si la persona elige otro movimiento, manda el suyo")
        r = servidor.aplicar_explicadas(pid, {"planos": {"S005": [cota5]}})
        ok("S005" not in r["cambiados"] and any(s["plano"] == "S005" for s in r["saltados"]),
           "y aplicar ya no se lo pisa: lo dice")

        ok(servidor.leer_explicadas(pid)["planos"]["S002"]["sin_dibujar"] == "",
           "con su foto y quieto, la medida saldrá")
        r = servidor.aplicar_explicadas(pid, {"planos": {"S002": [dict(trazos[0], texto="95 cm")]}})
        ok(any("95 cm" in x["por_que"] for x in r["saltados"]),
           "una cifra que no dice la voz, mandada a mano, no se guarda")
        try:
            servidor.proponer_explicadas(pid, {})
            sin_hueco = False
        except servidor.ErrorApi:
            sin_hueco = True
        ok(sin_hueco, "con todos los planos ya medidos, proponer otra vez no repite los mismos")
        _png(fotos["S002"], (0, 0, 200))
        ok("foto cambió" in servidor.leer_explicadas(pid)["planos"]["S002"]["sin_dibujar"],
           "tras rehacer la foto, la pantalla dice que su medida ya no saldrá")
        igual(servidor.proponer_explicadas(pid, {})["planos"], ["S002"],
              "y proponer vuelve a ofrecer ese plano")
        r = servidor.aplicar_explicadas(pid, {"planos": {"S002": [dict(trazos[0], x2=trazos[0]["x"] + 0.001,
                                                                       huella=FE.huella(fotos["S002"]))]}})
        ok(r["cambiados"] == [] and any("corto" in x["por_que"] for x in r["saltados"]),
           "una medida diminuta mandada a mano no se guarda")
        r = servidor.aplicar_explicadas(pid, {"planos": {"S002": [{"tipo": "texto", "texto": "x"}]}})
        ok(r["cambiados"] == [] and any("no es una medida" in x["por_que"] for x in r["saltados"]),
           "algo que no es una medida, tampoco, y se dice")
        r = servidor.aplicar_explicadas(pid, {"planos": {"S002": trazos}})
        ok(r["cambiados"] == [] and any("cambió" in s["por_que"] for s in r["saltados"]),
           "con la foto cambiada desde la propuesta, no se aplica")

        r = servidor.aplicar_explicadas(pid, {"planos": {"S002": []}})
        bloque = ctx.estado.params("callouts")["unidades"]["escena:S002"]
        ok("montaje" not in bloque and "quieto_por" not in bloque,
           "quitar la última medida devuelve el plano a su movimiento")
        igual([e["tipo"] for e in bloque.get("elementos") or []], ["icono"], "y la cruz sigue")

        # desde el editor de la diapositiva: quitar la medida también libera el plano
        servidor.aplicar_explicadas(pid, {"planos": {"S002": [dict(t, huella=FE.huella(fotos["S002"]))
                                                               for t in trazos]}})
        servidor.cambiar_elementos_de_plano(pid, "S002", {"elementos": [bloque["elementos"][0]]})
        bloque = ctx.estado.params("callouts")["unidades"]["escena:S002"]
        ok("montaje" not in bloque and "quieto_por" not in bloque,
           "quitarla en «✨ Elementos» también devuelve el movimiento")
        # elegir a mano el mismo «quieto» que puso la medida lo hace suyo
        servidor.aplicar_explicadas(pid, {"planos": {"S002": [dict(t, huella=FE.huella(fotos["S002"]))
                                                               for t in trazos]}})
        servidor.cambiar_montaje_de_plano(pid, "S002", {"movimiento": "quieto"})
        servidor.aplicar_explicadas(pid, {"planos": {"S002": []}})
        bloque = ctx.estado.params("callouts")["unidades"]["escena:S002"]
        igual(bloque.get("montaje"), {"movimiento": "quieto"},
              "si la persona eligió «quieto», quitar la medida no se lo quita")
        igual(servidor._sets_de(fotos["S002"]), os.path.join(os.path.dirname(carpeta), "assets", "sets"),  # noqa: SLF001
              "las anclas se buscan donde las lee el montaje")
        igual(ctx.estado.params("assets"), assets_antes, "los params de las imágenes, intactos")
    finally:
        (servidor._escenas_del_video, servidor._es_vertical, servidor._imagenes_de_planos,
         servidor._es_video_de_foto, FE.proponer) = reales
        p6.plan_actual = plan_real


def main():
    print("PRUEBA DE LA FOTO EXPLICADA")
    prueba_medidas()
    prueba_candidatos()
    prueba_leer()
    prueba_ventana()
    prueba_al_cuadro()
    prueba_dibujo()
    prueba_rutas()
    print("\n" + "=" * 70)
    if _fallos:
        print(f"FALLAN {len(_fallos)} de {_ok + len(_fallos)} comprobaciones:")
        for fallo in _fallos:
            print(f"  - {fallo.splitlines()[0]}")
        sys.exit(1)
    print(f"TODO BIEN: {_ok} comprobaciones")


if __name__ == "__main__":
    main()

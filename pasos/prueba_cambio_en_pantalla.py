"""
QUE ALGO CAMBIE CADA POCOS SEGUNDOS (rama cambio-en-pantalla, 23-12-2026).

Cuando las imágenes siguen el guion, una imagen dura lo que dura su frase: diez
segundos de voz eran diez segundos de la misma foto. Con `montaje.reencuadres`
el plano se parte en varios encuadres de la MISMA imagen, sin pagar nada.

Lo que se comprueba, en memoria:

  1. SIN LA CLAVE no cambia nada: el trayecto de cada nivel es el de antes.
  2. CON ELLA ningún encuadre pasa del tope ni baja del mínimo, con voz normal,
     con silencios largos y sin marcas de palabra.
  3. Se corta donde la frase respira, y los tramos cubren el plano entero.
  4. Cada cambio se nota (la escala salta), y en «sobrio» la cámara viaja: no
     hay ningún salto.
  5. La imagen con texto dibujado (mapa, gráfico, diagrama) no se recorta.
  6. Lo que ya se respetaba se respeta: quieta, cartelas, gancho y golpes.
  7. Se guarda solo lo elegido, y los vídeos nuevos nacen con ella.

    python pasos/prueba_cambio_en_pantalla.py
"""
import os
import random
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "pasos"))

import camara  # noqa: E402
import elementos_video  # noqa: E402

_ok = 0
_fallos = []

FRASE = ("Si tu sala tiene una sola luz en el techo, parece un interrogatorio; en cambio, "
         "con tres luces a distinta altura, la misma sala invita a quedarse. Empieza por la "
         "lámpara de pie.")
NIVELES = ("sobrio", "vivo", "dinamico")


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


def escena_de(texto, paso=0.36, t_in=10.0, **mas):
    palabras = texto.split()
    return dict({"id": "S001", "t_in": t_in, "t_out": t_in + len(palabras) * paso + 0.2,
                 "narracion": texto, "zoom": {"de": 1.0, "a": 1.05},
                 "marcas": [[t_in + k * paso, t_in + k * paso + paso * 0.8]
                            for k in range(len(palabras))]}, **mas)


def montaje(nivel, con=True, **mas):
    return camara.normalizar_montaje(dict({"movimiento": nivel, "reencuadres": con}, **mas))


def cambios(tray):
    """Los instantes en los que la pantalla cambia: un corte o el inicio de un viaje."""
    tramos = tray["tramos"]
    return [t["t0"] for t in tramos[1:]]


def escala(caja):
    return 1.0 / caja[2]


def prueba_sin_la_clave():
    print("\n1. sin la clave, lo de antes")
    larga = escena_de(FRASE)
    igual(camara.para_guardar({"reencuadres": False}), None, "apagado no se escribe (regla 1)")
    igual(camara.para_guardar({"reencuadres": True}), {"reencuadres": True}, "encendido, solo su clave")
    ok(all(camara.trayecto_de(larga, i, montaje("sobrio", False)) is None for i in range(6)),
       "sobrio sin ella: ni un trayecto")
    for nivel in ("vivo", "dinamico"):
        for i in range(6):
            viejo = camara.trayecto_de(larga, i, montaje(nivel, False), semilla=2)
            ok(len(viejo["tramos"]) == 2, f"{nivel}/{i} sin ella: dos encuadres, como siempre")
    corta = escena_de("Mira esta sala con una luz.")
    for nivel in NIVELES:
        for i in range(4):
            igual(camara.trayecto_de(corta, i, montaje(nivel), semilla=2),
                  camara.trayecto_de(corta, i, montaje(nivel, False), semilla=2),
                  f"{nivel}/{i}: un plano que ya cabe en el tope sale igual con ella que sin ella")


def prueba_los_topes():
    print("\n2 y 3. ningún encuadre pasa del tope, y se corta donde respira")
    azar = random.Random(7)
    for nivel, regla in camara.AJUSTES_REENCUADRES.items():
        mal = 0
        for _ in range(400):
            palabras, t = [], azar.uniform(0, 2)
            paso = azar.uniform(0.15, 0.9)
            for _k in range(azar.randint(0, 45)):
                palabras.append((azar.choice(["a", "casa,", "luz.", "ventana"]), t, t + paso * 0.8))
                t += paso + (azar.uniform(0, 6) if azar.random() < 0.05 else 0)
            duracion = t + azar.uniform(0, 3)
            cortes = camara._cortes_interiores(palabras, duracion, regla["tope"], regla["minimo"])
            bordes = [0.0] + cortes + [duracion]
            largos = [b - a for a, b in zip(bordes, bordes[1:])]
            if duracion > regla["tope"] and (max(largos) > regla["tope"] + 0.002
                                             or min(largos) < regla["minimo"] - 0.002):
                mal += 1
        igual(mal, 0, f"{nivel}: 400 voces al azar (con silencios de hasta 6 s) y ninguna se pasa")
    larga = escena_de(FRASE)
    duracion = larga["t_out"] - larga["t_in"]
    for nivel in NIVELES:
        tray = camara.trayecto_de(larga, 1, montaje(nivel))
        tramos = tray["tramos"]
        ok(tramos[0]["t0"] == 0 and abs(tramos[-1]["t1"] - duracion) < 0.01
           and all(abs(a["t1"] - b["t0"]) < 1e-6 for a, b in zip(tramos, tramos[1:])),
           f"{nivel}: los tramos cubren el plano entero, sin huecos")
        ok(len(cambios(tray)) >= 3, f"{nivel}: en 12 s la pantalla cambia tres veces o más ({cambios(tray)})")
        igual(tray, camara.trayecto_de(larga, 1, montaje(nivel)), f"{nivel}: el mismo plano da lo mismo")
    cortes = camara._cortes_interiores(camara._palabras_con_tiempo(larga), duracion, 4.0, 1.6)
    palabras = camara._palabras_con_tiempo(larga)
    finales = [next(p for p, _i, f in reversed(palabras) if f <= c) for c in cortes]
    ok(any(p[-1] in ".,;" for p in finales), f"los cortes buscan una pausa de la frase ({finales})")
    sin_marcas = dict(larga, marcas=[])
    ok(len(cambios(camara.trayecto_de(sin_marcas, 1, montaje("vivo")))) >= 3,
       "sin marcas de palabra se corta por reloj: tampoco se queda quieta")


def prueba_se_nota():
    print("\n4. cada cambio se nota, y en sobrio la cámara viaja")
    larga = escena_de(FRASE)
    for i in range(6):
        for nivel in ("vivo", "dinamico"):
            tramos = camara.trayecto_de(larga, i, montaje(nivel))["tramos"]
            saltos = [max(escala(b["ini"]), escala(a["fin"])) / min(escala(b["ini"]), escala(a["fin"]))
                      for a, b in zip(tramos, tramos[1:])]
            ok(min(saltos) >= 1.15, f"{nivel}/{i}: la escala salta un 15 % o más en cada corte")
            ok(max(escala(c) for t in tramos for c in (t["ini"], t["fin"])) <= 1.5,
               f"{nivel}/{i}: nunca se acerca tanto que la imagen pierda nitidez")
        tramos = camara.trayecto_de(larga, i, montaje("sobrio"))["tramos"]
        ok(all(a["fin"] == b["ini"] for a, b in zip(tramos, tramos[1:])),
           f"sobrio/{i}: ni un salto, la cámara va de una zona a otra")
        ok(max(escala(c) for t in tramos for c in (t["ini"], t["fin"])) >= 1.18,
           f"sobrio/{i}: y llega a un detalle que se nota")
    ancla = {"centro": [0.3, 0.6], "origen_centro": "ancla"}
    for t in camara.trayecto_de(larga, 1, montaje("vivo"), base=ancla)["tramos"]:
        if escala(t["ini"]) > 1.2:
            ok(t["ini"][0] <= 0.3 <= t["ini"][0] + t["ini"][2] and t["ini"][1] <= 0.6 <= t["ini"][1] + t["ini"][3],
               "con el sujeto anclado, el detalle no lo saca de cuadro")
    for forma, aspecto in (((1024, 1536), 9 / 16), ((1536, 1024), 16 / 9), ((1024, 1024), 1.0)):
        fuera = 0
        for nivel in NIVELES:
            tray = camara.trayecto_de(larga, 2, montaje(nivel), gancho=True)
            for k in range(60):
                x0, y0, x1, y1 = camara.ventana_en_t({"trayecto": tray}, 12.2 * k / 59, forma, aspecto)
                if x0 < -0.5 or y0 < -0.5 or x1 > forma[0] + 0.5 or y1 > forma[1] + 0.5 or x1 <= x0:
                    fuera += 1
        igual(fuera, 0, f"{forma}: la ventana nunca se sale de la imagen")


def prueba_con_texto():
    print("\n5. una imagen con texto dibujado no se recorta")
    casos = {"un mapa o un gráfico": {"componente": "mapa_lima"},
             "la carta «diagrama»": {"carta": "diagrama"},
             "una línea que pide un rótulo": {"linea_gv": {"visual": "A labelled floor plan"}},
             "una dirección que lo pide": {"direccion": "An infographic with labels"}}
    corta, media = "Mira este mapa de Lima.", "Mira este mapa de Lima con sus tres distritos."
    for que, mas in casos.items():
        peor, cortes, golpes = 1.0, 0, 0
        for frase in (corta, media, FRASE):
            for nivel in NIVELES:
                for i in range(4):
                    escena = escena_de(frase, **mas)
                    tray = camara.trayecto_de(escena, i, montaje(nivel, gancho=True), gancho=True, cifras=[2])
                    tramos = tray["tramos"]
                    golpes += len(tray["golpes"])
                    cortes += sum(a["fin"] != b["ini"] for a, b in zip(tramos, tramos[1:]))
                    dura = escena["t_out"] - escena["t_in"]
                    peor = max([peor] + [escala(camara.ventana_cruda_en(tray, dura * k / 40)) for k in range(41)])
        ok(peor <= 1.061 and not cortes and not golpes,
           f"{que}: corta o larga, en los tres niveles y con gancho, se ve entera (x{peor:.2f})")
    for texto in ("Esquema de las tres capas de luz", "Pizarra con la palabra AHORRO escrita",
                  "Plano de planta con medidas", "Captura de pantalla de la app", "Una señal que dice PARE",
                  "Un post de Instagram que dice «50 %»", "Precios escritos en etiquetas",
                  "Tabla de precios de tres sofás", "Cartel de SE VENDE en la fachada",
                  "Pared sin adornos con letrero de SE VENDE", "Cinta métrica marcando 84 cm", "Sala sin muebles y cartel en la pared",
                  "Un cartelito en la puerta", "A wooden sign on the door"):
        ok(camara.tiene_texto_dibujado({"linea_gv": {"visual": texto}}), f"«{texto}» lleva texto")
    for texto in ("Sala con una lámpara de pie, sin texto ni letreros", "A cozy room, no text, no labels",
                  "Una tabla de cortar sobre la mesa", "Suelo de tablas de madera clara",
                  "Un primer plano de la lámpara", "Sala vacía, plano medio"):
        ok(not camara.tiene_texto_dibujado({"linea_gv": {"visual": texto}}), f"«{texto}» no lleva texto")


def prueba_lo_que_se_respeta():
    print("\n6. lo que ya se respetaba")
    larga = escena_de(FRASE)
    quieto = camara.montaje_del_plano(montaje("vivo"), {"movimiento": "quieto"})
    igual(len(camara.trayecto_de(larga, 1, quieto)["tramos"]), 1,
          "una imagen puesta «quieta» en su diapositiva sigue quieta")
    sobrio = camara.montaje_del_plano(montaje("vivo"), {"movimiento": "sobrio"})
    ok(sobrio["reencuadres"] and len(camara.trayecto_de(larga, 1, sobrio)["tramos"]) > 2,
       "un plano en «sobrio» dentro de un vídeo vivo también cambia, a su manera")
    for nivel in NIVELES:
        con = camara.trayecto_de(larga, 0, montaje(nivel, gancho=True), gancho=True)["tramos"]
        ok(con[0]["t1"] <= 0.56 and escala(con[0]["ini"]) > escala(con[0]["fin"]) + 0.2,
           f"{nivel}: el gancho del primer plano sigue entrando desde cerca")
    golpes = 0
    for i in range(6):
        tray = camara.trayecto_de(larga, i, montaje("dinamico"))
        golpes += len(tray["golpes"])
        ok(all(abs(g["t"] - c) >= 0.3 for g in tray["golpes"] for c in cambios(tray)),
           f"dinamico/{i}: ningún golpe de zoom pegado a un corte")
        ok(not camara.trayecto_de(larga, i, montaje("vivo"))["golpes"], f"vivo/{i}: sin golpes")
    peor = 1.0
    for i in range(12):
        for semilla in range(4):
            tray = camara.trayecto_de(larga, i, montaje("dinamico"), semilla=semilla)
            peor = max([peor] + [escala(camara.ventana_cruda_en(tray, 12.2 * k / 120)) for k in range(121)])
    ok(peor <= 1.5, f"dinamico: contando los golpes, casi no pasa del detalle (x{peor:.2f})")
    ok(elementos_video.senala([{"tipo": "flecha"}]) and elementos_video.senala([{"tipo": "circulo"}])
       and elementos_video.senala([{"tipo": "icono", "x": 0.41, "y": 0.63}])
       and not elementos_video.senala(elementos_video.de_marca({"linea_gv": {"marca": "no"}}))
       and not elementos_video.senala(elementos_video.de_marca({"linea_gv": {"marca": "si"}}, True)) and not elementos_video.senala([]),
       "una flecha o un círculo señalan; la cruz y el check de la «Marca:», no")
    for nivel in NIVELES:
        se_va = 0.0
        for i in range(4):
            tray = camara.trayecto_de(larga, i, montaje(nivel, gancho=True), gancho=True, entera=True)
            xs = []
            for k in range(61):
                x, _y, w, _h = camara.ventana_cruda_en(tray, 12.2 * k / 60)
                xs.append((0.25 - x) / w)
            se_va = max(se_va, max(xs) - min(xs))
        ok(se_va < 0.02, f"{nivel}: lo señalado a mano no se va de su sitio ({100 * se_va:.1f} % del cuadro)")
    igual(camara.trayecto_de(larga, 1, montaje("vivo", False), entera=True),
          camara.trayecto_de(larga, 1, montaje("vivo", False)),
          "y sin los reencuadres, un plano señalado sale como salía")
    ok(golpes, "y en dinámico sigue habiendo golpe en la palabra clave")


def prueba_vive_en_los_nuevos():
    print("\n7. los vídeos nuevos nacen con ella")
    ok(camara.MONTAJE_CORTOS["reencuadres"] and camara.MONTAJE_CLASE["reencuadres"], "los cortos y las clases")
    igual(camara.para_guardar(camara.montaje_de_largo(None)), {"reencuadres": True}, "los largos: solo su clave")
    igual(camara.para_guardar(camara.montaje_de_largo({"movimiento": "dinamico", "barra": True})),
          {"movimiento": "dinamico", "barra": True, "reencuadres": True}, "y encima de lo que traiga el estilo")
    try:
        camara.normalizar_montaje({"reencuadres": "si"}, estricto=True)
        ok(False, "un valor que no es sí o no se rechaza")
    except ValueError:
        ok(True, "un valor que no es sí o no se rechaza")


def main():
    for prueba in (prueba_sin_la_clave, prueba_los_topes, prueba_se_nota, prueba_con_texto,
                   prueba_lo_que_se_respeta, prueba_vive_en_los_nuevos):
        prueba()
    print()
    if _fallos:
        print(f"FALLOS: {len(_fallos)} de {_ok + len(_fallos)} comprobaciones")
        for f in _fallos:
            print("  - " + f)
        sys.exit(1)
    print(f"TODO BIEN: {_ok} comprobaciones")


if __name__ == "__main__":
    main()

"""Prueba del corte por escenas de la Parrilla (rama corte-por-escenas).

    python pasos/prueba_corte_escenas.py

No llama a nadie ni paga nada: solo funciones puras con la voz de D6 tal como
la partio el guion el 17-12-2026 (la escena 1 repartida entre dos bloques).
"""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import corte_escenas  # noqa: E402
import guion_visual  # noqa: E402
import p6_assets  # noqa: E402

_ok = 0
_fallos = []


def ver(condicion, texto):
    global _ok
    if condicion:
        _ok += 1
    else:
        _fallos.append(texto)
        print(f"  FALLA  {texto}")


def _voz(frases, paso=0.4):
    """Marcas de palabra falsas: cada palabra dura `paso` segundos."""
    palabras, t = [], 0.0
    for frase in frases:
        for w in frase.split():
            palabras.append({"w": w, "s": round(t, 3), "e": round(t + paso - 0.05, 3)})
            t += paso
    return palabras


# D6 tal cual: lo que se oyo (con «Whats App» separado, como lo locuta el Studio)
VOZ_D6 = ["Estas tres cosas delatan una cocina vieja.",
          "Uno: todo blanco brillante y frío. Ahora manda la madera mate y las paredes en tonos tierra.",
          "Dos: electrodomésticos a la vista. Mejor guardados, con el tablero libre.",
          "Tres: mayólica brillante que imita mármol. Lo que viene: acabados mate y con textura.",
          "Comenta COCINA con cuántas tiene la tuya y recibe la guía gratis, o escríbenos por Whats App."]
VISUALES_D6 = [
    {"voz": "Estas tres cosas delatan una cocina vieja. Uno: todo blanco brillante y frío.",
     "visual": ["Plano general de la cocina vieja"], "estado": "vieja"},
    {"voz": "Ahora manda la madera mate y las paredes en tonos tierra.",
     "visual": ["Plano general de la cocina de roble"], "estado": "madera"},
    {"voz": "Dos: electrodomésticos a la vista. Mejor guardados, con el tablero libre.",
     "visual": ["Plano general con el tablero despejado"], "estado": "tablero"},
    {"voz": "Tres: mayólica brillante que imita mármol. Lo que viene: acabados mate y con textura.",
     "visual": ["Plano general con salpicadero verde"], "estado": "final"},
    {"voz": "Comenta COCINA con cuántas tiene la tuya y recibe la guía gratis, o escríbenos por WhatsApp.",
     "visual": ["Plano medio del tablero"], "estado": "final"},
]


def _planos(visuales):
    return [{"bloque": "B1", "visual": linea} for e in visuales for linea in e["visual"]]


def prueba_d6():
    print("\n· D6: «Uno: todo blanco brillante» se queda con la cocina vieja")
    palabras = _voz(VOZ_D6)
    escena_de = corte_escenas.escena_de_palabras(palabras, VISUALES_D6)
    ver(escena_de is not None, "D6 se reconoce en la voz")
    if not escena_de:
        return
    texto = [p["w"] for p in palabras]
    i_frio = texto.index("frío.")
    i_ahora = texto.index("Ahora")
    ver(escena_de[i_frio] == 0, "«frío» va con la escena 1 (la cocina vieja)")
    ver(escena_de[i_ahora] == 1, "«Ahora» abre la escena 2 (la madera)")
    ver(escena_de[-1] == 4 and escena_de[-2] == 4, "«Whats App» casa con «WhatsApp» en la escena 5")
    ver(escena_de == sorted(escena_de), "las escenas van en orden")
    planos = _planos(VISUALES_D6)
    salida = corte_escenas.segmentos(palabras, escena_de, planos, VISUALES_D6)
    ver(salida is not None, "D6 se corta por escenas")
    segs, lineas, avisos = salida
    ver(len(segs) == 5 and lineas == planos and not avisos, "un plano por linea, en orden y sin avisos")
    ver(segs[0][1] == palabras[i_frio]["e"] and segs[1][0] == palabras[i_ahora]["s"],
        "el primer plano acaba en «frío» y el segundo empieza en «Ahora»")
    ver(all(lineas[k] is planos[k] for k in range(5)), "los planos salen tal cual (sin claves nuevas)")


def prueba_dos_lineas_y_escena_sin_visual():
    print("\n· dos lineas en una escena y una escena sin «Visual:» en medio")
    visuales = [
        {"voz": "Primero pinta los frentes de blanco hueso mate.", "visual": ["Plano A", "Plano B"]},
        {"voz": "Al final suma una luz cálida bajo los muebles.", "visual": ["Plano C"]},
    ]
    # entre las dos, una escena de la Parrilla sin «Visual:» (no viaja en visuales)
    palabras = _voz(["Primero pinta los frentes de blanco hueso mate.",
                     "Esto se nota mucho de día.",
                     "Al final suma una luz cálida bajo los muebles."])
    escena_de = corte_escenas.escena_de_palabras(palabras, visuales)
    ver(escena_de is not None, "se reconoce con una escena sin visual en medio")
    if not escena_de:
        return
    texto = [p["w"] for p in palabras]
    ver(escena_de[texto.index("nota")] == 0, "la voz de la escena sin visual sigue con la imagen anterior")
    segs, lineas, _ = corte_escenas.segmentos(palabras, escena_de, _planos(visuales), visuales)
    ver([x["visual"] for x in lineas] == ["Plano A", "Plano B", "Plano C"], "tres planos en orden")
    ver(segs[2][0] == palabras[texto.index("Al")]["s"], "el plano C entra con «Al final»")


def prueba_no_se_reconoce():
    print("\n· otra voz (otro idioma o reescrita): no se toca el corte")
    palabras = _voz(["These three things give away an old kitchen.", "First, glossy white everywhere."])
    ver(corte_escenas.escena_de_palabras(palabras, VISUALES_D6[:2]) is None, "otro idioma -> None")
    ver(corte_escenas.escena_de_palabras([], VISUALES_D6) is None, "sin voz -> None")
    ver(corte_escenas.escena_de_palabras(_voz(VOZ_D6), [{"voz": "", "visual": ["x"]}]) is None,
        "una escena sin voz -> None")
    palabras = _voz(VOZ_D6)
    escena_de = corte_escenas.escena_de_palabras(palabras, VISUALES_D6)
    ver(corte_escenas.segmentos(palabras, escena_de, _planos(VISUALES_D6)[:4], VISUALES_D6) is None,
        "si no cuadran los planos con las escenas -> None")


def prueba_regla_1():
    print("\n· regla 1: sin `corte_escenas` el corte es el de siempre")
    palabras = _voz(VOZ_D6)
    planos = _planos(VISUALES_D6)
    sin = {"guion_visual": {"origen": "parrilla", "planos": [], "aprobado": False,
                            "visuales": VISUALES_D6, "sin_sorteo": True}}
    ver(p6_assets._corte_por_escenas(sin, palabras, planos) is None, "un video de antes no cambia")
    con = {"guion_visual": dict(sin["guion_visual"], corte_escenas=True)}
    ver(p6_assets._corte_por_escenas(con, palabras, planos) is not None, "uno nuevo corta por escenas")
    ver(guion_visual.normalizar(con["guion_visual"]).get("corte_escenas") is True,
        "normalizar conserva la clave")
    ver("corte_escenas" not in guion_visual.normalizar(sin["guion_visual"]),
        "normalizar no la inventa")
    anclados = [dict(planos[0], entra_con="Ahora manda la madera")] + planos[1:]
    ver(p6_assets._corte_por_escenas(con, palabras, anclados) is None,
        "con «Entra con» (visual-anclado) manda su corte, no el de escenas")


def main():
    print("PRUEBA DEL CORTE POR ESCENAS")
    for prueba in (prueba_d6, prueba_dos_lineas_y_escena_sin_visual, prueba_no_se_reconoce, prueba_regla_1):
        try:
            prueba()
        except Exception:                                    # noqa: BLE001
            _fallos.append(f"{prueba.__name__} lanzó:\n{traceback.format_exc()}")
            print(traceback.format_exc())
    print("\n" + "=" * 70)
    if _fallos:
        print(f"FALLAN {len(_fallos)} de {_ok + len(_fallos)} comprobaciones:")
        for fallo in _fallos:
            print(f"  - {fallo.splitlines()[0]}")
        return 1
    print(f"CORTE POR ESCENAS OK: {_ok} comprobaciones pasan")
    return 0


if __name__ == "__main__":
    sys.exit(main())

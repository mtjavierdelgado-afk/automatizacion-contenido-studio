"""«Adaptar a las redes» (rama graficas-6-redes, 22-12-2026).

Una gráfica guardada y sus versiones para Instagram, Facebook, TikTok y
YouTube. Tres partes:

- **Colocar** (`adaptar_doc`): el mismo documento en otro tamaño. Una lámina
  con estilo se vuelve a montar con el suyo; una hecha a mano se mueve entera,
  todo junto y a la misma escala. Las palabras no cambian nunca.
- **Comprobar** (`revisar`): se mide en el navegador lo ya pintado y se dice,
  con palabras, lo que no queda bien.
- **Guardar** (`adaptar`, `estado_de`, `zip_redes`…): cada versión es una pieza en
  capas normal con `origen.red`; qué redes se eligieron va en `redes.json`,
  dentro de la carpeta de la original.

Gratis: nada de aquí llama a una IA. No toca vídeos ni firmas (regla 1), y
abrir una pantalla no escribe nada: solo «Adaptar» y los botones que lo dicen."""
import copy
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import graficas as G                                        # noqa: E402
import graficas_capas as C                                  # noqa: E402
import graficas_carrusel as K                               # noqa: E402

ErrorGraficas = G.ErrorGraficas

#: Dónde va cada archivo. `video`: solo tiene sentido si es para un vídeo (sale
#: sin marcar). `tope`: cuántas imágenes admite publicando de forma automática.
SITIOS = [
    {"id": "ig_publicacion", "red": "Instagram", "nombre": "Publicación o carrusel", "diseno": "v45", "video": False, "tope": 10,
     "carpeta": "publicacion", "donde": "Se sube como publicación o, si son varias, como carrusel en este orden."},
    {"id": "ig_historia", "red": "Instagram", "nombre": "Historia", "diseno": "h916", "video": False, "tope": 0,
     "carpeta": "historia", "donde": "Se sube como historia: una por imagen."},
    {"id": "ig_reel", "red": "Instagram", "nombre": "Portada de Reel", "diseno": "red_portada", "video": True, "tope": 0,
     "carpeta": "portada-reel", "donde": "Al publicar el Reel, en «Portada»."},
    {"id": "fb_publicacion", "red": "Facebook", "nombre": "Publicación", "diseno": "v45", "video": False, "tope": 0,
     "carpeta": "publicacion", "donde": "Se sube como publicación."},
    {"id": "fb_historia", "red": "Facebook", "nombre": "Historia", "diseno": "h916", "video": False, "tope": 0,
     "carpeta": "historia", "donde": "Se sube como historia: una por imagen."},
    {"id": "fb_reel", "red": "Facebook", "nombre": "Portada de Reel", "diseno": "red_portada", "video": True, "tope": 0,
     "carpeta": "portada-reel", "donde": "Al publicar el Reel, en «Miniatura» o «Portada»."},
    {"id": "tt_fotos", "red": "TikTok", "nombre": "Fotos (una o carrusel)", "diseno": "red_tiktok", "video": False, "tope": 35,
     "carpeta": "fotos", "donde": "Se sube como fotos, en este orden."},
    {"id": "tt_portada", "red": "TikTok", "nombre": "Portada de vídeo", "diseno": "red_portada", "video": True, "tope": 0,
     "carpeta": "portada-video", "donde": "Al publicar el vídeo, en «Portada»."},
    {"id": "yt_comunidad", "red": "YouTube", "nombre": "Publicación de comunidad", "diseno": "red_comunidad", "video": False, "tope": 10,
     "carpeta": "comunidad", "donde": "En «Crear publicación», como imagen."},
    {"id": "yt_miniatura", "red": "YouTube", "nombre": "Miniatura de vídeo", "diseno": "red_miniatura", "video": True, "tope": 0,
     "carpeta": "miniatura", "donde": "En YouTube Studio, en «Miniatura»."},
    {"id": "yt_short", "red": "YouTube", "nombre": "Portada de Short", "diseno": "red_portada", "video": True, "tope": 0,
     "carpeta": "portada-short", "donde": "En YouTube Studio, en la miniatura del Short."},
]
POR_SITIO = {s["id"]: s for s in SITIOS}
REDES = ("Instagram", "Facebook", "TikTok", "YouTube")
#: Cómo se llama cada diseño y si solo lleva la primera imagen.
NOMBRE_DISENO = {"v45": "Publicación", "h916": "Historias", "red_tiktok": "TikTok", "red_comunidad": "Comunidad de YouTube",
                 "red_portada": "Portada vertical", "red_miniatura": "Miniatura de YouTube"}
SOLO_PORTADA = ("red_portada", "red_miniatura")
QR_MINIMO = 180 / 1080 * 100        # el lado de un QR, en % del lado corto
LETRA_MINIMA = 28 / 1080 * 100      # 28 px de 1080, en % del lado corto
#: En la miniatura el titular se pide más grande: el mayor que no pise nada.
CRECE_MINIATURA = (1.65, 1.35, 1.1, 1.0)


def catalogo():
    """Lo que la pantalla necesita para «Adaptar a las redes»."""
    return {"sitios": SITIOS, "redes": list(REDES), "nombres": NOMBRE_DISENO, "solo_portada": list(SOLO_PORTADA)}


# ====================================================================== medir

#: Lo que ocupa cada capa ya pintada, en px del lienzo: el texto, por sus letras
#: (o por su caja si lleva fondo); lo demás, por su caja.
_CAJAS = r"""(() => {
  const salida = [], tinta = document.createElement('canvas').getContext('2d');
  for (const e of document.querySelectorAll('.lienzo [data-c]')) {
    if (!e.getClientRects().length) continue;
    const s = getComputedStyle(e), t = e.dataset.r === 'logo' || e.querySelector('img') ? '' : (e.textContent || '').trim();
    const r = e.getBoundingClientRect();
    let b = [r.left, r.top, r.right, r.bottom];
    const alto = parseFloat(s.fontSize);
    if (t && s.backgroundColor === 'rgba(0, 0, 0, 0)' && s.borderTopStyle === 'none') {
      const g = document.createRange(); g.selectNodeContents(e);
      const q = [...g.getClientRects()].filter(x => x.width > 1);
      if (!q.length) continue;
      // la letra ocupa menos que su renglón, y en las letras altas (Anton) mucho menos: se mide su tinta
      tinta.font = `${s.fontStyle} ${s.fontWeight} ${s.fontSize} ${s.fontFamily}`;
      const m = tinta.measureText(s.textTransform === 'uppercase' ? t.toUpperCase() : t);
      const arriba = Math.max(alto * 0.14, m.fontBoundingBoxAscent - m.actualBoundingBoxAscent);
      const abajo = Math.max(alto * 0.14, m.fontBoundingBoxDescent - m.actualBoundingBoxDescent);
      b = [Math.min(...q.map(x => x.left)), Math.min(...q.map(x => x.top)) + arriba,
           Math.max(...q.map(x => x.right)), Math.max(...q.map(x => x.bottom)) - abajo];
    }
    const tope = parseFloat(e.dataset.ajusta || '0');
    salida.push({id: e.dataset.c, rol: e.dataset.r || '', t, b, letra: t ? alto : 0,
      largo: !!t && ((tope > 0 && e.offsetHeight > tope + 4) || e.scrollWidth > e.clientWidth + 3)});
  }
  return salida;
})()"""


def medir(pincel, doc, i, x):
    """-> (cajas de la lámina `i` ya ajustada, su formato). `x`: el contexto."""
    documento, f, _m, _f = C.html_capas(doc, x["kit"], x["imagen_de"], x["logo"], x["oscuro"], i)
    pincel.abrir(documento, f["W"], f["H"])
    pincel.evaluar(C._AJUSTAR)
    return pincel.evaluar(_CAJAS) or [], f


def _se_tocan(a, b, x=4, y=3):
    return min(a[2], b[2]) - max(a[0], b[0]) > x and min(a[3], b[3]) - max(a[1], b[1]) > y


def zonas(f):
    """Lo que tapa o corta la red en este tamaño, en px: las cuatro franjas y lo suelto."""
    W, H = f["W"], f["H"]
    cajas = [(0, 0, W, f["zT"] / 100 * H), (0, H - f["zB"] / 100 * H, W, H),
             (0, 0, f["zL"] / 100 * W, H), (W - f["zR"] / 100 * W, 0, W, H)]
    cajas += [(a / 100 * W, b / 100 * H, (a + c) / 100 * W, (b + d) / 100 * H) for a, b, c, d in f.get("evita") or []]
    return [z for z in cajas if z[2] - z[0] > 1 and z[3] - z[1] > 1]


def _dentro_de(c, px, py, f):
    """¿Cae el punto dentro de la forma? (rectángulo, elipse o polígono, sin giro)."""
    x0, y0 = c["x"] / 100 * f["W"], c["y"] / 100 * f["H"]
    w, h = c["w"] / 100 * f["W"], c["h"] / 100 * f["H"]
    if not w or not h:
        return False
    u, v = (px - x0) / w, (py - y0) / h
    if c.get("figura") == "elipse" or c.get("radio") == "elipse":
        return (u - 0.5) ** 2 + (v - 0.5) ** 2 <= 0.25
    if c.get("figura") == "poligono":
        dentro, p = False, c["puntos"]
        for (ax, ay), (bx, by) in zip(p, p[1:] + p[:1]):
            if (ay / 100 > v) != (by / 100 > v) and u < (bx - ax) / 100 * (v - ay / 100) / ((by - ay) / 100) + ax / 100:
                dentro = not dentro
        return dentro
    return 0 <= u <= 1 and 0 <= v <= 1


def _corto(t):
    t = " ".join(t.split())
    return f"«{t[:25]}…»" if len(t) > 26 else f"«{t}»"


def _junto(t):
    return " ".join(str(t or "").split()).lower()


def _color_de(c):
    r = c.get("relleno") or {}
    return r.get("color") if r.get("alfa", 0) >= 0.5 else None


def _cruces(capas, cajas, f, colores):
    """Lo que tapa o cruza un texto: {(texto, con qué): (frase, qué parte de 0 a 1)}.
    Una línea que pasa por debajo solo cuenta si la letra no se lee sobre ella."""
    orden = {c["id"]: n for n, c in enumerate(capas)}
    por_id = {c["id"]: c for c in capas}
    salida = {}
    for q in cajas:
        c = por_id.get(q["id"])
        if not q["t"] or q["rol"] == "deco" or c is None:
            continue
        x0, y0, x1, y1 = q["b"]
        puntos = [(x0 + (x1 - x0) * a, y0 + (y1 - y0) * b) for a in (0.03, 0.25, 0.5, 0.75, 0.97) for b in (0.1, 0.5, 0.9)]
        for o in capas:
            if o["tipo"] not in ("forma", "imagen") or o["oculto"] or o.get("giro") or o["opac"] < 0.35 or o["id"] == c["id"]:
                continue
            if o["tipo"] == "forma" and not o.get("relleno"):
                continue
            dentro = sum(_dentro_de(o, a, b, f) for a, b in puntos)
            encima = orden[o["id"]] > orden[c["id"]]
            clave = (q["t"], o["tipo"], o["rol"], o["nombre"])
            if encima and dentro > 1 and (o["tipo"] == "imagen" or _color_de(o)):
                salida[clave] = f"{_corto(q['t'])} queda tapado por {'una foto' if o['tipo'] == 'imagen' else 'una forma'}", dentro / len(puntos)
            elif not encima and 1 < dentro < len(puntos) - 1 and not c.get("fondo"):
                color = _color_de(o)
                if o["tipo"] == "forma" and color and G.contraste(C.resolver_color(c["color"], colores),
                                                                  C.resolver_color(color, colores)) >= 3:
                    continue
                if o["tipo"] == "forma" and not color:
                    continue
                salida[clave] = f"{_corto(q['t'])} pisa el borde de {'una foto' if o['tipo'] == 'imagen' else 'una forma'}", dentro / len(puntos)
    return salida


ROLES_TITULAR = ("titulo", "cita", "pregunta", "cifra", "precio", "mito")


def revisar(pincel, doc, x, antes=None):
    """-> (avisos en palabras, lo que ya se cruza). `antes`: los cruces y choques
    de la original; los que ya estaban ahí no son culpa de la adaptación,
    salvo que aquí tapen bastante más texto que en ella."""
    colores = G.colores_finales(x["kit"], doc)
    avisos, cruces = [], {}
    varias = len(doc["laminas"]) > 1
    for i in range(len(doc["laminas"])):
        cajas, f = medir(pincel, doc, i, x)
        capas = C.capas_de_lamina(doc, i, f)
        por_id = {c["id"]: c for c in capas}
        fuera, chicos, largos, pisa, qr_chico = [], [], [], [], False
        cosas = []
        for q in cajas:
            c = por_id.get(q["id"])
            if c is None or (q["t"] and q["rol"] == "deco"):
                continue
            es_qr = C.es_qr(c)
            if not q["t"] and c["tipo"] != "logo" and not es_qr:
                continue
            quien = _corto(q["t"]) if q["t"] else ("el código QR" if es_qr else "el logo")
            b = q["b"]
            cosas.append((quien, b, q["t"] or c["tipo"]))
            if b[0] < -2 or b[1] < -2 or b[2] > f["W"] + 2 or b[3] > f["H"] + 2 or any(_se_tocan(b, z) for z in zonas(f)):
                fuera.append(quien)
            corto = min(f["W"], f["H"])
            if q["letra"] and q["letra"] / corto * 100 < LETRA_MINIMA - 0.04:
                chicos.append(quien)
            if q["largo"]:
                largos.append(quien)
            if es_qr and (b[2] - b[0]) / corto * 100 < QR_MINIMO - 0.2:
                qr_chico = True
        for n, (a, A, ta) in enumerate(cosas):
            for b, B, tb in cosas[n + 1:]:
                if _se_tocan(A, B, 4, 0.009 * min(f["W"], f["H"])):
                    clave = (i, "choca", *sorted((str(ta), str(tb))))
                    cruces[clave] = 1
                    if not antes or clave not in antes:
                        pisa.append(f"{a} con {b}")
        donde = f"Imagen {i + 1}: " if varias else ""
        if fuera:
            avisos.append(f"{donde}cae donde tapa la app o corta el perfil: {', '.join(fuera)}.")
        if pisa:
            avisos.append(f"{donde}se pisan {'; '.join(pisa)}.")
        for clave, (frase, parte) in _cruces(capas, cajas, f, colores).items():
            cruces[(i, *clave)] = parte
            if not antes or parte > antes.get((i, *clave), 0) + 0.12:
                avisos.append(f"{donde}{frase}.")
        if largos:
            avisos.append(f"{donde}no cabe ni con la letra más pequeña: {', '.join(largos)}. Acórtalo.")
        if chicos:
            avisos.append(f"{donde}letra pequeña para el móvil: {', '.join(chicos)}.")
        if qr_chico:
            avisos.append(f"{donde}el código QR queda pequeño y puede no leerse: agrándalo.")
        titulares = [c for c in capas if c["tipo"] == "texto" and c["rol"] in ROLES_TITULAR]
        if titulares and not any(c["txt"].strip() and not c["oculto"] for c in titulares):
            avisos.append(f"{donde}falta el titular.")
    return [a[0].upper() + a[1:] for a in avisos], cruces


# ====================================================================== colocar

_ROLES_ESTILO = frozenset(K.ROLES) | C._ROLES_DE_PLANTILLA | frozenset(K.ROLES_EN_TODAS) | {K.FOTO_FONDO}


def _es_texto_de_estilo(c):
    return c["tipo"] == "texto" and c["rol"] in _ROLES_ESTILO and c["rol"] not in ("deco", *K.ROLES_EN_TODAS)


def _claves(capas):
    """{clave: capa}: con qué se empareja cada capa entre dos montajes del mismo estilo."""
    salida, vistos = {}, {}
    for c in capas:
        if c["rol"] in K.ROLES_EN_TODAS or c["rol"] == K.FOTO_FONDO:
            continue
        clave = ("t", c["rol"]) if _es_texto_de_estilo(c) else (c["tipo"], c["rol"], c["nombre"], c.get("figura"))
        n = vistos[clave] = vistos.get(clave, -1) + 1
        salida[(*clave, n)] = c
    return salida


_DE_TEXTO = ("peso", "cursiva", "subrayado", "mayus", "espaciado", "interlineado", "fuente", "color", "alfa", "tachado",
             "alin", "fondo", "borde", "radio", "sombra", "sombra_texto", "opac")
_DE_LO_DEMAS = ("relleno", "borde", "opac", "color", "alfa", "sombra", "variante")


def _igual(a, b):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return abs(a - b) < 0.02
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(_igual(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_igual(p, q) for p, q in zip(a, b))
    return a == b


def _pasar_retoques(original, fresca, nueva):
    """Lo que la persona cambió a mano sobre el estilo (color, negrita, tamaño,
    ocultar, quitar un adorno): se saca comparando su lámina con el estilo recién
    montado en el mismo tamaño, y se pasa a la versión."""
    O, F, V = _claves(original), _claves(fresca), _claves(nueva)
    fuera = set()
    # tenía logo y ya no lo hay en el proyecto: el estilo escribe la marca en su sitio
    con_logo = any(o["tipo"] == "logo" and not o["oculto"] for o in O.values())
    for clave, v in V.items():
        o, r = O.get(clave), F.get(clave)
        if r is None:
            continue
        if o is None:
            if (v["tipo"] != "texto" or clave[0] == "t") and not (con_logo and v["rol"] == "marca"):
                fuera.add(v["id"])              # lo quitó de su gráfica
            continue
        for k in (_DE_TEXTO if o["tipo"] == "texto" else _DE_LO_DEMAS):
            if not _igual(o.get(k), r.get(k)):
                if o.get(k) is None:
                    v.pop(k, None)
                else:
                    v[k] = copy.deepcopy(o[k])
        if o["oculto"] and not r["oculto"]:
            v["oculto"] = True
        if o["tipo"] == "texto" and r["tam"] and abs(o["tam"] / r["tam"] - 1) > 0.03:
            escala = o["tam"] / r["tam"]
            v["tam"] = max(round(v["tam"] * escala, 4), min(LETRA_MINIMA, v["tam"]))
            if escala > 1 and not v.get("fondo"):
                v["h"] *= escala
    return [c for c in nueva if c["id"] not in fuera]


def _movida(original, fresca):
    """¿Movió a mano un texto, la foto o el logo del estilo? (margen del 1 %). Un
    texto más largo empuja a los demás: eso no es moverlos."""
    O, F = _claves(original), _claves(fresca)
    pares = [(o, F[k]) for k, o in O.items() if k in F and not o["oculto"] and not F[k]["oculto"]
             and (_es_texto_de_estilo(o) or o["rol"] in ("foto", "logo", "sello"))]
    empuje = sum(abs(o["h"] - r["h"]) for o, r in pares if o["tipo"] == "texto")
    for o, r in pares:
        dx = min(abs(o["x"] - r["x"]), abs(o["x"] + o["w"] - r["x"] - r["w"]), abs(o["x"] + o["w"] / 2 - r["x"] - r["w"] / 2))
        dy = min(abs(o["y"] - r["y"]), abs(o["y"] + o["h"] - r["y"] - r["h"]))
        if dx > 1 or dy > 1 + empuje:
            return True
    return False


def _hueco(f):
    """La caja libre de un tamaño: (x0, y0, x1, y1) en %."""
    x, y = 4, 4 * f["W"] / f["H"] if f["W"] <= f["H"] else 5
    return max(x, f["zL"] + 1), max(y, f["zT"] + 1), 100 - max(x, f["zR"] + 1), 100 - max(y, f["zB"] + 1)


def _a_sangre(c):
    return c["x"] <= 0.5 and c["y"] <= 0.5 and c["x"] + c["w"] >= 99.5 and c["y"] + c["h"] >= 99.5


def _forma_fija(c):
    return (c["tipo"] in ("logo", "icono") or c.get("figura") == "elipse"
            or (c["tipo"] == "imagen" and (c.get("radio") == "elipse" or C.es_qr(c))))


_LARGOS = ("tam", "radio")


def _escalar(c, k):
    """Los largos que van en % del lado corto (letra, bordes, esquinas, sombras), por `k`."""
    for campo in _LARGOS:
        if isinstance(c.get(campo), (int, float)):
            c[campo] = round(c[campo] * k, 6)
    if c.get("relleno") and isinstance(c["relleno"], list):
        c["relleno"] = [round(v * k, 6) for v in c["relleno"]]
    if c.get("borde"):
        c["borde"] = dict(c["borde"], anchos=[round(v * k, 6) for v in c["borde"]["anchos"]])
    for campo in ("sombra", "sombra_texto"):
        for s in c.get(campo) or []:
            for eje in ("x", "y", "blur", "spread"):
                if eje in s:
                    s[eje] = round(s[eje] * k, 6)


def en_bloque(lam, a, b):
    """Una lámina hecha a mano (o «mi colocación»): todo se mueve junto y a la
    misma escala dentro del hueco libre; lo que iba a sangre sigue llegando a su
    borde. -> cuánto del hueco se llena (0 a 1), de lado y de alto."""
    capas = [c for c in lam["capas"] if not _a_sangre(c)]
    visibles = [c for c in capas if not c["oculto"] and c["x"] > -3 and c["y"] > -3 and c["x"] + c["w"] < 103
                and c["y"] + c["h"] < 103 and (c["tipo"] != "texto" or c["txt"].strip())]
    if not visibles:
        return 1, 1
    caja = (min(max(0, c["x"]) for c in visibles) / 100 * a["W"], min(max(0, c["y"]) for c in visibles) / 100 * a["H"],
            max(min(100, c["x"] + c["w"]) for c in visibles) / 100 * a["W"], max(min(100, c["y"] + c["h"]) for c in visibles) / 100 * a["H"])
    u = _hueco(b)
    libre = (u[0] / 100 * b["W"], u[1] / 100 * b["H"], u[2] / 100 * b["W"], u[3] / 100 * b["H"])
    ancho, alto = max(1, caja[2] - caja[0]), max(1, caja[3] - caja[1])
    e = min((libre[2] - libre[0]) / ancho, (libre[3] - libre[1]) / alto, 1.35)
    ox = (libre[0] + libre[2]) / 2 - (caja[0] + caja[2]) / 2 * e
    oy = (libre[1] + libre[3]) / 2 - (caja[1] + caja[3]) / 2 * e
    if b["W"] > b["H"]:
        ox = libre[0] - caja[0] * e                         # en la miniatura, a la izquierda
    k = e * min(a["W"], a["H"]) / min(b["W"], b["H"])
    for c in capas:
        borde = (c["x"] <= 0.5, c["y"] <= 0.5, c["x"] + c["w"] >= 99.5, c["y"] + c["h"] >= 99.5)
        c["x"], c["w"] = (c["x"] / 100 * a["W"] * e + ox) / b["W"] * 100, c["w"] / 100 * a["W"] * e / b["W"] * 100
        c["y"], c["h"] = (c["y"] / 100 * a["H"] * e + oy) / b["H"] * 100, c["h"] / 100 * a["H"] * e / b["H"] * 100
        _escalar(c, k)
        r = c.get("recorte")
        if r:
            r.update(x=(r["x"] / 100 * a["W"] * e + ox) / b["W"] * 100, w=r["w"] / 100 * a["W"] * e / b["W"] * 100,
                     y=(r["y"] / 100 * a["H"] * e + oy) / b["H"] * 100, h=r["h"] / 100 * a["H"] * e / b["H"] * 100)
        if c["tipo"] in ("forma", "imagen") and not _forma_fija(c) and not c["giro"] and not r:
            # una foto o un bloque que tocaba el borde, lo sigue tocando
            x1, y1 = c["x"] + c["w"], c["y"] + c["h"]
            x0, y0 = 0 if borde[0] else c["x"], 0 if borde[1] else c["y"]
            x1, y1 = 100 if borde[2] else x1, 100 if borde[3] else y1
            c.update(x=x0, y=y0, w=x1 - x0, h=y1 - y0)
    return ancho * e / (libre[2] - libre[0]), alto * e / (libre[3] - libre[1])


def _recolocar_anadidos(pincel, doc, i, anadidos, a, b, x, avisos):
    """Lo que se puso a mano encima del estilo (pegatina, QR, logo, icono): su
    misma esquina y su mismo tamaño. Si ahí pisa un texto, el sitio libre más
    cercano de los nueve; si no hay, se queda y se dice."""
    if not anadidos:
        return
    lam = doc["laminas"][i]
    cajas, _f = medir(pincel, doc, i, x)
    por_id = {c["id"]: c for c in lam["capas"]}
    ocupado = [q["b"] for q in cajas if q["t"] or (por_id.get(q["id"]) or {}).get("tipo") == "logo"]
    ma, mb, u, v = min(a["W"], a["H"]), min(b["W"], b["H"]), _hueco(b), _hueco(a)
    sueltas = [z for z in zonas(b)]
    detras = []
    for c, abajo in anadidos:
        c = copy.deepcopy(c)
        if _a_sangre(c):
            (detras if abajo else lam["capas"]).append(c)
            continue
        if c["tipo"] == "texto" and c["tam"] < LETRA_MINIMA:
            k = LETRA_MINIMA / c["tam"]
            c.update(tam=round(LETRA_MINIMA, 4), w=c["w"] * k, h=c["h"] * k)
        w = c["w"] * a["W"] / ma * mb / b["W"]
        h = c["h"] * a["H"] / ma * mb / b["H"]
        if C.es_qr(c) and w * b["W"] / mb < QR_MINIMO:
            k = QR_MINIMO / (w * b["W"] / mb)
            w, h = w * k, h * k
        tope = min(1, (u[2] - u[0]) / w, (u[3] - u[1]) / h) if w and h else 1
        if tope < 1:
            w, h = w * tope, h * tope
            _escalar(c, tope)
        fx = min(1, max(0, (c["x"] - v[0]) / max(0.1, v[2] - v[0] - c["w"])))
        fy = min(1, max(0, (c["y"] - v[1]) / max(0.1, v[3] - v[1] - c["h"])))
        sitios = [(fx, fy)] + sorted(((p, q) for p in (0, 0.5, 1) for q in (0, 0.5, 1)), key=lambda s: abs(s[0] - fx) + abs(s[1] - fy))
        cuenta = c["tipo"] in ("texto", "logo", "icono") or C.es_qr(c) or c["tipo"] == "imagen"
        elegido = None
        for p, q in sitios:
            px, py = u[0] + p * (u[2] - u[0] - w), u[1] + q * (u[3] - u[1] - h)
            caja = [px / 100 * b["W"], py / 100 * b["H"], (px + w) / 100 * b["W"], (py + h) / 100 * b["H"]]
            if abajo or not cuenta or c["oculto"] or not any(_se_tocan(caja, o, -8, -8) for o in ocupado + sueltas):
                elegido = (px, py, caja)
                break
        if elegido is None:
            px, py = u[0] + fx * (u[2] - u[0] - w), u[1] + fy * (u[3] - u[1] - h)
            elegido = (px, py, [px / 100 * b["W"], py / 100 * b["H"], (px + w) / 100 * b["W"], (py + h) / 100 * b["H"]])
            avisos.append(f"No hay un sitio libre para {_corto(c['txt']) if c['tipo'] == 'texto' else 'lo que añadiste (' + (c['nombre'] or c['tipo']) + ')'}: colócalo a mano.")
        c.update(x=elegido[0], y=elegido[1], w=w, h=h)
        if not c["oculto"] and cuenta and not abajo:
            ocupado.append(elegido[2])
        (detras if abajo else lam["capas"]).append(c)
    if detras:
        n = next((k for k, c in enumerate(lam["capas"]) if c["tipo"] == "texto"), len(lam["capas"]))
        lam["capas"][n:n] = detras


def _apartar(pincel, doc, i, b, x):
    """Lo que caiga en una esquina que tapa la app (la duración del vídeo) se
    corre a la izquierda; si por ahí se saldría, sube; y si al moverse pisaría la
    foto o un texto, se queda y encoge la letra hasta caber encima de la esquina.
    Un titular tan largo que empieza pegado al borde de arriba baja al margen."""
    esquinas = [z for z in zonas(b)][-len(b.get("evita") or []):] if b.get("evita") else []
    if not esquinas:
        return
    cajas, _f = medir(pincel, doc, i, x)
    por_id = {c["id"]: c for c in doc["laminas"][i]["capas"]}

    def pisaria(c, dx, dy):
        x0, y0, x1, y1 = c["x"] - dx, c["y"] - dy, c["x"] + c["w"], c["y"] + c["h"]
        for o in por_id.values():
            if o["tipo"] not in ("imagen", "texto", "logo") or o["oculto"] or o is c:
                continue
            derecha, abajo = o["x"] + o["w"], o["y"] + o["h"]
            if ((dy and y0 < abajo <= c["y"] + 0.1 and o["x"] < x1 and x0 < derecha)
                    or (dx and x0 < derecha <= c["x"] + 0.1 and o["y"] < y1 and y0 < abajo)):
                return True
        return False
    for q in cajas:
        c = por_id.get(q["id"])
        if c is None or not (q["t"] or c["tipo"] == "logo" or C.es_qr(c)):
            continue
        if q["t"] and c.get("ajusta") and not c["giro"] and q["b"][1] < 0.02 * b["H"] and c["h"] > 20:
            c["h"] -= 5 - c["y"]
            c["y"] = 5
        for z in esquinas:
            if _se_tocan(q["b"], z, 0, 0):
                lado = q["b"][2] - z[0]
                sube = (q["b"][3] - z[1]) / b["H"] * 100 + 1
                izquierda = lado / b["W"] * 100 + 1
                cabe = q["b"][0] - lado >= 0.04 * b["W"]
                if pisaria(c, izquierda if cabe else 0, 0 if cabe else sube) and c.get("ajusta") and c["h"] - sube > 8:
                    c["h"] = z[1] / b["H"] * 100 - 1 - c["y"]
                elif cabe:
                    c["x"] -= izquierda
                else:
                    c["y"] -= sube


def _encoger(pincel, doc, i, x):
    """Una palabra o una cifra que ni con la letra al 60 % cabe en este tamaño: se
    baja un poco más, sin pasar nunca de 28 px. Si ni así, lo dice `revisar`."""
    for _vuelta in range(3):
        cajas, _f = medir(pincel, doc, i, x)
        por_id = {c["id"]: c for c in doc["laminas"][i]["capas"]}
        cambio = False
        for q in cajas:
            c = por_id.get(q["id"])
            if c is not None and q["largo"] and c["ajusta"] and c["tam"] * 0.85 * 0.6 >= LETRA_MINIMA:
                c["tam"] = round(c["tam"] * 0.85, 4)
                cambio = True
        if not cambio:
            return


def _estilo_de(doc, i):
    """-> (familia, tipo) con que se vuelve a montar la lámina, o None si va a mano."""
    lam = doc["laminas"][i]
    n, tipo = lam.get("familia"), lam.get("tipo")
    if n in K.FAMILIAS and tipo in K.TIPOS:
        roles = {c["rol"] for c in lam["capas"] if c["tipo"] == "texto"}
        return (n, tipo) if roles & (set(K.ROLES) | set(G.CAMPOS)) else None
    n = doc["origen"].get("plantilla")
    if len(doc["laminas"]) == 1 and tipo in (None, "portada") and n in K.FAMILIAS:
        titular = "cita" if n == 9 else "titulo"
        if any(c["tipo"] == "texto" and c["rol"] == titular for c in lam["capas"]):
            return n, "portada"
    return None


def poner_estilo(pincel, doc, n, x):
    """«Ponerle un estilo» a una hecha a mano: la letra más grande es el titular,
    la que le sigue el apoyo, y la foto más grande, la foto. Lo demás (el QR, el
    logo…) se queda como añadido. -> el documento con ese estilo, en su tamaño."""
    doc = C.limpiar_doc(copy.deepcopy(doc))
    doc["laminas"] = doc["laminas"][:1]
    lam = doc["laminas"][0]
    textos = sorted((c for c in lam["capas"] if c["tipo"] == "texto" and not c["oculto"] and re.search(r"\w", c["txt"])),
                    key=lambda c: -c["tam"])
    fotos = sorted((c for c in lam["capas"] if c["tipo"] == "imagen" and c["src"] and not C.es_qr(c) and not c["oculto"]),
                   key=lambda c: -c["w"] * c["h"])
    if not textos:
        raise ErrorGraficas("esta gráfica no tiene ningún texto: ponle un titular y repite")
    campos = {"titulo": textos[0]["txt"]}
    marca = next((c for c in textos[1:] if " ".join(c["txt"].split()).lower() == x["marca"].lower()), None)
    apoyo = next((c for c in textos[1:] if c is not marca and len(c["txt"]) > 14), None)
    if apoyo:
        campos["apoyo"] = apoyo["txt"]
    usados = [c for c in (textos[0], marca, apoyo) if c is not None] + fotos[:1]
    base = C.limpiar_doc({"version": C.VERSION, "formato": doc["formato"], "nombre": doc["nombre"], "colores": doc["colores"],
                          "fuente_titulos": doc["fuente_titulos"], "fuente_texto": doc["fuente_texto"], "laminas": [{"capas": []}]})
    t = K.textos_de_portada(n, campos, (), x["marca"])
    t["cta"] = ""
    nuevo = C.montar(pincel, n, doc["formato"], base, t, x["kit"], x["logo"], x["oscuro"], 0, _limpio=1.0)
    nuevo["laminas"][0].update(tipo="portada", familia=n)
    if fotos:
        import graficas_crear as CREAR                      # noqa: PLC0415
        CREAR._poner_foto(nuevo, fotos[0]["src"], x["kit"], [], x["imagen_de"])
        for c in nuevo["laminas"][0]["capas"]:
            if c["tipo"] == "imagen" and c.get("src") == fotos[0]["src"]:
                c["encuadre"] = dict(fotos[0]["encuadre"])
    # lo que no era ni titular, ni apoyo, ni la foto, ni el fondo, sigue como añadido
    resto = [c for c in lam["capas"] if not any(c is u for u in usados) and not _a_sangre(c) and c["tipo"] != "forma"]
    for c in resto:
        c["rol"] = "qr" if C.es_qr(c) else ("" if c["rol"] in _ROLES_ESTILO else c["rol"])
    nuevo["laminas"][0]["capas"] += resto
    if lam.get("alt"):
        nuevo["laminas"][0]["alt"] = lam["alt"]
    K._ids_unicos(nuevo, 0)
    return C.limpiar_doc(nuevo)


def _montar(pincel, doc, i, n, tipo, x, avisos, limpio):
    """Vuelve a montar la lámina con su estilo. Lo que no tenía texto (o quitó)
    sigue sin él: sin esto volvían los textos de muestra."""
    vacios = None
    if tipo != "portada":
        hay = {c["rol"] for c in doc["laminas"][i]["capas"] if c["tipo"] == "texto" and c["txt"].strip()}
        vacios = {rol: "" for rol in K.MUESTRA.get(tipo, {}) if rol not in hay}
    lam = doc["laminas"][i]
    logos = x["logo"], x["oscuro"]
    if tipo == "portada" and not any(logos) and any(c["tipo"] == "logo" and c["rol"] == "logo" and not c["oculto"] for c in lam["capas"]):
        vacios = {"marca": x["marca"]}                      # se borró el logo del proyecto: el nombre, en su sitio
    if (any(c["tipo"] == "texto" and c["rol"] == "marca" for c in lam["capas"])
            and not any(c["tipo"] == "logo" and c["rol"] == "logo" for c in lam["capas"])):
        logos = None, None                                  # lleva la marca escrita (se hizo sin logo): su versión, igual
    return K.montar_lamina(pincel, doc, i, n, tipo, x["kit"], *logos, vacios, x["marca"], avisos,
                           x["imagen_de"], _limpio=limpio, mismo_estilo=True)


def montar_igual(pincel, antes, doc, i, x, avisos):
    """La lámina `i` con otros textos (una plantilla del proyecto): si va con su
    estilo, se vuelve a montar en su tamaño para que quepan, con los retoques que
    tenía; si algo se movió a mano, o no tiene estilo, se queda en su sitio.
    `antes`: el documento tal como era, con los textos de entonces."""
    como = _estilo_de(antes, i)
    if como is None:
        return doc
    fresca = _montar(pincel, copy.deepcopy(antes), i, *como, x, [], None)["laminas"][i]["capas"]
    suyas = antes["laminas"][i]["capas"]
    de_estilo = [c for c in suyas if c["rol"] in _ROLES_ESTILO]
    if _movida(de_estilo, fresca):
        return doc
    lam = doc["laminas"][i]
    primero = next((k for k, c in enumerate(suyas) if _es_texto_de_estilo(c)), len(suyas))
    detras = [c for k, c in enumerate(lam["capas"]) if c["rol"] not in _ROLES_ESTILO and k < primero]
    encima = [c for k, c in enumerate(lam["capas"]) if c["rol"] not in _ROLES_ESTILO and k >= primero]
    lam["capas"] = [c for c in lam["capas"] if c["rol"] in _ROLES_ESTILO]
    doc = _montar(pincel, doc, i, *como, x, avisos, 1.0)
    lam = doc["laminas"][i]
    lam["capas"] = _pasar_retoques(de_estilo, fresca, lam["capas"])
    n = next((k for k, c in enumerate(lam["capas"]) if c["tipo"] == "texto"), len(lam["capas"]))
    lam["capas"] = lam["capas"][:n] + detras + lam["capas"][n:] + encima
    K._ids_unicos(doc, i)
    return C.limpiar_doc(doc)


def _quitar_de_la_portada(lam, d, unica):
    """Los textos que en este diseño no van: el botón en portadas y miniatura, y
    el «Desliza» donde no se desliza. -> las capas quitadas, para dejarlas ocultas."""
    fuera = set()
    if d in SOLO_PORTADA:
        fuera |= {"cta", "usuario"}
    if d == "red_miniatura":
        fuera |= {"apoyo", "tipo", "i1", "i2", "i3"}
    quitadas = [c for c in lam["capas"] if c["tipo"] == "texto" and (
        c["rol"] in fuera or ((unica or d == "h916") and c["rol"] == "cta" and "desliza" in c["txt"].lower()))]
    ids = {c["id"] for c in quitadas}
    lam["capas"] = [c for c in lam["capas"] if c["id"] not in ids]
    return [dict(c, oculto=True) for c in quitadas]


def adaptar_doc(pincel, original, d, x, colocacion=False, estilo=None):
    """`_adaptar_doc`; en la miniatura, con el titular más grande que no pise nada."""
    if d != "red_miniatura":
        return _adaptar_doc(pincel, original, d, x, colocacion, estilo, 1.0)
    mejor = None
    for crece in CRECE_MINIATURA:
        r = _adaptar_doc(pincel, original, d, x, colocacion, estilo, crece)
        if mejor is None or len(r["avisos"]) < len(mejor["avisos"]):
            mejor = r
        if not r["avisos"] or r["a_mano"] or r["movida"] and colocacion:
            break
    return mejor


def _adaptar_doc(pincel, original, d, x, colocacion, estilo, limpio):
    """El documento `original` para el diseño `d`. -> {doc, avisos, movida, a_mano}.
    No guarda nada. `x`: {kit, logo, oscuro, marca, imagen_de}."""
    if d not in G.DISENOS_RED:
        raise ErrorGraficas("ese diseño no está en la lista")
    b = G.formato(d)
    doc = C.limpiar_doc(copy.deepcopy(original))
    doc["origen"] = {"plantilla": doc["origen"].get("plantilla"), "sello": "", "guardado": "", "nacida": False}
    avisos, movida, a_mano = [], False, False
    if d in SOLO_PORTADA:
        doc["laminas"] = doc["laminas"][:1]
        doc["laminas"][0]["capas"] = [c for c in doc["laminas"][0]["capas"] if c["rol"] not in K.ROLES_EN_TODAS]
    if type(estilo) is int and estilo in K.FAMILIAS and _estilo_de(doc, 0) is None:
        doc = poner_estilo(pincel, doc, estilo, x)
    else:
        estilo = None
    a = G.formato(doc["formato"])
    _avisos, ya = revisar(pincel, doc, x)
    propio = C.limpiar_doc(copy.deepcopy(doc))              # la original, en su tamaño, para comparar
    doc["formato"] = d
    unica = len(doc["laminas"]) == 1
    for i in range(len(doc["laminas"])):
        lam = doc["laminas"][i]
        como = _estilo_de(doc, i)
        if como is None:
            quitadas = _quitar_de_la_portada(lam, d, unica) if i == 0 else []
            lado, _alto = en_bloque(lam, a, b)
            lam["capas"] += quitadas
            a_mano = True
            if lado < 0.62 and b["W"] > b["H"]:
                avisos.append("Esta gráfica no tiene estilo: se ha movido entera y parte de la imagen queda vacía. Puedes ponerle un estilo.")
            continue
        n, tipo = como
        fresca = _montar(pincel, copy.deepcopy(propio), i, n, tipo, x, [], None)["laminas"][i]["capas"]
        suyas = propio["laminas"][i]["capas"]
        de_estilo = [c for c in suyas if c["rol"] in _ROLES_ESTILO]
        se_movio = _movida(de_estilo, fresca)
        movida = movida or se_movio
        if colocacion and se_movio:
            quitadas = _quitar_de_la_portada(lam, d, unica) if i == 0 else []
            en_bloque(lam, a, b)
            lam["capas"] += quitadas
            continue
        primero = next((k for k, c in enumerate(suyas) if _es_texto_de_estilo(c)), len(suyas))
        anadidos = [(c, k < primero) for k, c in enumerate(suyas) if c["rol"] not in _ROLES_ESTILO]
        lam["capas"] = [c for c in lam["capas"] if c["rol"] in _ROLES_ESTILO]
        quitadas = _quitar_de_la_portada(lam, d, unica) if tipo == "portada" else []
        doc = _montar(pincel, doc, i, n, tipo, x, avisos, limpio)
        lam = doc["laminas"][i]
        ocultas = {c["rol"] for c in quitadas}
        lam["capas"] = _pasar_retoques(de_estilo, fresca, lam["capas"])
        lam["capas"] = [c for c in lam["capas"] if not (c["tipo"] == "texto" and c["rol"] in ocultas)]
        for c in lam["capas"]:
            if tipo == "portada" and _es_texto_de_estilo(c):
                c["txt"] = re.sub(r"^\s*·\s*", "", c["txt"])        # el «·» de un lugar que no se puso
        doc = C.limpiar_doc(doc)
        _encoger(pincel, doc, i, x)
        _apartar(pincel, doc, i, b, x)
        _recolocar_anadidos(pincel, doc, i, anadidos, a, b, x, avisos)
        doc["laminas"][i]["capas"] += quitadas
        if len(doc["laminas"][i]["capas"]) > C.MAX_CAPAS:
            raise ErrorGraficas(f"con este tamaño serían más de {C.MAX_CAPAS} capas en una imagen: quita alguna")
        K._ids_unicos(doc, i)
    doc["nombre"] = f"{(original.get('nombre') or 'Gráfica')[:55]} · {NOMBRE_DISENO[d]}"
    doc = C.limpiar_doc(doc)
    if estilo:
        quedan = {_junto(c["txt"]) for c in doc["laminas"][0]["capas"] if c["tipo"] == "texto" and not c["oculto"]}
        for c in original["laminas"][0]["capas"]:
            if c["tipo"] == "texto" and not c["oculto"] and re.search(r"\w", c["txt"]) and _junto(c["txt"]) not in quedan:
                avisos.append(f"Con este estilo no sale «{_corto(c['txt'])}».")
    # un titular largo se come la foto de algunos estilos: que no salga una rendija sin decirlo
    # (una rendija es muy alargada: el retrato redondo de la Testimonio es pequeño, pero se ve bien)
    f = G.formato(d)

    def rendija(c):
        ancho, alto = c["w"] * f["W"], c["h"] * f["H"]
        return min(c["w"], c["h"]) < 8 and max(ancho, alto) > 5 * min(ancho, alto)
    if any(c["tipo"] == "imagen" and c["rol"] == "foto" and not c["oculto"] and rendija(c) for lam in doc["laminas"] for c in lam["capas"]):
        avisos.append("La foto casi no se ve: el texto ocupa su sitio. Acórtalo en esta versión.")
    mas, _ya = revisar(pincel, doc, x, ya)
    return {"doc": doc, "avisos": avisos + mas, "movida": movida, "a_mano": a_mano, "estilo": estilo}


# ====================================================================== guardar

def _ruta_redes(raiz, cid, pieza_id):
    return os.path.join(G._carpeta_pieza(raiz, cid, pieza_id), "redes.json")


def leer_redes(raiz, cid, pieza_id):
    """{sitios, versiones: {diseño: id}, de_siempre} de una original, o None. Solo lee."""
    try:
        crudo = G._leer_json(_ruta_redes(raiz, cid, pieza_id))
    except Exception:                                       # noqa: BLE001
        return None
    if not isinstance(crudo, dict):
        return None
    versiones = crudo.get("versiones") if isinstance(crudo.get("versiones"), dict) else {}
    marca = crudo.get("de_siempre") if isinstance(crudo.get("de_siempre"), dict) else {}
    return {"sitios": [s["id"] for s in SITIOS if s["id"] in (crudo.get("sitios") or [])],
            "versiones": {d: v for d, v in versiones.items() if d in G.DISENOS_RED and G._RE_PIEZA.match(str(v))},
            "de_siempre": {"sello": str(marca.get("sello") or ""), "huella": str(marca.get("huella") or ""),
                           "logo": marca.get("logo") is not False}}


def _escribir_redes(raiz, cid, pieza_id, cambio):
    """Cambia `redes.json` con el cerrojo de la original. -> lo guardado, o None
    si la original ya no está (nunca se crea su carpeta otra vez)."""
    with G.cerrojo_pieza(cid, pieza_id):
        if not G._ficha(raiz, cid, pieza_id):
            return None
        datos = leer_redes(raiz, cid, pieza_id) or {"sitios": [], "versiones": {}, "de_siempre": {}}
        cambio(datos)
        G._escribir_json(_ruta_redes(raiz, cid, pieza_id), datos)
        return datos


def _con_kit(huella, con):
    """La huella de la original con lo que usa del Kit (`G.huella_kit`): cambiar un
    color o el logo del Kit también la cambia; la versión se compara sin Kit."""
    import hashlib                                          # noqa: PLC0415
    return hashlib.sha256(f"{huella}|{con}".encode()).hexdigest()[:32]


def _a_la_vista(hoy, kit, logos):
    """Lo que tiene delante quien mira las versiones: la original de hoy y el Kit
    entero (una versión puede llevar un logo que la original no lleva)."""
    return _con_kit(hoy, G.huella_kit(kit, None, logos))


def _ahora(raiz, cid, pieza_id, ficha, de_siempre=None):
    """La huella de hoy de una pieza (sin Kit), sin escribir. La trae la ficha
    pequeña; si falta (guardada antes de esta rama), se cuenta de `capas.json`;
    y si nunca ha estado en capas, vale la que se apuntó al adaptarla."""
    meta = G.capas_que_valen(raiz, cid, pieza_id, ficha)
    if meta is None:
        if de_siempre and de_siempre.get("sello") and de_siempre["sello"] == ficha.get("sello"):
            return de_siempre["huella"]
        return "sello:" + str(ficha.get("sello") or "")
    if meta.get("ahora"):
        return meta["ahora"]
    try:
        return C.huella_doc(C.limpiar_doc(G._leer_json(C._rutas(raiz, cid, pieza_id)["json"])))
    except Exception:                                       # noqa: BLE001
        return "ilegible"


def _version_de(piezas, pieza_id, redes):
    """{diseño: pieza} de las versiones de una original que siguen estando. Vale lo
    que dice la propia versión (`red.de`); `redes.json` desempata si hay dos."""
    salida = {}
    for p in piezas:
        red = p.get("red")
        if red and red.get("de") == pieza_id:
            d = red["diseno"]
            if d not in salida or (redes or {}).get("versiones", {}).get(d) == p["id"]:
                salida[d] = p
    return salida


AL_DIA, REVISA, CAMBIO, RETOCADA = "al_dia", "revisala", "cambio", "retocada"


def _kit_antiguo(raiz, cid, v, red, kit, logos):
    """-> (lo que esta versión usa hoy del Kit, si se pintó con otro). Puede llevar
    un logo que su original no lleva: hay que mirarla a ella."""
    con, antigua = _lo_del_kit(raiz, cid, v, {"de_siempre": {}}, kit, logos)
    return con, antigua and red.get("con_visto") != con


def _resumen_version(raiz, cid, v, huella_original, kit, logos):
    red = v["red"]
    retocada = _ahora(raiz, cid, v["id"], v) != red["huella"]
    _con, antigua = _kit_antiguo(raiz, cid, v, red, kit, logos)
    if antigua or red["huella_original"] != huella_original:
        estado = CAMBIO
    elif retocada:
        estado = RETOCADA
    else:
        estado = REVISA if red["avisos"] else AL_DIA
    # una retocada ya no se mide con los avisos de cuando se hizo: con los de su último guardado
    avisos = [] if retocada else red["avisos"]
    if retocada:
        avisos = [a for a in v.get("avisos") or [] if "tapa la red" in a]
    return {"id": v["id"], "diseno": red["diseno"], "nombre": NOMBRE_DISENO[red["diseno"]], "medida": v.get("medida") or "",
            "sello": v.get("sello") or "", "laminas": v.get("laminas") or 1, "estado": estado, "retocada": retocada,
            "avisos": avisos, "movida": red["movida"], "colocacion": red["colocacion"], "a_mano": red["a_mano"],
            "estilo": red["estilo"], "aceptado": bool(red.get("aceptado")), "kit_antiguo": antigua}


def agrupar(raiz, cid, piezas, logos=(None, None)):
    """La lista de piezas con sus redes: cada original gana `redes` ({sitios,
    versiones, sin_usar}); una versión cuya original ya no está sale suelta.
    `logos`: el del proyecto y el de fondo oscuro. Solo lee, y solo mira de más
    en las que se adaptaron."""
    ids = {p["id"] for p in piezas}
    for p in piezas:
        red = C.limpiar_red(p.get("red")) if p.get("red") else None
        p.pop("red", None)
        if red and red["de"] in ids and red["de"] != p["id"]:
            p["red"] = red
    kit = None
    for p in piezas:
        if p.get("red"):
            continue
        redes = leer_redes(raiz, cid, p["id"]) if os.path.isfile(_ruta_redes(raiz, cid, p["id"])) else None
        suyas = _version_de(piezas, p["id"], redes)
        if redes is None and not suyas:
            continue
        kit = kit if kit is not None else G.leer_kit(raiz, cid)
        redes = redes or {"sitios": [], "versiones": {}, "de_siempre": {}}
        p["redes"] = _resumen(raiz, cid, p, redes, suyas, kit, logos)
    return piezas


def _lo_del_kit(raiz, cid, p, redes, kit, logos):
    """-> (lo que esta pieza usa hoy del Kit, si su PNG se pintó con otro Kit)."""
    fuente, lleva, con = p, G.pone_logo(p), p.get("con")
    suyos = logos if lleva else ()
    if p.get("en_capas"):
        meta = G.capas_que_valen(raiz, cid, p["id"]) or {}
        lleva, con = meta.get("logo"), meta.get("con")
        if lleva is None or not p.get("nacida_en_capas"):
            try:
                fuente = C.limpiar_doc(G._leer_json(C._rutas(raiz, cid, p["id"])["json"]))
                lleva = C.lleva_logo(fuente)
            except Exception:                               # noqa: BLE001
                lleva = True
    elif redes["de_siempre"].get("sello") == p.get("sello"):
        lleva = redes["de_siempre"]["logo"]
    hoy = G.huella_kit(kit, fuente, logos if lleva else ())
    if con:
        return hoy, con != (hoy if p.get("en_capas") else G.huella_kit(kit, fuente, suyos))
    # pintada antes de que se apuntara: vale la fecha del Kit y la del logo
    try:
        pintada = time.mktime(time.strptime(str(p.get("cambiada")), "%Y-%m-%dT%H:%M:%S")) + 1
    except ValueError:
        return hoy, False
    ficheros = [G._ruta_kit(raiz, cid)] + ([r for r in logos if r] if lleva else [])
    return hoy, any(os.path.isfile(f) and os.path.getmtime(f) > pintada for f in ficheros)


def _resumen(raiz, cid, p, redes, suyas, kit, logos):
    con, antigua = _lo_del_kit(raiz, cid, p, redes, kit, logos)
    hoy = _con_kit(_ahora(raiz, cid, p["id"], p, redes["de_siempre"]), con)
    usados = {POR_SITIO[s]["diseno"] for s in redes["sitios"]}
    propio = p.get("formato") if p.get("formato") in G.DISENOS_RED else ""
    if p.get("en_capas") and not p.get("nacida_en_capas"):
        try:
            propio = G._leer_json(C._rutas(raiz, cid, p["id"])["json"]).get("formato") or propio
        except Exception:                                   # noqa: BLE001
            pass
    # si la original ha pasado al tamaño de una versión, esa versión ya no hace
    # falta, pero sigue ahí con sus retoques: va a «Sin usar», no desaparece
    versiones = [dict(_resumen_version(raiz, cid, v, hoy, kit, logos), igual_que_original=d == propio) for d, v in suyas.items()]
    versiones.sort(key=lambda v: G.DISENOS_RED.index(v["diseno"]))
    en_uso = lambda v: v["diseno"] in usados and not v["igual_que_original"]   # noqa: E731
    return {"sitios": redes["sitios"], "diseno_original": propio, "huella": _a_la_vista(hoy, kit, logos),
            # su PNG es de antes de cambiar el Kit: en el ZIP saldría distinto de sus versiones
            "original_antigua": antigua and propio in usados,
            "versiones": [v for v in versiones if en_uso(v)],
            "sin_usar": [v for v in versiones if not en_uso(v)],
            "faltan": sorted(usados - {propio} - set(suyas))}


def estado_de(raiz, cid, pieza_id, logos=(None, None)):
    """Las redes de una gráfica (o de la original, si es una versión). Solo lee."""
    piezas = agrupar(raiz, cid, G.listar_piezas(raiz, cid), logos)
    p = next((q for q in piezas if q["id"] == pieza_id), None)
    if p is None:
        raise G.ErrorNoEsta("esa pieza no está")
    if p.get("red"):
        p = next(q for q in piezas if q["id"] == p["red"]["de"])
    vacio = {"sitios": [], "huella": "", "versiones": [], "sin_usar": [], "faltan": [], "original_antigua": False,
             "diseno_original": _formato_de(raiz, cid, p)}
    return {"id": p["id"], "nombre": p.get("nombre") or "", "sello": p.get("sello") or "",
            "cambiada": p.get("cambiada") or "", "laminas": p.get("laminas") or 1,
            "medida": p.get("medida") or "", "redes": p.get("redes") or vacio}


def _formato_de(raiz, cid, p):
    if p.get("en_capas") and not p.get("nacida_en_capas"):
        try:
            return G._leer_json(C._rutas(raiz, cid, p["id"])["json"]).get("formato") or p.get("formato")
        except Exception:                                   # noqa: BLE001
            pass
    return p.get("formato")


class Cancelado(Exception):
    """«Cancelar» en la barra: lo hecho se queda."""


class _RecienTocada(Exception):
    """La versión se retocó (en otra pestaña) mientras se ponía al día: no se pisa."""


def _original(raiz, cid, pieza_id, x):
    """-> (doc de la original, huella sin Kit, ficha). La que nunca estuvo en
    capas se convierte en memoria: su pieza no se toca."""
    ficha, doc = C.leer(raiz, cid, pieza_id)
    if doc is None:
        doc = G._con_turno(lambda p: C.convertir(p, ficha, x["kit"], x["logo"], x["oscuro"]))
        return doc, C.huella_doc(doc), ficha
    return doc, C.huella_doc(doc), None


def adaptar(raiz, cid, pieza_id, sitios, x, avisar=None, sigue=None, rehacer=(), opciones=None,
            vistos=None, original=False):
    """Hace (o pone al día) las versiones de una gráfica para `sitios`.

    `rehacer`: diseños que se vuelven a hacer aunque estén retocados o al día.
    `vistos`: {diseño: sello} de las de `rehacer`, tal como las veía quien lo
    pide: si ya es otro, esa no se toca. `original`: si se pintó con otro Kit, se
    vuelve a pintar (el diseño no cambia).
    `opciones`: {diseño: {colocacion, estilo}}. `sigue()`: False para cancelar.
    `avisar(hechos, total, nombre)`. Una versión que falla, o que se borra o se
    retoca mientras tanto, no para a las demás; solo para si falta la original.
    -> {hechas, saltadas, tocadas: [nombre], fallos: [{diseno, nombre, error}]}"""
    avisar, sigue, opciones, vistos = avisar or (lambda *_: None), sigue or (lambda: True), opciones or {}, vistos or {}
    sitios = [s["id"] for s in SITIOS if s["id"] in set(sitios or [])]
    if not sitios:
        raise ErrorGraficas("marca al menos una red")
    logos = (x["logo"], x["oscuro"])
    estado = estado_de(raiz, cid, pieza_id, logos)
    if estado["id"] != pieza_id:
        raise ErrorGraficas("esta ya es la versión de una red: adapta su original")
    hechas, fallos, tocadas = [], [], []
    if original and estado["redes"]["original_antigua"]:
        avisar(0, 1, "tu original")
        try:
            _repintar(raiz, cid, pieza_id, x)
        except C.ErrorConflicto:
            tocadas.append("tu original")
        except G.ErrorNoEsta:
            raise
        except Exception as fallo:                          # noqa: BLE001
            fallos.append(_fallo("", "tu original", fallo))
        if not sigue():
            raise Cancelado
    doc, sin_kit, de_siempre = _original(raiz, cid, pieza_id, x)
    # la de siempre sin logo que poner: si algún día lo hay, su plantilla lo pondrá
    lleva = C.lleva_logo(doc) or (de_siempre is not None and not any(logos) and G.pone_logo(de_siempre))
    huella = _con_kit(sin_kit, G.huella_kit(x["kit"], doc, logos if lleva else ()))

    def apuntar(datos):
        datos["sitios"] = sitios
        if de_siempre is not None:
            datos["de_siempre"] = {"sello": de_siempre["sello"], "huella": sin_kit, "logo": lleva}
    if _escribir_redes(raiz, cid, pieza_id, apuntar) is None:
        raise G.ErrorNoEsta("esa pieza no está")
    ya = {v["diseno"]: v for v in estado["redes"]["versiones"] + estado["redes"]["sin_usar"]}
    pendientes, saltadas = [], []
    for d in dict.fromkeys(POR_SITIO[s]["diseno"] for s in sitios):
        if d == doc["formato"]:
            continue
        v = ya.get(d)
        if v and d not in rehacer:
            # con otra huella (o el Kit de hoy) ya no está al día; la retocada no se pisa sola
            fresca = G.leer_pieza(raiz, cid, v["id"]) if G._ficha(raiz, cid, v["id"]) else None
            red = C._red_guardada(raiz, cid, v["id"]) if fresca else None
            if red and (v["retocada"] or (red["huella_original"] == huella and not v["kit_antiguo"])):
                saltadas.append(d)
                continue
        pendientes.append(d)
    for n, d in enumerate(pendientes):
        if not sigue():
            raise Cancelado
        avisar(n, len(pendientes), NOMBRE_DISENO[d])
        try:
            if d in rehacer and d in vistos and ya.get(d) and ya[d]["sello"] != vistos[d]:
                raise _RecienTocada
            _hacer_version(raiz, cid, pieza_id, d, doc, huella, ya.get(d), x, opciones.get(d) or {}, sigue, d in rehacer)
            hechas.append(d)
        except Cancelado:
            raise
        except _RecienTocada:
            saltadas.append(d)
            tocadas.append(NOMBRE_DISENO[d])
        except Exception as fallo:                          # noqa: BLE001
            if not G._ficha(raiz, cid, pieza_id):
                raise G.ErrorNoEsta("la gráfica original se ha borrado: no se han hecho más versiones") from fallo
            if isinstance(fallo, G.ErrorNoEsta):
                saltadas.append(d)                          # se borró esa versión mientras se rehacía
                continue
            fallos.append(_fallo(d, NOMBRE_DISENO[d], fallo))
    avisar(len(pendientes), len(pendientes), "")
    return {"hechas": hechas, "saltadas": saltadas, "tocadas": tocadas, "fallos": fallos}


def _fallo(d, nombre, fallo):
    return {"diseno": d, "nombre": nombre, "error": str(fallo) if isinstance(fallo, ErrorGraficas)
            else "ha fallado al pintarla; vuelve a intentarlo"}


def _repintar(raiz, cid, pieza_id, x):
    """Vuelve a guardar la original tal cual, para que su PNG lleve el Kit de hoy."""
    ficha, doc = C.leer(raiz, cid, pieza_id)
    if doc is not None:
        doc["origen"].pop("envio", None)
        C.guardar(raiz, cid, doc, pieza_id, x["logo"], x["oscuro"])
        return

    def la_misma(hoy):
        if hoy.get("sello") != ficha["sello"] or G.capas_que_valen(raiz, cid, pieza_id, hoy):
            raise C.ErrorConflicto("esta gráfica se acaba de guardar en otra ventana")
    nueva = G.guardar_pieza(raiz, cid, ficha, pieza_id, x["logo"], x["oscuro"], mirar=la_misma)

    def mismo_diseno(datos):
        # estrena sello, pero es la misma: sus versiones no se quedan viejas por esto
        if datos["de_siempre"].get("sello") == ficha["sello"]:
            datos["de_siempre"]["sello"] = nueva["sello"]
    _escribir_redes(raiz, cid, pieza_id, mismo_diseno)


def componer(pincel, raiz, cid, original, d, x, opciones=None, antes=None):
    """La versión `d` de una original, sin guardar -> (lo de `adaptar_doc`,
    colocación). Manda lo elegido ahora; si no, la versión retocada que guardó su
    plantilla del proyecto; y si no, lo que ya tenía esa versión (`antes`)."""
    import graficas_mis_plantillas as MIAS                  # noqa: PLC0415
    opciones = opciones or {}
    lista = MIAS.version_de_plantilla(raiz, cid, original, d) or {}
    if lista.get("doc") and "colocacion" not in opciones and "estilo" not in opciones:
        lista["doc"]["nombre"] = f"{(original.get('nombre') or 'Gráfica')[:55]} · {NOMBRE_DISENO[d]}"
        return {"doc": lista["doc"], "avisos": revisar(pincel, lista["doc"], x)[0], "movida": lista["movida"],
                "a_mano": lista["a_mano"], "estilo": lista["estilo"]}, lista["colocacion"]
    colocacion = bool(opciones.get("colocacion", (antes or lista).get("colocacion")))
    estilo = opciones.get("estilo", (antes or lista).get("estilo"))
    return adaptar_doc(pincel, original, d, x, colocacion, estilo), colocacion


def _hacer_version(raiz, cid, pieza_id, d, original, huella, vieja, x, opciones, sigue, forzada=False):
    """Hace una versión y la guarda. El sello se lee ANTES de componer: si alguien
    la guarda mientras tanto, el guardado choca y no se pisa. `forzada`: se pidió
    rehacerla aunque esté retocada, pero solo tal como estaba al pedirlo."""
    vid = vieja["id"] if vieja and G._ficha(raiz, cid, vieja["id"]) else None
    antes, sello, guardado = None, "", ""
    if vid:
        ficha, hay = C.leer(raiz, cid, vid)
        antes = C._red_guardada(raiz, cid, vid)
        sello, guardado = ficha["sello"], (hay or {"origen": {}})["origen"].get("guardado") or ""
        if sello != vieja["sello"] if forzada else (hay and antes and C.huella_doc(hay) != antes["huella"]):
            raise _RecienTocada
    r, colocacion = G._con_turno(lambda p: componer(p, raiz, cid, original, d, x, opciones, antes))
    if not r["movida"]:
        colocacion = False                                  # la original ya no tiene textos movidos
    doc = r["doc"]
    red = {"de": pieza_id, "diseno": d, "huella_original": huella, "huella": C.huella_doc(doc), "colocacion": colocacion,
           "movida": r["movida"], "a_mano": r["a_mano"], "estilo": r["estilo"], "avisos": r["avisos"]}
    if vid:
        doc["origen"].update(sello=sello, guardado=guardado)
    if not sigue():
        raise Cancelado
    try:
        hecha = C.guardar(raiz, cid, doc, vid, x["logo"], x["oscuro"], None, red=C.limpiar_red(red),
                          sigue=lambda: bool(G._ficha(raiz, cid, pieza_id)))
    except C.ErrorConflicto as fallo:
        raise _RecienTocada from fallo
    if _escribir_redes(raiz, cid, pieza_id, lambda datos: datos["versiones"].update({d: hecha["id"]})) is None:
        # se borró la original mientras tanto: no se deja una versión huérfana
        G.borrar_pieza(raiz, cid, hecha["id"])
        raise G.ErrorNoEsta("la gráfica original se ha borrado: no se han hecho más versiones")
    return hecha["id"]


def aceptar(raiz, cid, version_id, x, huella=""):
    """«Mantener la mía» (retocada) y «Está bien así» (con avisos): el aviso se va
    hasta el próximo cambio de la original. No toca el dibujo. `huella`: la de la
    original que tenía delante quien lo pulsa; si ya es otra, no se acepta a ciegas."""
    red = C._red_guardada(raiz, cid, version_id)
    if not red:
        raise G.ErrorNoEsta("esa versión no está")
    redes = leer_redes(raiz, cid, red["de"]) or {"de_siempre": {}}
    piezas = {p["id"]: p for p in G.listar_piezas(raiz, cid)}
    p = piezas.get(red["de"])
    if p is None:
        raise G.ErrorNoEsta("su gráfica original ya no está")
    con, _antigua = _lo_del_kit(raiz, cid, p, redes, x["kit"], (x["logo"], x["oscuro"]))
    hoy = _con_kit(_ahora(raiz, cid, p["id"], p, redes["de_siempre"]), con)
    v = next((q for q in piezas.values() if q["id"] == version_id), None)
    if v is None:
        raise G.ErrorNoEsta("esa versión no está")
    logos = (x["logo"], x["oscuro"])
    suyo, antigua = _kit_antiguo(raiz, cid, v, red, x["kit"], logos)
    if _ahora(raiz, cid, version_id, v) != red["huella"]:
        if huella != _a_la_vista(hoy, x["kit"], logos):
            raise C.ErrorConflicto("la original ha vuelto a cambiar: mírala antes de decidir")
        C.cambiar_red(raiz, cid, version_id, lambda r: dict(r, huella_original=hoy, con_visto=suyo, avisos=[]))
    else:
        if antigua or red["huella_original"] != hoy:
            raise C.ErrorConflicto("la original ha cambiado: actualiza esta versión")
        C.cambiar_red(raiz, cid, version_id, lambda r: dict(r, avisos=[], aceptado=True))
    return estado_de(raiz, cid, red["de"], (x["logo"], x["oscuro"]))


def borrar(raiz, cid, pieza_id, versiones="soltar"):
    """Borra una pieza. Si es una original, sus versiones se sueltan (por
    defecto) o se borran con ella; si es una versión, su original la olvida."""
    if versiones not in ("soltar", "borrar"):
        raise ErrorGraficas("¿las versiones se sueltan o se borran?")
    piezas = G.listar_piezas(raiz, cid)
    red = C._red_guardada(raiz, cid, pieza_id)
    suyas = [p["id"] for p in piezas if isinstance(p.get("red"), dict) and p["red"].get("de") == pieza_id]
    llamada = next((p.get("nombre") for p in piezas if p["id"] == pieza_id), "") or "Gráfica"

    def con_su_nombre(actual):
        # se quedan sueltas: con el nombre que tenía hoy su original (si no se les puso otro a mano)
        fin = next((f" · {n}" for n in NOMBRE_DISENO.values() if actual.endswith(f" · {n}")), "")
        return f"{llamada[:55]}{fin}" if fin else actual
    G.borrar_pieza(raiz, cid, pieza_id)
    for vid in suyas:
        try:
            if versiones == "borrar":
                G.borrar_pieza(raiz, cid, vid)
            else:
                C.cambiar_red(raiz, cid, vid, lambda _r: None, con_su_nombre)
        except ErrorGraficas:
            continue                                        # ya no estaba
    if red:
        madre = next((p for p in piezas if p["id"] == red["de"]), None)
        # si la original ya tiene ese tamaño, sus sitios los cubre ella: no se quitan
        la_cubre = madre is not None and _formato_de(raiz, cid, madre) == red["diseno"]

        def olvidar(datos):
            datos["versiones"] = {d: v for d, v in datos["versiones"].items() if v != pieza_id}
            datos["sitios"] = [s for s in datos["sitios"] if la_cubre or POR_SITIO[s]["diseno"] != red["diseno"]]
        if leer_redes(raiz, cid, red["de"]) is not None:
            _escribir_redes(raiz, cid, red["de"], olvidar)
    return {"ok": True, "versiones": len(suyas)}


# ====================================================================== el ZIP

def zip_redes(raiz, cid, pieza_id):
    """-> (ruta de un ZIP temporal, nombre): una carpeta por red, todo en JPG, con
    los textos alternativos y un LEEME. Se arma con lo ya guardado, de fichero en
    fichero (no cabe todo en memoria con 11 carruseles)."""
    import tempfile                                         # noqa: PLC0415
    import zipfile                                          # noqa: PLC0415
    estado = estado_de(raiz, cid, pieza_id)
    redes = estado["redes"]
    if not redes["sitios"]:
        raise ErrorGraficas("esta gráfica todavía no se ha adaptado a ninguna red")
    por_diseno = {v["diseno"]: v["id"] for v in redes["versiones"]}
    por_diseno[redes["diseno_original"]] = estado["id"]
    faltan = [d for d in redes["faltan"]]
    if faltan:
        raise ErrorGraficas(f"falta hacer {', '.join(NOMBRE_DISENO[d] for d in faltan)}: pulsa «Adaptar a las redes»")
    base = C._nombre_fichero(estado["nombre"])
    temporal = tempfile.NamedTemporaryFile(prefix="redes_", suffix=".zip", delete=False)
    alts, leeme = [], [estado["nombre"], "", "Dónde va cada carpeta:", ""]
    try:
        with temporal, zipfile.ZipFile(temporal, "w", zipfile.ZIP_STORED) as z:
            for d in dict.fromkeys(POR_SITIO[s]["diseno"] for s in redes["sitios"]):
                datos = C.laminas_de_pieza(raiz, cid, por_diseno[d])
                sitios = [POR_SITIO[s] for s in redes["sitios"] if POR_SITIO[s]["diseno"] == d]
                laminas = datos["laminas"][:1] if d in SOLO_PORTADA else datos["laminas"]
                for s in sitios:
                    for n, lam in enumerate(laminas, 1):
                        z.writestr(f"{base}/{s['red']}/{s['carpeta']}/{base}-{n:02d}.jpg", lam["jpg"])
                    f = G.formato(d)
                    leeme.append(f"{s['red']}/{s['carpeta']}: {len(laminas)} {'imágenes' if len(laminas) > 1 else 'imagen'} de "
                                 f"{f['W']}×{f['H']}. {s['donde']}")
                    if s["tope"] and len(laminas) > s["tope"]:
                        leeme.append(f"   Ojo: aquí caben {s['tope']} imágenes y hay {len(laminas)}.")
                # una portada solo trae la primera imagen: valen los del diseño con más
                textos = datos["alts"] or _alts(raiz, cid, por_diseno[d])
                suyos = [f"Imagen {n}: {t}" for n, t in enumerate(textos[:len(laminas)], 1) if t]
                alts = suyos if len(suyos) > len(alts) else alts
            leeme += ["", "Los textos de «textos-alternativos.txt» son la descripción de cada imagen para personas ciegas:",
                      "pégalos en «Texto alternativo» al publicar.", ""]
            z.writestr(f"{base}/LEEME.txt", "\ufeff" + "\r\n".join(leeme))
            if alts:
                z.writestr(f"{base}/textos-alternativos.txt", "\ufeff" + "\r\n".join(alts) + "\r\n")
    except BaseException:
        os.unlink(temporal.name)
        raise
    return temporal.name, f"{base}-redes.zip"


def _alts(raiz, cid, pieza_id):
    """El texto alternativo de una pieza de una sola imagen (el escrito, o sus textos)."""
    try:
        doc = G._leer_json(C._rutas(raiz, cid, pieza_id)["json"])
        return [str(lam.get("alt") or "").strip() or C.alt_de_textos(doc, i) for i, lam in enumerate(doc["laminas"])]
    except Exception:                                       # noqa: BLE001
        try:
            t = G.leer_pieza(raiz, cid, pieza_id).get("textos") or {}
        except ErrorGraficas:
            return []
        return [". ".join(str(t[k]).rstrip(".") for k in ("titulo", "cita", "apoyo", "autor", "cta") if t.get(k))]

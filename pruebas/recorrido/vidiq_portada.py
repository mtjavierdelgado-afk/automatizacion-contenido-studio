"""Recorrido de la rama vidiq-portada (03-12-2026): «Puntuar la portada» en el
bloque de vidIQ del paso SEO. Solo sale con el vídeo ya en YouTube; pregunta
antes con lo que gasta (5 créditos), no cambia nada del vídeo y enseña la nota
con lo que funciona y lo que cambiar. Con ESTUDIO_SIMULAR: no se gasta nada."""
import os
import sys

from prueba_recorrido import Pagina, escenario, ok, _paso_ficha, _panel_casa  # noqa: F401

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "pasos"))
import publicar as P  # noqa: E402
import vidiq as V  # noqa: E402

CLAVE = "vq_recorrido_portada_123456"


@escenario
def vidiq_puntuar_portada(navegador, datos):
    pid = datos["video"]
    api = datos["api"]
    api.libre(pid)
    # lo que este escenario cambia se deja como estaba (la ficha con sus envíos
    # y lo de vidIQ): un escenario de después no debe heredar el vídeo en YouTube
    raiz = datos["proyectos"]
    ficha_original = P._leer_video(raiz, pid)
    api.put("/api/claves", {"vidiq": {"clave": CLAVE}})
    api.put(f"/api/publicar/videos/{pid}", {"redes": ["youtube"], "textos": {
        "youtube": {"titulo": "Cumple con consolas", "descripcion": "Un vídeo para puntuar su portada"}}})
    try:
        _r, ficha = api.get(f"/api/publicar/videos/{pid}")
        en_youtube = bool((ficha.get("seo") or {}).get("en_youtube"))
        if not en_youtube:
            # 1. sin estar en YouTube, no se ofrece (vidIQ pide el vídeo publicado)
            pg = Pagina(navegador, datos)
            pg.js(f"abrirPublicarVideo('{pid}');")
            _paso_ficha(pg, "seo")
            ok(pg.esperar(".vidiq-seo", segundos=15), "el bloque de vidIQ del paso SEO")
            pg.p.wait_for_timeout(800)
            ok(not pg.visible(".portada-vidiq"), "sin el vídeo en YouTube, no ofrece puntuar la portada")
            pg.sin_errores("vidIQ sin el vídeo en YouTube")
            pg.cerrar()
            r, _d = api.post(f"/api/vidiq/videos/{pid}/portada")
            ok(r.status_code == 409, f"y la ruta tampoco gasta nada: {r.status_code}")
            api.post(f"/api/publicar/videos/{pid}/a-mano",
                     {"red": "youtube", "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"})
            _r, ficha = api.get(f"/api/publicar/videos/{pid}")
        ok((ficha.get("seo") or {}).get("en_youtube"), "con el enlace de YouTube, la ficha lo sabe")
        textos_antes = ficha.get("textos")

        # 2. puntuar: pregunta con lo que gasta y enseña la nota
        pg = Pagina(navegador, datos)
        pg.js(f"abrirPublicarVideo('{pid}');")
        _paso_ficha(pg, "seo")
        boton = ".portada-vidiq button[data-accion=puntuar-portada-vidiq]"
        ok(pg.esperar(boton, "Puntuar la portada", 15), "con el vídeo en YouTube, «Puntuar la portada»")
        ok(pg.visible(".portada-vidiq .meta", "5 créditos"), "y dice lo que gasta antes de pulsar")
        pg.pulsar(boton)
        texto = _panel_casa(pg)
        ok("5 créditos" in texto and "No cambia nada" in texto, f"pregunta antes: {texto[:100]!r}")
        ok(pg.esperar(".portada-vidiq .pastilla", "nota", 20), "sale la nota de la portada")
        ok(pg.visible(".portada-vidiq", "Qué cambiar para que la pulsen más"), "con lo que cambiar")
        ok(pg.visible(".portada-vidiq", "Lo que ya funciona"), "y lo que ya funciona")
        ok(pg.visible(boton, "Volver a puntuar"), "el botón pasa a «Volver a puntuar»")
        _r, ficha = api.get(f"/api/publicar/videos/{pid}")
        ok(ficha.get("textos") == textos_antes, "puntuar la portada no cambia ningún texto")
        pg.p.locator(".portada-vidiq").first.scroll_into_view_if_needed()
        pg.captura("vidiq_portada", entera=False)
        pg.sin_errores("puntuar la portada con vidIQ")
        # volver a puntuar lo mismo: la pregunta dice que ya hay nota (cobra otra vez)
        pg.pulsar(boton)
        texto = _panel_casa(pg, aceptar=False)
        ok("Ya la puntuaste" in texto and "nota" in texto, f"volver a puntuar avisa de la nota que ya hay: {texto[:140]!r}")
        pg.cerrar()

        # salir de la ficha mientras puntúa y volver: se sigue preguntando, sin otro POST
        pg = Pagina(navegador, datos)
        posts = []
        pg.p.on("request", lambda r: posts.append(r.url) if r.method == "POST" and r.url.endswith("/portada") else None)
        pg.js(f"abrirPublicarVideo('{pid}');")
        _paso_ficha(pg, "seo")
        ok(pg.esperar(boton, "Volver a puntuar", 15), "vuelve a la ficha con su nota")
        pg.pulsar(boton)
        _panel_casa(pg)
        pg.pulsar("#barra-modulos .boton-modulo", "Inicio")
        pg.p.wait_for_timeout(300)
        pg.pulsar("#barra-modulos .boton-modulo", "Publicar")
        pg.js(f"abrirPublicarVideo('{pid}');")
        _paso_ficha(pg, "seo")
        # el simulado tarda 3 s (ESTUDIO_VIDIQ_SIMULADO_S): al volver sigue mirando
        ok(pg.esperar(boton, "vidIQ está mirando la portada", 4), "al volver, se ve que vidIQ sigue mirando")
        ok(pg.esperar(".portada-vidiq .pastilla", "nota", 20) and pg.esperar(boton, "Volver a puntuar", 10),
           "y sale la nota sola cuando acaba (la pantalla siguió preguntando)")
        ok(len(posts) == 1, f"y con un solo POST: salir y volver no vuelve a cobrar ({len(posts)})")
        # la pantalla limpia el título como el servidor, también con emojis
        for t in ["🎮 " * 40 + "fin de la fiesta", "  Hola\u200b  mundo\u2028x\x85y\x1cz\ufeff \u3000fin",
                  "Título\tcon\nsaltos   y espacios"]:
            en_pantalla = pg.p.evaluate("t => tituloYoutubeVidiq({textos: {youtube: {titulo: t}}})", t)
            ok(en_pantalla == V.limpiar_titulo(t),
               f"el título se compara igual en la pantalla y en el servidor: {en_pantalla[:30]!r}")
        pg.sin_errores("salir y volver mientras puntúa")
        pg.cerrar()

        # 3. si el título de YouTube cambia, avisa de que la nota es del de antes
        api.put(f"/api/publicar/videos/{pid}", {"textos": {"youtube": {"titulo": "Otro título para YouTube"}}})
        pg = Pagina(navegador, datos)
        pg.js(f"abrirPublicarVideo('{pid}');")
        _paso_ficha(pg, "seo")
        ok(pg.esperar(".portada-vidiq .caja-aviso", "Se puntuó con el título", 15),
           "con otro título, avisa de que la nota es del de antes")
        pg.sin_errores("el aviso de otro título")
        pg.cerrar()

        # 4. en el móvil, sin salirse
        pg = Pagina(navegador, datos, ancho=390, alto=844, nombre="portada vidIQ móvil")
        pg.js(f"abrirPublicarVideo('{pid}');")
        _paso_ficha(pg, "seo")
        ok(pg.esperar(".portada-vidiq .pastilla", "nota", 15), "la nota en el móvil")
        ancho = pg.p.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        ok(ancho <= 2, f"cabe en un móvil ({ancho}px)")
        pg.p.locator(".portada-vidiq").first.scroll_into_view_if_needed()
        pg.captura("vidiq_portada_movil", entera=False)
        pg.sin_errores("la portada de vidIQ en el móvil")
        pg.cerrar()
    finally:
        api.put("/api/claves", {"vidiq": {"clave": ""}})
        P._escribir(P._ruta_video(raiz, pid), ficha_original)
        try:
            os.remove(os.path.join(V.carpeta(raiz), "videos", f"{pid}.portada.json"))
        except OSError:
            pass
        _r, ficha = api.get(f"/api/publicar/videos/{pid}")
        ok(bool((ficha.get("seo") or {}).get("en_youtube")) == bool(P.video_de_youtube(ficha_original)),
           "y el vídeo queda como estaba")

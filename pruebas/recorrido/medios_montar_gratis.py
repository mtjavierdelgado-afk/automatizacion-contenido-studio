"""Montar es gratis con las imágenes que hay (pedido del dueño, 23-12-2026: «veo
ese mensaje y lo más seguro es que sí le daría para rehacer, y posiblemente con
eso esté empeorando o dañando cosas»). De verdad y de punta a punta, con los
motores simulados: se deja vieja una imagen y se monta sin redibujarla."""
import glob
import hashlib
import os

from prueba_recorrido import Pagina, escenario, ir_al_paso, ok, _montar_desde_video  # noqa: F401


def _huellas(datos, pid, api):
    """{plano: huella del PNG} de las imágenes de la versión activa."""
    _r, ficha = api.get(f"/api/proyectos/{pid}/pasos/assets")
    carpeta = os.path.join(datos["proyectos"], pid, "pasos", "assets",
                           f"v{ficha.get('version') or ficha.get('activa')}", "escenas")
    salida = {}
    for ruta in glob.glob(os.path.join(carpeta, "*.png")):
        with open(ruta, "rb") as fh:
            salida[os.path.basename(ruta)[:-4]] = hashlib.sha1(fh.read()).hexdigest()
    return salida


def _plan(api, pid, sin_dibujar=True):
    _r, plan = api.get(f"/api/proyectos/{pid}/generar?tanda=render" + ("&sin_dibujar=1" if sin_dibujar else ""))
    return plan


def _versiones(api, pid, paso):
    _r, d = api.get(f"/api/proyectos/{pid}/pasos/{paso}/versiones")
    return len(d.get("versiones") or [])


@escenario
def montar_es_gratis_con_lo_que_hay(navegador, datos):
    """Una imagen vieja no se redibuja al montar; su aviso dice por qué, y
    «Darla por buena» lo cierra sin pagar y sin volver a montar."""
    api, pid = datos["api"], datos["video"]
    api.libre(pid)
    pg = Pagina(navegador, datos, nombre="montar gratis")
    _r, ficha = api.get(f"/api/proyectos/{pid}/pasos/assets")
    de_antes = dict((ficha.get("params") or {}).get("unidades") or {})
    try:
        pg.js(f"await abrirVideoLight('{pid}');")
        ok(_montar_desde_video(pg), "se parte de un vídeo montado al día")
        api.libre(pid)
        viejas0 = {x["id"] for x in ((_plan(api, pid)["coste"].get("viejas") or {}).get("planos") or [])}
        huellas = _huellas(datos, pid, api)
        plano = next(s for s in sorted(huellas) if s not in viejas0)
        # cambia algo de ese plano después de dibujarlo, sin tocar su frase
        suya = dict(de_antes.get(f"escena:{plano}") or {}, direccion="otra descripción, con la luz de la tarde")
        api.put(f"/api/proyectos/{pid}/pasos/assets/params",
                {"params": {"unidades": dict(de_antes, **{f"escena:{plano}": suya})}})
        normal = _plan(api, pid, sin_dibujar=False)["coste"]
        plan = _plan(api, pid)["coste"]
        ok(normal["imagenes_por_generar"] >= 1, f"la tanda de siempre la redibujaría ({normal['imagenes_por_generar']})")
        ok(plan["imagenes_por_generar"] == 0 and plan["usd_por_generar"] == 0,
           f"montar con lo que hay no paga nada ({plan['imagenes_por_generar']})")
        ok(plano in [x["id"] for x in plan["viejas"]["planos"]], f"y dice cuál es vieja ({plan['viejas']})")

        pg.js(f"await abrirVideoLight('{pid}');")
        ir_al_paso(pg, "Vídeo")
        ok(pg.esperar(".imagenes-viejas", "No tienes que hacer nada", 15), "el aviso dice que no hace falta hacer nada")
        ok(pg.visible(".imagenes-viejas", "lo que se oye es lo mismo"), "y por qué sale vieja")
        ok(pg.visible(".barra-accion button", "Montar el vídeo · gratis"), "y la barra ofrece montar gratis")
        pg.captura("montar_gratis_aviso", entera=False)
        dialogos, montajes = len(pg.dialogos), _versiones(api, pid, "render")
        ok(_montar_desde_video(pg), "monta")
        api.libre(pid)
        ok(len(pg.dialogos) == dialogos, "sin preguntar por ningún pago")
        ok(_versiones(api, pid, "render") == montajes + 1, "hay un montaje nuevo")
        ahora = _huellas(datos, pid, api)
        ok(ahora == huellas, "y ninguna imagen ha cambiado")
        ok(_plan(api, pid)["tareas"] == 0, "el vídeo queda al día")

        ok(pg.esperar(".imagenes-viejas button", "por buena", 15), "el aviso sigue, por si se quiere redibujar")
        # el vídeo ya lleva esas imágenes: ni «es de antes» ni un «Montar» apagado (C6M01, 23-12)
        ok(pg.esperar(".barra-accion button", "Enviar a Publicar", 15), "la barra da el vídeo por hecho, aunque haya viejas")
        ok(not pg.visible(".light-video", "es de ANTES de tus"), "y nadie dice que el vídeo es de antes")
        montajes = _versiones(api, pid, "render")
        pg.pulsar(".imagenes-viejas button", "por buena")
        pg.p.wait_for_timeout(2500)
        ok(not pg.visible(".imagenes-viejas"), "«por buena» cierra el aviso")
        ok(_plan(api, pid, sin_dibujar=False)["coste"]["imagenes_por_generar"] == 0,
           "y ninguna tanda la vuelve a ofrecer")
        ok(_plan(api, pid)["tareas"] == 0 and _versiones(api, pid, "render") == montajes,
           "sin dejar el vídeo por montar otra vez")
        ok(pg.visible(".barra-accion button", "Enviar a Publicar"), "la barra pasa a «Enviar a Publicar»")
        pg.sin_errores("montar es gratis con lo que hay")
    finally:
        api.put(f"/api/proyectos/{pid}/pasos/assets/params", {"params": {"unidades": de_antes}})
        api.post(f"/api/proyectos/{pid}/imagenes/dar-por-buenas", {})
        pg.cerrar()


@escenario
def con_una_vieja_se_dibuja_solo_la_que_falta(navegador, datos):
    """Una imagen vieja y otra que falta: se cobra y se dibuja la que falta, y
    la vieja no se cambia por otra sin decirlo (árbitro, 23-12-2026)."""
    api, pid = datos["api"], datos["video"]
    api.libre(pid)
    pg = Pagina(navegador, datos, nombre="falta una")
    _r, ficha = api.get(f"/api/proyectos/{pid}/pasos/assets")
    de_antes = dict((ficha.get("params") or {}).get("unidades") or {})
    try:
        pg.js(f"await abrirVideoLight('{pid}');")
        ok(_montar_desde_video(pg), "se parte de un vídeo montado al día")
        api.libre(pid)
        api.post(f"/api/proyectos/{pid}/imagenes/dar-por-buenas", {})
        huellas = _huellas(datos, pid, api)
        vieja, falta = [s for s in sorted(huellas)][:2]
        suya = dict(de_antes.get(f"escena:{vieja}") or {}, direccion="otra descripción, con la luz de la noche")
        api.put(f"/api/proyectos/{pid}/pasos/assets/params",
                {"params": {"unidades": dict(de_antes, **{f"escena:{vieja}": suya})}})
        for ruta in glob.glob(os.path.join(datos["proyectos"], pid, "pasos", "assets", "*", "escenas", f"{falta}.png")):
            os.remove(ruta)
        coste = _plan(api, pid)["coste"]
        ok((coste["faltan"], coste["imagenes_por_generar"], coste["viejas"]["imagenes"]) == (1, 1, 1),
           f"una falta y otra es vieja, por separado ({coste['faltan']}, {coste['viejas']['imagenes']})")
        # reabrirlo justo después de haber pedido su plan: se vuelve a pedir (23-12)
        pg.js(f"for (const t of ['render', 'video']) PLANES_LIGHT.ultima['{pid}:' + t] = Date.now() + 60000;")
        pg.js(f"await abrirVideoLight('{pid}');")
        ir_al_paso(pg, "Imágenes")
        ok(pg.esperar(".barra-accion button", "Dibujar la imagen que falta", 20), "Imágenes ofrece dibujar solo la que falta")
        ok(pg.visible(".imagenes-viejas", "se queda como está"), "y de la vieja dice que se queda como está")
        dialogos = len(pg.dialogos)
        pg.pulsar(".barra-accion button", "Dibujar la imagen que falta")
        pg.p.wait_for_timeout(2500)
        api.libre(pid)
        ahora = _huellas(datos, pid, api)
        ok(falta in ahora, "la que faltaba ya está")
        ok(ahora.get(vieja) == huellas[vieja], "y la vieja es la misma de antes")
        ok(len(pg.dialogos) == dialogos, "sin preguntar de más: el precio iba en el botón")
        ok([x["id"] for x in _plan(api, pid)["coste"]["viejas"]["planos"]] == [vieja], "y sigue en su aviso")
        # y si se decide redibujarla, se pregunta, y se hace esa y ninguna mas
        ok(pg.esperar(".imagenes-viejas button", "Redibujarla y montar", 15), "se puede redibujar, con su precio")
        dialogos = len(pg.dialogos)
        pg.pulsar(".imagenes-viejas button", "Redibujarla y montar")
        pg.p.wait_for_timeout(2500)
        api.libre(pid)
        ok(any("se cambia por otra" in str(d) for d in pg.dialogos[dialogos:]), f"antes pregunta ({pg.dialogos[dialogos:]})")
        luego = _huellas(datos, pid, api)
        ok([s for s in sorted(luego) if luego[s] != ahora.get(s)] == [vieja], "y cambia esa imagen y ninguna más")
        ok(not _plan(api, pid)["coste"]["viejas"]["imagenes"], "sin dejar ninguna vieja")
        pg.sin_errores("con una vieja se dibuja solo la que falta")
    finally:
        api.put(f"/api/proyectos/{pid}/pasos/assets/params", {"params": {"unidades": de_antes}})
        api.post(f"/api/proyectos/{pid}/imagenes/dar-por-buenas", {})
        pg.cerrar()

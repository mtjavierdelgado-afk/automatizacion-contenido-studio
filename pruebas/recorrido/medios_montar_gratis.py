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

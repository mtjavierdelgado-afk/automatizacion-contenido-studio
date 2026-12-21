"""Recorrido de la rama visual-anclado (02-12-2026): el campo «Entra con» del
guion visual. Se escribe una marca que no está en la voz (avisa), luego una que
sí (el aviso se va), se guarda y el servidor la tiene en su plano. No dibuja ni
paga nada; al final el vídeo vuelve a como estaba."""
import re

from prueba_recorrido import Pagina, escenario, ok  # noqa: F401


@escenario
def visual_anclado(navegador, datos):
    """Imágenes → guion visual → «Entra con» mal (aviso) → bien (sin aviso) →
    Guardar → el plano la lleva → se deja todo como estaba."""
    api = datos["api"]
    pid = datos["video"]
    pg = Pagina(navegador, datos, nombre="visual anclado")
    _r, antes = api.get(f"/api/proyectos/{pid}/guion_visual")
    modo_antes = (antes or {}).get("del_video") or None
    planos_antes = ((antes or {}).get("guion_visual") or {}).get("planos") or []
    aprobado_antes = bool(((antes or {}).get("guion_visual") or {}).get("aprobado"))
    try:
        pg.sin_trabajo(300)
        r, f = api.put(f"/api/proyectos/{pid}/guion_visual/modo", {"imagenes": "guion"})
        bloques = (f or {}).get("bloques") or []
        ok(getattr(r, "status_code", 0) == 200 and bloques, "(0) el vídeo dibuja lo que dice el guion")
        # dos planos en el primer bloque con voz suficiente: el segundo es el que se marca
        bloque = next((b for b in bloques if len(re.findall(r"\w+", b.get("texto") or "")) >= 8), bloques[0])
        palabras = (bloque.get("texto") or "").split()
        marca = " ".join(palabras[len(palabras) // 2:len(palabras) // 2 + 3])
        r, _f = api.put(f"/api/proyectos/{pid}/guion_visual", {"planos": [
            {"bloque": bloque["id"], "visual": "A wide view of the room"},
            {"bloque": bloque["id"], "visual": "A close-up of the detail the voice names"}]})
        ok(getattr(r, "status_code", 0) == 200, "(0) un guion visual de dos planos, guardado")
        pg.js(f"await abrirVideoLight('{pid}'); APP.light.video.vista = 'previa'; "
              "APP.light.video.gv = null; pintarLight();")
        ok(pg.esperar(".editor-gv", segundos=20), "(1) el paso Imágenes trae el guion visual")
        ok(pg.esperar(".plano-gv label", "Entra con (opcional)", 15), "(1) cada plano trae «Entra con (opcional)»")
        ok(pg.esperar(".plano-gv .meta", (bloque.get("texto") or "")[-25:].strip(), 10),
           "(1) y la voz de su bloque, entera (para copiar de ahí)")
        campo = pg.p.locator(".plano-gv").nth(1).locator("input[placeholder*='palabras de la voz']")
        campo.fill("cierra la aplicación ahora")
        ok(pg.esperar(".plano-gv .caja-aviso", "no está en la voz de este bloque", 10),
           "(2) unas palabras que no dice la voz se avisan al escribirlas")
        campo.scroll_into_view_if_needed()
        pg.captura("visual_anclado_aviso")
        campo.fill(marca)
        pg.p.wait_for_timeout(400)
        ok(not pg.visible(".plano-gv .caja-aviso", "no está en la voz de este bloque"),
           f"(3) unas que sí dice («{marca}») no se avisan")
        pg.pulsar(".editor-gv button", "Guardar")
        pg.p.wait_for_timeout(1500)
        _r, f = api.get(f"/api/proyectos/{pid}/guion_visual")
        guardados = ((f or {}).get("guion_visual") or {}).get("planos") or []
        ok(len(guardados) == 2 and guardados[1].get("entra_con") == marca and "entra_con" not in guardados[0],
           f"(4) guardado: el segundo plano entra con «{marca}» y el primero sin marca")
        ok(not (f or {}).get("entra_con_sin_casar"), "(4) y el servidor dice que casa con la voz")
        pg.captura("visual_anclado_guardado")
    finally:
        # primero se espera a que el vídeo no tenga nada en marcha (si no, 409)
        # y se vuelve al modo de antes: fuera del modo guion las marcas no mueven
        # ningún corte, así que devolver las líneas de antes no se para por las
        # imágenes insertadas que dejaron otros escenarios en este vídeo
        api.libre(pid)
        r1, _d = api.put(f"/api/proyectos/{pid}/guion_visual/modo", {"imagenes": modo_antes})
        api.libre(pid)
        r2, _d = api.put(f"/api/proyectos/{pid}/guion_visual",
                         {"planos": planos_antes} if planos_antes else {"planos": []})
        if aprobado_antes and planos_antes:
            api.post(f"/api/proyectos/{pid}/guion_visual/aprobar", {"aprobado": True})
        codigos = (getattr(r1, "status_code", 0), getattr(r2, "status_code", 0))
        ok(codigos == (200, 200), f"(5) y el vídeo vuelve a como estaba {codigos} "
                                 f"{'' if codigos == (200, 200) else (_d or {}).get('detail') or _d}")
        pg.sin_errores("visual anclado")
        pg.cerrar()

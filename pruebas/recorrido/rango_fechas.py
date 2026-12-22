"""Recorrido de la rama rango-fechas (22-12-2026): en Publicar → Resultados se
pueden elegir dos fechas («Fechas») además de 7/30/90 días."""
from prueba_recorrido import Pagina, escenario, ok  # noqa: F401


@escenario
def publicar_resultados_por_fechas(navegador, datos):
    """«Fechas» abre dos calendarios; «Ver» pide los resultados de ese periodo y
    el periodo sale en la pantalla; «30 días» vuelve a lo de siempre."""
    api = datos["api"]
    _r, r = api.get("/api/publicar/resultados?desde=2026-12-01&hasta=2026-12-15")
    ok((r.get("rango") or {}).get("desde") == "2026-12-01", f"la API devuelve el periodo pedido ({r.get('rango')})")
    _r, r = api.get("/api/publicar/palabras-y-ganchos?desde=2026-12-01&hasta=2026-12-15")
    ok(_r.status_code == 200 and r.get("dias") == 15 and (r.get("rango") or {}).get("hasta") == "2026-12-15",
       f"palabras y ganchos dicen su periodo y sus días de verdad ({r.get('dias')}, {r.get('rango')})")
    _r, r = api.get("/api/publicar/resultados?desde=2026-13-01")
    ok(_r.status_code == 400, f"una fecha mal escrita se rechaza ({_r.status_code})")

    pg = Pagina(navegador, datos, nombre="rango fechas")
    try:
        pg.js("PUB.seccion = 'resultados'; PUB.rangoResultados = null; irAModulo('publicar');")
        ok(pg.esperar(".mandos-resultados", segundos=10), "Resultados con sus mandos")
        ok(not pg.p.locator(".fecha-resultados").count(), "al abrir, sin calendarios (30 días como siempre)")
        pg.p.locator(".mandos-resultados button", has_text="Fechas").first.click()
        ok(pg.esperar(".fecha-resultados", segundos=5), "«Fechas» enseña los dos calendarios")
        cajas = pg.p.locator(".fecha-resultados")
        ok(cajas.count() == 2, "desde y hasta")
        cajas.nth(0).fill("2026-12-01")
        cajas.nth(1).fill("2026-12-15")
        pg.p.locator(".fechas-resultados button", has_text="Ver").first.click()
        pg.p.wait_for_timeout(2500)
        ok(pg.p.evaluate("() => PUB.rangoResultados && PUB.rangoResultados.desde") == "2026-12-01",
           "«Ver» guarda el periodo elegido en la página")
        ok(pg.esperar(".resultados-publicar", segundos=10), "y los resultados se vuelven a pintar")
        ok(pg.p.locator(".fecha-resultados").nth(0).input_value() == "2026-12-01",
           "el calendario sigue con la fecha elegida tras repintar")
        pg.captura("resultados_por_fechas")
        pg.p.locator(".mandos-resultados button", has_text="30").first.click()
        pg.p.wait_for_timeout(2000)
        ok(pg.p.evaluate("() => PUB.rangoResultados") is None, "«30 días» quita el periodo elegido")
        ok(not pg.p.locator(".fecha-resultados").count(), "y se cierran los calendarios")
    finally:
        pg.cerrar()

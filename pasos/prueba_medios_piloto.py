"""Rama medios-piloto (23-12-2026): los fallos medios y leves del piloto, del
gasto de Claude y de los textos. Sin red, sin CLI de verdad y sin gastar:

  1] el cupo de Claude: un «agotado» caduca, la clave de API no tiene cupo y sin
     saldo se dice; lo que cobra la clave cuenta en el vídeo y en su tope;
  2] el piloto: parar justo cuando arranca, el gasto que no se puede leer, el
     cupo a mitad, el permiso de «Seguir igualmente», lo programado no se quita;
  3] el automático: el aviso que no salió se reintenta y lo terminado a mano
     espera tu OK sin publicarse solo;
  4] parar la voz no es «se ha cortado Cartesia», y un vídeo que falla al nacer
     no se queda en Tus proyectos;
  5] los textos: rutas de menú que existen, «gratis» solo cuando lo es, tildes en
     los errores, el manual y lo que lee el asistente.

    python pasos/prueba_medios_piloto.py
"""
import ast
import datetime as dt
import glob
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import traceback

CARPETA = tempfile.mkdtemp(prefix="estudio_medios_piloto_")
for clave, nombre in (("ESTUDIO_SECRETOS", "secretos"), ("ESTUDIO_PRESETS", "presets.json"),
                      ("ESTUDIO_BANCO_PRESETS", "banco"), ("ESTUDIO_AJUSTES", "ajustes.json"),
                      ("ESTUDIO_PROYECTOS", "proyectos"), ("ESTUDIO_BANCO", "banco_imagenes"),
                      # la carpeta del CLI: nunca la de esta máquina
                      ("CLAUDE_CONFIG_DIR", "claude")):
    os.environ[clave] = os.path.join(CARPETA, nombre)
    if "." not in nombre:
        os.makedirs(os.environ[clave], exist_ok=True)
os.environ["ESTUDIO_SIMULAR"] = "1"

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "pasos"))

_cuenta, _fallos = [0], []


def ok(cond, texto):
    _cuenta[0] += 1
    print(f"  {'ok  ' if cond else 'FALLO'} {texto}")
    if not cond:
        _fallos.append(texto)


def igual(a, b, texto):
    ok(a == b, texto if a == b else f"{texto}\n        salió:    {a!r}\n        esperado: {b!r}")


class poner:
    """Cambia atributos mientras dura el `with` y los deja como estaban."""

    def __init__(self, *cambios):
        self.cambios = cambios

    def __enter__(self):
        self.viejos = [(o, n, getattr(o, n)) for o, n, _v in self.cambios]
        for o, n, v in self.cambios:
            setattr(o, n, v)

    def __exit__(self, *_e):
        for o, n, v in self.viejos:
            setattr(o, n, v)


class _Pet:
    headers = {}


def _clave_de_api(puesta):
    """El modo clave de API: `apiKeyHelper` en el settings.json del CLI."""
    ruta = os.path.join(os.environ["CLAUDE_CONFIG_DIR"], "settings.json")
    if puesta:
        with open(ruta, "w", encoding="utf-8") as fh:
            json.dump({"apiKeyHelper": "/no/se/lee/NUNCA-SE-ENSENA"}, fh)
    elif os.path.exists(ruta):
        os.remove(ruta)


def _servidor():
    import app as servidor                                        # noqa: PLC0415
    servidor.fijar_raiz_proyectos(os.environ["ESTUDIO_PROYECTOS"])
    return servidor


def _encolar(P, base, gid, **auto):
    datos = {"cid": "c1", "gid": gid, "estilo": "e1"}
    if auto:
        datos["auto"] = dict({"cid": "c1", "gid": gid, "indice": 0, "hueco": "2099-11-23T19:00",
                              "redes": ["tiktok"], "modo": 3, "paso": "preparando", "rev": 0,
                              "envios_antes": []}, **auto)
    return P.encolar(base, datos)


# ------------------------------------------------------------ 1] cupo y gasto
def _cupo(servidor, **ficha):
    cc = servidor.CONSUMO_CLAUDE
    cc._escribir_cupo({cc.clave_de(servidor._cuentas_para_medir()[0]): dict(
        {"cuenta": "principal", "ventanas": {}, "medido_en": 0}, **ficha)})


def prueba_a1_agotado_caduca():
    print("\n[1] A1: un cupo «agotado» no para el piloto para siempre")
    servidor = _servidor()
    ya = time.time()
    _clave_de_api(False)
    _cupo(servidor, estado="rejected", agotado_en=ya - 3600)
    ok("esperando cupo" in servidor._piloto_cupo_lleno(90), "agotado hace una hora: espera")
    _cupo(servidor, estado="rejected", agotado_en=ya - 6 * 3600)
    igual(servidor._piloto_cupo_lleno(90), "", "agotado hace 6 h sin más datos: ya no espera")
    _cupo(servidor, estado="rejected", agotado_en=ya - 7200, medido_en=ya - 7200,
          ventanas={"five_hour": {"uso": 1.0, "reinicia": ya - 60}})
    igual(servidor._piloto_cupo_lleno(90), "", "la ventana que se llenó ya se reinició: sigue")
    _cupo(servidor, estado="rejected", agotado_en=ya - 8 * 3600, medido_en=ya - 8 * 3600,
          ventanas={"seven_day": {"uso": 1.0, "reinicia": ya + 86400}})
    ok("esperando cupo" in servidor._piloto_cupo_lleno(90),
       "la semanal llena y sin reiniciar sigue parando, aunque pasen 5 h")
    cc = servidor.CONSUMO_CLAUDE
    cuenta = servidor._cuentas_para_medir()[0]
    _cupo(servidor, estado="allowed", medido_en=ya - 40 * 60)
    with poner((cc, "simulado", lambda: False)):
        cc._ULTIMA.clear()
        ok(not cc.toca_medir(cuenta), "sin llamadas a Claude no se mide solo (como siempre)")
        ok(cc.toca_medir(cuenta, esperando=True), "pero con el piloto esperando, cada media hora sí")
        _cupo(servidor, estado="allowed", medido_en=ya - 20 * 60)
        ok(not cc.toca_medir(cuenta, esperando=True), "y no más a menudo")


class _Proceso:
    def __init__(self, sobre):
        self.returncode, self.pid, self._sobre = 0, 999999, sobre

    def communicate(self, entrada=None, timeout=None):
        return json.dumps(self._sobre).encode("utf-8"), b""

    def poll(self):
        return 0

    def kill(self):
        pass


def _llamar(servidor, ctx, sobre, suelta=False):
    """Una llamada a Claude con un CLI de mentira, medida como en un paso (o
    suelta: el revisor y el piloto llaman desde fuera de un paso)."""
    CLI = servidor.CLI_CLAUDE
    with poner((subprocess, "Popen", lambda *a, **k: _Proceso(sobre))):
        if suelta:
            with servidor.COSTE.claude_de(ctx.proyecto, "assets"):
                return CLI.ejecutar("hola")
        with servidor.COSTE.contexto(ctx.proyecto, "guion"):
            return CLI.ejecutar("hola")


def prueba_a2_lo_que_se_paga_cuenta():
    print("\n[2] A2: con clave de API, lo que cobra Claude cuenta en el vídeo y en su tope")
    servidor = _servidor()
    from nucleo import Proyecto                                   # noqa: PLC0415
    base = os.environ["ESTUDIO_PROYECTOS"]
    sobre = {"result": "vale", "total_cost_usd": 0.42, "usage": {"input_tokens": 10, "output_tokens": 5}}
    _clave_de_api(False)
    ctx = servidor.contexto(Proyecto.crear(base, "con suscripcion").id)
    _llamar(servidor, ctx, sobre)
    igual(servidor._piloto_gastado(ctx), 0.0, "con suscripción no suma dólares (como siempre)")
    ok(servidor.medidor(ctx).total()["proveedores"]["claude_cli"].get("usd") is None,
       "y Claude sigue saliendo sin importe")
    _clave_de_api(True)
    ctx = servidor.contexto(Proyecto.crear(base, "con clave").id)
    _llamar(servidor, ctx, sobre)
    igual(round(servidor._piloto_gastado(ctx), 4), 0.42, "con clave de API, el tope ve lo que declaró el CLI")
    _llamar(servidor, ctx, sobre, suelta=True)
    igual(round(servidor._piloto_gastado(ctx), 4), 0.84, "también lo del revisor, una sola vez")
    _clave_de_api(False)


def prueba_f2_se_dice_que_cobra():
    print("\n[3] F2 y A7: el modo clave de API se sabe, se dice y no se enseña la clave")
    from fastapi.testclient import TestClient                     # noqa: PLC0415
    servidor = _servidor()
    web = TestClient(servidor.app)
    _clave_de_api(False)
    igual(web.get("/api/claude/consumo").json().get("por_uso"), False, "con suscripción: no cobra por uso")
    _clave_de_api(True)
    r = web.get("/api/claude/consumo")
    igual(r.json().get("por_uso"), True, "con apiKeyHelper: la pantalla se entera")
    ok("NUNCA-SE-ENSENA" not in r.text, "y no viaja nada de la clave")
    ya = time.time()
    _cupo(servidor, estado="allowed", medido_en=ya, ventanas={"five_hour": {"uso": 0.97, "reinicia": ya + 3600}})
    igual(servidor._piloto_cupo_lleno(90), "", "A7: el cupo de la suscripción no frena lo que va con clave")
    _cupo(servidor, estado="rejected", agotado_en=ya, sin_saldo=True)
    ok("sin saldo" in servidor._piloto_cupo_lleno(90), "A7: sin saldo sí para, y dice que es el saldo")
    CLI = servidor.CLI_CLAUDE
    try:
        with poner((subprocess, "Popen", lambda *a, **k: _Proceso(
                {"is_error": True, "result": "Credit balance is too low"}))):
            CLI.ejecutar("hola")
        ok(False, "sin saldo tenía que fallar")
    except CLI.LimiteAgotado as fallo:
        ok("sin saldo" in str(fallo) and fallo.sin_saldo, "«Credit balance is too low» se dice en español")
    _clave_de_api(False)
    js = _leer("web/app.js")
    ok("function claudeDePago(" in js and "Claude está cobrando por uso" in js, "la pantalla trae el aviso fijo")
    for trozo in ("gratis: lo hace Claude con tu membresía", "gratis: lo hace tu cuenta de Claude",
                  "Va con tu suscripción de Claude (no se paga aparte)", "nunca pago por uso"):
        lineas = [i for i, x in enumerate(js.split("\n")) if trozo in x]
        cerca = [" ".join(js.split("\n")[max(0, i - 1):i + 1]) for i in lineas]
        ok(lineas and all("segunClaude(" in x or "claudeDePago()" in x for x in cerca),
           f"«{trozo[:45]}…» solo se dice si es verdad")


# --------------------------------------------------------------- 2] el piloto
def prueba_a4_parar_justo_al_arrancar():
    print("\n[4] A4: parar un vídeo que acaba de arrancar lo para de verdad")
    servidor = _servidor()
    P, base = servidor.PILOTO, os.environ["ESTUDIO_PROYECTOS"]
    f = _encolar(P, base, "a4")
    leida = P.leer(base, f["id"])                       # la pantalla la vio en cola…
    P.arrancar(base, f["id"], mensaje="creando el vídeo")   # …y el vigía la arrancó
    with poner((servidor, "_piloto_ficha_o_404", lambda vid, pet: leida)):
        servidor.piloto_parar(f["id"], _Pet())
    v = P.leer(base, f["id"])
    igual((v["estado"], bool(v.get("cancelar"))), ("trabajando", True),
          "queda «parando…» con la marca que mira el hilo, no un «cancelado» que sigue pagando")
    g = _encolar(P, base, "a4b")
    servidor.piloto_parar(g["id"], _Pet())
    igual(P.leer(base, g["id"])["estado"], "cancelado", "y uno que sigue en cola se cancela como siempre")


def prueba_a6_sin_cifra_no_se_sigue():
    print("\n[5] A6: si no se puede leer lo gastado, el tope no lo da por cero")
    servidor = _servidor()

    def roto(_ctx):
        raise OSError("coste.jsonl no se puede leer")

    with poner((servidor, "medidor", roto)):
        try:
            servidor._piloto_gastado(None)
            ok(False, "tenía que pararse, y contó 0 $")
        except servidor._PilotoPara as parada:
            igual(parada.tipo, "tope", "se para como el tope, y lo dice")
        igual(servidor._piloto_portada_ia_cabe(None, {"portadas": "ambas"}, 5.0), False,
              "la portada con IA no se paga a ciegas")


def prueba_a10_a14_paradas_que_siguen_solas():
    print("\n[6] A10 y A14: sin cupo a mitad sigue solo, y no pierde el permiso que le diste")
    servidor = _servidor()
    from nucleo import Proyecto                                   # noqa: PLC0415
    P, base = servidor.PILOTO, os.environ["ESTUDIO_PROYECTOS"]
    ctx = servidor.contexto(Proyecto.crear(base, "sin cupo").id)
    CLI = servidor.CLI_CLAUDE

    def tanda(*_a, **_k):
        try:
            raise CLI.LimiteAgotado("se ha agotado el cupo")
        except CLI.LimiteAgotado as fallo:
            raise RuntimeError("el guion ha fallado") from fallo

    f = _encolar(P, base, "a10")
    P.cambiar(base, f["id"], estado="trabajando", pid=ctx.id, saltar="tope")
    lleno = {"si": True}
    with poner((servidor, "_piloto_tanda", tanda), (servidor, "_piloto_despertar", lambda: None),
               (servidor, "_piloto_cupo_lleno", lambda *a, **k: "lleno" if lleno["si"] else "")):
        servidor._piloto_cadena(lambda *a, **k: None, ctx, base, f["id"])
        v = P.leer(base, f["id"])
        igual((v["estado"], v.get("tipo_parada"), v.get("saltar")), ("parado", "cupo", "tope"),
              "se aparta por el cupo y conserva el «Seguir igualmente» que ya le habías dado")
        servidor._piloto_retomar_ocupados(P, base)
        igual(P.leer(base, f["id"])["estado"], "parado", "con el cupo todavía lleno no se retoma")
        lleno["si"] = False
        servidor._piloto_retomar_ocupados(P, base)
        v = P.leer(base, f["id"])
        igual((v["estado"], v.get("saltar")), ("en_cola", "tope"), "vuelve el cupo: sigue solo, con su permiso")
        servidor._PILOTO_CUPO[f["id"]] = servidor.PILOTO_CUPO_VECES + 1
        P.cambiar(base, f["id"], estado="parado", tipo_parada="cupo")
        servidor._piloto_retomar_ocupados(P, base)
        igual(P.leer(base, f["id"])["estado"], "parado", "y si se agota una y otra vez, lo miras tú")


def prueba_quitar_programado():
    print("\n[7] un vídeo ya programado no se puede quitar de la lista, y al parar se avisa del siguiente")
    servidor = _servidor()
    P, base = servidor.PILOTO, os.environ["ESTUDIO_PROYECTOS"]
    f = _encolar(P, base, "del", paso="programado")
    P.cambiar(base, f["id"], estado="listo")
    try:
        servidor.piloto_quitar(f["id"], _Pet())
        ok(False, "tenía que negarse: saldría igual en las redes")
    except servidor.ErrorApi as fallo:
        ok(fallo.codigo == 409 and "No publicar" in fallo.mensaje, "409, y dice que pulses «No publicar»")
    g = _encolar(P, base, "otro")
    servidor.piloto_quitar(g["id"], _Pet()) if P.cambiar(base, g["id"], estado="listo") else None
    ok(all(x["id"] != g["id"] for x in P.listar(base)), "uno normal se quita como siempre")
    h = _encolar(P, base, "par", paso="preparando")
    with poner((servidor.AUTO, "leer_ficha", lambda raiz, cid: {"activo": True})):
        igual(servidor._piloto_para_pantalla(P.leer(base, h["id"]))["auto"].get("empieza_otro"), True,
              "con el automático encendido, la pantalla sabe que empezará otro")
    ok("empieza_otro" in _leer("web/app.js"), "y lo dice al pulsar «Parar»")
    P.cambiar(base, h["id"], estado="cancelado")


# ----------------------------------------------------------- 3] el automático
def _con_auto(servidor, telegram, extra=()):
    return poner((servidor, "TELEGRAM", telegram), (servidor, "_auto_existe_video", lambda pid: True),
                 (servidor, "_auto_proyectos", lambda: {"c1": "Cliente uno"}),
                 (servidor, "_auto_ahora", lambda: dt.datetime(2099, 11, 23, 8, 0, tzinfo=dt.timezone(
                     dt.timedelta(hours=-5)))), *extra)


def _telegram(estado):
    class Telegram:
        ErrorTelegram = RuntimeError
        conectado = staticmethod(lambda: True)
        en_pausa = staticmethod(lambda: False)
        base_url = staticmethod(lambda: "https://studio.test")
        editar = staticmethod(lambda mensaje, texto: True)

        @staticmethod
        def enviar(texto, silencioso=False, respetar_pausa=True):
            if estado["caido"]:
                raise RuntimeError("no se pudo hablar con Telegram")
            estado["salieron"].append(texto)
            return "1"
    return Telegram


def prueba_a8_aviso_se_reintenta():
    print("\n[8] A8: con Telegram caído, el aviso sale después")
    servidor = _servidor()
    P, base = servidor.PILOTO, os.environ["ESTUDIO_PROYECTOS"]
    estado = {"caido": True, "salieron": []}
    f = _encolar(P, base, "a8", paso="espera_ok")
    P.cambiar(base, f["id"], estado="listo", pid="un_video")
    with _con_auto(servidor, _telegram(estado), ((servidor, "_auto_envios", lambda pid: []),)):
        servidor._auto_avisar(base, P.leer(base, f["id"]), "espera_ok", "Iría hoy.", clave="espera_ok")
        igual(estado["salieron"], [], "caído: no sale")
        estado["caido"] = False
        for _ in range(3):
            servidor._auto_seguir(base, P.leer(base, f["id"]), servidor._auto_ahora())
        igual(len([t for t in estado["salieron"] if "Iría hoy." in t]), 1, "vuelve Telegram: sale UNA vez")
    P.cambiar(base, f["id"], estado="cancelado")


def prueba_a9_terminado_a_mano():
    print("\n[9] A9: el que falló y terminaste a mano espera tu OK, y nunca se publica solo")
    servidor = _servidor()
    P, base = servidor.PILOTO, os.environ["ESTUDIO_PROYECTOS"]
    estado, enviados = {"caido": False, "salieron": []}, []
    envios = []
    f = _encolar(P, base, "a9", modo=3)
    P.cambiar(base, f["id"], estado="error", etapa="imagenes", pid="un_video", porque="falló un plano")
    al_dia = {"si": False}
    with _con_auto(servidor, _telegram(estado), (
            (servidor, "_auto_envios", lambda pid: envios), (servidor, "_piloto_render_al_dia", lambda pid: al_dia["si"]),
            (servidor._publicar(), "enviar", lambda *a, **k: enviados.append(a)))):
        servidor._auto_seguir(base, P.leer(base, f["id"]), servidor._auto_ahora())
        igual(P.leer(base, f["id"])["auto"]["paso"], "preparando", "sin montar todavía: sigue detenido")
        al_dia["si"] = True
        servidor._auto_seguir(base, P.leer(base, f["id"]), servidor._auto_ahora())
        v = P.leer(base, f["id"])
        igual((v["estado"], v["auto"]["paso"]), ("revisar", "espera_ok"), "montado a mano: espera tu OK")
        igual(enviados, [], "aunque sea nivel 3, no se publica solo")
        ok(any("a mano" in t for t in estado["salieron"]), "y avisa")
    P.cambiar(base, f["id"], estado="cancelado")


# --------------------------------------------------------- 4] voz y nacimiento
def prueba_a11_parar_la_voz():
    print("\n[10] A11: parar la voz no dice que Cartesia se cortó, ni la vuelve a pagar")
    import p4_voz as V                                            # noqa: PLC0415
    from nucleo.trabajos import Cancelado                         # noqa: PLC0415
    pagadas = []

    def cortada(*_a, **_k):
        raise V.TomaCortada("cortada", caracteres=10, secciones=1, audio_s=2.0,
                            palabras=3) from Cancelado("parado")

    def limpio(*_a, **_k):
        raise Cancelado("parado")

    cfg = dict(V.resolver_params({}), simular=False)
    for nombre, toma in (("con audio ya recibido", cortada), ("antes de recibir nada", limpio)):
        with poner((V, "_toma_por_contexto", toma), (V, "simulado", lambda: False),
                   (V, "agrupar_secciones", lambda b: [{"id": f"SB{i}", "bloques": [x["id"]]}
                                                       for i, x in enumerate(b, 1)]),
                   (V, "sintetizar_toma", lambda *a, **k: pagadas.append(1))):
            try:
                V.sintetizar_bloques([{"id": "B001", "texto": "Una frase cualquiera."},
                                      {"id": "B002", "texto": "Y otra detrás."}],
                                     os.path.join(CARPETA, "voz"), cfg)
                ok(False, f"{nombre}: tenía que pararse")
            except Cancelado:
                ok(True, f"{nombre}: es «cancelado», no un fallo de Cartesia")
            except Exception as fallo:                            # noqa: BLE001
                ok(False, f"{nombre}: salió {type(fallo).__name__}: {str(fallo)[:90]}")
    igual(pagadas, [], "y no se graba otra vez de una tirada")


def prueba_a12_nace_a_medias():
    print("\n[11] A12: si falla al nacer, no deja un vídeo vacío en Tus proyectos")
    servidor = _servidor()
    base = os.environ["ESTUDIO_PROYECTOS"]
    real = servidor.contexto

    def roto(pid, *a, **k):
        raise RuntimeError("no se ha podido abrir")

    class Presets:
        ErrorPreset = ValueError
        leer = staticmethod(lambda pid: {"id": pid, "tipo": "canal", "nombre": "Uno", "datos": {}})

    antes = set(os.listdir(base))
    with poner((servidor, "_presets", lambda: Presets), (servidor, "contexto", roto)):
        for _ in range(2):
            try:
                servidor.crear_video_light("uno", {"nombre": "Nace mal"})
                ok(False, "tenía que fallar")
            except Exception:                                     # noqa: BLE001
                pass
    igual(sorted(x for x in set(os.listdir(base)) - antes if not x.startswith("_")), [],
          "dos intentos fallidos: ninguna carpeta nueva")
    ok(servidor.contexto is real, "(y todo queda como estaba)")


# --------------------------------------------------------------- 5] los textos
def _leer(relativo):
    with open(os.path.join(RAIZ, relativo), encoding="utf-8") as fh:
        return fh.read()


def _codigo_py():
    for ruta in sorted(glob.glob(os.path.join(RAIZ, "pasos", "*.py"))) + [os.path.join(RAIZ, "app.py")]:
        if not os.path.basename(ruta).startswith("prueba"):
            with open(ruta, encoding="utf-8") as fh:
                yield os.path.relpath(ruta, RAIZ), ast.parse(fh.read())


def _textos_py():
    """Las cadenas de verdad, sin docstrings ni comentarios. Las f-strings, a trozos."""
    for nombre, arbol in _codigo_py():
        docs = {id(n.body[0].value) for n in ast.walk(arbol)
                if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                and n.body and isinstance(n.body[0], ast.Expr)}
        for n in ast.walk(arbol):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs:
                yield f"{nombre}:{n.lineno}", n.value


#: Sitios de la pantalla que ya no se llaman así. Si uno reaparece en un texto,
#: alguien está mandando a la persona a una pestaña que no existe.
RUTAS_VIEJAS = ("Cuentas y ajustes", "Configuración → Claves", "Configuración > Claves",
                "Configuración → Cuentas que te gustan", "Automatizar → Analizar una cuenta",
                "Automatizar → Piloto", "Lo fijo de este proyecto", "Lo fijo del proyecto",
                "Regenerar Vídeo", "«Su estilo» en el Encargo")


def prueba_f3_rutas_de_menu():
    print("\n[12] F3 y E13b: ningún texto manda a un sitio que ya no existe")
    malos = [f"{donde} «{r}»" for donde, s in _textos_py() for r in RUTAS_VIEJAS if r in s]
    for fichero in ("web/app.js", "web/aprobar.js", "web/index.html"):
        # sin comentarios: /* … */ y las líneas que empiezan por //
        limpio = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), _leer(fichero), flags=re.S)
        malos += [f"{fichero}:{i} «{r}»" for i, x in enumerate(limpio.split("\n"), 1)
                  if not x.strip().startswith("//") for r in RUTAS_VIEJAS if r in x]
    manual = _leer("docs/MANUAL.md").replace("(antes «Lo fijo de\neste proyecto»)", "")
    malos += [f"docs/MANUAL.md «{r}»" for r in RUTAS_VIEJAS if r in manual]
    igual(malos, [], "ni en los avisos, ni en las guías, ni en la pantalla, ni en el manual")
    import piloto_auto as A                                       # noqa: PLC0415
    for ficha in ({"estado": "parado", "tipo_parada": "tope"}, {"estado": "error"}, {"estado": "interrumpido"}):
        r = A.razones_durante(ficha)[0]["que_hacer"]
        ok("Automatizar → Parrilla" in r, f"A15: el aviso dice dónde está el botón ({r[:60]}…)")


#: Palabras que sin tilde no existen: si salen en un mensaje de error, falta la tilde
SIN_TILDE = re.compile(r"\b(todavia|aqui|ahi|asi|tambien|ningun|algun|segun|despues|pestana|pagina|numero|codigo|"
                       r"sesion|conexion|configuracion|imagenes|unico|unica|tamano|peticion|version|seccion|narracion|"
                       r"catalogo|vacio|vacia|credito|laminas|devolvio|llego|depuracion)\b")
#: Lo que se le devuelve a la IA o es interno: no lo lee una persona.
NO_SON_PARA_PERSONAS = ("respuesta", "JSON", "espacio_fijo", "'version'", "{pestana", "--")


def prueba_f12_tildes():
    print("\n[13] F12: los mensajes de error, con sus tildes")
    ficheros = {"app.py"} | {f"pasos/{x}.py" for x in (
        "p1_ingesta", "p2_brief", "p4_voz", "p6_assets", "claves", "login_cli", "clientes", "asistente",
        "cli_claude", "estilo", "tono", "sonido", "estructura_guion", "exportes", "moodboard", "presets_canal",
        "p8_render", "recetas", "revisar_campo")}
    malos = []
    for nombre, arbol in _codigo_py():
        if nombre.replace(os.sep, "/") not in ficheros:
            continue
        for n in ast.walk(arbol):
            if not (isinstance(n, ast.Raise) and isinstance(n.exc, ast.Call)):
                continue
            for a in n.exc.args:
                texto = " ".join(c.value for c in ast.walk(a) if isinstance(c, ast.Constant) and isinstance(c.value, str))
                limpio = re.sub(r"'[a-z_]+'|«[a-z_]+»|\{[^}]*\}", "", texto).replace(" id pestana", "")
                if " " in limpio.strip() and SIN_TILDE.search(limpio) and not any(
                        x in texto for x in NO_SON_PARA_PERSONAS):
                    malos.append(f"{nombre}:{n.lineno} {SIN_TILDE.search(limpio).group(0)} · {texto[:70]}")
    igual(malos, [], "ninguno se quedó sin tildes")


def prueba_f13_errores_legibles():
    print("\n[14] F13: un fallo inesperado se dice en español, con un código que el asistente conoce")
    from fastapi.testclient import TestClient                     # noqa: PLC0415
    servidor = _servidor()
    web = TestClient(servidor.app, raise_server_exceptions=False)
    r = web.put("/api/ajustes", json="esto no es un objeto")
    ok(r.status_code == 400 and "Input should be" not in r.json()["error"] and "petición" in r.json()["error"],
       f"un dato mal formado, en español ({r.json().get('error')})")

    def lanza(fallo):
        def _f(*_a, **_k):
            raise fallo
        return _f

    with poner((servidor, "_listar_proyectos", lanza(KeyError("x")))):
        r = web.get("/api/salud")
    marca = r.json().get("marca") or "?"
    ok(r.status_code == 500 and "KeyError" not in r.json()["error"] and marca in r.json()["error"],
       f"sin nombres internos y con su código ({r.json().get('error')})")
    ok(marca in servidor._foto_para_asistente(""), "y el asistente sabe a qué corresponde ese código")
    with poner((servidor, "_listar_proyectos", lanza(RuntimeError("falta la voz de este vídeo")))):
        r = web.get("/api/salud")
    ok("falta la voz de este vídeo" in r.json()["error"], "lo que el Studio ya explica en español no se tapa")


def prueba_documentos():
    print("\n[15] F4, F7, F10, F11, F14, F17 y F18: manual, asistente, guías y README")
    manual = _leer("docs/MANUAL.md")
    for que in ("## La cola del Studio", "seis pestañas", "**Ficha del negocio**", "«Entra con»", "**Sin personas**",
                "«Personas: no»", "«Estilo: <nombre>»", "otro idioma**", "**Cada escena con su voz:**",
                "clave de API de Claude", "**Revisor de imágenes**", "**Cómo se pronuncia**", "**Consumo de Claude**"):
        ok(que in manual, f"el manual explica {que.strip('#* ')}")
    import asistente                                              # noqa: PLC0415
    arranque = asistente.mensaje_de_arranque("FOTO", "hola", RAIZ)
    ok(len(arranque) < 150_000, f"el asistente ya no lee medio millón de letras por charla ({len(arranque)})")
    ok("DOCUMENTO docs/MANUAL.md" in arranque and "DOCUMENTO docs/RETOMAR.md" not in arranque,
       "parte del manual y no del histórico")
    ok("seis pasos" in asistente.sistema() and "\n" not in asistente.sistema(), "y habla de los seis pasos de la pantalla")
    import guias                                                  # noqa: PLC0415
    import presets_light                                          # noqa: PLC0415
    ok(f"de 1 a {presets_light.MAX_IMAGENES_ESTILO}" in guias.como_texto("estilo_grafico"),
       "F10: la guía dice el tope de imágenes de verdad")
    import claves                                                 # noqa: PLC0415
    ok("Analizar cuentas" in (claves._youtube_de_cuentas.__doc__ if hasattr(claves, "_youtube_de_cuentas")
                              else _leer("pasos/claves.py")), "F11: una sola clave de YouTube vale para los dos sitios")
    ok("desde la API" not in _leer("docs/novedades/2026-12-21-direccion-al-dia.md"),
       "F14: la novedad de «Sin personas» no se contradice")
    readme = _leer("README.md")
    ok("cinco paradas" not in readme and "147 endpoints" not in readme and "Veinticuatro" not in readme,
       "F17: el README sin números que caducan")
    ok(not os.path.exists(os.path.join(RAIZ, "_sin_rec.sh")), "F18: sin la copia recortada de pruebas.sh")


def main():
    print("MEDIOS Y LEVES DEL PILOTO, EL GASTO Y LOS TEXTOS (23-12-2026)")
    for prueba in (prueba_a1_agotado_caduca, prueba_a2_lo_que_se_paga_cuenta, prueba_f2_se_dice_que_cobra,
                   prueba_a4_parar_justo_al_arrancar, prueba_a6_sin_cifra_no_se_sigue,
                   prueba_a10_a14_paradas_que_siguen_solas, prueba_quitar_programado,
                   prueba_a8_aviso_se_reintenta, prueba_a9_terminado_a_mano, prueba_a11_parar_la_voz,
                   prueba_a12_nace_a_medias, prueba_f3_rutas_de_menu, prueba_f12_tildes,
                   prueba_f13_errores_legibles, prueba_documentos):
        try:
            prueba()
        except Exception:                                    # noqa: BLE001
            _fallos.append(f"{prueba.__name__} lanzó un error")
            print(traceback.format_exc())
        finally:
            _clave_de_api(False)
    print("\n" + "=" * 70)
    if _fallos:
        print(f"FALLAN {len(_fallos)} de {_cuenta[0]} comprobaciones:")
        for fallo in _fallos:
            print(f"  - {fallo.splitlines()[0]}")
        return 1
    print(f"MEDIOS PILOTO OK: {_cuenta[0]} comprobaciones pasan")
    return 0


if __name__ == "__main__":
    sys.exit(main())

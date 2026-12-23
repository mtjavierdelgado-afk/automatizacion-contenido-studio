"""Los PROYECTOS (clientes): carpetas que agrupan estilos, y con ellos sus videos.

    listar()                      -> {"clientes": [...], "estilos": {preset: cliente}}
    crear(nombre)                 -> ficha
    cambiar(cid, nombre=, oculto=, clave=)  -> ficha
    borrar(cid)                   -> los estilos que tenia quedan sin proyecto
    recuperar(cid)                -> un proyecto borrado vuelve, con lo suyo
    asignar(preset_id, cid|"")
    abrir(cid, clave)             -> bool

Para que
--------
Un mismo Estudio trabaja para varios clientes, y la galeria los mezclaba: los
estilos de uno y los videos de otro en la misma lista (10-10-2026). Un proyecto
agrupa ESTILOS; un video pertenece al proyecto de su estilo (lo dice su config,
`estilo_light`), asi que no hay que asignar cada video a mano ni dos sitios
que puedan contradecirse.

Ocultar y la clave
------------------
Un proyecto OCULTO no sale en la lista hasta que se pide «ver los ocultos». Uno
con CLAVE no enseña sus estilos ni sus videos hasta que se escribe: es
privacidad DE PANTALLA --que quien mira por encima del hombro, o quien comparte
el acceso, no vea lo de otro cliente--, no seguridad. La seguridad de verdad es
el acceso de delante (el login); quien entra en el servidor lee los ficheros.
Por eso la clave se guarda con sal y PBKDF2 y nunca se devuelve, pero no cifra
nada.

Vive en `<proyectos>/_sistema/clientes.json`: son datos, como las notas, y
`asvs actualizar` no los toca.

Borrar se puede deshacer (22-12-2026)
-------------------------------------
Los guiones de la Parrilla, la marca, las graficas y los ajustes de Publicar de
un proyecto se guardan por su id. Al borrar el proyecto seguian en el disco,
pero sin ninguna pantalla que llegara a ellos y sin aviso. Ahora la ficha se
APARTA en `borrados` (con lo que era suyo) y se devuelve desde la Papelera: al
volver el id, todo lo guardado con el vuelve a verse.
"""
import hashlib
import os
import re
import secrets
import threading
import time

try:
    from nucleo.proyecto import escribir_json, leer_json
except ImportError:                                     # corriendo desde pasos/
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from nucleo.proyecto import escribir_json, leer_json

MAX_NOMBRE = 80
MAX_CLIENTES = 200
_LOCK = threading.Lock()


class ErrorCliente(ValueError):
    """Lo pedido no se puede hacer, con el motivo en castellano."""


def ruta(raiz_proyectos):
    return os.path.join(raiz_proyectos, "_sistema", "clientes.json")


def _leer(raiz):
    datos = leer_json(ruta(raiz), {}) or {}
    clientes = [c for c in (datos.get("clientes") or [])
                if isinstance(c, dict) and c.get("id")]
    estilos = {str(k): str(v) for k, v in (datos.get("estilos") or {}).items()
               if isinstance(v, str)}
    # un VIDEO va al proyecto de su estilo; esto es solo para el que se ha
    # movido a mano a otro (el mismo estilo puede servir a dos clientes)
    videos = {str(k): str(v) for k, v in (datos.get("videos") or {}).items()
              if isinstance(v, str)}
    salida = {"clientes": clientes, "estilos": estilos, "videos": videos}
    # los apartados (ver «Borrar se puede deshacer»): la clave solo existe si hay
    borrados = [b for b in (datos.get("borrados") or [])
                if isinstance(b, dict) and isinstance(b.get("ficha"), dict)
                and b["ficha"].get("id")]
    if borrados:
        salida["borrados"] = borrados
    return salida


def _escribir(raiz, datos):
    os.makedirs(os.path.dirname(ruta(raiz)), exist_ok=True)
    escribir_json(ruta(raiz), datos)


def _huella(clave, sal):
    return hashlib.pbkdf2_hmac("sha256", str(clave).encode("utf-8"),
                               bytes.fromhex(sal), 120_000).hex()


def publica(ficha):
    """La ficha sin la clave: solo si la tiene."""
    return {"id": ficha["id"], "nombre": ficha.get("nombre") or ficha["id"],
            "oculto": bool(ficha.get("oculto")),
            "con_clave": bool(ficha.get("clave")),
            "logo": ficha.get("logo") or None,
            "creado": ficha.get("creado") or ""}


def listar(raiz):
    datos = _leer(raiz)
    ids = {c["id"] for c in datos["clientes"]}
    return {"clientes": [publica(c) for c in datos["clientes"]],
            # una asignacion a un proyecto borrado no cuenta
            "estilos": {k: v for k, v in datos["estilos"].items() if v in ids},
            "videos": {k: v for k, v in datos["videos"].items() if v in ids}}


def _nombre(nombre):
    limpio = " ".join(str(nombre or "").split())[:MAX_NOMBRE]
    if not limpio:
        raise ErrorCliente("el proyecto necesita un nombre")
    return limpio


def _ficha(datos, cid):
    for ficha in datos["clientes"]:
        if ficha["id"] == cid:
            return ficha
    raise ErrorCliente(f"no hay ningún proyecto «{cid}»")


def crear(raiz, nombre):
    with _LOCK:
        datos = _leer(raiz)
        if len(datos["clientes"]) >= MAX_CLIENTES:
            raise ErrorCliente(f"como mucho {MAX_CLIENTES} proyectos")
        nombre = _nombre(nombre)
        if any(c.get("nombre", "").lower() == nombre.lower() for c in datos["clientes"]):
            raise ErrorCliente(f"ya hay un proyecto que se llama «{nombre}»")
        base = re.sub(r"[^a-z0-9]+", "_", nombre.lower()).strip("_")[:24] or "proyecto"
        cid = f"cl_{base}_{secrets.token_hex(3)}"
        ficha = {"id": cid, "nombre": nombre, "oculto": False, "clave": "",
                 "creado": time.strftime("%Y-%m-%d %H:%M")}
        datos["clientes"].append(ficha)
        _escribir(raiz, datos)
        return publica(ficha)


def cambiar(raiz, cid, nombre=None, oculto=None, clave=None, logo=False):
    """`clave` "" la quita; None la deja como estaba. `logo`: un dict
    {fichero, posicion, tamano, opacidad} lo pone, None lo quita y False (el
    defecto) no lo toca. Es el logo que llevan de fabrica los videos NUEVOS de
    los estilos de este proyecto."""
    with _LOCK:
        datos = _leer(raiz)
        ficha = _ficha(datos, cid)
        if nombre is not None:
            nuevo = _nombre(nombre)
            if any(c["id"] != cid and c.get("nombre", "").lower() == nuevo.lower()
                   for c in datos["clientes"]):
                raise ErrorCliente(f"ya hay un proyecto que se llama «{nuevo}»")
            ficha["nombre"] = nuevo
        if oculto is not None:
            ficha["oculto"] = bool(oculto)
        if logo is None:
            ficha.pop("logo", None)
        elif isinstance(logo, dict) and logo.get("fichero"):
            ficha["logo"] = {k: logo[k] for k in ("fichero", "posicion", "tamano", "opacidad")
                             if k in logo}
        if clave is not None:
            clave = str(clave)
            if clave and len(clave) < 4:
                raise ErrorCliente("la clave necesita al menos 4 caracteres")
            if clave:
                sal = secrets.token_hex(16)
                ficha["clave"] = f"{sal}:{_huella(clave, sal)}"
            else:
                ficha["clave"] = ""
        _escribir(raiz, datos)
        return publica(ficha)


def borrar(raiz, cid):
    """El proyecto se va; sus estilos (y sus videos) se quedan, sin proyecto.

    Su ficha se aparta con lo que era suyo, para poder devolverlo entero."""
    with _LOCK:
        datos = _leer(raiz)
        ficha = _ficha(datos, cid)
        datos["clientes"] = [c for c in datos["clientes"] if c["id"] != cid]
        sueltos = [k for k, v in datos["estilos"].items() if v == cid]
        for preset in sueltos:
            datos["estilos"].pop(preset, None)
        videos = [k for k, v in datos["videos"].items() if v == cid]
        for video in videos:
            datos["videos"].pop(video, None)
        datos["borrados"] = [b for b in datos.get("borrados") or []
                             if b["ficha"]["id"] != cid]
        datos["borrados"].append({"ficha": ficha, "estilos": sueltos, "videos": videos,
                                  "borrado": time.strftime("%Y-%m-%d %H:%M")})
        _escribir(raiz, datos)
        return sueltos


def apuntar_en_borrado(raiz, cid, **datos_extra):
    """Apunta algo en un proyecto apartado (que se quito su ficha del negocio)."""
    with _LOCK:
        datos = _leer(raiz)
        for apartado in datos.get("borrados") or []:
            if apartado["ficha"]["id"] == cid:
                apartado.update(datos_extra)
                _escribir(raiz, datos)
                return


def apartados(raiz):
    """Los proyectos borrados, el ultimo primero. Sin la clave, como `publica`."""
    return [dict(publica(b["ficha"]), borrado=b.get("borrado") or "",
                 estilos=len(b.get("estilos") or []), videos=len(b.get("videos") or []))
            for b in reversed(_leer(raiz).get("borrados") or [])]


def recuperar(raiz, cid):
    """Un proyecto borrado vuelve a la lista. -> {"cliente", "estilos", "videos",
    "negocio"}

    Un estilo o un video que ya esta en OTRO proyecto se queda en ese: lo movio
    alguien despues de borrar. Si su nombre ya lo usa otro, vuelve con
    «(recuperado)»."""
    with _LOCK:
        datos = _leer(raiz)
        apartado = next((b for b in datos.get("borrados") or [] if b["ficha"]["id"] == cid), None)
        if apartado is None:
            raise ErrorCliente("ese proyecto ya no está en la papelera")
        if len(datos["clientes"]) >= MAX_CLIENTES:
            raise ErrorCliente(f"como mucho {MAX_CLIENTES} proyectos")
        ficha = apartado["ficha"]
        usados = {str(c.get("nombre") or "").lower() for c in datos["clientes"]}
        nombre, n = str(ficha.get("nombre") or ficha["id"]), 1
        base = nombre
        while nombre.lower() in usados:
            cola = " (recuperado)" if n == 1 else f" (recuperado {n})"
            nombre, n = base[:MAX_NOMBRE - len(cola)] + cola, n + 1
        ficha["nombre"] = nombre
        datos["clientes"].append(ficha)
        vivos = {c["id"] for c in datos["clientes"]}
        vuelven = {}
        for clave in ("estilos", "videos"):
            vuelven[clave] = [k for k in apartado.get(clave) or []
                              if datos[clave].get(k) not in vivos]
            datos[clave].update({k: cid for k in vuelven[clave]})
        datos["borrados"] = [b for b in datos["borrados"] if b is not apartado]
        if not datos["borrados"]:
            datos.pop("borrados")
        _escribir(raiz, datos)
        return {"cliente": publica(ficha), "estilos": vuelven["estilos"],
                "videos": vuelven["videos"], "negocio": bool(apartado.get("negocio"))}


def asignar(raiz, preset_id, cid):
    preset_id = str(preset_id or "").strip()
    if not preset_id:
        raise ErrorCliente("falta el estilo")
    with _LOCK:
        datos = _leer(raiz)
        if cid:
            _ficha(datos, cid)
            datos["estilos"][preset_id] = cid
        else:
            datos["estilos"].pop(preset_id, None)
        _escribir(raiz, datos)


def asignar_video(raiz, video_id, cid):
    """Mueve un video a un proyecto aunque su estilo sea de otro. "" lo devuelve
    al de su estilo."""
    video_id = str(video_id or "").strip()
    if not video_id:
        raise ErrorCliente("falta el vídeo")
    with _LOCK:
        datos = _leer(raiz)
        if cid:
            _ficha(datos, cid)
            datos["videos"][video_id] = cid
        else:
            datos["videos"].pop(video_id, None)
        _escribir(raiz, datos)


def cliente_de(raiz, estilo_id="", video_id="", datos=None):
    """El proyecto de un video (el suyo propio o el de su estilo) o de un estilo."""
    datos = datos or _leer(raiz)
    ids = {c["id"] for c in datos["clientes"]}
    cid = datos["videos"].get(str(video_id or "")) or datos["estilos"].get(str(estilo_id or ""))
    return cid if cid in ids else ""


# ---------------------------------------------------- la clave, en el servidor
#
# Abrir un proyecto con clave da un PASE (una firma del id con un secreto de la
# instalacion). La pantalla lo manda en cada peticion (`X-Estudio-Abiertos`) y
# las LISTAS de estilos y de videos esconden lo de un proyecto con clave a quien
# no lo trae. Sigue sin cifrar ficheros: quien entra en el servidor los lee.

def _secreto(raiz):
    fichero = os.path.join(raiz, "_sistema", "clientes.secreto")
    try:
        with open(fichero, "r", encoding="utf-8") as fh:
            valor = fh.read().strip()
        if valor:
            return valor
    except OSError:
        pass
    valor = secrets.token_hex(32)
    os.makedirs(os.path.dirname(fichero), exist_ok=True)
    with open(fichero, "w", encoding="utf-8") as fh:
        fh.write(valor)
    return valor


def pase(raiz, cid):
    import hmac                                             # noqa: PLC0415
    return hmac.new(_secreto(raiz).encode("utf-8"), str(cid).encode("utf-8"),
                    "sha256").hexdigest()[:32]


def cerrados_para(raiz, cabecera):
    """Los proyectos con clave que esta peticion NO ha abierto. -> set de ids"""
    datos = _leer(raiz)
    con_clave = {c["id"] for c in datos["clientes"] if c.get("clave")}
    if not con_clave:
        return set()
    abiertos = set()
    for trozo in str(cabecera or "").split(","):
        cid, _, firma = trozo.strip().partition(".")
        if cid in con_clave and firma and secrets.compare_digest(firma, pase(raiz, cid)):
            abiertos.add(cid)
    return con_clave - abiertos


def de_estilo(raiz, preset_id):
    """La ficha publica del proyecto de un estilo, o None."""
    datos = _leer(raiz)
    cid = datos["estilos"].get(str(preset_id or ""))
    ficha = next((c for c in datos["clientes"] if c["id"] == cid), None)
    return publica(ficha) if ficha else None


def abrir(raiz, cid, clave):
    """Si la clave es la del proyecto (o no tiene). -> bool"""
    datos = _leer(raiz)
    guardada = _ficha(datos, cid).get("clave") or ""
    if not guardada:
        return True
    sal, _, huella = guardada.partition(":")
    try:
        return secrets.compare_digest(_huella(clave or "", sal), huella)
    except ValueError:
        return False

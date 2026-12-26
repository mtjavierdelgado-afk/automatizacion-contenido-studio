"""El cliente de Upload-Post: subir un video a varias redes, programarlo y seguirlo.

    cli = ClienteUploadPost(clave)
    cli.probar()                                   -> {"ok", "email", "plan"}
    cli.perfiles()                                 -> [{"perfil", "cuentas": {red: {...}|None}}]
    cli.crear_perfil("cliente_x")                  -> {"perfil", "cuentas"}
    cli.enlace_conectar("cliente_x", redes=[...])  -> {"url", "caduca"}
    cli.publicar(perfil, redes, mp4, campos, cuando=None, zona=..., id_propio=...)
                                                   -> {"modo", "request_id"|"job_id", "resultados"}
    cli.estado(request_id=..., job_id=...)         -> {"estado", "redes": {red: {...}}}
    cli.cancelar(job_id)                           -> {"ok"}
    cli.metricas_post(request_id)                  -> {red: {"vistas", "me_gusta", ..., "error"}}
    cli.metricas_guardadas(perfil)                 -> {"posts": [{red, post_id, url, al, cifras}], "completo"}
    cli.analiticas_perfil(perfil, redes)           -> {red: {"seguidores", "alcance", "vistas", "error"}}

Por que un intermediario
------------------------
Las APIs propias de TikTok y de YouTube piden una auditoria de semanas antes de
dejar publicar en publico, y los robots de navegador se rompen con cada cambio
de pantalla. Upload-Post ya esta auditado en las cuatro redes y cobra por
PERFIL (un perfil = un cliente, con una cuenta por red), que es como se cuenta
aqui el trabajo. Decidido por el dueño el 13-10-2026 (ver el documento
`estado/redes_parrilla_publicar_2026-10-15.md` del Proyecto).

Lo que este modulo NO hace
--------------------------
- **No lee claves de ningun sitio.** La clave llega como argumento; de donde
  sale (el almacen, el .env) lo decide `pasos/publicar.py`. Un motor no importa
  codigo de la aplicacion (motores/README.md).
- **No reintenta una subida.** Si la conexion se corta a mitad, Upload-Post
  puede haberla recibido igual: reenviar publicaria el video DOS veces en la
  red de un cliente. Cada subida lleva un `Idempotency-Key` propio y lo que
  queda es preguntar por su estado (la documentacion de Upload-Post dice lo
  mismo: «si tu cliente HTTP vence, no reenvies; pregunta con tu request_id»).
- **Nunca pone la clave en un mensaje de error.** Ni la cabecera ni nada que
  el servicio devuelva con ella dentro (`_tachar`).

Solo biblioteca estandar: el video se sube en streaming (`_Multipart`), sin
cargarlo entero en memoria, para que un video de treinta minutos no sean
cientos de megas de RAM en el VPS.
"""
import http.client
import io
import json
import mimetypes
import os
import re
import ssl
import uuid
import urllib.error
import urllib.parse
import urllib.request

BASE_POR_DEFECTO = "https://api.upload-post.com"

#: Las redes que el Studio sabe publicar hoy, con el nombre que les da
#: Upload-Post. El orden es el de la pantalla.
REDES = ("tiktok", "instagram", "youtube", "facebook",
         # publicar-mas (18-10-2026): las demás que acepta Upload-Post (sin Reddit,
         # que da 503, ni WordPress, que no es una red)
         "linkedin", "x", "threads", "pinterest", "bluesky", "discord", "telegram",
         "mastodon", "google_business")
#: Las de siempre: las que salen marcadas y a la vista en un proyecto nuevo.
REDES_CLASICAS = ("tiktok", "instagram", "youtube", "facebook")
#: Las que dan seguidores en /api/analytics (docs.upload-post.com/api/get-analytics,
#: 18-10-2026). Esa ruta no tiene limite ni coste. Discord, Telegram y Mastodon
#: no dan cifras de ningun tipo.
CON_SEGUIDORES = ("tiktok", "instagram", "youtube", "facebook", "linkedin", "x",
                  "threads", "pinterest", "bluesky", "google_business")
#: Las que dan cifras POR POST. Preguntar por un envio que solo fue a otras
#: gasta una consulta del cupo (100 cada 5 minutos) para nada. Google Business
#: no sale en la lista de cifras por post.
CON_CIFRAS_POST = ("tiktok", "instagram", "youtube", "facebook", "linkedin", "x",
                   "threads", "pinterest", "bluesky")

#: Para hablar con Upload-Post. La subida en si puede tardar: un MP4 de 200 MB
#: por la linea del VPS son minutos, y el plazo es por operacion de socket, no
#: total, asi que un plazo largo no bloquea nada que no este ya esperando.
PLAZO_CONSULTA_S = 30
PLAZO_SUBIDA_S = 300

#: EL IDIOMA DEL AUDIO DE YOUTUBE (20-10-2026, en el servidor: el Short no
#: subía). Upload-Post solo acepta `defaultAudioLanguage` con la forma
#: «idioma-PAÍS» de dos letras y dos letras («Invalid defaultAudioLanguage
#: format: "es-419". Expected format: "en-US", "es-ES", etc.»), aunque YouTube
#: por su lado sí conozca «es-419». Lo que no tiene esa forma se traduce aquí,
#: en `campos_para_enviar`, por donde pasa TODA subida (la de verdad y la
#: simulada): una región con números (419 = Latinoamérica) va a «es-US», que
#: YouTube enseña como «Español (Estados Unidos)» y es el español de América
#: más cercano que entra en esa forma; un idioma sin país va a su país más
#: común. Lo que no se sabe traducir NO se manda: sin el campo YouTube lo
#: deduce, y con uno malo la subida entera falla.
FORMA_IDIOMA_AUDIO = re.compile(r"^[a-z]{2}-[A-Z]{2}$")
IDIOMA_REGION_NUMERICA = {"es": "es-US", "en": "en-US", "pt": "pt-BR"}
IDIOMA_SIN_PAIS = {"es": "es-ES", "en": "en-US", "pt": "pt-BR", "fr": "fr-FR",
                   "it": "it-IT", "de": "de-DE"}
CAMPOS_IDIOMA_AUDIO = ("defaultAudioLanguage",)


def idioma_audio_youtube(codigo):
    """«es-419» -> «es-US», «es» -> «es-ES», «pt-br» -> «pt-BR»; «» si no se
    puede llevar a la forma que acepta Upload-Post."""
    texto = str(codigo or "").strip().replace("_", "-")
    if not texto:
        return ""
    partes = texto.split("-")
    idioma = partes[0].lower()
    if not re.fullmatch(r"[a-z]{2}", idioma):
        return ""
    if len(partes) == 1:
        return IDIOMA_SIN_PAIS.get(idioma, "")
    region = partes[1]
    if region.isdigit():
        return IDIOMA_REGION_NUMERICA.get(idioma, IDIOMA_SIN_PAIS.get(idioma, ""))
    candidato = f"{idioma}-{region.upper()}"
    return candidato if FORMA_IDIOMA_AUDIO.match(candidato) else ""


def _capacidades(bruto):
    """Las capacidades de una cuenta, como lista de nombres cortos."""
    if isinstance(bruto, dict):
        nombres = [k for k, v in bruto.items() if v]
    elif isinstance(bruto, (list, tuple)):
        nombres = [x.get("name") if isinstance(x, dict) else x for x in bruto]
    else:
        nombres = []
    return sorted({str(n).strip()[:40] for n in nombres if n and str(n).strip()})[:30]


def campos_para_enviar(campos):
    """Los campos de una subida tal como los acepta Upload-Post (hoy: el idioma
    del audio de YouTube). Devuelve una copia; no toca la que llega."""
    salida = dict(campos or {})
    for nombre in CAMPOS_IDIOMA_AUDIO:
        if nombre in salida:
            valor = idioma_audio_youtube(salida[nombre])
            if valor:
                salida[nombre] = valor
            else:
                salida.pop(nombre)
    return salida


class ErrorUploadPost(RuntimeError):
    """Upload-Post dijo que no, o no contesto. El mensaje es para una persona.

    `codigo` es el HTTP (0 si no hubo respuesta) y `sin_respuesta` dice si la
    peticion pudo llegar y no sabemos que paso: en una subida eso NO se reintenta.
    """

    def __init__(self, mensaje, codigo=0, cuerpo=None, sin_respuesta=False):
        super().__init__(mensaje)
        self.codigo = int(codigo or 0)
        self.cuerpo = cuerpo if isinstance(cuerpo, dict) else {}
        self.sin_respuesta = bool(sin_respuesta)


# ------------------------------------------------------------------ utilidades

def _tachar(texto, clave):
    """El texto sin la clave (entera o casi): nunca sale por un error."""
    texto = str(texto or "")
    clave = str(clave or "")
    if len(clave) >= 6:
        texto = texto.replace(clave, "…")
    # y cualquier «Apikey xxxx» que el servicio repita en su mensaje
    return re.sub(r"(?i)(apikey|bearer)\s+[A-Za-z0-9._\-]{8,}", r"\1 …", texto)


def _mensaje_de(cuerpo, codigo, al_subir=False):
    cuerpo = cuerpo if isinstance(cuerpo, dict) else {}
    texto = (cuerpo.get("message") or cuerpo.get("error") or cuerpo.get("detail")
             or "")
    if isinstance(texto, (dict, list)):
        texto = json.dumps(texto, ensure_ascii=False)[:300]
    texto = " ".join(str(texto).split())[:400]
    por_codigo = {
        401: "Upload-Post no acepta la clave (no es válida o ha caducado)",
        403: "tu plan de Upload-Post no permite esto",
        404: "Upload-Post no encuentra lo pedido",
        # el cupo del mes solo lo gasta subir; en una consulta es ir muy seguido
        429: ("has llegado al límite de subidas de este mes en Upload-Post" if al_subir else
              "Upload-Post pide ir más despacio (demasiadas consultas seguidas): espera un momento "
              "y vuelve a intentarlo"),
    }
    base = por_codigo.get(int(codigo or 0), f"Upload-Post contestó {codigo}")
    return f"{base}: {texto}" if texto else base


class _Multipart:
    """Un cuerpo multipart/form-data que se lee por trozos (streaming).

    Los campos de texto van en memoria; el fichero se lee del disco a medida
    que http.client lo pide. Sabe su longitud antes de empezar, que es lo que
    hace falta para mandar `Content-Length` y no partir la subida en chunks
    (algunos proxys no los aceptan)."""

    def __init__(self, campos, ficheros):
        self.limite = f"----estudio{uuid.uuid4().hex}"
        self._partes = []          # bytes o (ruta, tamano)
        for nombre, valor in campos:
            self._partes.append(
                (f"--{self.limite}\r\n"
                 f'Content-Disposition: form-data; name="{nombre}"\r\n\r\n'
                 f"{valor}\r\n").encode("utf-8"))
        for fichero in ficheros:
            # (campo, ruta) o (campo, ruta, nombre con el que se sube)
            nombre, ruta = fichero[0], fichero[1]
            subido = fichero[2] if len(fichero) > 2 and fichero[2] else os.path.basename(ruta)
            tipo = mimetypes.guess_type(ruta)[0] or "application/octet-stream"
            base = re.sub(r'["\r\n\\]', "", str(subido))[:120] or "video.mp4"
            self._partes.append(
                (f"--{self.limite}\r\n"
                 f'Content-Disposition: form-data; name="{nombre}"; filename="{base}"\r\n'
                 f"Content-Type: {tipo}\r\n\r\n").encode("utf-8"))
            self._partes.append((ruta, os.path.getsize(ruta)))
            self._partes.append(b"\r\n")
        self._partes.append(f"--{self.limite}--\r\n".encode("utf-8"))
        self.longitud = sum(len(p) if isinstance(p, bytes) else p[1]
                            for p in self._partes)
        self._indice = 0
        self._actual = None

    @property
    def tipo(self):
        return f"multipart/form-data; boundary={self.limite}"

    def read(self, n=-1):
        n = 65536 if n is None or n < 0 else n
        while self._indice < len(self._partes):
            if self._actual is None:
                parte = self._partes[self._indice]
                self._actual = (io.BytesIO(parte) if isinstance(parte, bytes)
                                else open(parte[0], "rb"))
            trozo = self._actual.read(n)
            if trozo:
                return trozo
            self._actual.close()
            self._actual = None
            self._indice += 1
        return b""

    def cerrar(self):
        if self._actual is not None:
            self._actual.close()
            self._actual = None


# ---------------------------------------------------------------------- cliente

CUPO_YOUTUBE_AGOTADO = (
    "hoy YouTube ya no admite más vídeos por Upload-Post: su cupo diario lo comparten todos sus "
    "clientes (no es tu canal). No se ha publicado ni se reintenta solo: prográmalo para mañana, "
    "o súbelo tú directamente en YouTube (daily upload limit)")


def _es_cupo_youtube(fila):
    """El limite diario de YouTube que comparten los clientes de Upload-Post."""
    if str(fila.get("platform") or "") != "youtube":
        return False
    if fila.get("error_code"):
        return str(fila["error_code"]) == "youtube_project_daily_upload_limit"
    return any("daily upload limit" in str(fila.get(k) or "").lower()
               for k in ("error", "error_message", "message", "skip_reason"))


def _con_cupo(respuesta, redes=("youtube",)):
    """El limite en una respuesta que se da por error (HTTP 429, o `success: false`
    en la raiz): dicho en la raiz o en la fila de YouTube.
    -> los resultados como lista de filas, o None si no va de eso."""
    if not isinstance(respuesta, dict):
        return None
    filas = respuesta.get("results")
    if isinstance(filas, dict):
        filas = [dict(v, platform=k) for k, v in filas.items() if isinstance(v, dict)]
    if filas:
        filas = [f for f in filas if isinstance(f, dict)] if isinstance(filas, list) else []
        return filas if any(_es_cupo_youtube(f) for f in filas) else None
    if tuple(redes) != ("youtube",):
        return None
    fila = {"platform": "youtube", "success": False}
    fila.update({k: respuesta[k] for k in ("error_code", "error", "error_message", "message", "retry_at")
                 if isinstance(respuesta.get(k), str)})
    return [fila] if _es_cupo_youtube(fila) else None


class ClienteUploadPost:
    """Habla con la API de Upload-Post. Cada metodo es una llamada."""

    simulado = False

    def __init__(self, clave, base=None):
        self.clave = str(clave or "").strip()
        if not self.clave:
            raise ErrorUploadPost("falta la clave de Upload-Post")
        self.base = (base or os.environ.get("UPLOADPOST_URL")
                     or BASE_POR_DEFECTO).rstrip("/")

    # ------------------------------------------------------------- transporte

    def _contexto_tls(self):
        try:
            return ssl.create_default_context()
        except Exception:                                   # noqa: BLE001
            return None

    def _pedir(self, metodo, ruta, cuerpo=None, consulta=None, cabeceras=None,
               multipart=None, plazo=PLAZO_CONSULTA_S):
        url = f"{self.base}{ruta}"
        if consulta:
            url += "?" + urllib.parse.urlencode(
                {k: v for k, v in consulta.items() if v not in (None, "")})
        datos = None
        todas = {"Authorization": f"Apikey {self.clave}",
                 "Accept": "application/json",
                 "User-Agent": "CrearIAStudio/5.1"}
        todas.update(cabeceras or {})
        if multipart is not None:
            datos = multipart
            todas["Content-Type"] = multipart.tipo
            todas["Content-Length"] = str(multipart.longitud)
        elif cuerpo is not None:
            datos = json.dumps(cuerpo).encode("utf-8")
            todas["Content-Type"] = "application/json"
        peticion = urllib.request.Request(url, data=datos, headers=todas,
                                          method=metodo)
        contexto = self._contexto_tls() if url.startswith("https") else None
        try:
            with urllib.request.urlopen(peticion, timeout=plazo,
                                        context=contexto) as resp:
                crudo = resp.read()
                codigo = resp.status
        except urllib.error.HTTPError as fallo:
            crudo = fallo.read() if hasattr(fallo, "read") else b""
            try:
                cuerpo_error = json.loads(crudo.decode("utf-8", "replace") or "{}")
            except ValueError:
                cuerpo_error = {"message": crudo.decode("utf-8", "replace")[:300]}
            # UN 5xx NO DICE QUE NO HAYA LLEGADO: el servidor (o el Cloudflare de
            # delante, con su 524 a los ~100 s) puede haber recibido el video y
            # seguir procesandolo. Para una subida eso es «no se sabe», nunca
            # «fallo»: reenviar podria publicarlo dos veces.
            raise ErrorUploadPost(_tachar(_mensaje_de(cuerpo_error, fallo.code, ruta == "/api/upload"),
                                          self.clave),
                                  fallo.code, cuerpo_error,
                                  sin_respuesta=fallo.code >= 500) from None
        except (urllib.error.URLError, OSError, TimeoutError,
                http.client.HTTPException) as fallo:
            motivo = getattr(fallo, "reason", fallo)
            raise ErrorUploadPost(
                _tachar(f"Upload-Post no contesta ({motivo})", self.clave),
                sin_respuesta=True) from None
        finally:
            if multipart is not None:
                multipart.cerrar()
        try:
            respuesta = json.loads(crudo.decode("utf-8", "replace") or "{}")
        except ValueError:
            raise ErrorUploadPost("Upload-Post devolvió algo que no es JSON",
                                  codigo, sin_respuesta=True) from None
        if isinstance(respuesta, dict) and respuesta.get("success") is False:
            raise ErrorUploadPost(_tachar(_mensaje_de(respuesta, codigo, ruta == "/api/upload"), self.clave),
                                  codigo, respuesta)
        return respuesta if isinstance(respuesta, dict) else {"datos": respuesta}

    # ------------------------------------------------------------------ cuenta

    def probar(self):
        """Comprueba la clave sin gastar ninguna subida."""
        r = self._pedir("GET", "/api/uploadposts/me")
        cuenta = r.get("account") if isinstance(r.get("account"), dict) else r
        return {"ok": True,
                "email": str(cuenta.get("email") or ""),
                "plan": str(cuenta.get("plan") or cuenta.get("subscription_plan")
                            or cuenta.get("subscription") or "")}

    @staticmethod
    def _cuentas(sociales):
        """{red: {"nombre", "usuario", "foto", "reconectar"} o None}."""
        salida = {}
        sociales = sociales if isinstance(sociales, dict) else {}
        for red in REDES:
            valor = sociales.get(red)
            if isinstance(valor, dict) and valor:
                salida[red] = {
                    "nombre": str(valor.get("display_name") or valor.get("username")
                                  or valor.get("handle") or red),
                    "usuario": str(valor.get("username") or valor.get("handle") or ""),
                    "foto": str(valor.get("social_images") or ""),
                    "reconectar": bool(valor.get("reauth_required")),
                    # lo que esa cuenta deja hacer (p. ej. «cover_image» en
                    # TikTok: la portada propia). Lista o {nombre: bool}
                    "capacidades": _capacidades(valor.get("capabilities")),
                }
            elif isinstance(valor, str) and valor.strip():
                # alguna respuesta vieja trae un texto en vez de la ficha
                salida[red] = {"nombre": valor.strip(), "usuario": "", "foto": "",
                               "reconectar": False}
            else:
                salida[red] = None
        return salida

    def perfiles(self):
        r = self._pedir("GET", "/api/uploadposts/users")
        salida = []
        for p in r.get("profiles") or []:
            if isinstance(p, dict) and p.get("username"):
                salida.append({"perfil": str(p["username"]),
                               "cuentas": self._cuentas(p.get("social_accounts"))})
        return {"perfiles": salida, "limite": r.get("limit"), "plan": r.get("plan") or ""}

    def tableros_pinterest(self, perfil):
        """Los tableros de la cuenta de Pinterest del perfil. -> [{"id", "nombre"}]
        (docs.upload-post.com/api/get-pinterest-boards)"""
        r = self._pedir("GET", "/api/uploadposts/pinterest/boards", consulta={"profile": perfil})
        return [{"id": str(b["id"])[:80], "nombre": str(b.get("name") or b["id"])[:120]}
                for b in (r.get("boards") or []) if isinstance(b, dict) and b.get("id")]

    def crear_perfil(self, perfil):
        r = self._pedir("POST", "/api/uploadposts/users", cuerpo={"username": perfil})
        ficha = r.get("profile") if isinstance(r.get("profile"), dict) else {}
        return {"perfil": str(ficha.get("username") or perfil),
                "cuentas": self._cuentas(ficha.get("social_accounts"))}

    def enlace_conectar(self, perfil, redes=None, volver_a=None):
        """El enlace (48 h) donde el cliente conecta o reconecta sus cuentas."""
        cuerpo = {"username": perfil}
        if redes:
            cuerpo["platforms"] = [r for r in redes if r in REDES]
        if volver_a:
            cuerpo["redirect_url"] = volver_a
            cuerpo["redirect_button_text"] = "Volver al Studio"
        r = self._pedir("POST", "/api/uploadposts/users/generate-jwt", cuerpo=cuerpo)
        url = str(r.get("access_url") or "")
        if not url.startswith("https://"):
            raise ErrorUploadPost("Upload-Post no ha devuelto el enlace para conectar")
        return {"url": url, "caduca": str(r.get("duration") or "")}

    # ---------------------------------------------------------------- publicar

    def publicar(self, perfil, redes, mp4, campos, cuando=None, zona="America/Lima",
                 id_propio=None, ficheros=None, nombre_video=None):
        """Sube el MP4 a las redes pedidas, ya o programado.

        `campos` son los campos de formulario de Upload-Post tal cual
        (tiktok_title, youtube_description, tags[] en lista...): los arma
        `pasos/publicar.py`, que es quien sabe de textos. `cuando` es
        «AAAA-MM-DDTHH:MM:SS» en la hora de `zona`; sin el, se sube ya en
        segundo plano y se sigue con `estado(request_id=...)`. `ficheros` son
        las imagenes de portada: [(campo, ruta)] (cover_image, thumbnail...).
        """
        redes = [r for r in redes if r in REDES]
        if not redes:
            raise ErrorUploadPost("no hay ninguna red que publicar")
        if not os.path.isfile(mp4):
            raise ErrorUploadPost("no encuentro el MP4 del vídeo")
        id_propio = id_propio or uuid.uuid4().hex
        pares = [("user", perfil)] + [("platform[]", r) for r in redes]
        for nombre, valor in campos_para_enviar(campos).items():
            if isinstance(valor, (list, tuple)):
                pares.extend((nombre, str(v)) for v in valor)
            elif isinstance(valor, bool):
                pares.append((nombre, "true" if valor else "false"))
            elif valor not in (None, ""):
                pares.append((nombre, str(valor)))
        if cuando:
            pares += [("scheduled_date", cuando), ("timezone", zona)]
        else:
            pares.append(("async_upload", "true"))
        pares += [("request_id", id_propio), ("external_id", id_propio)]
        extra = [(c, r) for c, r in (ficheros or []) if r and os.path.isfile(r)]
        cuerpo = _Multipart(pares, [("video", mp4, nombre_video)] + extra)
        try:
            r = self._pedir("POST", "/api/upload", multipart=cuerpo,
                            cabeceras={"Idempotency-Key": id_propio},
                            plazo=PLAZO_SUBIDA_S)
        except ErrorUploadPost as fallo:
            filas = None if fallo.sin_respuesta else _con_cupo(fallo.cuerpo, redes)
            if not filas:
                raise
            r = dict(fallo.cuerpo, results=filas)
        # EL MODO LO DICE LO PEDIDO, no la respuesta: una subida de mas de 59 s
        # pasa a segundo plano aunque fuera programada, y vuelve con request_id
        # y sin job_id (el job_id llega despues, al preguntar por su estado).
        return {
            "modo": "programado" if cuando else (
                "en_cola" if r.get("request_id") else "hecho"),
            "request_id": str(r.get("request_id") or id_propio),
            "job_id": str(r.get("job_id") or ""),
            "programado_para": str(r.get("scheduled_date") or ""),
            "resultados": self._resultados(r.get("results")),
            "avisos": [str(a)[:300] for a in (r.get("warnings") or [])][:10],
        }

    @staticmethod
    def _resultados(resultados):
        """{red: {"estado", "url", "error"}} desde cualquiera de las dos formas
        que usa Upload-Post (dict por red en la subida, lista en el estado)."""
        salida = {}
        if isinstance(resultados, dict):
            filas = [dict(v, platform=k) for k, v in resultados.items()
                     if isinstance(v, dict)]
        elif isinstance(resultados, list):
            filas = [f for f in resultados if isinstance(f, dict)]
        else:
            filas = []
        for f in filas:
            red = str(f.get("platform") or "")
            if not red:
                continue
            estado = str(f.get("status") or "").lower()
            if f.get("skipped"):
                estado = "fallido"
            elif not estado:
                if f.get("success") is True:
                    estado = "publicado"
                elif f.get("success") is False:
                    estado = "fallido"
                else:
                    estado = "procesando"
            estado = {"completed": "publicado", "success": "publicado",
                      "failed": "fallido", "skipped": "fallido",
                      "queued": "procesando", "processing": "procesando",
                      "in_progress": "procesando", "pending": "procesando",
                      "retryable": "procesando"}.get(estado, estado)
            url = str(f.get("url") or f.get("post_url") or "")
            if not url.startswith("http"):
                url = ""
            error, vuelve = "", ""
            if estado != "publicado" and _es_cupo_youtube(f):
                # EL CUPO DE YOUTUBE (guides/youtube-upload-limit): con `retry_at`
                # lo sube Upload-Post solo a esa hora y NO hay que mandarlo otra
                # vez (saldria dos veces); sin el, no se publica
                vuelve = str(f.get("retry_at") or "").strip()[:40]
                estado = "procesando" if vuelve else "fallido"
            if estado == "fallido" and _es_cupo_youtube(f):
                error = CUPO_YOUTUBE_AGOTADO
            elif estado == "fallido":
                error = str(f.get("error") or f.get("error_message") or f.get("message")
                            or f.get("skip_reason") or f.get("error_code")
                            or "la red no lo aceptó")[:400]
            # el texto que quedó en la red, si Upload-Post lo devuelve (para
            # avisar de que lo recortó)
            texto = next((f.get(k) for k in ("caption", "post_text", "text", "description")
                          if isinstance(f.get(k), str) and f.get(k).strip()), "")
            salida[red] = {"estado": estado, "url": url, "error": error,
                           "texto": str(texto)[:5000]}
            if vuelve:
                salida[red]["vuelve"] = vuelve
        return salida

    def estado(self, request_id=None, job_id=None):
        try:
            r = self._pedir("GET", "/api/uploadposts/status",
                            consulta={"request_id": request_id, "job_id": job_id})
        except ErrorUploadPost as fallo:
            filas = _con_cupo(fallo.cuerpo)
            if not filas:
                raise
            r = dict(fallo.cuerpo, results=filas)
        general = str(r.get("status") or "").lower()
        return {"estado": general, "redes": self._resultados(r.get("results")),
                "job_id": str(r.get("job_id") or ""),
                "mensaje": str(r.get("message") or "")[:300]}

    def cancelar(self, job_id):
        self._pedir("DELETE", f"/api/uploadposts/schedule/{urllib.parse.quote(str(job_id))}")
        return {"ok": True}

    # ------------------------------------------------------------- metricas
    #
    # Lo que cada red cuenta de un post y de una cuenta. Upload-Post las pide en
    # vivo a la red (100 consultas cada 5 minutos por cuenta): quien llama se
    # encarga de no pedir lo mismo dos veces seguidas. Cada red trae los campos
    # que trae: lo que no viene se queda en None, no en 0 (no es lo mismo «no
    # lo dice» que «nadie lo ha visto»).

    #: nombre en el Studio -> nombres posibles en la respuesta de Upload-Post
    CAMPOS_METRICAS = {
        # NO «impressions»: en Facebook son impresiones, no reproducciones
        "vistas": ("views", "video_views", "plays"),
        "me_gusta": ("likes", "like_count", "reactions"),
        "comentarios": ("comments", "comment_count"),
        "compartidos": ("shares", "share_count"),
        "guardados": ("saves", "saved", "favorites"),
        "alcance": ("reach",),
        # METRICAS COMPLETAS (rama `metricas-completas`, 11-11-2026): lo que
        # Upload-Post ya trae y no se guardaba. Las impresiones van APARTE de las
        # vistas (veces que se ENSEÑÓ, no que se reprodujo); de TikTok, los
        # seguidores que trajo el post y las visitas al perfil; de Instagram, lo
        # que se vio del mismo Reel en Facebook.
        "impresiones": ("impressions",),
        "nuevos_seguidores": ("new_followers",),
        "visitas_perfil": ("profile_views", "profileViews"),
        "vistas_facebook": ("facebook_views",),
    }
    #: Tiempo TOTAL visto (TikTok), en segundos: no es una cuenta de veces
    CAMPOS_TIEMPO_TOTAL = ("total_time_watched",)
    #: Cuántos puntos de la curva de retención se guardan como mucho
    TOPE_CURVA = 120
    #: Cuántas fuentes / tipos de público se guardan como mucho
    TOPE_REPARTO = 12

    #: LA RETENCION (publicar-redes-2, 17-10-2026). Son DOS medidas distintas y
    #: van en campos distintos, porque no se pueden comparar ni promediar juntas:
    #:   - `vista_entera`: la FRACCION de quien vio el video HASTA EL FINAL. La da
    #:     TikTok (`full_video_watched_rate`, ya en fraccion: 0,184 = 18,4 %).
    #:   - `media_vista`: QUE PARTE del video se ve de media. La da YouTube solo en
    #:     la lectura guardada (`average_view_percentage`, en tanto por cien), y en
    #:     un Short pasa del 100 % cuando se vuelve a ver: se guarda tal cual (1,3).
    #: Instagram y Facebook no dan ninguna: se quedan en None.
    CAMPOS_FRACCION = ("full_video_watched_rate",)
    CAMPOS_PORCENTAJE = ("average_view_percentage",)
    CAMPOS_TIEMPO_MEDIO = ("average_time_watched", "average_view_duration_seconds")
    #: Con vistas, no pueden ser 0 (ver `_cifras`)
    SIN_CERO_CON_VISTAS = ("alcance", "impresiones", "tiempo_total_s", "media_vista", "tiempo_medio_s")
    #: Mas de 10 veces el video de media no es una cifra, es un error
    TOPE_MEDIA_VISTA = 10.0

    @staticmethod
    def _numero(valor, miles=False):
        """Un número de lo que manda Upload-Post, o None. Acepta texto: «3»,
        «0.184», «0,5» (coma decimal), «40%» (el signo se quita: la escala la
        decide quien lo lee) y «1,234.5» (con las dos marcas). Con `miles`
        (solo los RECUENTOS: vistas, me gusta…) también «1,234» y «1.234.567»;
        nunca si el primer grupo empieza por 0 («0.881» es siempre 0,881). Lo
        demás («1e3», «1_000», «- 5»), None (2.ª revisión, 12-11)."""
        if isinstance(valor, bool) or not isinstance(valor, (int, float)):
            if not isinstance(valor, str) or not valor.strip():
                return None
            texto = valor.strip().replace("\u00a0", "")
            if texto.endswith("%"):
                texto = texto[:-1].rstrip()
            if re.fullmatch(r"-?[1-9]\d{0,2}(,\d{3})+\.\d+", texto):
                texto = texto.replace(",", "")                 # 1,234.5
            elif miles and re.fullmatch(r"-?[1-9]\d{0,2}(,\d{3})+", texto):
                texto = texto.replace(",", "")                 # 1,234
            elif miles and re.fullmatch(r"-?[1-9]\d{0,2}(\.\d{3})+(,\d+)?", texto):
                texto = texto.replace(".", "").replace(",", ".")  # 1.234,5
            elif re.fullmatch(r"-?\d+,\d+", texto):
                texto = texto.replace(",", ".")                 # 0,5
            if not re.fullmatch(r"-?\d+(\.\d+)?", texto, flags=re.ASCII):
                return None
            valor = float(texto)
        if valor is None or valor != valor or valor in (float("inf"), float("-inf")):
            return None
        return float(valor)

    @classmethod
    def _retencion(cls, bruto):
        """{"vista_entera": fraccion|None, "media_vista": fraccion|None,
        "tiempo_medio_s": s|None}"""
        bruto = bruto if isinstance(bruto, dict) else {}
        entera = None
        for suyo in cls.CAMPOS_FRACCION:
            v = cls._numero(bruto.get(suyo))
            if v is None:
                continue
            if v > 1:                      # una fraccion que llega como «18.4»
                v = v / 100
            if 0 <= v <= 1:
                entera = round(v, 4)
                break
        media = None
        for suyo in cls.CAMPOS_PORCENTAJE:
            v = cls._numero(bruto.get(suyo))
            if v is not None and 0 <= v / 100 <= cls.TOPE_MEDIA_VISTA:
                media = round(v / 100, 4)
                break
        medio = None
        for suyo in cls.CAMPOS_TIEMPO_MEDIO:
            v = cls._numero(bruto.get(suyo))
            if v is not None and 0 <= v < 86400:
                medio = round(v, 1)
                break
        return {"vista_entera": entera, "media_vista": media, "tiempo_medio_s": medio}

    @classmethod
    def _cifras(cls, bruto):
        datos = cls._numeros(bruto)
        datos.update(cls._retencion(bruto))
        datos.update(cls._detalle(bruto))
        # con vistas, un 0 de alcance, impresiones o tiempo visto es el «no lo
        # sé» de la red, no un cero (TikTok manda `reach: 0`; prueba del
        # servidor, 12-11). La misma lista que `publicar.SIN_CERO_CON_VISTAS`
        # solo con «0 vistas» de verdad un 0 de alcance es un cero; sin vistas
        # todavía (TikTok las completa en horas), tampoco (2.ª revisión, 12-11)
        vistas = datos.get("vistas")
        if not (isinstance(vistas, (int, float)) and vistas <= 0):
            for k in cls.SIN_CERO_CON_VISTAS:
                if datos.get(k) == 0:
                    datos[k] = None
        return datos

    @staticmethod
    def _primero(item, claves):
        """El primer valor de `claves` que no es None ni vacío (un «second»
        null no tapa el «time» de al lado)."""
        for k in claves:
            if item.get(k) not in (None, ""):
                return item.get(k)
        return None

    @classmethod
    def _escala_comun(cls, crudos, reparto=False):
        """Porcentajes de UNA lista como fracciones (0..1). La escala se decide
        una vez POR LISTA, no punto a punto (revision independiente, 11-11): si
        algun valor pasa de 1, la lista viene en 0-100 y se dividen TODOS. Punto
        a punto, el 1 % del final de una curva en 0-100 se leia como 100 % y la
        curva volvia a subir. Lo que no es un numero >= 0 queda en None.
        -> [fraccion|None] en el mismo orden"""
        numeros = [cls._numero(v) for v in crudos]
        numeros = [v if v is not None and v >= 0 else None for v in numeros]
        # «0.5%» es medio por ciento, no la fracción 0,5: un texto con «%»
        # dice que la lista está en 0-100 (2.ª revisión, 12-11)
        con_signo = any(isinstance(v, str) and v.strip().endswith("%") for v in crudos)
        # 1,5 y no 1: una lista 0-100 de verdad nunca tiene su maximo tan bajo
        # (la curva empieza cerca de 100, un reparto suma cerca de 100), y una
        # fraccion que se pasa un pelo de 1 (1,02) no divide la lista entera.
        # Upload-Post las manda en fracciones (docs, get-analytics: «fractions
        # of 1»); esto es por si algún día llegan en 0-100.
        en_cien = con_signo or any(v is not None and v > 1.5 for v in numeros)
        # un REPARTO de enteros que suma más de 1,5 ([1, 1]) solo puede estar en
        # 0-100: en fracciones, dos enteros serían dos «100 %» (revisión, 12-11)
        validos = [v for v in numeros if v is not None]
        if reparto and not en_cien and len(validos) >= 2 and sum(validos) > 1.5 \
                and all(float(v).is_integer() for v in validos):
            en_cien = True
        salida = []
        for v in numeros:
            if v is not None and en_cien:
                v = v / 100
            salida.append(round(v, 6) if v is not None and v <= 1 else None)
        return salida

    @classmethod
    def _detalle(cls, bruto):
        """Lo que no es una cuenta (rama `metricas-completas`): el tiempo total
        visto, la CURVA de retencion de TikTok (que parte sigue viendo en cada
        segundo), de donde vinieron las vistas y que publico lo vio. Cada red
        trae lo suyo y con su forma: lo que no se entiende se deja fuera (None),
        nunca se inventa.
        -> {"tiempo_total_s", "curva", "mitad_s", "fuentes", "publico"}"""
        bruto = bruto if isinstance(bruto, dict) else {}
        total = None
        vistas = next((x for x in (cls._numero(bruto.get(k), miles=True)
                                   for k in cls.CAMPOS_METRICAS["vistas"]) if x), None)
        medio = cls._numero(cls._primero(bruto, cls.CAMPOS_TIEMPO_MEDIO))
        if medio is not None and not 0 <= medio < 86400:
            medio = None                     # el mismo filtro que en _retencion
        for suyo in cls.CAMPOS_TIEMPO_TOTAL:
            # en texto, «297,613» puede ser miles o decimales: se lee de las
            # dos formas y manda la que cuadra con vistas × tiempo medio; sin
            # eso, miles (es una cifra grande) (3.ª revisión, 12-11)
            a, b = cls._numero(bruto.get(suyo)), cls._numero(bruto.get(suyo), miles=True)
            v = b if b is not None else a
            if a is not None and b is not None and a != b and vistas and medio:
                esperado = vistas * medio
                v = min((a, b), key=lambda x: abs(x - esperado))
            if v is not None and 0 <= v < 10 ** 10:
                total = round(v, 1)
                break
        # En SEGUNDOS (docs de Upload-Post, get-analytics, comprobado el 12-11:
        # 40.218 vistas × 7,4 s de media = 297.613). Si un día llegara en
        # milisegundos, cuadraría mil veces por encima de vistas × tiempo medio:
        # se pasa a segundos en vez de enseñar «mil veces más».
        if total and vistas and medio and vistas > 0 and medio > 0 \
                and total > 100 * vistas * medio:
            total = round(total / 1000, 1)
        curva, mitad = [], None
        crudo = bruto.get("retention")
        if isinstance(crudo, dict):
            crudo = [{"second": k, "percentage": v} for k, v in crudo.items()]
        if isinstance(crudo, list):
            puntos = [p for p in crudo if isinstance(p, dict)]
            segundos = [cls._numero(cls._primero(p, ("second", "time", "seconds"))) for p in puntos]
            partes = cls._escala_comun([cls._primero(p, ("percentage", "rate", "value")) for p in puntos])
            por_segundo = {}
            for segundo, parte in zip(segundos, partes):
                if segundo is None or parte is None or segundo < 0 or segundo > 86400:
                    continue
                # a la milésima: a la décima, el segundo 0,04 pisaba al 0 (12-11)
                por_segundo[round(segundo, 3)] = parte      # un segundo repetido: manda el ultimo
            curva = [[sg, round(pt, 4)] for sg, pt in sorted(por_segundo.items())]
            # EN QUE SEGUNDO SE VA LA MITAD, con la curva ENTERA (antes de
            # aligerarla): la pantalla lo dice en una frase y no puede mentir
            mitad = next((sg for sg, pt in curva if pt <= 0.5), None)
            if len(curva) > cls.TOPE_CURVA:
                # se aligera repartiendo los puntos por TODO el video (no los
                # primeros 120: un video de 200 s se cortaba en el segundo 119) y
                # conservando siempre el ultimo
                paso = -(-len(curva) // cls.TOPE_CURVA)
                ligera = curva[::paso]
                if ligera[-1] != curva[-1]:
                    ligera = ligera[:cls.TOPE_CURVA - 1] + [curva[-1]]
                curva = ligera

        def reparto(crudo, claves):
            if isinstance(crudo, dict):
                crudo = [{"nombre": k, "percentage": v} for k, v in crudo.items()]
            if not isinstance(crudo, list):
                return None
            items = [i for i in crudo if isinstance(i, dict)]
            partes = cls._escala_comun([cls._primero(i, ("percentage", "value")) for i in items],
                                       reparto=True)
            salida = []
            for item, parte in zip(items, partes):
                nombre = next((str(item[k]) for k in claves if item.get(k) not in (None, "")), "")
                if nombre and parte is not None:
                    salida.append([nombre[:60], round(parte, 4)])
            salida.sort(key=lambda x: -x[1])
            return salida[:cls.TOPE_REPARTO] or None

        return {"tiempo_total_s": total, "curva": curva or None,
                "mitad_s": mitad if curva else None,
                "fuentes": reparto(bruto.get("impression_sources"),
                                   ("impression_source", "source", "nombre", "name")),
                # «audience_type» es como lo llama Upload-Post (docs, 12-11)
                "publico": reparto(bruto.get("audience_types"),
                                   ("audience_type", "type", "nombre", "name"))}

    #: Un recuento por encima de esto no es una cifra, es un error
    TOPE_RECUENTO = 10 ** 12

    @classmethod
    def _numeros(cls, bruto):
        """Los recuentos (vistas, me gusta…): numeros >= 0 y razonables; un
        numero en texto («3») vale, un negativo o un 1e30 no (no se sumarian
        bien en los totales de Resultados)."""
        bruto = bruto if isinstance(bruto, dict) else {}
        salida = {}
        for nuestro, suyos in cls.CAMPOS_METRICAS.items():
            valor = None
            for suyo in suyos:
                v = cls._numero(bruto.get(suyo), miles=True)
                if v is not None and 0 <= v < cls.TOPE_RECUENTO:
                    valor = int(v)
                    break
            salida[nuestro] = valor
        return salida

    def metricas_post(self, request_id, red=None, plazo=PLAZO_CONSULTA_S):
        """Las cifras de un envio (todas sus redes, o una). -> {red: {...}}"""
        r = self._pedir("GET", f"/api/uploadposts/post-analytics/{urllib.parse.quote(str(request_id))}",
                        consulta={"platform": red} if red else None, plazo=plazo)
        salida = {}
        for nombre, ficha in (r.get("platforms") or {}).items():
            if nombre not in REDES or not isinstance(ficha, dict):
                continue
            datos = self._cifras(ficha.get("post_metrics"))
            url = str(ficha.get("post_url") or "")
            datos["url"] = url if url.startswith("http") else ""
            # el id del post EN LA RED: con el se reconoce en la lectura guardada
            datos["post_id"] = str(ficha.get("platform_post_id") or "")[:120]
            datos["error"] = str(ficha.get("post_metrics_error") or "")[:300]
            salida[nombre] = datos
        return salida

    #: La lectura guardada: Upload-Post deja hasta 200 posts por pagina; mas de
    #: PAGINAS_GUARDADAS paginas no se piden en una vuelta (la peticion de la
    #: pantalla se corta a los 60 s detras del proxy).
    POR_PAGINA_GUARDADAS = 200
    PAGINAS_GUARDADAS = 3

    def metricas_guardadas(self, perfil, red=None, desde=None, hasta=None,
                           paginas=PAGINAS_GUARDADAS, plazo=PLAZO_CONSULTA_S):
        """Lo ultimo que Upload-Post leyo EN VIVO de cada post del perfil, sin
        volver a preguntar a las redes: NO gasta del limite de 100 consultas
        cada 5 minutos. Solo trae posts que se leyeron en vivo alguna vez, y
        para YouTube es el unico sitio con la retencion.
        -> {"posts": [{"red", "post_id", "url", "al", vistas…}], "completo": bool}"""
        consulta = {"user": perfil, "limit": self.POR_PAGINA_GUARDADAS,
                    "platform": red if red in REDES else None,
                    "since": desde or None, "until": hasta or None}
        posts, cursor, completo = [], None, False
        for _ in range(max(1, int(paginas))):
            if cursor:
                consulta["cursor"] = cursor
            r = self._pedir("GET", "/api/uploadposts/post-analytics/cached", consulta=consulta,
                            plazo=plazo)
            for item in r.get("posts") or []:
                if not isinstance(item, dict) or item.get("platform") not in REDES:
                    continue
                datos = self._cifras(item.get("metrics"))
                url = str(item.get("post_url") or "")
                datos.update(red=item["platform"], post_id=str(item.get("post_id") or "")[:120],
                             url=url if url.startswith("http") else "",
                             al=str(item.get("captured_at") or "")[:40])
                posts.append(datos)
            cursor = r.get("next_cursor")
            if not r.get("has_more") or not cursor:
                completo = True
                break
        return {"posts": posts, "completo": completo}

    def analiticas_perfil(self, perfil, redes, pagina_facebook=None):
        """Seguidores, alcance y vistas de cada cuenta del perfil. -> {red: {...}}"""
        redes = [r for r in redes if r in REDES]
        if not redes:
            return {}
        consulta = {"platforms": ",".join(redes)}
        if pagina_facebook:
            consulta["page_id"] = pagina_facebook
        r = self._pedir("GET", f"/api/analytics/{urllib.parse.quote(str(perfil))}", consulta=consulta)
        salida = {}
        for red in redes:
            ficha = r.get(red)
            if not isinstance(ficha, dict):
                salida[red] = {"seguidores": None, "alcance": None, "vistas": None,
                               "error": str(ficha or "sin datos")[:300] if ficha else "sin datos"}
                continue
            numeros = self._numeros(ficha)
            seguidores = ficha.get("followers")
            salida[red] = {
                "seguidores": int(seguidores) if isinstance(seguidores, (int, float))
                and not isinstance(seguidores, bool) else None,
                "alcance": numeros["alcance"], "vistas": numeros["vistas"],
                "error": str(ficha.get("error") or ficha.get("message") or "")[:300],
            }
        return salida


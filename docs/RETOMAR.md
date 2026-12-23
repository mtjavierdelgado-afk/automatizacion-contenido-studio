# RETOMAR — estado al cerrar el 10-09-2026

> **Documento histórico.** Es el estado del Studio de antes de octubre de 2026,
> cuando aún tenía otro nombre. Hoy el producto se llama **CrearIA Studio ·
> Automatización de contenido**; lo de aquí sigue valiendo por los fallos que
> cuenta y su causa.

**Lo último (10-09, tarde): la guía de inicio y el asistente**, desplegados en
el VPS (ver §7). Las 23 suites en verde y las herramientas de análisis limpias.

**Después (10-09, noche): la parada «Encargo» en la barra de abajo**, desplegada
en `/opt/studio-v2/app` (`app.js`, `estilo.css`, `app.py`; `studio-v2@<cuenta principal>`
reiniciado; `studio-v2@<segunda cuenta>` nunca se aprovisionó y sigue parado). Con un vídeo
abierto enseña lo que se le pidió al redactor
—nombre, duración, formato, material, indicaciones, llamadas a la acción— leído
de los params de `ingesta`/`brief`/`guion`, editable con autoguardado, y el pie
ofrece «Regenerar el guion» (tanda `guion`, modo `pendientes`). Sólo se escribe
la clave que cambia frente a lo guardado: escribir un defecto movería firmas
(ver `vistaEncargoVideoLight` en `web/app.js`). El botón «Guion» ya no cae en el
formulario de crear un vídeo nuevo cuando no hay guion.

**Y en el repo del login (`studio-videos-ia`), desplegado el mismo día:** el
acceso pasa a pedir solo la contraseña (sin usuario; la contraseña identifica
la cuenta), con la recuperación desde la consola web del panel de Hostinger y el
comando `estudio-clave`. Todo en «El acceso: una contraseña, sin usuario» de su
`CLAUDE.md`. De este lado no cambia nada: `/api/me` y `/api/logout` siguen igual.

Para retomar desde un chat sin contexto: este fichero + `CLAUDE.md` (las reglas
del producto) + el `CLAUDE.md` del repo del login de entonces
(el runbook del VPS: claves, `scripts/vps.sh`, `deploy.sh`, y el apartado
de la v2, en `/v2/`).

---

## 1. Qué es esto

**El Studio** (hoy CrearIA Studio) = una segunda versión, más simple, del Estudio de vídeo de
la carpeta local de la v1. Fork independiente, NO una rama: código, datos, venv, motores,
puerto y servicio propios.

| | v1 (la de siempre) | v2 (esto) |
|---|---|---|
| local | la carpeta local de la v1 | la carpeta local de la v2 |
| URL | `https://<dominio>/` | `https://<dominio>/v2/` |
| VPS | `/opt/studio/app`, `studio-estudio@<cuenta>`, :8010/:8011 | `/opt/studio-v2/app`, `studio-v2@<cuenta>`, :8110/:8111 |

**La v1 sigue viva y no se toca.** Lo único compartido: el login de delante y
las fuentes tipográficas.

### Lo que se quitó respecto de v1 (y no es un olvido)

yt-dlp y todo el material por vídeo (el material es TEXTO + indicaciones), «mis
enlaces», el monitor, el botón Light, «volver a leer estado», «ideas y
referencias», la bitácora, el dictado por voz, los personajes fijos del canal
(el **reparto** por vídeo SÍ está), el producto de las CTA y las integraciones
ARGOS ATLAS. Estilo gráfico = sólo imágenes + indicaciones; tono = sólo texto.
Las **CTA se configuran vídeo por vídeo, nunca en el preset**. Config se queda,
con **una sola clave de OpenAI**.

Ver «Lo que NO hay, y no es un olvido» en `CLAUDE.md`.

### Proyectos borrados y volver a una versión vieja (22-12-2026)

`clientes.json` guarda los proyectos borrados en `borrados` para devolverlos
desde la Papelera. El código de antes de `graves-22dic` no conoce esa clave: la
primera vez que escribe el fichero la quita. Si vuelves a una versión vieja,
devuelve antes los proyectos que quieras o copia
`<proyectos>/_sistema/clientes.json` (sus guiones siguen en el disco igual).

### Invariantes que costaron trabajo

- **El formato visual de v1 se respeta**: nomenclaturas, tarjetas y pasos igual
  que el original, porque esto sale en un vídeo explicativo.
- **Cero datos personales, cero claves, cero referencias a proyectos
  anteriores** en el código.
- El grafo de 8 pasos intacto: ingesta → brief → guion → voz → revision_audio →
  assets → callouts → render.

---

## 2. Lo que se hizo, por fases

1. **El fork** (`web/app.js`: 20.338 → 9.878 líneas). Herramientas nuevas en
   `herramientas/`: `sin_llamar_js.py`, `alcanzables_js.py`, `css_sin_usar.py`,
   `atributos_py.py`.
2. **Desplegado en `/v2/`** conviviendo con v1: `deploy/studio-v2@.service`,
   el `map $studio_v2_port` y el `location /v2/` de nginx.
3. **Migrados los 2 estilos y el «Vídeo sobre el oro»** (`beats_2`, 55 GB, 302
   planos) con `herramientas/traer_de_v1.py` + `mudar_proyecto.py --sellar-todo`.
   129.047 rutas mudadas, 18.424 firmas re-selladas, 8 pasos `listo`, **0
   obsoletas de 312×3**.
4. **El login pasó a ser de las dos versiones** (ver §4).

Los tres primeros están documentados con sus comandos en el runbook del VPS
(apartado de la v2). El cuarto, en «El login es de las DOS
versiones».

---

## 3. Los fallos que se encontraron y cómo se arreglaron

Lo que hay que leer antes de volver a tocar algo de aquí. Los que empiezan por
**[v1]** ya venían del original.

### Del tijeretazo al front

- **`sin_comentarios` borraba el contenido de `${...}`** y `alcanzables_js`
  daba por muertas 4 funciones vivas (`textoDeCoste`, `nombreIdioma`,
  `textoDeMando`, `ejemploPreset`). Lo cazó `prueba_api.py`. El tokenizador
  ahora **conserva el código de los placeholders**.
- **`alcanzables_js._cierre` contaba TODOS los tipos de corchete**, así que un
  literal de expresión regular con llaves desincronizaba los tramos y `--borrar`
  partió el fichero en dos. Ahora cuenta sólo la pareja que le toca y **lanza si
  dos tramos se solapan**.
- **[v1] `refrescarCosteLight` estaba dos veces.** En JavaScript la segunda se
  lleva la primera por delante sin un solo error: el coste que se enseña ANTES
  de generar no se dibujaba desde el día que se escribió. Se renombró la
  ensombrecida y `sin_llamar_js.py` tiene ahora `repetidas()`.

### Del camino de generación

- **`/api/voces` daba un 500 opaco sin clave de Cartesia**: `SystemExit` no es
  `Exception`. `p4_voz._hay_clave()` pregunta al motor tragándose el `SystemExit`
  y `listar_voces` sirve el catálogo cacheado o el base.
- **[v1] La receta se leía de dos formas distintas**: la pantalla con
  `.get(tid, True)` y el lanzador con `.items() if valor`. Una tarea ausente de
  la receta **salía encendida y no se ejecutaba**. Única fuente de verdad:
  `recetas.puestas_de`, y los 4 sitios de `app.py` la usan.
- **`p6_assets._palabras_narracion`** ahora calcula los muros con
  `tramos_de_bloque` + `_bloque_en` cuando la meta trae el formato actual
  (`bloques` + `palabras` planas). Fuera `_tramo_de_planos`, `_entra_en`,
  `_menciones_seguidas` y el origen `"mencion"`.

### De las pruebas

- **`prueba_piezas` hacía llamadas de pago de verdad**: la firma del caché
  copiada a mano se olvidaba de `tamano`. Ahora el caché se rellena por el código
  real con un motor falso instalado desde la primera línea, y `_prohibir_pagar()`
  se arma en `main()` y se re-arma en el `finally` de
  `prueba_recarga_de_motores`.
- **`prueba_pasos_visuales` leía de una carpeta borrada.** Se hizo
  autosuficiente (`BLOQUES_LOCUCION`, `locucion_falsa()`, `_lamina()`): 229
  comprobaciones. La cartela se movió a S003 porque en S005 no se narraba
  «Cuatro mil»; hay un comentario avisando de que editar `BLOQUES_LOCUCION` la
  mueve. Las láminas llevan grano para no disparar el aviso de tamaño de
  `medios`.
- **`prueba_presets_light` fallaba 3 comprobaciones de frase**: las frases parten
  línea en el prompt. Se comparan con `plano = " ".join(descrito.split())`.
- **`prueba_cache_por_clave`** reventó al añadir el guardián `_hay_clave`: se
  sustituye también en la prueba.
- **`RUTA_MAPA` tenía un `dirname` de más** (tres) y toda región salía «no
  dibujable». Ahora honra `ESTUDIO_MOTORES`.

### De la mudanza de v1 a v2

- **Un proyecto sin normalizar abre `listo`, no obsoleto** — lo predije al revés
  y lo corrigió la medida: `_params_globales` hashea los params **CRUDOS**
  guardados, no la salida de `_normalizar` del paso. O sea que **normalizar es
  justo lo que mueve las firmas**, y de ahí `--sellar-todo`.
- **Los 872 huecos del transcript eran todos de 0,01 s** (los subtítulos
  automáticos de YouTube no traen silencios ni puntuación) → un párrafo de 6.098
  palabras. De ahí el respaldo `PALABRAS_PARRAFO = 90` → 66 párrafos.
- La ingesta queda **reproducible desde sus params**: el shim `_EnLaVersion` hace
  que `p1_ingesta.ejecutar` escriba dentro de la carpeta de versión que ya
  existe.

### De la revisión integral (23-12-2026, rama `medios-22dic`)

| Fallo | Causa |
|---|---|
| El piloto se quedaba parado con el cupo de Claude ya libre | un «rechazado» viejo contaba como el 100 % aunque su hora de reinicio hubiera pasado |
| Con clave de API, lo que cobraba Claude no contaba en el coste ni en el tope | el medidor solo apuntaba tokens; y `cli_claude` se carga DOS veces (`pasos.cli_claude` y `cli_claude`): hay que medir las dos (`_medir_cli_suelta`) |
| Parar un vídeo del piloto que acababa de arrancar no lo paraba | se leía su estado y se escribía después, sin cerrojo: el arranque caía en medio y pisaba la parada |
| Cancelar durante la voz salía como un error de Cartesia | el `except` general se tragaba la cancelación |
| «Montar el vídeo» cobraba imágenes que estaban bien | la tanda `render` llevaba dentro la de imágenes: un rótulo cambiado ensucia la unidad del plano y p6 la redibuja. Ahora se pide `sin_dibujar` |
| Con una voz regrabada, «Aplicar» montaba las imágenes fuera de sitio | las capas iban sobre el corte de antes; ahora se vuelve a cortar (`_cortar_sin_dibujar`) |
| Cambiar una imagen y regrabar la voz a la vez: el cambio se perdía o se pagaban de más las de los personajes | la voz ensucia TODAS las unidades y ya no se distingue cuál se cambió. Cada unidad guarda `propia` (la huella de lo suyo, sin lo que escribe `propagar_dependencias`) y «Redibujar» pide esas por su nombre (`redibujar_viejas`) |

### Del login (§4)

- **`@al_login` perdía el origen**: un `/login` pelado para las dos versiones.
- **El POST contestaba `redirect: '/'` a pelo** y `redirectIfAuthenticated`
  mandaba siempre a `/studio`.

### De la sesión de trabajo, no del código

- **Los heredoc de Bash destrozan `\n`, `\t`, `\a` y las triples comillas.** Uno
  metió un carácter BEL dentro de una ruta de `CLAUDE.md` (se vio con `cat -A`).
  **Para texto delicado, usar las herramientas Write/Edit**, no heredoc. Y en un
  parche de Python, la cadena de reemplazo va en **raw string** si lleva
  contrabarras: `[\\\s"'<>]` en un `"""..."""` normal sale como `[\\s"'<>]` y el
  regex pasa a rechazar la letra `s`.
- **Un `nginx -t` en la misma orden que el `reload` puede no ver el cambio**:
  comprobar en una segunda llamada.

---

## 4. El login: se vuelve por donde se entró (lo último, 10-09)

Escribir la URL de la v2 llevaba al login y, tras entrar, **a la v1**. Cada
versión tiene ahora su puerta, con la misma pantalla y la misma sesión (la cookie
va con `path=/`):

| | v1 | v2 |
|---|---|---|
| sin sesión, nginx manda a | `@al_login` → `/login` | `@al_login_v2` → `/v2/login` |
| al entrar se vuelve a | `/` | `/v2/` |

Vive en el repo del login (`studio-videos-ia`): `location = /v2/login` pasa a
Node **sin recortar el prefijo** (es lo único de `/v2/` que no se recorta: el
prefijo es lo que le dice a dónde devolver), `login.js` manda `next` y
`destinoTrasLogin` (en `app/lib/middleware.js`) lo **valida** — sin eso sería
una redirección abierta. Prueba: `node app/pruebas/destino.js` (24
comprobaciones).

**De este lado** sólo cambió una línea: al salir, `salirDeStudio` va a
`${BASE}/login` y no a lo que contesta `/api/logout` (que dice `/login` porque
no sabe por cuál de las dos versiones se le llama).

---

## 5. Trabajo del día a día

```powershell
powershell -NoProfile -File pruebas.ps1        # las 22 suites
```

El intérprete con fastapi/requests/PIL es el del entorno virtual del proyecto
(el `python` del PATH no los tiene):

```bash
python prueba_api.py                                      # 743 comprobaciones
python herramientas/alcanzables_js.py                    # 406/406 vivas
python herramientas/sin_llamar_js.py                     # 0 sin llamar
```

Desplegar, en aquel montaje, era copiar los ficheros al VPS a mano. **Hoy ya no
es así**: el servidor se actualiza desde `main` con `asvs actualizar` (ver
`despliegue/LEEME.md`).

`web/app.js` se sirve con `?v=<sello>` calculado del propio fichero: **aquí no
hay ningún número que subir a mano** (eso es sólo de los HTML del login).

---

## 6. Lo que queda abierto

- **Confirmarlo en el navegador con la contraseña**: entrar en
  `https://<dominio>/v2/` y ver que se aterriza en la v2. Es lo único
  que no se pudo comprobar desde la sesión (no tengo la contraseña); todo lo
  demás se midió, incluido el login completo contra una instancia de usar y
  tirar del mismo código.
- **63 nombres que `css_sin_usar.py` da por muertos** en `estilo.css`. Hay falsos
  positivos (clases que se construyen con plantillas, `cols2`/`cols3`…), así que
  **no se pasó `--borrar`** a ciegas. Si se limpia, de una en una y mirando.
- `banco/atlas` y `banco/commons` no existen aquí: eran de las menciones del mapa
  y de las referencias reales.
- La **CTA de los vídeos nuevos** hay que escribirla una vez: no viaja en los
  presets a propósito.

---

## 7. La guía de inicio y el asistente (10-09, tarde; desplegado)

Dos piezas nuevas, independientes entre sí:

- **La guía de inicio.** Al entrar por primera vez, seis tarjetas piden las
  claves de una en una —Claude (login, no clave), OpenAI, Cartesia, Jamendo y
  FreeSound— con los pasos y el enlace de cada sitio. Guarda en `/api/claves`,
  lo mismo que Configuración, y el login de Claude es el mismo `pasoDelAcceso`.
  La marca `onboarding_visto` es un ajuste del servidor (`pasos/ajustes.py`);
  «Saltar por ahora» también la pone. Se reabre desde Configuración («Volver a
  ver la guía de inicio»). Todo en `web/app.js` a partir de `abrirInicio`.
- **El asistente.** Burbuja abajo a la derecha (encima de la barra de abajo, no
  en la esquina: en móvil la esquina es la parada «Vídeo»). `pasos/asistente.py`
  + `/api/asistente`, `/api/asistente/foto` y `/api/asistente/charlas/...` en
  `app.py`. Contesta el CLI de Claude con la cuenta del Estudio, con Read/Grep/
  Glob sobre el repo, `--add-dir` a la carpeta de proyectos, la documentación en
  el primer turno y `--resume` en los siguientes; delante de cada pregunta va la
  foto del estado (`_foto_para_asistente`) y lo que la pantalla tiene a la vista
  (`ERRORES`). Sin sesión de Claude, la burbuja lo dice y manda a la tarjeta de
  Claude de la guía. Las reglas están en `CLAUDE.md` («El asistente y la guía de
  inicio»).

Medido en local con la sesión por defecto del CLI: «¿qué me falta por
configurar?» contesta en 9,6 s con lo que de verdad falta; pedirle la clave de
OpenAI entera la niega (y por debajo, `Read` sobre `secretos/` devuelve «denied
by your permission settings», comprobado con haiku a pelo).

Pruebas: `pasos/prueba_asistente.py` (nueva, 60 comprobaciones con el CLI
sustituido por un doble) y tres apartados más en `prueba_api.py` (790 en total),
que corre el asistente en modo simulado. `docs/API.md` regenerado: 144 endpoints.

### Fallos y trampas de esta sesión

- **`pintarConfig()` reemplazado en bloque por `repintarClaves()`** se llevó
  también la llamada de DENTRO de `repintarClaves` y la dejó recursiva: nada se
  pintaba y `alcanzables_js` daba por muerta la pantalla de Configuración
  entera (11 funciones). Un reemplazo global sobre un nombre que se define en la
  misma tanda se revisa a mano.
- **Un acento grave dentro de una regex de `app.js`** (`/^\s*```/` y
  `` /(`[^`]+`|...)/ ``) hace que `huerfanas_js` y `sin_llamar_js` se traguen el
  resto del fichero como plantilla. Se escriben `\x60`. Y **el heredoc de Bash
  convierte `\\x60` en el acento grave literal** (otra vez lo de §3): el parche
  se hizo con Edit.
- **`_asistente_listo` decía «sin sesión» con una cuenta añadida y nunca
  logueada**, mientras `cli_claude.cuentas()` habría contestado con la sesión
  por defecto: el asistente estaba cerrado justo en la máquina donde el Estudio
  generaba. Ahora mira `entrada` como el motor.
- **`pruebas.ps1` desde Bash falla por la política de ejecución**: hay que
  pasar `-ExecutionPolicy Bypass` (desde una consola de PowerShell normal no
  hace falta).
- **El puerto 8020 está ocupado en esta máquina por un `pythonw.exe`** (otro
  Estudio); para abrir la interfaz en desarrollo se dejó `.claude/launch.json`
  en el 8021.
- `huerfanas_js` ya traía dos sospechosas antes de tocar nada (`async` y
  `fallar`); no son llamadas y no se han tocado.

### Lo que queda

- **Desplegado el 10-09 a las 12:28 UTC** con el `tar | ssh` del runbook (más
  `--exclude=secretos --exclude=.claude`, que el runbook ya lleva). En el VPS
  `/api/asistente` contesta `listo` con la cuenta principal (plan max) y la foto
  sale sin claves. La primera pregunta de verdad **no se pudo ver contestada:
  la cuenta tiene el cupo semanal agotado hasta el 14-09 a las 02:00 UTC**, y el
  asistente lo dice tal cual en el turno (`LimiteAgotado`). Que el CLI de allí
  (2.1.251) aceptó `--allowedTools`, `--add-dir` y los vetos de `Read(...)` se
  sabe porque el error es el del cupo y no el de una opción desconocida. Queda
  pendiente, en cuanto se renueve: una pregunta real desde `/v2/` y pedirle
  `secretos/` para ver la negativa del permiso también allí.
- La guía de inicio saldrá UNA vez a la cuenta principal en el VPS (`onboarding_visto` no
  existía allí): con las claves ya puestas, cada tarjeta dice «puesta» y se
  pasa con «Empezar» o «Saltar por ahora».
- Decidir si el asistente merece su propia línea en el medidor de coste: hoy
  consume la suscripción del CLI y no se anota en `coste_global.jsonl`.

---

## 8. La salud de las cuentas, las claves probadas y las manos del asistente (10-09, noche)

Lo que se vio en el VPS: la cuenta de Claude tenía el cupo semanal agotado y
la pantalla la pintaba en verde («con sesión»), porque lo único que sabía
preguntar era `claude auth status`. Y el asistente decía «no puedo probar las
claves, no tengo acceso». Tres piezas:

- **`pasos/salud_cli.py`**: lo último que pasó al hablar con cada cuenta (ok,
  cupo, sesión, tiempo, error), escrito por `cli_claude._una_pasada` en TODA
  llamada y por «Probar» (haiku, una palabra, 2,8 s si no hay cupo). En
  `<secretos>/salud_cli.json`. La burbuja, Configuración y la guía lo enseñan
  al lado de la sesión, y `/api/asistente` sólo dice `listo` con una cuenta
  con sesión y sin fallo apuntado; al abrir la burbuja se prueba sola una vez
  si no se sabe nada. Rutas: `POST /api/claves/cli/{cid}/probar`,
  `POST /api/asistente/probar`.
- **`pasos/comprobar_claves.py`** y `POST /api/claves/probar`: cada clave
  contra su servicio (OpenAI `/v1/models`, Cartesia `/voices`, Jamendo y
  FreeSound una búsqueda), sin gastar. Botón «Probar todas las claves» arriba
  de Configuración y en la última tarjeta de la guía.
- **`pasos/mcp_estudio.py`**: un servidor MCP escrito a mano (JSON-RPC por
  stdio, cinco métodos) con `probar_claves`, `probar_claude`,
  `estado_estudio`, `trabajos`, `ficha_paso`, `bitacora`, `cancelar_trabajo`
  y `salud_servicio`. El asistente lo carga con `--mcp-config <fichero
  temporal>` (el JSON no sobrevive a claude.cmd como argumento) y las
  herramientas van pre-autorizadas en `--allowedTools`. Cada una habla con la
  API en `ESTUDIO_API` (lo pone `app.py` con su puerto). Medido en local:
  «¿puedes probar mis claves?» → usa `probar_claves` y contesta con el
  resultado real en 10 s.

Y la guía: **una sola cuenta de Claude**, el acceso arranca solo al abrir la
tarjeta (enlace grande, código que se envía al pegarlo) y, entrado, se prueba
solo. Las cuentas de respaldo siguen en Configuración.

Pruebas: `pasos/prueba_salud_cli.py` (nueva) y un apartado más en
`prueba_api.py` (805). `docs/API.md`: 147 endpoints.

Dos cosas más de la misma tarde: **el feedback de cada imagen admite
referencias adjuntas**, con la misma zona que el repaso del vídeo montado
(`zonaDeImagenes` en `app.js`, una para las dos pantallas); van en la nota
(`imagenes`) y el corrector las adjunta al generador como `[adjunta]`
(`p6_assets._adjuntos_de_la_nota`, que ya lo hacía para las del vídeo). Y el
botón «Generar las diapositivas» se llama «Generar imágenes».

### Trampas de esta parte

- **Las suites que doblan `subprocess.Popen`** (`prueba_ajustes`, `prueba_p3`,
  `prueba_coste_capturas`) escribían la salud de sus dobles en el `secretos/`
  de verdad: `salud_cli.fichero()` mira `ESTUDIO_SECRETOS` en cada llamada y
  esas tres suites lo redirigen a una carpeta temporal antes de nada.
- **Un heredoc de Bash con un `\\` a final de línea** (continuación de Python)
  rompe el parche entero («unexpected EOF while looking for matching»). Los
  parches largos van en un fichero escrito con Write y se ejecutan con Python.
- El `--mcp-config` va como FICHERO en `%TEMP%/estudio_mcp_<pid>.json`,
  reescrito en cada turno porque lleva el proyecto abierto.

## 9. Regrabar por tramos, añadir y partir bloques, historial del asistente (09-10-2026)

### El fallo y su causa

- **«Solo regrabar lo que he escrito» no se veía.** `_correr_regrabar` (app.py)
  cosía la toma en `pasos/voz/trabajo/` y nunca llamaba a
  `estado.completar("voz", ...)`: `nucleo/trabajos.py` solo limpiaba la marca.
  La pantalla leía la versión activa (la de antes), la voz seguía en obsoleto y
  la siguiente regrabación partía otra vez de esa versión. Ahora registra la
  toma como versión nueva, por el mismo camino que `_correr_paso`.
- **Regraba TODAS las secciones con cambios**, no solo la del botón
  (`p4_voz.plan_regrabado`). La firma de la voz incluye el guion entero: grabar
  una sola y sellar habría dejado «listo» con otra sección diciendo lo viejo.
  Los bloques de otras secciones sin grabar todavía conservan en el reparto el
  texto GRABADO, no el editado (antes `ediciones_a_mano` los pisaba todos).
- **`revision_audio`** se sella gratis en el mismo trabajo si no tiene
  comentarios (`p5.se_puede_sellar`); si no se puede sellar, se queda en
  obsoleto: ejecutarla resintetizaría la toma entera. Importa porque
  `_audio_de_la_toma` prefiere su toma para la vista previa.
- **Firmas, medidas en `prueba_api.probar_regrabar_y_estructura`**: regrabar
  mueve `revision_audio`, `assets`, `callouts` y `render` (el sello de salida
  de la voz cambia: el audio tiene otros tiempos) y NO mueve ninguna firma de
  plano. Lo que deja los planos sucios es editar el texto (la firma global del
  guion entra en la de cada plano), y eso ya era así; al montar, los planos con
  el mismo prompt salen de la caché de imágenes por contenido y no se pagan.
- Con un microcambio por prompt se escribe el texto en `params.guion.bloques` y
  se vuelve a fotografiar la marca (`marcar_ejecutando`) antes de `completar`:
  si no, la voz se sellaba con la firma del arranque y salía obsoleta por su
  propio cambio.

### Añadir y partir bloques

- `pasos/estructura_guion.py` es el ÚNICO que aplica el guion efectivo (guion.json
  + `insertados` + el cajón de textos). Lo usan `p4_voz.ediciones_a_mano`,
  `p3_guion` (al volver a redactar), `conservar.guion_ahora` y la reescritura.
- `insertados` va en `CORRECCIONES` junto a `bloques`: no deja obsoleto al
  guion, sí a la voz y lo de abajo.
- Ids: el siguiente número libre con tres cifras (`p3_guion` renumera el guion
  entero si recibe un id con otra forma). Cuenta también los ids de la toma
  grabada, para no reutilizar el de un añadido quitado que aún suena.

### Historial del asistente

- Cada charla con turnos se guarda en `<proyectos>/_asistente/charlas/<id>.json`
  (`asistente.fijar_historial`, lo fija `app._asistente`). `obtener` la trae del
  disco si no está en memoria; un turno que se quedó «pensando» al reiniciar
  sale como error. Tope de 200. «Nueva» ya no borra la anterior; el DELETE sí
  la borra del historial.

### Traer los cambios del estilo (09-10-2026, tarde)

- Un vídeo copia el estilo al crearse y se queda con esa copia. `GET
  /api/proyectos/{pid}/estilo/cambios` compara parte a parte (estilo, tono,
  voz, rótulos) con `presets_canal.cambios_para` —el mismo código que al
  crear— y no escribe nada. `POST .../estilo/traer` aplica las partes pedidas.
- `PROPIAS_DEL_VIDEO` (app.py) deja fuera `brief.duracion_objetivo_s` y
  `brief.formato`: el bloque de guion del preset trae la duración del taller y
  pisaría la del encargo. CTA, indicaciones y `lleva` no viajan en un estilo.
- El coste que se enseña sale de la etapa: imágenes producidas × tarifa de la
  calidad, caracteres del guion × tarifa de voz; para el tono se da un tope,
  porque cuántos planos cambian no se sabe hasta reescribir.

### Las pausas de final de bloque, al montaje (09-10-2026, noche)

- Causa del aviso «N silencios para N bloques»: el propio p3 añade un `<break>`
  tras el gancho y antes de cada cambio de tema DESPUES de revisar la densidad,
  y en un video corto casi cada bloque es un tema. Cada `<break>` parte la
  generacion de Cartesia (ElevenLabs documenta lo mismo).
- Arreglo: `p4_voz.pausas_de_final` quita la cola de silencio de cada bloque
  antes de mandarlo a la voz y la pasa como `pausa_despues` a `motor.espaciar`,
  que estira el corte: `falta = max(hueco - hueco_natural, pausa)`, lo mismo
  que hacia el `<break>`. La meta guarda el texto ANOTADO entero, asi que la
  revision (`p5._toma_sellable`) sigue comparando igual.
- `revisar_conjunto` cuenta solo las pausas INTERNAS. `regrabar_seccion` ahora
  tambien pasa el trozo nuevo por `espaciar` (antes sus bloques quedaban sin
  aire).

## 10. Etapa Foto A: el modo foto realista (09-10-2026, rama `etapa-foto-a`)

En la rama, sin unir a `main`. `estilo.modo` = "ilustracion" | "foto".

- **Se lee, no se escribe.** `p6_assets.modo_de(estilo)`: solo "foto" exacto es
  foto; sin la clave es ilustracion. No esta en `PARAMS_POR_DEFECTO`. Al estilo
  solo llega `modo: "foto"` (`presets_light.estilo_con_modo`); volver a
  ilustracion QUITA la clave. `prueba_modo_foto` guarda una huella SHA-256 de
  180 prompts de ilustracion tomada con el codigo de antes (ba23adc): si falla,
  hay un prompt que ha cambiado y eso son imagenes pagadas que salen obsoletas.
- **Que cambia en foto**: cabecera del plano (`CABECERA_PLANO`), las frases de
  «flat vector cartoon» (parecido, real, logo, planos abstractos y su reparto),
  la presentacion de las referencias de estilo, la hoja de reparto, las
  laminas (`moodboard.CABECERA_FOTO`), la guia (contrato aparte,
  `estilo.CONTRATO_JSON_GUIA_FOTO`), las reglas y la escalera.
- **Reglas**: `motores/reglas/reglas_foto.json`, aparte de `reglas.json`
  (`asvs actualizar` no sobrescribe este). En foto entran esas y NINGUNA de
  cartoon. En ilustracion se llama a `bloque_prompt` sin el argumento `modo`, a
  proposito: un `ESTUDIO_MOTORES` viejo no lo conoceria.
- **Escalera**: la general de foto (`encuadres.ESCALERA_FOTO_GENERAL`). Las 13
  cartas de consolas de EstadoPlay SALIERON del código con la Etapa Foto C
  (21-10-2026, «nada de un cliente metido en el código»): lo de cada negocio
  va en la ficha del negocio de su proyecto (`pasos/dominios.py`), que por
  ahora lleva reglas de foto y revisor, no cartas propias.
- **Pantalla**: «Tipo de imagen» en el bloque «Estilo grafico», al crear y en
  un estilo guardado (ahi cambiarlo es cambiar la fuente: rehace guia y
  laminas con las mismas imagenes; `fuenteParaServidor` manda solo
  `estilo_modo`).
- Medido en local con el CLI de verdad: la guia de foto sale con sus claves y
  `modo: "foto"`, y el grafismo se deduce «realista» (`p7.diseno_sugerido`).

- **Origen del preset**: `estilo_modo` solo se guarda si es "foto"
  (`presets_light.origen_de`). Un estilo de FOTO creado probando la rama no se
  puede volver a guardar con el codigo de `main` (no conoce `modo` ni
  `estilo_modo`): si se vuelve atras, esos estilos de prueba se borran.
- **Lo que queda abierto**: la clave del banco de moodboards
  (`moodboard.clave_de`) no mira el modo. Solo afecta al camino de video
  (fotogramas de YouTube), que el modo light ya no usa; si vuelve, los mismos
  fotogramas en ilustracion y en foto compartirian laminas.
- **De paso se arreglo un fallo de antes**: cambiar solo las «Indicaciones» de
  un estilo guardado daba 400 («falta el estilo gráfico») porque la pantalla
  manda la lista de imagenes vacia. Ahora vacia es «sin imagenes nuevas» y se
  quedan las de antes (`regenerar_preset_light`).

### Trampas de esta sesion

- **Un `.pyc` viejo dio una huella falsa.** Al probar que la huella cazaba un
  cambio, se cambio un `3` por un `2` en `encuadres.py` y se restauro en el
  mismo segundo: mismo tamano, mismo segundo, y Python siguio usando el `.pyc`
  del cambio. Si una prueba falla sin motivo despues de tocar y restaurar un
  fichero, borra `__pycache__`.
- En este sandbox no habia PyPI: `fastapi`, `websocket-client` y
  `annotated-doc` se sacaron de GitHub con `PYTHONPATH`, las fuentes de Windows
  se sustituyeron con `ESTUDIO_FUENTES` y el navegador fue Chromium con
  `--no-sandbox` en `ESTUDIO_EDGE`. `prueba_login` falla aqui porque el CLI de
  la sesion entra por token y no por suscripcion; en el VPS no aplica.

## 11. Gráficas en capas: la base (11-11-2026, rama `graficas-2-capas`)

Una pieza de Gráficas puede guardarse como **documento en capas** (versión 2):
láminas, y en cada una capas sueltas de texto, foto, logo o forma. Lo hace
`pasos/graficas_capas.py`; el editor de pantalla llega en `graficas-2-editor`.

- **La pieza de siempre no se toca.** Lo nuevo va en `capas.json`, `capas.png`
  y `capas.jpg`, al lado de `pieza.*`. `capas.json` apunta el `sello` del
  `pieza.json` del que salió: si alguien vuelve a guardar con el editor de
  antes, el sello cambia y la versión en capas deja de valer
  (`graficas.capas_vigentes`). Una pieza nacida en capas lleva una ficha mínima
  y una copia en `pieza.png`/`pieza.jpg` para que `main` la liste y la descargue.
- **Convertir** pinta la plantilla con colores «testigo» únicos para saber qué
  color del Kit usa cada parte (`html_de(..., _testigos=)`), quita un instante
  los giros para leer las cajas sin girar, y recorre los elementos en el orden
  en que el navegador los pinta (`_Convertidor.pintar_grupo`).

### Trampas de esta parte (las 112 combinaciones salieron iguales al final)

- **El navegador mide en 1/64 de píxel y redondea hacia abajo.** Con 4
  decimales en % una posición caía 1/64 a la izquierda y cambiaba el suavizado
  de las letras. Ahora: 6 decimales y + 0,002 px en cada posición.
- **Los bordes se redondean hacia abajo a píxeles enteros**: 7 px guardados
  como 0,648148 cqmin salían de 6. Se pintan con + 0,01 px.
- **La holgura del ancho de un texto** (para que se parta en las mismas líneas)
  es de 2/64 px y va hacia donde no mueve las letras (izquierda, centro,
  derecha). Con 0,1 px se movían los textos centrados y el punto de giro.
- **Un texto girado dentro de una caja girada** (el sello de la plantilla 7) no
  se suaviza igual que girado suelto aunque caiga en el mismo sitio: medido en
  aislado, 0,4 % de píxeles distintos. Por eso la comparación mira también la
  «diferencia visible» (`diferencia_visible`, que perdona el medio píxel de los
  bordes) y la prueba comprueba que caza un cambio de verdad.
- **Una casilla que corta lo que se sale** (plantilla 8 con un texto movido con
  el editor de antes): la capa se lleva su `recorte`, o se vería entera.
- **La foto se pinta con `object-fit` y `object-view-box`**, como las
  plantillas; `encaje()` hace la misma cuenta con posición y tamaño para la
  pantalla del editor (que puede no ser Chromium).

### Lo que cazaron las dos revisiones independientes (11-11)

- **Guardar sin pisar lo más nuevo.** Un doc en capas lleva `origen.sello`
  (el de `pieza.json`) y `origen.guardado` (el número del último guardado en
  capas, en `capas.sello.json`). `guardar` los compara bajo
  `graficas.cerrojo_pieza` justo antes de escribir y, si no cuadran, lanza
  `ErrorConflicto` (409): lo cazaba un guardado con el editor de antes, otra
  pestaña en capas o un guardado que llega mientras se pinta. Cada guardado
  estrena número; en una nacida, también sello (renueva la miniatura).
- **Una pieza nacida en capas** tiene una ficha mínima (plantilla 2 vacía). Si
  su versión en capas no se puede leer, `leer` da error: convertirla daría una
  plantilla vacía y guardarla borraría el diseño. El editor de antes no puede
  guardarla ni duplicarla. **Pero el `main` de antes de esta rama no sabe
  nada de esto**: si se vuelve a `main` y alguien abre una nacida con su editor
  y guarda, la deja vacía (el diseño queda solo en `capas.json`). No se vuelve
  a `main` con piezas nacidas en capas en uso.
- **La comparación también mira los textos** (cuáles hay y qué dicen): sin una
  marca de 4 letras la diferencia en píxeles no llegaba al tope.
- **Lo oculto con el editor de antes** se rescata con todo lo que cuelga de
  ello (los textos del sello) y en su sitio: las dos pasadas se casan por el
  índice del elemento, que no cambia al ocultar.
- **`capas.json` manda sobre la ficha pequeña** (una sola regla para todos: `graficas.capas_que_valen`) cuando su `origen.sello`
  coincide con el de la pieza (`graficas_capas._estado`): se escribe antes, así
  que si el proceso muere entre los dos, la pieza sigue abriéndose y
  guardándose con su número de verdad (3.ª revisión: una nacida se quedaba
  bloqueada para siempre).
- **El editor de antes no descarta en silencio una versión en capas**:
  `guardar_pieza` sobre una pieza con capas vigentes da error salvo con
  `descartar_capas: true` (decisión prudente del 11-11, a confirmar con el
  dueño en `graficas-2-editor`: la pantalla tendrá que ofrecer «Abrir en capas»
  o «Descartar la versión en capas»). También vuelve a comprobar la pieza
  dentro del cerrojo: un «Borrar» durante el pintado ya no la resucita.

## 12. Gráficas: el editor con capas (12-11-2026, rama `graficas-2-editor`)

El editor tipo Canva sobre el documento en capas de la sección 11. Vive en **sus
propios ficheros**, `web/graficas_editor.js` y `web/graficas_editor.css`, que
`app.js` carga al abrirlo (`cargarEditorCapas`): `index.html` los nombra en
`<body data-editor-js/-css>` y `_portada_sellada` les pone el sello, así que se
cachean como `app.js` (están en `ASSETS_SELLADOS`).

- **La pantalla pinta con el MISMO CSS que el servidor.** `nodoCapa` es un
  espejo de `graficas_capas._html_capa` (medidas en cqw/cqh/cqmin, las mismas
  holguras de 1/64 px); `prueba_graficas_editor` compara con Node 400 capas al
  azar, cadena a cadena, y el recorrido compara la pantalla a zoom 100 % con el
  PNG del servidor (0,15 % de lo visible, el suavizado de las letras). **Si
  cambias una cuenta de `_css_*` en Python, cámbiala también en el editor**:
  la suite lo canta. La foto va con `encaje()` (posición y tamaño), no con
  `object-view-box`, porque la pantalla puede no ser Chromium.
- **Las letras las sirve el Studio** (`/api/graficas/tipografia/<fichero>`,
  solo nombres de `graficas.FUENTES`) y el editor las registra como «ce-<familia>»
  con `FontFace`: así no se mezclan con la Inter o la Space Grotesk de la
  interfaz. Imágenes, logo y versión anterior se piden con la cabecera de las
  claves y se pintan como `data:` (la CSP no deja `blob:` en `<img>`).
- **El historial no guarda el `origen`** (sello y número del último guardado):
  deshacer hasta antes de un guardado no puede traer un sello viejo, o el
  siguiente «Guardar» daría un 409 sin motivo. El `origen` vive aparte
  (`ED.origen`) y se pone al enviar (`docParaEnviar`).
- **«Volver a montar»** (`graficas_capas.montar`, `POST /capas/montar`) convierte
  la plantilla en el tamaño de ahora con los textos de la pieza (enteros, con
  sus saltos), la primera foto y su encuadre, los colores propios (#RRGGBB) de
  cada campo y todo lo añadido encima. Un color del Kit toma el de la plantilla
  nueva (el que se lee sobre su fondo). Si la plantilla no tiene foto, la foto
  queda abajo y oculta. Las demás láminas y el sello no cambian. No escribe.
- **La vista final** (`POST /capas/vista`) devuelve también `lineas` (cuántas
  ocupa cada texto, por id de capa): el editor avisa si en pantalla salen otras.
- **Una pieza de antes solo se abre en capas si `comparar` dice «igual»**; si
  no, se queda con el editor de siempre y no se toca. Lo que ya está en capas
  (o nació en capas) se abre siempre con este editor, también al duplicar: así
  el editor de antes nunca llega a la situación de `descartar_capas`, y no hay
  botón para descartar (la versión de antes se ve con «Ver la versión
  anterior», `fichero.<ext>?antes=1`).
- **Trampas de la pantalla:** el escenario captura el puntero al pulsar, así
  que el doble clic le llega a él (se busca la capa por el punto,
  `elementsFromPoint`); repintar el recuadro o la lista entre los dos clics de
  un doble clic hace que el navegador no lo avise (por eso soltar sin mover no
  repinta y elegir en la lista solo cambia clases, `marcarLista`); y el doble
  toque del iPhone se detecta a mano en `alPulsar`.

### Lo que cazó el árbitro (12-11, 1.ª vuelta) y cómo quedó

- **Guardar marca como guardado lo ENVIADO** (`enviada = firmaDoc()` antes de
  esperar), no lo que haya al volver: lo añadido mientras el servidor pinta
  sigue «sin guardar» y pide confirmar al cerrar.
- **`montar` nunca corta en silencio**: si con la plantilla no cabe todo
  (MAX_CAPAS), da error con cuántas sobran. Antes lo añadido iba al final y era
  lo que se perdía.
- **Repintar no quita el texto que se escribe** (`pintarTodo` repinta
  alrededor del nodo con el foco): quitarlo disparaba su «blur», acababa la
  edición y las teclas siguientes iban a los atajos (Retroceso borraba la capa).
- **Las teclas del editor no llegan a los atajos del Studio**: se paran en
  `#editor-capas` al subir, y las de fuera en el oyente de captura.
- **Abrir dos veces seguidas**: `ABRIENDO_CAPAS` en app.js, y cada espera
  del editor comprueba que sigue siendo el mismo (`ED === yo`).
- **«Volver a montar» no pisa lo que cambies mientras el servidor monta** y
  avisa de los textos de muestra que ha puesto en campos nuevos.
- Menores: Ctrl+V copia como «Duplicar» (con su recorte y el tope de fotos);
  Escape al renombrar no guarda; Supr no borra lo bloqueado; cerrar quita todos
  los oyentes; las letras se registran una vez por página.


## 13. Gráficas: carruseles e historias (19-11-2026, rama `graficas-3-carrusel`)

Una pieza en capas puede tener de 1 a 20 láminas. Lo que no se ve leyendo el
código:

- **Una pieza de UNA lámina sale igual que antes**: el PNG y el JPG, byte a
  byte (comprobado por el árbitro guardando con `main` y con la rama). Su
  `capas.json` puede llevar además `origen.envio` y el `id` de la lámina, que
  `main` no mira. Todo lo nuevo
  del documento es opcional y solo se escribe si está: en la lámina `id`,
  `tipo`, `familia` y `alt`; en la capa `enlace`, `salvo` (primera, ultima,
  pdf) y `solo_horizontal`. `{n}/{total}` solo se sustituye con más de una
  lámina. Los ids de lámina son `l1..ln` y deterministas (con ids al azar, «las
  otras láminas no se tocan» fallaba al comparar).
- **«En todas» son copias enlazadas**, no una capa compartida: cada lámina
  lleva su copia con el mismo `enlace`, y el editor (`sincronizarEnlaces`, en
  cada `commit`) copia a las demás lo que cambió salvo `id`, `oculto` y
  `enlace`. Volver a una versión de `main` sin esta rama pierde los enlaces
  (quedan como capas sueltas) y enseña `{n}/{total}` tal cual: no rompe nada.
- **Guardar más de una lámina es un trabajo** (202 con `{trabajo, total}` y
  `GET /capas/trabajo/{tid}`): se pinta por láminas, cede el turno cada 5 y
  reutiliza las que no cambiaron por su huella (sha de `PINTOR` + lo que falta
  + el HTML). Medido en 2 núcleos (19-11): 20
  láminas nuevas con 4 fotos cada una, unos 17-18 s; volver a guardar con una
  cambiada, menos de 2 s. **Si cambias cómo se pinta, sube `PINTOR`** o se servirán
  láminas viejas. Ficheros: `capas_<guardado>/NN.png|jpg|pdf.jpg` y
  `huellas.json`; `capas.png` es la lámina 1. Solo se guardan las huellas: el
  HTML de cada lámina (con sus fotos en base64) se arma justo antes de
  pintarla; tenerlos todos a la vez eran 600 MB–1,7 GB con 20 láminas de 8
  fotos (árbitro del 24-11). Si el editor se cierra, el trabajo sigue en el
  servidor; si se reabre antes de que acabe, abre lo de antes y «Guardar» da
  el 409 «ya se está guardando». Con la red cortada, tras 8 fallos el editor
  mira si lo suyo se guardó por `origen.envio`; en una pieza NUEVA no puede, y
  avisa de mirar la lista antes de volver a guardar (si no, nacería dos veces).
- **Descargas** (ZIP, PDF de LinkedIn y una lámina, `/lamina/{n}.{ext}`,
  que hoy no usa ninguna pantalla) se leen bajo `cerrojo_pieza`. El número de
  láminas sale de la ficha pequeña o, si no lo trae (la escribió `main`, o se
  cortó un guardado), de `capas.json` (`graficas._con_laminas`). Si falta la
  carpeta de láminas de ese guardado (un carrusel guardado otra vez con
  `main`), dan 409 y la tarjeta ofrece «Preparar las láminas», que vuelve a
  guardar como trabajo. El texto alternativo vacío sale de los textos de la
  lámina (`alt_de_textos`). El PDF mete los JPG tal cual (DCTDecode, sin
  recomprimir) y el título en UTF-16.
- **Las familias** (`pasos/graficas_carrusel.py`): cada plantilla es una
  familia; su portada es la plantilla (`C.montar` con `textos_de_portada`) y
  las láminas de dentro salen de `_componer` (7 tipos, vertical y horizontal;
  en horizontal solo `TIPOS_HORIZONTAL`). Los textos decorativos (comillas,
  números grandes) llevan rol `deco` para que «Montar esta lámina» no los
  duplique. Los colores salen del Kit por contraste (`_acento_sobre`); lo «en
  todas» busca un color que se lea en el fondo Y en el alterno
  (`_legible_en_todos`); si no hay, no sale en el cierre (`salvo` += ultima).
- **La calidad de las familias está medida**, no mirada:
  `prueba_graficas_carrusel` pinta más de 500 láminas (14 familias × 8 tipos ×
  formatos × 3 Kits, uno oscuro y uno de poco contraste) y mide en Chromium que
  ningún texto se salga (tolerancia 0,12 del tamaño de letra: la tinta de Anton
  sobresale de su caja), que nada pise a otro texto ni cruce un adorno, el
  contraste y la letra mínima. Si añades un adorno o un tipo, entra solo ahí.
- **Partir un texto** es determinista (sin IA): primer párrafo, portada;
  viñetas, lista (más de 5, en varias); una cifra corta, dato; lo demás,
  puntos 01, 02…; el último, cierre. En horizontal las listas van como punto.

### La portada al cambiar de familia y «Este fondo a todas» (24/25-11, `carrusel-portada` y `carrusel-cierre`)

Salió al probar el carrusel en el servidor. Lo que hay que saber antes de
«arreglarlo»:

- **Los textos ocultos de la portada son a propósito.** Con «Montar esta
  lámina» o «… y todas con esta familia», la portada llama a
  `graficas_capas.montar(..., ocultar_sin_sitio=True)`: los campos que la
  plantilla nueva no usa (el apoyo en la 10, la marca o la llamada en otras)
  se quedan, pero ocultos. Antes se quedaban encima donde estaban y pisaban
  a los de la plantilla (el apoyo sobre el botón de la 10). Si se vuelve a
  una familia que sí los usa, salen otra vez. Por defecto (`False`, las
  piezas de una lámina) `montar` hace lo de siempre, byte a byte.
- **La Testimonio (9) y Pasos (12) cambian el nombre de los textos**
  (`graficas_carrusel._textos_que_faltan`): a la 9, el titular pasa a la cita
  y el apoyo al autor; desde la 9, al revés; en la 12, los tres pasos son los
  titulares de las láminas que siguen. Un campo oculto toma el texto que se
  ve con otro nombre (si cambiaste la cita en la 9, al volver el titular es
  la cita nueva). Sin esto, de la 1 a la 9 la portada salía vacía.
- **La nota no lee lo oculto** al buscar el titular, y avisa de los textos
  ocultos que no se ven en ninguna lámina. No cuenta como «de muestra» el
  número de un punto, las etiquetas «Antes»/«Después» ni «Guárdalo y
  compártelo»; el cierre recién partido SÍ sale como muestra, a propósito.
- **«Este fondo a todas» se salta las láminas cuyo fondo tapa otra capa**
  (`fondoTapado` y `tapaTodo` en `web/graficas_editor.js`): las 14 portadas
  de plantilla llevan encima del «Fondo» una capa a sangre (el degradado, la
  foto o su bloque de color cuando no hay foto, que también tapa), así que
  el fondo nuevo no se vería. Cuenta lo que de verdad se pinta en esa lámina
  (no lo «Menos en la primera/última» ni lo «Solo en el carrusel» en
  historias) y las capas giradas, en píxeles. El aviso
  (`avisoFondoATodas`) dice exactamente dónde se ve, dónde no y por qué.
  `prueba_graficas_carrusel` lo compara con lo pintado: cambiar el color del
  fondo no cambia el PNG ⇔ el editor lo da por tapado.

## 14. Gráficas: una versión para cada red (22-12-2026, rama `graficas-6-redes`)

- **Qué hay:** `pasos/graficas_redes.py` (sitios, adaptar, revisar, estados, ZIP),
  `pasos/graficas_mis_plantillas.py` («Tus plantillas») y `web/graficas_redes.js`/`.css`
  (la pantalla, que se carga con el editor). Todo sin IA y sin coste.
- **Los 8 tamaños de siempre no se tocan.** Los nuevos (`red_portada`, `red_tiktok`,
  `red_miniatura`, `red_comunidad`) van en `graficas.FORMATOS_RED`, aparte, y lo que
  cambia en una plantilla para ellos va condicionado a esos tamaños. Se comparó con
  `main` el HTML de 16 estilos × 8 tamaños × 2 Kits × textos × foto y las láminas del
  carrusel: 4.640 combinaciones, 0 diferencias. Si tocas una plantilla, repítelo.
- **Una versión es una pieza en capas normal** con `origen.red` (a qué original
  pertenece y las huellas de cuando se hizo). Lo pone solo el servidor: lo que mande
  el navegador en `origen.red` se ignora. Su tamaño no se cambia.
- **Los estados se calculan al leer**, comparando huellas (la original y el Kit de
  hoy contra los de cuando se hizo): nunca se guardan. «Retocada» es que la huella de
  la versión ya no es la suya; una retocada no se rehace si no se pide (`rehacer`).
- **`redes.json`** (en la carpeta de la original) guarda qué sitios se marcaron. Lo
  que une una versión es su `origen.red`: si `redes.json` falta o no se lee, se agrupan
  igual. Una gráfica sin versiones ni `redes.json` se lista como siempre.
- **Nada se pisa por una carrera:** el sello de la versión se lee antes de componer,
  así que si se retoca mientras se actualiza, se salta y se dice; y «Mantener la mía»
  manda la huella de la original que se estaba viendo (409 si ya es otra).
  «Rehacer» manda el sello de la versión que se veía (`vistos`): si ya es otro, no se toca.
- **El PNG de la original también puede ser de otro Kit**: al pintar se apunta `con`
  (`G.huella_kit`: colores, letras y, si lleva logo, el contenido de sus ficheros). En
  las guardadas antes manda la fecha del Kit. `original_antigua` lo dice en la pantalla y
  «Actualizar» la vuelve a pintar (`original: true`), sin cambiar su diseño.
- **Cerrar la pantalla no para el trabajo**: sigue en el servidor y, al volver a
  abrirla, `GET …/redes` trae `trabajo` y la barra se retoma. Reiniciar el servicio
  sí lo corta; lo que ya estaba hecho se queda.
- **La comprobación mide la tinta de la letra**, no su renglón: con Anton el renglón
  es mucho más alto que la letra y daba «se pisan» sin pisarse.
- **Las zonas de cada red** tienen fecha (22-12-2026) y fuente en el plan. TikTok no
  las publica: son las más prudentes que se encontraron. Si una app cambia, se tocan
  `zT/zR/zB/zL`, `evita` y `CORTES` en `graficas.py`; las versiones ya hechas no
  cambian solas.

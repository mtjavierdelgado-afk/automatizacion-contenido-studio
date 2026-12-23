# La API

Todo lo que sirve `app.py`, sacado del propio código: ruta, verbo y la primera
frase del docstring de cada endpoint. **Este fichero no se escribe a mano**: lo
escribe `generar_api.py`, y `prueba_api.py` comprueba que no se quede viejo.

Reglas que valen para toda la API y no se repiten en cada fila:

- **Un endpoint por cosa que sabe hacer el núcleo.** La pantalla no calcula
  estado: lo pide. Ver [README.md](../README.md).
- **Los errores hablan castellano.** `ErrorApi(codigo, "frase")` sale como
  `{"error": {...}}` con la frase que lee una persona y el detalle técnico
  aparte.
- **Nada bloquea.** Lo que tarda devuelve `202` con `trabajo_id`, y el progreso
  se sigue por `GET /api/trabajos/{tid}` o por el `eventos` que devuelve.
- **Editar es decidir.** No hay endpoint de «guardar y confirmar»: `PUT` guarda,
  y pasar de paso es aprobar.


## Proyectos y papelera

| | Ruta | Qué hace |
|---|---|---|
| `GET` | `/api/proyectos` | Proyectos disponibles, del mas reciente al mas antiguo. |
| `POST` | `/api/proyectos` | Crea un proyecto nuevo a partir de {"nombre"}. |
| `GET` | `/api/proyectos/_resumen` | Por dónde va cada vídeo, para su tarjeta en Tus proyectos (rediseño de |
| `DELETE` | `/api/proyectos/papelera` | Vacia la papelera entera. Tampoco tiene vuelta atras. |
| `GET` | `/api/proyectos/papelera` | Proyectos apartados, del mas recientemente apartado al mas antiguo. |
| `DELETE` | `/api/proyectos/papelera/{carpeta}` | Borra DE VERDAD un proyecto apartado. No hay vuelta atras. |
| `GET` | `/api/proyectos/papelera/{carpeta}` | Que hay dentro de un proyecto apartado, para poder decir que se pierde. |
| `POST` | `/api/proyectos/papelera/{carpeta}/restaurar` | Devuelve a su sitio un proyecto apartado. |
| `DELETE` | `/api/proyectos/{pid}` | Mueve el proyecto a la papelera. No borra nada. |
| `GET` | `/api/proyectos/{pid}` | Estado del proyecto: los ocho pasos, sus params, versiones y trabajos. |
| `PUT` | `/api/proyectos/{pid}` | Cambia el nombre VISIBLE del proyecto. -> la ficha. |
| `GET` | `/api/proyectos/{pid}/diagramas` | — |
| `PUT` | `/api/proyectos/{pid}/diagramas` | {diagramas: modo | null}: cuanto se explica dibujando en ESTE video. |
| `POST` | `/api/proyectos/{pid}/duplicar` | Copia un proyecto entero con lo que tiene puesto HOY. -> el nuevo. |
| `POST` | `/api/proyectos/{pid}/elementos/aplicar` | Pone los elementos de varios planos de una vez: {planos: {sid: [...]}, |
| `POST` | `/api/proyectos/{pid}/elementos/proponer` | Claude propone elementos para el video (o para {planos: [sid]}) con la |
| `GET` | `/api/proyectos/{pid}/elementos/proponer/{rid}` | Como va la propuesta de elementos, y cual es al terminar. |
| `POST` | `/api/proyectos/{pid}/escenas/{sid}/vale` | «Este dibujo me vale para lo que dice ahora». -> {ok} |
| `GET` | `/api/proyectos/{pid}/espacio_fijo` | El espacio fijo guardado del video ({} si no tiene) y los planos que cambiarian. |
| `POST` | `/api/proyectos/{pid}/espacio_fijo/aplicar` | Guarda el espacio fijo de un video hecho y ajusta su catalogo. No dibuja nada. |
| `GET` | `/api/proyectos/{pid}/espacio_fijo/imagen` | La imagen de referencia del espacio fijo de este video. |
| `POST` | `/api/proyectos/{pid}/espacio_fijo/rehacer` | Rehace SOLO los planos pedidos de los que cambian con el espacio fijo (se paga). |
| `GET` | `/api/proyectos/{pid}/explicadas` | {foto, planos: {sid: {...}}, candidatos: [sid], maximo}: lo que sale en |
| `POST` | `/api/proyectos/{pid}/explicadas/aplicar` | {planos: {sid: [trazos]}}: pone los trazos de esos planos (una lista |
| `POST` | `/api/proyectos/{pid}/explicadas/proponer` | Claude mira las fotos de los planos que dicen una medida (o {planos}) |
| `GET` | `/api/proyectos/{pid}/explicadas/proponer/{rid}` | — |
| `POST` | `/api/proyectos/{pid}/exportar` | Prepara el vídeo, o una parte, para descargar (gratis, no toca el proyecto). |
| `GET` | `/api/proyectos/{pid}/exportes/{ruta:path}` | Un fichero preparado por /exportar, para descargar con su nombre. |
| `POST` | `/api/proyectos/{pid}/feedback` | Feedback general o sobre una unidad; rehace SOLO lo que apunta. |
| `GET` | `/api/proyectos/{pid}/lleva` | Lo que lleva este video: voz, subtitulos, musica y efectos. |
| `PUT` | `/api/proyectos/{pid}/lleva` | Enciende o apaga lo que lleva el video. Rehace solo el montaje, nunca imagenes. |
| `GET` | `/api/proyectos/{pid}/logo` | El logo de este video y donde va, o null si no lleva. |
| `POST` | `/api/proyectos/{pid}/logo` | Sube el logo (PNG con transparencia, mejor) y lo pone arriba a la derecha. |
| `PUT` | `/api/proyectos/{pid}/logo` | Donde va y como: {posicion?, tamano? (0,04-0,4), opacidad?} o {quitar: true}. |
| `GET` | `/api/proyectos/{pid}/logo/imagen` | — |
| `PUT` | `/api/proyectos/{pid}/musica/animo` | Rehace la música AUTOMÁTICA con un ánimo para todo el vídeo, y remezcla. |
| `GET` | `/api/proyectos/{pid}/musica/presencia` | Cuánto se oye la música bajo la voz en este vídeo, y los niveles que hay. |
| `PUT` | `/api/proyectos/{pid}/musica/presencia` | Fija cuánto se oye la música y, si el vídeo ya está montado, lo REMONTA. |
| `POST` | `/api/proyectos/{pid}/ortografia/aplicar` | Pone los subtitulos corregidos: {cambios: {plano: texto}}. |
| `POST` | `/api/proyectos/{pid}/ortografia/descartar` | Lo que se deja SIN marcar al aplicar: {rid, ids: [...]}. Esos textos se |
| `POST` | `/api/proyectos/{pid}/ortografia/revisar` | Revisa la ortografia de {fuente: "subtitulos"} (los del video) o de |
| `GET` | `/api/proyectos/{pid}/ortografia/{rid}` | Como va la revision de ortografia, y lo que propone al terminar. |
| `GET` | `/api/proyectos/{pid}/otro_idioma` | Lo que hace falta para elegir: idiomas, de qué idioma sale, avisos y, con |
| `POST` | `/api/proyectos/{pid}/otro_idioma` | {idioma, voz_id?, nombre?, confirmado: true} -> el trabajo que lo hace. |
| `POST` | `/api/proyectos/{pid}/planos/describir` | Pide a Claude, en un hilo, la descripción en español de los planos que |
| `GET` | `/api/proyectos/{pid}/planos/descripciones` | Lo que se pidió dibujar en cada plano, en español. -> la ficha |
| `POST` | `/api/proyectos/{pid}/planos/devolver` | Deshace «Quitar esta imagen». {narracion: lo que decía la imagen quitada} |
| `GET` | `/api/proyectos/{pid}/planos/elementos` | {planos: {sid: [elementos]}, no_aplica, tipos, entradas, intensidades, |
| `POST` | `/api/proyectos/{pid}/planos/insertadas/deshacer` | Quita una imagen insertada: el plano del que salió recupera toda su voz, |
| `GET` | `/api/proyectos/{pid}/planos/insertar` | Cómo va la última imagen insertada y lo que cuesta una. -> {estado, |
| `GET` | `/api/proyectos/{pid}/planos/montaje` | {video, planos: {sid: {movimiento?, profundidad?}}, no_aplica, niveles, profundidad} |
| `GET` | `/api/proyectos/{pid}/planos/prompts` | Los prompts de cada plano tal como los recibiria el generador, sin pagar |
| `PUT` | `/api/proyectos/{pid}/planos/{sid}/elementos` | {elementos: [...]} de UN plano (vacia, los quita). Deja pendientes ese |
| `POST` | `/api/proyectos/{pid}/planos/{sid}/elementos/nota-ia` | LA OTRA OPCION (se paga al aplicarla): una nota de imagen que pide |
| `POST` | `/api/proyectos/{pid}/planos/{sid}/elementos/vista` | La imagen del plano con sus elementos encima, quietos (todos a la vez), |
| `POST` | `/api/proyectos/{pid}/planos/{sid}/explicadas/vista` | El plano como saldra quieto en el video, con {elementos?} (sin ellos, |
| `POST` | `/api/proyectos/{pid}/planos/{sid}/insertar` | Inserta una imagen nueva en `sid`. {palabra, que, usd} |
| `PUT` | `/api/proyectos/{pid}/planos/{sid}/montaje` | {movimiento?: quieto|sobrio|vivo|dinamico|null, profundidad?: true|false|null} |
| `POST` | `/api/proyectos/{pid}/planos/{sid}/quitar` | Quita la imagen `sid`: su voz pasa a la de antes o a la de después. |
| `POST` | `/api/proyectos/{pid}/presets-canal/{preset_id}/aplicar` | Copia los valores del preset a los params de los pasos que toque. |
| `GET` | `/api/proyectos/{pid}/previsualizacion` | Las piezas para ver el video sin montarlo. -> {escenas, audio, ...} |
| `PUT` | `/api/proyectos/{pid}/redactor` | Guarda el prompt escrito de cada plano. Un prompt vacío lo quita. |
| `POST` | `/api/proyectos/{pid}/redactor/proponer` | Escribe el prompt de cada plano, con TODOS los planos delante de una vez. |
| `POST` | `/api/proyectos/{pid}/reparar-estilo` | Repunta las imagenes de estilo perdidas a las que SI estan. No regenera. |
| `GET` | `/api/proyectos/{pid}/repaso` | Las notas escritas sobre el vídeo montado, con los cortes para anclarlas. |
| `POST` | `/api/proyectos/{pid}/repaso` | Una nota nueva, anclada al segundo en el que se pausó. |
| `POST` | `/api/proyectos/{pid}/repaso/aplicar` | Aplica las notas del repaso y vuelve a generar SOLO lo que cambian. |
| `POST` | `/api/proyectos/{pid}/repaso/imagenes` | Las imágenes de referencia que acompañan a una nota. |
| `GET` | `/api/proyectos/{pid}/repaso/imagenes/{nombre}` | Una imagen de referencia de una nota. |
| `DELETE` | `/api/proyectos/{pid}/repaso/{nid}` | Quita una nota del repaso. |
| `PUT` | `/api/proyectos/{pid}/repaso/{nid}` | Cambia el texto, el instante o las imágenes de una nota. |
| `POST` | `/api/proyectos/{pid}/repaso/{nid}/sin-marcas` | Propone la nota reescrita sin marcas ni personajes: NO la guarda. |
| `GET` | `/api/proyectos/{pid}/subtitulos` | Como son los subtitulos de este video, y si son los del estilo. |
| `PUT` | `/api/proyectos/{pid}/subtitulos` | {tam?, caja? ("auto" o 0-1), diseno?, color? ("#rrggbb" o ""), |
| `POST` | `/api/proyectos/{pid}/subtitulos/aplicar` | Rehace las capas de texto y vuelve a montar el video. Ni una imagen. |
| `POST` | `/api/proyectos/{pid}/subtitulos/rehacer` | Rehace los subtitulos (y monta) de un video cuya voz llego con las |
| `GET` | `/api/proyectos/{pid}/subtitulos/rotos` | {planos}: cuantos planos tienen los subtitulos dibujados con las tildes |
| `GET` | `/api/proyectos/{pid}/tipo_relato` | El tipo de relato del video: el guardado, el que rige, las bases y los planos que cambian. |
| `POST` | `/api/proyectos/{pid}/tipo_relato/aplicar` | Guarda el tipo de relato de un video (hecho o no). No dibuja nada. |
| `POST` | `/api/proyectos/{pid}/tipo_relato/base/aprobar` | {sitio?, estado?, aprobada: true|false}: aprueba (o retira) la imagen base del |
| `POST` | `/api/proyectos/{pid}/tipo_relato/base/generar` | Genera la imagen base del sitio, o con {estado} la de ese estado (SE PAGA una |
| `GET` | `/api/proyectos/{pid}/tipo_relato/base/imagen` | La imagen base (aprobada o no) de un sitio del video, o la de un estado. |
| `POST` | `/api/proyectos/{pid}/tipo_relato/base/usar_subida` | La imagen subida del espacio fijo pasa a ser la base, aprobada (gratis). |
| `POST` | `/api/proyectos/{pid}/tipo_relato/cambios` | En «un espacio que cambia», Claude escribe el cambio de cada tramo (solo texto). |
| `POST` | `/api/proyectos/{pid}/tipo_relato/estado/editar` | Reescribe en ESPAÑOL el cambio de un estado. {estado, es} |
| `POST` | `/api/proyectos/{pid}/tipo_relato/rehacer` | Rehace SOLO los planos pedidos de los que cambian con el tipo de relato (se paga). |
| `POST` | `/api/proyectos/{pid}/tipo_relato/traducir` | Traduce al español lo que falte (cada cambio y `inicial`). {auto?: bool} |

## Pasos: estado, params y ejecución

| | Ruta | Qué hace |
|---|---|---|
| `GET` | `/api/proyectos/{pid}/pasos` | Resumen del DAG con el estado de cada paso. |
| `GET` | `/api/proyectos/{pid}/pasos/{paso}` | Detalle de un paso: params, salidas, unidades y versiones. |
| `POST` | `/api/proyectos/{pid}/pasos/{paso}/ejecutar` | Lanza el paso en segundo plano y devuelve el id del trabajo. |
| `PUT` | `/api/proyectos/{pid}/pasos/{paso}/params` | Actualiza los parametros del paso; la obsolescencia cae en cascada sola. |
| `POST` | `/api/proyectos/{pid}/pasos/{paso}/revertir` | Activa una version anterior del paso; nada se borra. |
| `GET` | `/api/proyectos/{pid}/pasos/{paso}/versiones` | Historico de versiones del paso. |

## Trabajos en marcha

| | Ruta | Qué hace |
|---|---|---|
| `GET` | `/api/trabajos` | Trabajos conocidos, opcionalmente de un solo proyecto. |
| `GET` | `/api/trabajos/{tid}` | Estado y progreso de un trabajo. |
| `POST` | `/api/trabajos/{tid}/cancelar` | Pide la cancelacion cooperativa de un trabajo. |
| `GET` | `/api/trabajos/{tid}/eventos` | Progreso del trabajo en vivo por Server-Sent Events. |

## Recetas y pestañas

| | Ruta | Qué hace |
|---|---|---|
| `GET` | `/api/proyectos/{pid}/generar` | Lo que va a hacer, cuanto tarda y cuanto cuesta. NO lanza nada. |
| `POST` | `/api/proyectos/{pid}/generar` | Recorre varias pestanas seguidas, en orden, en UN trabajo. |
| `GET` | `/api/proyectos/{pid}/pestanas/{pestana}` | Que le falta a esta pestana para estar terminada. |
| `POST` | `/api/proyectos/{pid}/pestanas/{pestana}/generar` | Un boton: hace todo lo de esta pestana, en orden y en paralelo lo que se pueda. |
| `GET` | `/api/recetas` | El catalogo de tareas por pestana y las recetas guardadas. |
| `POST` | `/api/recetas` | — |
| `DELETE` | `/api/recetas/{rid}` | — |

## Coste y bitácora

| | Ruta | Qué hace |
|---|---|---|
| `GET` | `/api/coste/global` | Agregado de todos los videos, con el desglose de cada uno. |
| `GET` | `/api/coste/tarifas` | Tabla de tarifas. Vive en un unico sitio: estudio/tarifas.json. |
| `PUT` | `/api/coste/tarifas` | Actualiza tarifas.json. Sirve para rellenar el precio por caracter. |
| `GET` | `/api/proyectos/{pid}/bitacora` | Historial estructurado del proyecto. |
| `GET` | `/api/proyectos/{pid}/bitacora/llm` | Historial en texto navegable, pensado para darselo a un LLM. |
| `GET` | `/api/proyectos/{pid}/coste` | Total del video, desglosado por proveedor, con la linea de cabecera. |
| `GET` | `/api/proyectos/{pid}/coste/detalle` | EL COSTE DE UN VIDEO, TODO Y DESGLOSADO (11-10-2026). |
| `GET` | `/api/proyectos/{pid}/coste/eventos` | Detalle de cada consumo, filtrable por proveedor, paso y unidad. |
| `GET` | `/api/proyectos/{pid}/coste/flujo` | Coste en vivo por SSE, para que la cabecera se mueva mientras corre un paso. |
| `GET` | `/api/proyectos/{pid}/coste/por-paso` | Desglose por paso del pipeline: que fase se come el presupuesto. |
| `PUT` | `/api/proyectos/{pid}/coste/presupuesto` | Fija el presupuesto en dolares del video (null para quitarlo). |

## Origen y guion

| | Ruta | Qué hace |
|---|---|---|
| `GET` | `/api/proyectos/{pid}/guion/bloques` | El orden de los bloques de ahora y lo que costaria regrabar lo cambiado. |
| `POST` | `/api/proyectos/{pid}/guion/bloques` | Un bloque nuevo: {texto, donde: antes|despues|principio|final, ancla}. |
| `POST` | `/api/proyectos/{pid}/guion/bloques/reescribir` | Reescribe unos bloques del guion con una frase. Sin tocar el audio. |
| `DELETE` | `/api/proyectos/{pid}/guion/bloques/{bid}` | Quita un bloque AÑADIDO a mano. Los del guion original no se quitan. |
| `POST` | `/api/proyectos/{pid}/guion/bloques/{bid}/partir` | Parte un bloque: {trozos: [texto, texto, ...]}. El primero se queda en el. |
| `POST` | `/api/proyectos/{pid}/guion/pausas/quitar` | Quita las pausas largas de unos bloques: {bloques: [ids]} o {sobrantes: true}. |
| `GET` | `/api/proyectos/{pid}/guion_visual` | Qué dibujan las imágenes de un vídeo, su guion visual y lo que hay que revisar. |
| `PUT` | `/api/proyectos/{pid}/guion_visual` | {planos: [{bloque, visual, camara?, estado?, personajes?}]}: el guion visual |
| `POST` | `/api/proyectos/{pid}/guion_visual/aprobar` | {aprobado: true|false}. Aprobar lanza también la comprobación contra lo |
| `PUT` | `/api/proyectos/{pid}/guion_visual/modo` | {imagenes: "guion" | "voz" | null}: qué dibujan las imágenes de ESTE vídeo. |
| `POST` | `/api/proyectos/{pid}/guion_visual/proponer` | Claude escribe el guion visual leyendo el guion entero (solo texto, no se |

## Voz

| | Ruta | Qué hace |
|---|---|---|
| `POST` | `/api/proyectos/{pid}/voz/describir` | Describe como quieres que suene y devuelve voz y mandos propuestos. |
| `POST` | `/api/proyectos/{pid}/voz/previsualizar` | Sintetiza unos segundos con estos mandos de voz para escucharlos. |
| `POST` | `/api/proyectos/{pid}/voz/secciones/{seccion_id}/regrabar` | Regraba una seccion de la toma, con microcambio si se pide. |
| `GET` | `/api/voces` | Catalogo de voces de Cartesia, sin atarlo a ningun proyecto. |
| `POST` | `/api/voces/muestra` | Doce segundos de una voz del catalogo, sin estilo ni proyecto. |
| `GET` | `/api/voces/muestra/{nombre}` | El wav de una muestra ya sintetizada. |

## Catálogo, escenarios y piezas

| | Ruta | Qué hace |
|---|---|---|
| `GET` | `/api/proyectos/{pid}/assets/hechos` | Los planos que hay generados AHORA en la carpeta de trabajo. |
| `GET` | `/api/proyectos/{pid}/catalogo` | El catalogo APROBADO que hay guardado en los params de assets. |
| `PUT` | `/api/proyectos/{pid}/catalogo` | Guarda el catalogo aprobado en los params de assets. |
| `POST` | `/api/proyectos/{pid}/catalogo/proponer` | Lee el guion ENTERO y propone quien sale, donde y con que tono. |
| `GET` | `/api/proyectos/{pid}/conservacion` | Que se puede mantener del video, sin llamar a nadie y sin gastar. |
| `POST` | `/api/proyectos/{pid}/conservacion/analizar` | Pregunta por los planos dudosos y devuelve el plan definitivo. |
| `POST` | `/api/proyectos/{pid}/conservacion/aplicar` | Conserva lo que se puede conservar y marca el resto para rehacer. |
| `POST` | `/api/proyectos/{pid}/escenarios` | Un clic: deduce del guion quien sale y donde ocurre. |

## Estilo y moodboard

| | Ruta | Qué hace |
|---|---|---|
| `GET` | `/api/moodboard/{clave}/{origen}/{archivo}` | Sirve una lamina del banco de moodboards, que vive fuera de los proyectos. |
| `PUT` | `/api/proyectos/{pid}/estilo` | PASA EL VIDEO A OTRO ESTILO: {estilo, partes: [...]} (19-10-2026). |
| `GET` | `/api/proyectos/{pid}/estilo/cambios` | Que tiene el estilo del video que el video no tiene, por partes, y lo que |
| `POST` | `/api/proyectos/{pid}/estilo/guia` | Escribe la guia de estilo mirando los fotogramas elegidos. |
| `PUT` | `/api/proyectos/{pid}/estilo/seleccion` | Guarda las imagenes de estilo elegidas en los params de assets. |
| `POST` | `/api/proyectos/{pid}/estilo/traer` | Trae al video las partes elegidas del estilo: {partes: [estilo, tono, |
| `GET` | `/api/proyectos/{pid}/moodboard` | Las referencias de estilo dibujadas a proposito para este estilo. |
| `POST` | `/api/proyectos/{pid}/moodboard` | Dibuja las laminas de estilo. Quedan PROPUESTAS hasta que alguien las mira. |
| `POST` | `/api/proyectos/{pid}/moodboard/aprobar` | Mete el moodboard en el banco del canal. Es la decision de una persona. |

## Grafismo: subtítulos y cartelas

| | Ruta | Qué hace |
|---|---|---|
| `GET` | `/api/proyectos/{pid}/callouts/diseno` | Sets de diseno, el elegido y el que sugiere la guia de estilo del video. |
| `PUT` | `/api/proyectos/{pid}/callouts/plan` | Guarda el GRAFISMO del video en los params de callouts. |
| `GET` | `/api/proyectos/{pid}/callouts/vista` | La capa de ESE plano, dibujada ahora con el código de p7. |
| `GET` | `/api/proyectos/{pid}/cartelas` | Las plantillas de cartela con su muestra dibujada, y el plan guardado. |
| `PUT` | `/api/proyectos/{pid}/cartelas` | Guarda que planos son cartela (POR UNIDAD) y que plantillas se pueden usar. |
| `POST` | `/api/proyectos/{pid}/cartelas/plan` | Lee el guion y decide que tramos se cuentan mejor con texto que con dibujo. |
| `GET` | `/api/proyectos/{pid}/cartelas/vista` | El SVG de la cartela de ESE plano, dibujado ahora con el grafismo de ahora. |
| `GET` | `/api/proyectos/{pid}/direccion` | Qué se ve en cada plano: lo dirigido, y los planos que lo admiten. |
| `PUT` | `/api/proyectos/{pid}/direccion` | Guarda qué se ve en cada plano. Un texto vacío la quita. |
| `POST` | `/api/proyectos/{pid}/direccion/proponer` | Escribe qué se ve en cada plano, con TODOS los planos delante de una vez. |
| `POST` | `/api/proyectos/{pid}/imagenes/calidad` | REHACE LAS IMAGENES QUE SIGUEN EN OTRA CALIDAD, y solo esas. |
| `GET` | `/api/proyectos/{pid}/imagenes/cola` | La cola de notas de imagenes: cual se dibuja, cuanto lleva y que espera. |
| `DELETE` | `/api/proyectos/{pid}/imagenes/cola/{nid}` | Saca una nota de la cola (la que ya se esta dibujando no se para). |
| `POST` | `/api/proyectos/{pid}/imagenes/dar-por-buenas` | {planos?: ["S001", ..]} -> {ok, planos, con_nota}. Ni una imagen. |
| `POST` | `/api/proyectos/{pid}/imagenes/rehacer` | Pone en la cola las notas de imagenes: {notas?: [ids], desde_cero?} (sin ids, todas). |
| `POST` | `/api/proyectos/{pid}/imagenes/revisar` | Revisa las imagenes: {planos?: [ids], forzar?}. Sin planos, las que no se |
| `GET` | `/api/proyectos/{pid}/imagenes/revision` | La ultima revision, las notas del revisor sin aplicar, lo que falta por |
| `POST` | `/api/proyectos/{pid}/imagenes/revision/aplicar` | Rehace las notas pendientes del revisor ({notas?: [ids]}; sin ids, todas) |
| `POST` | `/api/proyectos/{pid}/imagenes/revision/descartar` | «Esta imagen está bien así»: {plano}. Quita la nota pendiente del revisor |
| `GET` | `/api/proyectos/{pid}/imagenes/zip` | Todas las imágenes de plano del vídeo en un .zip, en orden (solo lee). |

## Sonido y transiciones

| | Ruta | Qué hace |
|---|---|---|
| `POST` | `/api/efectos/buscar` | Efectos de FreeSound por texto libre, para elegir uno: {texto, papel?, pagina?}. |
| `GET` | `/api/efectos/{archivo}` | Sirve un efecto del banco del canal, para poder oírlo antes de vetarlo. |
| `GET` | `/api/proyectos/{pid}/sonido` | Qué suena en este vídeo: el tema puesto, los efectos surtidos y el catálogo. |
| `PUT` | `/api/proyectos/{pid}/sonido` | Fija el tema (bajándolo al banco), el interruptor o el nivel de música. |
| `GET` | `/api/proyectos/{pid}/sonido/arco` | El arco que sale del RITMO del montaje. Gratis, sin salir a la red. |
| `POST` | `/api/proyectos/{pid}/sonido/banda` | Monta la banda sonora SOLA: un tema por tramo, elegido por el ritmo. |
| `PUT` | `/api/proyectos/{pid}/sonido/efecto` | Fija UN sonido para un papel ({papel, efecto}) o lo devuelve a automático |
| `POST` | `/api/proyectos/{pid}/sonido/efectos` | Llena el banco de efectos del canal para los papeles que se pidan. |
| `PUT` | `/api/proyectos/{pid}/sonido/efectos/volumen` | Fija cuánto se oyen los efectos ({nivel: bajos|normales|altos}) y, si |
| `POST` | `/api/proyectos/{pid}/sonido/musica` | Temas de Jamendo que pegan con el tono. Devuelve candidatos, no elige. |
| `POST` | `/api/proyectos/{pid}/sonido/vetados` | Prohíbe un efecto en TODO el canal, o levanta el veto con `quitar`. |
| `GET` | `/api/proyectos/{pid}/transiciones` | Las transiciones que existen, con su GLSL, y cuales entran en este video. |

## Render y montaje

| | Ruta | Qué hace |
|---|---|---|
| `GET` | `/api/proyectos/{pid}/capturas` | Capturas del proyecto, filtrables por paso y escena. |
| `POST` | `/api/proyectos/{pid}/capturas` | Guarda una captura anotada de los pasos callouts o render. |
| `POST` | `/api/proyectos/{pid}/capturas/aplicar` | Traduce las capturas a instruccion y rehace SOLO las escenas tocadas. |
| `GET` | `/api/proyectos/{pid}/capturas/contexto` | Donde cae un instante y con que material se compone ese fotograma. |
| `DELETE` | `/api/proyectos/{pid}/capturas/{cid}` | Borra una captura y su PNG. |
| `GET` | `/api/proyectos/{pid}/montaje` | El montaje de este video, las transiciones elegidas y si esta aplicado. |
| `PUT` | `/api/proyectos/{pid}/montaje` | {montaje?: {movimiento, subtitulos, gancho, cifras, barra, reencuadres}, transiciones?: [..]} |
| `POST` | `/api/proyectos/{pid}/montaje/aplicar` | Aplica lo que quede del montaje en UN solo trabajo. Ni una imagen. |
| `GET` | `/api/proyectos/{pid}/montaje/notas` | Lo escrito sobre el vídeo terminado. No toca ninguna firma. |
| `PUT` | `/api/proyectos/{pid}/montaje/notas` | Guarda la nota del vídeo entero. Autoguardado, como todo lo demás. |

## Presets del canal

| | Ruta | Qué hace |
|---|---|---|
| `GET` | `/api/presets` | Presets de estilo de locucion. |
| `GET` | `/api/presets-canal` | Presets guardados, agrupados por tipo, mas su papelera y el catalogo. |
| `POST` | `/api/presets-canal` | Guarda un preset nuevo, o sustituye el contenido de uno que ya existe. |
| `DELETE` | `/api/presets-canal/papelera/{pid}` | Borrado definitivo. Solo alcanza a lo que ya esta en la papelera. |
| `GET` | `/api/presets-canal/papelera/{pid}` | Que hay dentro de un preset apartado, para decir que se pierde. |
| `POST` | `/api/presets-canal/papelera/{pid}/restaurar` | Devuelve a la lista un preset apartado. Y si es un estilo, su taller con |
| `DELETE` | `/api/presets-canal/{pid}` | A la papelera. No borra nada: la ficha y sus fotogramas siguen enteros. |
| `PATCH` | `/api/presets-canal/{pid}` | Cambia solo el nombre o la nota. Lo que el preset guarda no se toca. |
| `GET` | `/api/presets-canal/{pid}/fichero/{archivo:path}` | Un fichero de la carpeta del preset (fotogramas, laminas del moodboard). |
| `GET` | `/api/presets-canal/{pid}/miniatura` | La cara del preset en el desplegable: uno de sus propios fotogramas. |

## Modo light: estilos y vídeo

| | Ruta | Qué hace |
|---|---|---|
| `POST` | `/api/estimacion` | Lo que va a salir de esa duracion: palabras, planos y dolares. |
| `GET` | `/api/presets-light` | Los presets de canal, con sus viñetas y su plan de generacion. |
| `POST` | `/api/presets-light` | Crea el estilo entero a partir de los cuatro campos. |
| `POST` | `/api/presets-light/imagenes` | Guarda las imagenes que acompanan a una descripcion de estilo. |
| `DELETE` | `/api/presets-light/imagenes/{nombre}` | Quita una imagen de la carpeta de espera. Quitarla de la lista es esto. |
| `GET` | `/api/presets-light/imagenes/{nombre}` | La miniatura de una imagen que espera en el buzon. |
| `POST` | `/api/presets-light/plan` | Lo que va a hacer, en orden y con sus tiempos. No lanza nada. |
| `DELETE` | `/api/presets-light/talleres/{taller_id}` | Tira un intento a medias. A la papelera de proyectos, no al vacio. |
| `DELETE` | `/api/presets-light/{preset_id}` | A la papelera de presets, y su taller con el. |
| `PUT` | `/api/presets-light/{preset_id}` | El nombre, el idioma y la guia de tono: lo que se cambia a mano. |
| `GET` | `/api/presets-light/{preset_id}/aportadas` | Las imagenes de referencia de un estilo, con lo que se dijo de cada una. |
| `PUT` | `/api/presets-light/{preset_id}/aportadas` | Guarda lo que se dice de cada imagen y las ★: {descripciones, destacadas}. |
| `GET` | `/api/presets-light/{preset_id}/aportadas/{nombre}/imagen` | Una de tus imagenes de referencia, tal cual la subiste. |
| `GET` | `/api/presets-light/{preset_id}/coste` | Lo que costo hacer este estilo (su taller), desglosado. |
| `PUT` | `/api/presets-light/{preset_id}/diagramas` | {diagramas: modo | null}: el ajuste por defecto de un estilo. null lo |
| `PUT` | `/api/presets-light/{preset_id}/dominio` | Fija el negocio de un estilo: {dominio: id de un tipo (de fábrica o del |
| `POST` | `/api/presets-light/{preset_id}/duplicar` | Una copia del estilo, con su taller. |
| `PUT` | `/api/presets-light/{preset_id}/guia` | REESCRIBE A MANO LA GUIA DE UN ESTILO (rama direccion-al-dia, 21-12-2026). |
| `GET` | `/api/presets-light/{preset_id}/imagenes` | Qué dibujan por defecto las imágenes de los vídeos de un estilo. |
| `PUT` | `/api/presets-light/{preset_id}/imagenes` | {imagenes: "guion" | null}: el defecto de los vídeos NUEVOS de este estilo. |
| `GET` | `/api/presets-light/{preset_id}/laminas` | Las laminas de un estilo, limpias y con lo que ensena cada una. |
| `POST` | `/api/presets-light/{preset_id}/laminas` | Una accion sobre las laminas de un estilo. |
| `GET` | `/api/presets-light/{preset_id}/laminas/{lamina}/imagen` | Una lamina LIMPIA, sin texto encima: la que va en la hoja de cada plano. |
| `POST` | `/api/presets-light/{preset_id}/regenerar` | Rehace UNA de las tres partes con una frase de feedback. |
| `GET` | `/api/presets-light/{preset_id}/reglas` | Las reglas de un estilo. -> {reglas, gravedades, maximo} |
| `PUT` | `/api/presets-light/{preset_id}/reglas` | Guarda las reglas de un estilo: {reglas: [{id?, nombre, texto, palabras?, |
| `GET` | `/api/presets-light/{preset_id}/relato` | El tipo de relato por defecto de un estilo (rama tipo-de-relato). |
| `PUT` | `/api/presets-light/{preset_id}/relato` | Guarda el tipo de relato por defecto de un estilo: {relato: {modo, cambia?}}. |
| `POST` | `/api/presets-light/{preset_id}/video` | Un proyecto de video nuevo con ese estilo ya aplicado. -> la ficha. |
| `POST` | `/api/presets-light/{preset_id}/voz/previsualizar` | Unos segundos con la voz de este estilo, para escucharla. |

## Ajustes del CLI y estadísticas

| | Ruta | Qué hace |
|---|---|---|
| `GET` | `/api/ajustes` | Lo que hay puesto, y lo que cuesta cada calidad de imagen. |
| `PUT` | `/api/ajustes` | Cambia ajustes. NO toca ningun proyecto: es el valor de los NUEVOS. |
| `GET` | `/api/ajustes-cli` | Catalogo de modelos y esfuerzos, y en que pasos se puede elegir. |
| `GET` | `/api/estadisticas` | Historico de tiempos reales, entre todos los proyectos. |
| `POST` | `/api/estadisticas/valoracion` | Anota si el resultado de un ajuste gusto o no. |

## Claves y enlaces

| | Ruta | Qué hace |
|---|---|---|
| `GET` | `/api/claves` | Que claves hay puestas, sin ninguna clave dentro. |
| `PUT` | `/api/claves` | Guarda las claves y espeja el .env que leen los motores. |
| `GET` | `/api/claves/cli` | Las cuentas del CLI en orden, con quién hay logueado en cada una. |
| `POST` | `/api/claves/cli/{cid}/codigo` | Le pasa al CLI el código que devolvió la página de acceso. |
| `DELETE` | `/api/claves/cli/{cid}/entrar` | Tira el acceso a medias de esa cuenta. |
| `POST` | `/api/claves/cli/{cid}/entrar` | Arranca el acceso de esa cuenta y devuelve el enlace donde entrar. |
| `POST` | `/api/claves/cli/{cid}/probar` | Le habla a esa cuenta con una llamada mínima y apunta cómo responde. |
| `POST` | `/api/claves/cli/{cid}/salir` | Cierra la sesión de esa cuenta, sin quitarla de la lista. |
| `POST` | `/api/claves/probar` | Prueba cada clave contra su servicio y dice cuál funciona de verdad. |

## El asistente

| | Ruta | Qué hace |
|---|---|---|
| `GET` | `/api/asistente` | Si el asistente puede contestar ahora, y con qué cuenta. |
| `GET` | `/api/asistente/charlas` | El historial: las charlas guardadas, la más reciente primero. |
| `POST` | `/api/asistente/charlas` | Abre una charla vacía con el asistente. |
| `DELETE` | `/api/asistente/charlas/{cid}` | Borra una charla del historial; lo que estuviera contestando se cancela. |
| `GET` | `/api/asistente/charlas/{cid}` | Los turnos de una charla; el último dice si sigue pensando. |
| `POST` | `/api/asistente/charlas/{cid}/cancelar` | Para la respuesta que esté en marcha en esa charla. |
| `POST` | `/api/asistente/charlas/{cid}/mensajes` | Manda una pregunta; la respuesta se sigue con GET de la charla. |
| `POST` | `/api/asistente/dictado` | Un audio grabado en el navegador, pasado a texto para la pregunta. |
| `GET` | `/api/asistente/foto` | Lo que el asistente ve del Estudio ahora mismo, en texto y sin claves. |
| `POST` | `/api/asistente/imagenes` | Imagenes para la proxima pregunta al asistente (pegadas o adjuntas). |
| `GET` | `/api/asistente/imagenes/{nombre}` | Una imagen pegada al asistente, para su miniatura en la charla. |
| `POST` | `/api/asistente/probar` | Prueba las cuentas con las que contestaría el asistente y dice cómo están. |

## Ficheros y salud

| | Ruta | Qué hace |
|---|---|---|
| `GET` | `/a/{pid}/{ruta:path}` | Sirve un archivo del proyecto (imagen, wav, svg, mp4) con proteccion. |
| `GET` | `/api/salud` | Estado del servicio. |

## Lo demás

| | Ruta | Qué hace |
|---|---|---|
| `GET` | `/` | La interfaz del Estudio. |
| `GET` | `/api/aprobar/{vid}` | La página del móvil de un vídeo del piloto automático (todo en vivo). |
| `POST` | `/api/aprobar/{vid}/fecha` | «Cambiar fecha» + OK: {rev, cuando}. Si ya estaba programado, se cancela |
| `POST` | `/api/aprobar/{vid}/no-publicar` | «No publicar»: {rev, devolver?}. Si ya estaba en Upload-Post, se cancela |
| `POST` | `/api/aprobar/{vid}/publicar` | «✓ Publicar así»: {rev, cuando?, desde?: movil|studio}. Lo programa en |
| `POST` | `/api/aprobar/{vid}/redes` | Cambia en qué redes sale este vídeo: {rev, redes}. Solo antes del OK. |
| `POST` | `/api/aprobar/{vid}/reintentar-red` | «Reintentar esta red» (una red que falló): {rev, red, cuando?}. Es un |
| `POST` | `/api/aprobar/{vid}/ya-lo-mire` | «Ya lo miré»: {rev}. El dueño miró en Upload-Post la subida cortada a |
| `GET` | `/api/claude/consumo` | El medidor de Claude: cupo de cada cuenta, avisos y consumo (solo lee). |
| `POST` | `/api/claude/consumo/medir` | «Medir ahora»: lee el cupo de cada cuenta con una llamada mínima. |
| `GET` | `/api/clientes` | Los proyectos (clientes) y a cual pertenece cada estilo. En `apartados`, |
| `POST` | `/api/clientes` | Un proyecto nuevo: {nombre}. |
| `PUT` | `/api/clientes/estilos/{preset_id}` | Mueve un estilo (y sus videos) a un proyecto: {cliente} ("" lo saca). |
| `PUT` | `/api/clientes/videos/{video_id}` | Mueve un video a otro proyecto ("" lo devuelve al de su estilo). |
| `DELETE` | `/api/clientes/{cid}` | Borra el proyecto. Sus estilos y videos NO se borran: quedan sin proyecto. |
| `PUT` | `/api/clientes/{cid}` | Renombra, oculta o pone clave: {nombre?, oculto?, clave?} ("" la quita). |
| `POST` | `/api/clientes/{cid}/abrir` | Comprueba la clave de un proyecto. 403 si no es. |
| `GET` | `/api/clientes/{cid}/contenido` | Lo que dejaría de verse al borrar el proyecto: {guarda: [frases]}. |
| `DELETE` | `/api/clientes/{cid}/negocio` | Quita la ficha del negocio de un proyecto: sus estilos vuelven a |
| `GET` | `/api/clientes/{cid}/negocio` | La ficha del negocio de un proyecto. -> {negocio: ficha|null, estilos} |
| `PUT` | `/api/clientes/{cid}/negocio` | Crea o cambia la ficha del negocio de un proyecto: {nombre, reglas?, |
| `POST` | `/api/clientes/{cid}/recuperar` | Devuelve un proyecto borrado, con sus estilos, sus vídeos movidos a mano y |
| `GET` | `/api/cola_studio` | La cola de todo el Studio (solo lee; sin nombres de proyectos con clave). |
| `GET` | `/api/dominios` | El negocio general y las fichas de los clientes (Etapa Foto C). |
| `GET` | `/api/graficas/carrusel/catalogo` | Las familias (una por plantilla) y los tipos de lámina. |
| `GET` | `/api/graficas/catalogo` | — |
| `GET` | `/api/graficas/iconos` | Los iconos que se pueden poner en una lámina (graficas-3c-extras): id, |
| `GET` | `/api/graficas/redes/catalogo` | Los sitios de cada red («Adaptar a las redes») y qué diseño usa cada uno. |
| `GET` | `/api/graficas/tipografia/{fichero}` | Una letra de la lista, para que el editor escriba con la misma que el PNG. |
| `POST` | `/api/graficas/{cid}/capas` | Una pieza nueva que nace en capas (un carrusel, como trabajo: 202). |
| `POST` | `/api/graficas/{cid}/capas/crear` | La pieza del «+ Crear», sin guardar (el editor la abre en el modo |
| `POST` | `/api/graficas/{cid}/capas/foto-fondo` | La foto de fondo de una imagen del carrusel (graficas-desde-video): `src` |
| `POST` | `/api/graficas/{cid}/capas/historias` | «Hacer también las historias»: el mismo carrusel en 9:16 (no se guarda: |
| `POST` | `/api/graficas/{cid}/capas/lamina` | Una lámina de un carrusel: `donde` (posición) añade una nueva del `tipo` |
| `POST` | `/api/graficas/{cid}/capas/lote` | Carruseles en lote (graficas-3c-extras): una lista (separada por ---) o |
| `POST` | `/api/graficas/{cid}/capas/miniaturas` | Las miniaturas de «Estilo» del «+ Crear»: la portada de hasta 4 familias |
| `POST` | `/api/graficas/{cid}/capas/montar` | «Volver a montar» y «Empezar de»: la plantilla en el tamaño pedido, en |
| `POST` | `/api/graficas/{cid}/capas/montar-todas` | «Volver a montar a todas» con una familia (las «En blanco» no se tocan). |
| `POST` | `/api/graficas/{cid}/capas/nota` | La nota del carrusel (sin IA): portada, segunda portada, una idea por |
| `POST` | `/api/graficas/{cid}/capas/partir` | «Partir un texto en láminas», sin IA: cada párrafo, una lámina. |
| `GET` | `/api/graficas/{cid}/capas/trabajo/{tid}` | Cómo va el guardado de un carrusel: láminas hechas, y al acabar lo que |
| `POST` | `/api/graficas/{cid}/capas/vista` | La vista de una pieza en capas tal como saldría. No guarda nada. |
| `POST` | `/api/graficas/{cid}/escribir` | «Escríbelo por mí»: Claude (cupo de la membresía, sin dinero) escribe los |
| `DELETE` | `/api/graficas/{cid}/escribir/{tid}` | Cerrar «+ Crear» mientras Claude escribe: se corta el CLI y el proyecto |
| `POST` | `/api/graficas/{cid}/imagen` | — |
| `POST` | `/api/graficas/{cid}/imagen/de-plano` | Copia la imagen ya hecha de un plano de un vídeo DE ESTE proyecto. Gratis. |
| `GET` | `/api/graficas/{cid}/imagen/{nombre}` | — |
| `GET` | `/api/graficas/{cid}/kit` | — |
| `PUT` | `/api/graficas/{cid}/kit` | — |
| `GET` | `/api/graficas/{cid}/logo/{variante}` | El logo del proyecto («normal») o el de fondo oscuro del Kit («oscuro»), |
| `GET` | `/api/graficas/{cid}/piezas` | Las gráficas del proyecto, la última primero. Las que se adaptaron a las |
| `POST` | `/api/graficas/{cid}/piezas` | — |
| `DELETE` | `/api/graficas/{cid}/piezas/{pieza_id}` | Borra una gráfica. Si se adaptó a las redes, `versiones` dice qué pasa con |
| `PUT` | `/api/graficas/{cid}/piezas/{pieza_id}` | — |
| `GET` | `/api/graficas/{cid}/piezas/{pieza_id}/capas` | La pieza en capas: la guardada si sigue valiendo, o la pieza de siempre |
| `PUT` | `/api/graficas/{cid}/piezas/{pieza_id}/capas` | Guarda la versión en capas de una pieza, al lado de la de siempre. Un |
| `POST` | `/api/graficas/{cid}/piezas/{pieza_id}/comparar` | Pinta la pieza como siempre y convertida en capas, y dice si salen |
| `GET` | `/api/graficas/{cid}/piezas/{pieza_id}/fichero.{extension}` | El PNG o JPG de la pieza. Con `?antes=1`, la de siempre aunque haya una |
| `GET` | `/api/graficas/{cid}/piezas/{pieza_id}/lamina/{n}.{extension}` | Una lámina sola (desde 1), en PNG o JPG. |
| `GET` | `/api/graficas/{cid}/piezas/{pieza_id}/laminas.pdf` | El carrusel en PDF para LinkedIn: los JPG tal cual, sin «Desliza →». |
| `GET` | `/api/graficas/{cid}/piezas/{pieza_id}/laminas.zip` | Todas las láminas en un ZIP (JPG o PNG), con sus textos alternativos. |
| `POST` | `/api/graficas/{cid}/piezas/{pieza_id}/laminas/preparar` | «Preparar las láminas»: vuelve a guardar lo último guardado, como trabajo |
| `GET` | `/api/graficas/{cid}/piezas/{pieza_id}/redes` | Las versiones por red de una gráfica (o las de su original, si es una |
| `POST` | `/api/graficas/{cid}/piezas/{pieza_id}/redes` | Hace, o pone al día, las versiones de una gráfica para los sitios marcados: |
| `GET` | `/api/graficas/{cid}/piezas/{pieza_id}/redes.zip` | Todas las versiones en un ZIP, con una carpeta por red. |
| `POST` | `/api/graficas/{cid}/piezas/{pieza_id}/redes/aceptar` | «Mantener la mía» y «Está bien así», sobre una versión: quita su aviso |
| `GET` | `/api/graficas/{cid}/piezas/{pieza_id}/textos` | Lo que enseña «Guardar como plantilla»: los textos de una gráfica y si lleva foto. |
| `GET` | `/api/graficas/{cid}/plantillas` | «Tus plantillas» de este proyecto, la última primero. |
| `POST` | `/api/graficas/{cid}/plantillas` | «Guardar como plantilla»: {pieza, nombre, cambian: [clave de texto], foto}. La gráfica no cambia. |
| `DELETE` | `/api/graficas/{cid}/plantillas/{tid}` | Borra una plantilla; las gráficas hechas con ella se quedan. |
| `PUT` | `/api/graficas/{cid}/plantillas/{tid}` | Cambia el nombre de una plantilla: {nombre}. |
| `POST` | `/api/graficas/{cid}/plantillas/{tid}/crear` | «Crear la gráfica» con una plantilla: {textos, foto?, encuadre?, sitios?}. |
| `GET` | `/api/graficas/{cid}/plantillas/{tid}/miniatura.jpg` | La imagen de la gráfica con la que se guardó. |
| `POST` | `/api/graficas/{cid}/plantillas/{tid}/vista` | Cómo queda con {textos, foto?, encuadre?}, y con `diseno`, en esa red. No guarda nada. |
| `POST` | `/api/graficas/{cid}/qr` | Un QR con tu WhatsApp o tu web (graficas-3c-extras), hecho aquí con |
| `DELETE` | `/api/graficas/{cid}/redes/trabajo/{tid}` | «Cancelar» mientras se adapta: para antes de la siguiente; lo hecho se queda. |
| `GET` | `/api/graficas/{cid}/videos/{pid}/planos` | Lo que «Crear desde un vídeo» puede usar de ese vídeo: sus planos con |
| `POST` | `/api/graficas/{cid}/vista` | Las miniaturas de los diseños con estos datos. No guarda nada. |
| `GET` | `/api/inicio/panel` | El panel guardado de ese usuario, o {panel: null} si no tiene. |
| `PUT` | `/api/inicio/panel` | Guarda el panel de un usuario: {usuario, panel} (panel null lo borra). |
| `GET` | `/api/inicio/resumen` | Lo del Inicio que no sale de otras rutas, en una sola llamada. |
| `POST` | `/api/logos` | Guarda un logo sin video todavia: el de un borrador o el de un proyecto. |
| `GET` | `/api/logos/{nombre}` | Un logo subido que todavia no esta en ningun video. |
| `GET` | `/api/montaje` | Lo que la pantalla necesita para elegir el montaje antes de que exista |
| `POST` | `/api/musica/buscar` | Temas de Jamendo por animo, sin video: el borrador de un video nuevo. |
| `GET` | `/api/musica/escucha` | Pasa por aqui la escucha de un tema de Jamendo antes de elegirlo. |
| `GET` | `/api/musica/propia/{archivo}` | Un tema tuyo del banco, para escucharlo. |
| `POST` | `/api/ortografia/textos` | Revisa la ortografia de campos sueltos que se ven o se publican: {textos: |
| `POST` | `/api/ortografia/textos/descartar` | Lo que se deja como estaba: {rid, ids: [...]}. No se vuelve a proponer. |
| `GET` | `/api/ortografia/textos/{rid}` | Como va la revision de unos campos sueltos, y lo que propone al terminar. |
| `POST` | `/api/parrilla/conjuntos` | {cuentas, aunque_cupo?} -> el trabajo: Claude compara las cuentas (con la membresía). Con el cupo al 90 % da 409 hasta que llega aunque_cupo: true. |
| `GET` | `/api/parrilla/conjuntos/historial` | Los análisis de varias cuentas guardados, el más nuevo primero (ficha corta). |
| `POST` | `/api/parrilla/conjuntos/plan` | {cuentas: ["red:usuario"]} -> cuántas cuentas y vídeos, tokens, cupo y aviso_cupo (al 90 % avisa, no frena). |
| `GET` | `/api/parrilla/conjuntos/trabajos/{tid}` | — |
| `POST` | `/api/parrilla/conjuntos/ultimo` | {cuentas} -> {analisis: el último de EXACTAMENTE esa selección, o null}. |
| `GET` | `/api/parrilla/conjuntos/{aid}` | — |
| `GET` | `/api/parrilla/conjuntos/{aid}/comparar` | ?con=<otro análisis> -> qué fórmulas, temas y ganchos aparecen, siguen y |
| `GET` | `/api/parrilla/cuentas` | Las cuentas ya leídas, las conexiones (sin claves) y el gasto del mes. |
| `PUT` | `/api/parrilla/cuentas/conexiones` | {youtube_clave?, meta_token?, ig_id?, apify_token?, pago?, tope_usd?} ("" quita una). |
| `POST` | `/api/parrilla/cuentas/conexiones/instagram` | Con el token de Meta puesto: tu cuenta profesional (se guarda si es una). |
| `POST` | `/api/parrilla/cuentas/leer` | {texto, red?, cuantos?, forzar?, pagar?} -> el trabajo (se sigue preguntando). |
| `POST` | `/api/parrilla/cuentas/plan` | {texto, red?, cuantos?} -> qué vía se usaría y cuánto costaría. |
| `GET` | `/api/parrilla/cuentas/trabajos/{tid}` | — |
| `DELETE` | `/api/parrilla/cuentas/{red}/{usuario}` | — |
| `GET` | `/api/parrilla/cuentas/{red}/{usuario}` | Lo guardado de la cuenta, con sus cifras relativas (`metricas`, rama |
| `POST` | `/api/parrilla/cuentas/{red}/{usuario}/analizar` | Claude dice qué le funciona a esa cuenta -> el trabajo. |
| `POST` | `/api/parrilla/cuentas/{red}/{usuario}/duraciones` | {pagar} -> el trabajo. Completa con Apify la duración que falta (solo |
| `GET` | `/api/parrilla/plantilla` | Un guion en blanco en el formato del Studio, para «Escribir uno». |
| `GET` | `/api/parrilla/proyectos` | Los proyectos que se pueden ver, con cuántos guiones tiene cada uno, y |
| `GET` | `/api/parrilla/proyectos/{cid}` | Las matrices del proyecto y sus guiones, con el estado al día. |
| `GET` | `/api/parrilla/proyectos/{cid}/chats` | Las conversaciones del proyecto, la más nueva primero. |
| `POST` | `/api/parrilla/proyectos/{cid}/chats` | Una conversación nueva: {modelo?, estilo?}. No se guarda hasta el primer mensaje. |
| `DELETE` | `/api/parrilla/proyectos/{cid}/chats/{chid}` | — |
| `GET` | `/api/parrilla/proyectos/{cid}/chats/{chid}` | — |
| `POST` | `/api/parrilla/proyectos/{cid}/chats/{chid}/cancelar` | — |
| `POST` | `/api/parrilla/proyectos/{cid}/chats/{chid}/guardar` | Los guiones de una respuesta a la Parrilla: {turno, indices?, matriz?, nombre?}. |
| `POST` | `/api/parrilla/proyectos/{cid}/chats/{chid}/mensajes` | Un mensaje (multipart): «texto», «web» (1/0), «resultados» (1/0), «modelo» |
| `POST` | `/api/parrilla/proyectos/{cid}/convertir` | Claude convierte lo pegado al formato: {texto, modo, matriz?, nombre?, |
| `GET` | `/api/parrilla/proyectos/{cid}/cuentas-propias` | Las cuentas del proyecto cuyo contenido publicado entra en el cruce «ya lo tienes». |
| `PUT` | `/api/parrilla/proyectos/{cid}/cuentas-propias` | {cuentas: ["red:usuario"]} -> las cuentas propias (solo ya leídas; [] las quita). |
| `POST` | `/api/parrilla/proyectos/{cid}/desde-cuenta` | Guiones para ESTE proyecto con lo que le funciona a una cuenta ajena: |
| `POST` | `/api/parrilla/proyectos/{cid}/desde-resultados` | Claude escribe guiones a partir de lo que mejor funcionó: {claves?, dias?, |
| `POST` | `/api/parrilla/proyectos/{cid}/guiones` | Sin Claude: {texto (ya en el formato), matriz?, nombre?, avisar_repetidos?} |
| `DELETE` | `/api/parrilla/proyectos/{cid}/guiones/{gid}` | — |
| `GET` | `/api/parrilla/proyectos/{cid}/guiones/{gid}` | Un guion entero: el texto, lo leído y lo que iría al Encargo. |
| `PUT` | `/api/parrilla/proyectos/{cid}/guiones/{gid}` | {texto?, uso?, formato?, duracion_s?, estado?, texto_antes?} -> el guion. |
| `POST` | `/api/parrilla/proyectos/{cid}/guiones/{gid}/encargo` | {indice?, estilo?} -> lo que la pantalla pone en «Un vídeo nuevo». El |
| `POST` | `/api/parrilla/proyectos/{cid}/guiones/{gid}/marca` | «Usar su marca para el proyecto»: {pisar?} -> {marca, cambiados}. |
| `GET` | `/api/parrilla/proyectos/{cid}/marca` | La marca del cliente guardada en el proyecto, con sus campos. |
| `PUT` | `/api/parrilla/proyectos/{cid}/marca` | {quien?, mostrar?, evitar?, tono?, cta?, otras?} -> la marca. |
| `POST` | `/api/parrilla/proyectos/{cid}/matrices` | {nombre} -> {id} |
| `DELETE` | `/api/parrilla/proyectos/{cid}/matrices/{mid}` | — |
| `PUT` | `/api/parrilla/proyectos/{cid}/matrices/{mid}` | {nombre} |
| `POST` | `/api/parrilla/proyectos/{cid}/pedir` | Claude escribe guiones nuevos: {peticion, cuantos, modo, matriz?, nombre?, |
| `GET` | `/api/parrilla/proyectos/{cid}/resultados` | Lo que mejor funcionó en el proyecto (solo lo guardado). |
| `POST` | `/api/parrilla/proyectos/{cid}/subir` | Una matriz en Word, Excel, PDF o texto (multipart: «documento», «modo», |
| `GET` | `/api/parrilla/proyectos/{cid}/temas` | La propuesta de temas del proyecto (o {propuesta: null}). |
| `POST` | `/api/parrilla/proyectos/{cid}/temas` | {analisis, cuantos, aunque_cupo?} -> el trabajo: Claude propone temas (no escribe guiones). Con el cupo al 90 % da 409 hasta que llega aunque_cupo: true. |
| `POST` | `/api/parrilla/proyectos/{cid}/temas/escribir` | {confirmado: true, modo?, nombre?, aunque_cupo?} -> el trabajo de la Parrilla: un guion |
| `POST` | `/api/parrilla/proyectos/{cid}/temas/plan` | {analisis, cuantos} -> lo que se mandará a Claude y aviso_cupo (al 90 % avisa, no frena). |
| `PUT` | `/api/parrilla/proyectos/{cid}/temas/{tid}` | {tema?, gancho?, tipo_video?, espacio?, problema?, estado?, incluir?} -> la propuesta. |
| `GET` | `/api/parrilla/temas/trabajos/{tid}` | — |
| `DELETE` | `/api/parrilla/trabajos/{tid}` | Quita de la pantalla un trabajo terminado (el aviso de listo o de error). |
| `GET` | `/api/parrilla/trabajos/{tid}` | Cómo va una conversión: {estado: trabajando|listo|error, avance, ...}. |
| `GET` | `/api/piloto` | La cola del piloto, la bandeja «Necesita revisión», los ajustes y el cupo. |
| `PUT` | `/api/piloto/ajustes` | {si_falla?, umbral_pct?, vueltas?, tope_usd?, a_la_vez?, portadas?, |
| `GET` | `/api/piloto/auto/{cid}` | La ficha «🤖 Piloto automático» de un proyecto: la guardada o una |
| `PUT` | `/api/piloto/auto/{cid}` | Guarda la ficha (lo ÚNICO que la escribe): {activo, modo, huecos, |
| `POST` | `/api/piloto/auto/{cid}/cancelar-programados` | «Cancelarlos también» al apagar: los ya programados pasan a retirarse. |
| `POST` | `/api/piloto/auto/{cid}/devolver` | «Devolver a la lista» ESE encargo del guion: {gid, indice}. Se volverá |
| `POST` | `/api/piloto/auto/{cid}/hacer-igualmente` | «Hacer igualmente» un encargo frenado ANTES de gastar: {gid, indice}. |
| `POST` | `/api/piloto/auto/{cid}/vista` | Los próximos 7 días con la ficha que se está editando, SIN guardarla |
| `POST` | `/api/piloto/videos` | Manda un guion de la Parrilla al piloto: {cid, gid, indice?, estilo, |
| `DELETE` | `/api/piloto/videos/{vid}` | Lo quita de la lista. El video, si se creo, se queda en Tus proyectos. |
| `POST` | `/api/piloto/videos/{vid}/parar` | Para un video: si espera, sale de la cola; si trabaja, se cancela su |
| `POST` | `/api/piloto/videos/{vid}/portada` | {id}: deja esa portada candidata como portada del video (gratis). |
| `GET` | `/api/piloto/videos/{vid}/portadas/{cual}.png` | La imagen de una portada candidata. |
| `POST` | `/api/piloto/videos/{vid}/seguir` | «Seguir igualmente» ({forzar: true}: salta el tope y el interruptor una |
| `GET` | `/api/portadas/catalogo` | Plantillas, paletas, fuentes, elementos y formatos de las portadas. |
| `GET` | `/api/pronunciaciones` | Las palabras que la voz dice como se escriben aqui (sobre todo en ingles). |
| `PUT` | `/api/pronunciaciones` | {lista: [{escrito, dicho}]} -> la lista guardada. No graba nada ni paga nada. |
| `GET` | `/api/publicar/aprobaciones` | Las respuestas de los clientes, para la Cola (solo de los vídeos que |
| `GET` | `/api/publicar/cola` | Los videos listos para publicar y los envios de la semana (hora de Lima). |
| `GET` | `/api/publicar/estado` | Si hay clave de Upload-Post (y de donde sale). Nunca la clave. |
| `GET` | `/api/publicar/horarios` | El mejor día y hora de cada red con lo propio (o el punto de partida |
| `GET` | `/api/publicar/informe` | El informe del mes de un proyecto, para el cliente: {proyecto, mes}. |
| `GET` | `/api/publicar/lo-que-funciono` | Los posts que mejor fueron: {proyecto?, dias, red?, por, cuantos, desde?, hasta?}. |
| `GET` | `/api/publicar/metricas-auto` | La configuracion, la ultima vuelta, la proxima y lo que gasta. Los avisos |
| `PUT` | `/api/publicar/metricas-auto` | Guarda la eleccion (tras confirmar el coste en pantalla). |
| `POST` | `/api/publicar/metricas-auto/ahora` | Una vuelta ya, en segundo plano (puede tardar minutos). |
| `POST` | `/api/publicar/metricas-auto/coste` | Lo que gastaria una eleccion SIN guardarla: {frecuencia?, hora?, posts?}. |
| `GET` | `/api/publicar/palabra-clave` | La palabra clave y la zona del proyecto de un estilo, para sugerirlas en |
| `GET` | `/api/publicar/palabras-y-ganchos` | Qué palabras clave y qué primeras líneas fueron mejor. No pregunta a nadie. |
| `POST` | `/api/publicar/probar` | Prueba la clave contra Upload-Post sin gastar ninguna subida. |
| `GET` | `/api/publicar/proyectos` | Cada proyecto con lo fijo de publicar y sus cuentas (lo ultimo visto). |
| `PUT` | `/api/publicar/proyectos/{cid}` | Lo fijo de un proyecto: {perfil, redes, hora, firma, hashtags, tono, |
| `POST` | `/api/publicar/proyectos/{cid}/conectar` | El enlace (48 h) para conectar o reconectar las cuentas: {redes?, volver_a?}. |
| `POST` | `/api/publicar/proyectos/{cid}/cuentas` | Pregunta a Upload-Post que cuentas tiene conectadas el perfil del proyecto |
| `POST` | `/api/publicar/proyectos/{cid}/metricas` | Pide las cifras de lo publicado del proyecto y los seguidores de sus |
| `POST` | `/api/publicar/proyectos/{cid}/palabras` | Claude propone la palabra clave principal, las secundarias y la zona del |
| `POST` | `/api/publicar/proyectos/{cid}/perfil` | Apunta el perfil de Upload-Post del proyecto: {perfil, crear?}. Si ya |
| `GET` | `/api/publicar/proyectos/{cid}/perfiles` | Los perfiles que hay de verdad en Upload-Post, para elegir uno: los que |
| `GET` | `/api/publicar/proyectos/{cid}/tableros` | Los tableros de Pinterest del perfil del proyecto: [{id, nombre}]. |
| `POST` | `/api/publicar/refrescar` | Pregunta a Upload-Post por los envios que siguen en el aire. |
| `GET` | `/api/publicar/resultados` | El resumen de un proyecto (lo que ya se sabe; no pregunta a nadie). |
| `GET` | `/api/publicar/videos/{pid}` | La ficha de publicar de un video: redes, textos, encaje, envios. |
| `PUT` | `/api/publicar/videos/{pid}` | {redes?, textos?: {red: {titulo, descripcion, cta, hashtags}}, capitulos?, |
| `POST` | `/api/publicar/videos/{pid}/a-mano` | «Lo he subido yo»: {red, url?}. Queda en el historial. |
| `GET` | `/api/publicar/videos/{pid}/aprobacion` | El último enlace de aprobación del vídeo (sin el token: no se guarda). |
| `POST` | `/api/publicar/videos/{pid}/aprobacion` | {dias?, nota?, fecha?} -> {token (SOLO ahora), enlace, …}. Anula los anteriores. |
| `DELETE` | `/api/publicar/videos/{pid}/aprobacion/{ident}` | — |
| `POST` | `/api/publicar/videos/{pid}/copiado` | {red}: se copiaron los textos de esa red para publicar a mano. Solo lo |
| `POST` | `/api/publicar/videos/{pid}/emojis` | «✨ Más emojis» (rama `textos-emojis`): {red, campo: titulo|descripcion, |
| `POST` | `/api/publicar/videos/{pid}/enviar` | {redes, modo: ahora|programar|pendiente, cuando?, confirmado, repetir?} |
| `POST` | `/api/publicar/videos/{pid}/envios/{eid}/cancelar` | Cancela lo programado (en Upload-Post) o lo que esperaba tu OK, y quita |
| `POST` | `/api/publicar/videos/{pid}/envios/{eid}/confirmar` | Un envio que esperaba tu OK sale: {confirmado, modo?, cuando?}. |
| `POST` | `/api/publicar/videos/{pid}/envios/{eid}/reintentar` | Vuelve a mandar un envio que quedo en «comprobar», con su misma clave de |
| `GET` | `/api/publicar/videos/{pid}/fotograma` | El fotograma del momento `ms` (vista pequeña), para elegir la portada. |
| `POST` | `/api/publicar/videos/{pid}/ganchos` | Tres ganchos para la primera línea de una red: {red}. |
| `POST` | `/api/publicar/videos/{pid}/ganchos/usar` | Pone el gancho elegido como primera línea: {red, indice}. |
| `POST` | `/api/publicar/videos/{pid}/metricas` | Pide las cifras de lo publicado de este video: {forzar?}. |
| `POST` | `/api/publicar/videos/{pid}/optimizar` | Claude revisa el SEO de los textos: {redes}. Deja una PROPUESTA campo a |
| `POST` | `/api/publicar/videos/{pid}/portada` | Sube una imagen de portada (multipart, campo «portada»). |
| `GET` | `/api/publicar/videos/{pid}/portada.jpg` | La imagen de portada subida para este vídeo. |
| `POST` | `/api/publicar/videos/{pid}/portada/descargar` | La portada a tamaño real, para guardarla (respaldo): {diseno}. PNG |
| `GET` | `/api/publicar/videos/{pid}/portada/diseno` | El diseno de portada de este video (el guardado o uno de partida, SIN |
| `PUT` | `/api/publicar/videos/{pid}/portada/diseno` | Guarda el diseno (para retocarlo otro dia). No cambia la portada. |
| `POST` | `/api/publicar/videos/{pid}/portada/fondo` | Sube una imagen para el fondo (multipart, campo «imagen»). -> {nombre} |
| `GET` | `/api/publicar/videos/{pid}/portada/fondos/{nombre}` | Un fondo subido o hecho con IA. |
| `POST` | `/api/publicar/videos/{pid}/portada/ia` | Dibuja con la IA de imagenes (SE PAGA): {diseno, que: "fondo"|"portada", |
| `POST` | `/api/publicar/videos/{pid}/portada/ideas-ia` | Claude lee el guion entero y propone tres ideas de imagen, cada una con |
| `GET` | `/api/publicar/videos/{pid}/portada/ideas-ia/{rid}` | Cómo van las ideas de imagen, y cuáles son al terminar. |
| `GET` | `/api/publicar/videos/{pid}/portada/planos/{sid}.jpg` | La imagen de un plano, en pequeno, para elegir el fondo. |
| `POST` | `/api/publicar/videos/{pid}/portada/plantilla` | Rehace el diseno con otra plantilla: {plantilla, paleta?, fuente?, |
| `POST` | `/api/publicar/videos/{pid}/portada/proponer` | Claude propone tres portadas (suscripcion, sin coste aparte). -> {id}; |
| `GET` | `/api/publicar/videos/{pid}/portada/proponer/{rid}` | Como van las portadas propuestas, y cuales son al terminar. |
| `POST` | `/api/publicar/videos/{pid}/portada/usar` | La pinta a tamano real y la deja como portada del video (como si la |
| `POST` | `/api/publicar/videos/{pid}/portada/vista` | La portada pintada en pequeno, para la pantalla: {diseno, ancho?, |
| `POST` | `/api/publicar/videos/{pid}/seo/encontraron` | «Cómo te encontraron»: las búsquedas de YouTube que trajeron vistas a |
| `POST` | `/api/publicar/videos/{pid}/seo/investigar` | Investiga las búsquedas de verdad para la palabra clave de este vídeo. |
| `POST` | `/api/publicar/videos/{pid}/textos` | Claude escribe los textos de las redes pedidas: {redes}. Se sigue |
| `POST` | `/api/publicar/videos/{pid}/titulos` | «Dame 4 títulos» (titulos-gancho): gancho primero, tema corto + gancho, |
| `POST` | `/api/publicar/videos/{pid}/titulos/usar` | Pone el título elegido: {red, indice}. |
| `POST` | `/api/publicar/youtube/oauth/desconectar` | Olvida el permiso del canal (y lo que se trajo de él). |
| `POST` | `/api/publicar/youtube/oauth/empezar` | {redireccion} (la dirección de vuelta de ESTE Studio) -> {url} de Google |
| `GET` | `/api/publicar/youtube/oauth/vuelta` | Adonde vuelve Google con el permiso: cambia el código por el token. |
| `POST` | `/api/publicar/youtube/probar` | Prueba la clave de la API de datos de YouTube (gasta 1 unidad del cupo) |
| `GET` | `/api/recibidos` | Los recibidos (el más nuevo primero), el estado del código y la versión de la extensión. |
| `POST` | `/api/recibidos` | {url, titulo?, autor?, texto?, seleccion?, nota?, cifras?, imagen?, captura?} -> el recibido. |
| `POST` | `/api/recibidos/borrar-archivados` | Borra todos los archivados (los que quien pide puede ver), mirándolos en el servidor. |
| `POST` | `/api/recibidos/codigo` | Un código de envío nuevo (el de antes deja de valer). Se ve UNA vez. |
| `GET` | `/api/recibidos/extension.zip` | La extensión de Chrome, en un ZIP para descomprimir y cargar. |
| `GET` | `/api/recibidos/ping` | Lo que pulsa «Probar» en la extensión: el código vale y el Studio contesta. |
| `GET` | `/api/recibidos/proyectos` | Los proyectos, para el menú «Proyecto» de la extensión (pide el código de envío). |
| `DELETE` | `/api/recibidos/{rid}` | Lo borra, con su captura. |
| `POST` | `/api/recibidos/{rid}/archivar` | {archivado: true|false} -> lo archiva o lo devuelve (no se borra). |
| `GET` | `/api/recibidos/{rid}/captura` | La captura de lo que se veía al enviarlo (PNG, JPG o WEBP). |
| `POST` | `/api/recibidos/{rid}/proyecto` | {proyecto, estilo?} -> lo anexa a ese proyecto («» lo deja sin proyecto) y al |
| `POST` | `/api/recibidos/{rid}/usado` | Lo marca como usado (lo hace «Usar en el chat»). |
| `POST` | `/api/reglas-estilo/afinar` | Claude reescribe una regla para el generador: {texto, nombre?, palabras?}. |
| `GET` | `/api/reglas-estilo/afinar/{rid}` | Como va «Afinar con Claude», y la propuesta al terminar. |
| `POST` | `/api/reglas-estilo/choques` | {preset} -> {id}; el resultado ({pares, negocio, estilo}) en GET. |
| `GET` | `/api/reglas-estilo/choques/{rid}` | Cómo va «Revisar si se contradicen», y los pares al terminar. |
| `GET` | `/api/sistema/estilos-perdidos` | Los videos que apuntan a imagenes de estilo que ya no estan. Solo mira. |
| `GET` | `/api/sistema/guias` | Como rellenar cada campo de texto: plantilla, ejemplo y prompt para otra IA. |
| `POST` | `/api/sistema/guias/{gid}/revisar` | Lanza la revision de un texto contra la guia de su campo. -> {id} |
| `GET` | `/api/sistema/manual` | Cómo se usa el Estudio, tal cual esta en docs/MANUAL.md. |
| `GET` | `/api/sistema/notas` | Las notas de mejoras futuras, las pendientes primero. |
| `POST` | `/api/sistema/notas` | Apunta una mejora para hacer mas adelante. |
| `DELETE` | `/api/sistema/notas/{nid}` | — |
| `PUT` | `/api/sistema/notas/{nid}` | Cambia el texto de una nota o la marca como hecha / pendiente. |
| `GET` | `/api/sistema/novedades` | El historial de cambios: docs/NOVEDADES.md con lo de docs/novedades/ dentro. |
| `GET` | `/api/sistema/revisiones/{rid}` | — |
| `GET` | `/api/sistema/terminos` | Los terminos de uso, tal cual estan en docs/TERMINOS.md (el pie). |
| `POST` | `/api/sonido/subir` | Sube un audio tuyo (MP3, WAV, M4A, OGG) para la música o un efecto. |
| `DELETE` | `/api/telegram` | — |
| `GET` | `/api/telegram` | Si los avisos al móvil están conectados (nunca el token). |
| `POST` | `/api/telegram/chat` | {id, nombre, base_url}: este es mi chat; los enlaces van a esa dirección. |
| `GET` | `/api/telegram/chats` | Quién ha escrito «/start» al bot: el dueño elige su nombre. |
| `POST` | `/api/telegram/prueba` | Manda un mensaje de prueba (gratis). |
| `POST` | `/api/telegram/token` | {token}: el token del bot (de @BotFather). Se comprueba con Telegram. |
| `GET` | `/api/vidiq/estado` | {puesta, simulado, saldo, saldo_al, creditos_aprox, trabajando}. Sin la clave. |
| `POST` | `/api/vidiq/probar` | Prueba la clave contra vidIQ (`vidiq_balance`): {estado, mensaje, saldo}. |
| `GET` | `/api/vidiq/videos/{pid}` | El último «Mejorar con vidIQ» de un vídeo y si sigue consultando. |
| `POST` | `/api/vidiq/videos/{pid}/portada` | «Puntuar la portada con vidIQ» (rama vidiq-portada): la nota de 0 a 100 |
| `POST` | `/api/vidiq/videos/{pid}/titulo` | «Mejorar con vidIQ»: la palabra clave del vídeo, la nota de su título de |
| `GET` | `/cliente/_/{nombre}` | El JS y el CSS de la página del cliente (pasan por la `location` |
| `GET` | `/cliente/{token}` | La página del cliente. Sale siempre (con un token que no vale, la propia |
| `GET` | `/cliente/{token}/datos` | Lo que ve el cliente: el vídeo, los textos de cada red y la fecha. |
| `POST` | `/cliente/{token}/respuesta` | {decision: «aprobado» o «cambios», comentario, v: el montaje que vio} |
| `GET` | `/cliente/{token}/video.mp4` | El MP4 de ahora del vídeo (con Range, para poder saltar). |
| `GET` | `/{fichero}` | Sirve un fichero suelto de web/ (app.js, estilo.css...). |

---

**531 endpoints.** Escrito por `generar_api.py` desde `app.py`.

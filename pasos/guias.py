"""Las GUIAS de escritura: como rellenar cada campo para que el sistema lo entienda.

QUE PROBLEMA RESUELVE
---------------------
Cada campo de texto del Studio lo lee una pieza distinta, y cada pieza solo sabe
hacer una cosa con el. Las indicaciones del estilo grafico se convierten en una
guia de DIBUJO de 260-400 palabras: lo que no sea como se ve una imagen (un
titular, un logo, el formato vertical) no tiene donde caer y, peor, puede salir
dibujado como letras inventadas. El tono se convierte en instrucciones para el
redactor que tienen que valer para CUALQUIER tema. Y asi con todos.

Escribir sin saber eso es la causa de casi todos los «el sistema no me hace
caso». Estas guias lo dicen campo por campo, con una plantilla que se rellena y
un prompt para pegar en otra IA (ChatGPT, Claude) junto con unas notas sueltas,
para que te devuelva el texto ya en la forma que el Studio entiende.

UNA SOLA FUENTE
---------------
La pantalla las pide a `/api/sistema/guias` y el asistente las lee de aqui
mismo (lo dice su prompt de sistema). Cambiar una guia es cambiarla en este
fichero, y las dos caras se enteran.

Lo que dicen las guias esta sacado del codigo que usa cada campo, y lo dice al
lado de cada una (`usa`): si ese codigo cambia, la guia se revisa con el.
"""

GUIAS = {
    # ------------------------------------------------------------------ estilo
    "tipo_negocio": {
        "titulo": "Ficha del negocio",
        "donde": "Crear → tu proyecto (el cliente) → «⚙ Ajustes del proyecto» → «Ficha del negocio»; se ve, sin "
                 "editarla, en la pestaña «Reglas» de cada estilo del proyecto",
        "usa": "pasos/dominios.py (validar, reglas_de_foto, frases_revisor), "
               "motores/reglas/reglas_foto.json (el hueco reglas-del-negocio), "
               "pasos/p6_assets.py y pasos/revisor_imagenes.py",
        "que_hace": [
            "La ficha del negocio dice lo que el Studio debe saber de ESTE cliente "
            "para que sus fotos parezcan de verdad: qué hace, sus reglas de foto y "
            "lo que tiene que vigilar el revisor. Se llena una vez por proyecto.",
            "TODOS LOS ESTILOS DEL PROYECTO LA USAN SOLOS: llega a los vídeos nuevos "
            "al crearlos y a los ya hechos con «Traer el estilo». Un proyecto sin "
            "ficha usa lo general: ninguna regla de ningún negocio.",
            "El Studio no trae ningún negocio de fábrica: ni EstadoPlay ni ningún "
            "otro. Todo lo de un cliente está en su ficha.",
            "LAS DEL NEGOCIO Y LAS DEL ESTILO SE SUMAN: cada imagen de foto lleva "
            "las reglas de esta ficha (valen para todos los estilos de foto del "
            "proyecto) más las propias de su estilo (valen solo para ese estilo). "
            "Aquí va lo que vale para todo el cliente; lo específico de un estilo "
            "(un montaje, un tipo de plano), en las reglas de ese estilo.",
            "En la pestaña «📏 Reglas» de cada estilo se ven separadas, con cuántas "
            "recibe cada imagen, y «Revisar si se contradicen» le pide a Claude "
            "(con tu membresía, y avisando antes) que compare las dos listas; no "
            "cambia nada, lo cambias tú. En un estilo de dibujo, las del negocio "
            "no se aplican.",
            "Cada REGLA entra en el prompt de cada imagen de foto, junto a las "
            "reglas de la casa. Si le pones palabras en «Solo si el plano habla "
            "de…», solo entra en los planos que las nombran; si no, en todos.",
            "La «Versión para el generador» es la regla en inglés, concreta y "
            "física, que es lo que lee el generador de imágenes. «Afinar con "
            "Claude» la escribe por ti; si la dejas vacía, va tu texto tal cual.",
            "Lo que escribes para el REVISOR (el equipo o producto, y hacia dónde "
            "mira la gente) es lo que anota como fallo al mirar cada imagen.",
            "Los encuadres son los generales de foto (los propios de cada negocio "
            "llegarán más adelante).",
            "Cambiar las reglas de una ficha que ya usa un vídeo de foto cambia el "
            "prompt de sus imágenes: quedan para rehacer, y rehacerlas se paga.",
        ],
        "si": [
            "Una regla, una exigencia física y comprobable: «las mamparas son de "
            "vidrio transparente con perfiles finos».",
            "Lo que el generador suele hacer mal en ESE negocio: materiales, cómo "
            "se monta o se usa el producto, la ropa del personal, el sitio.",
            "Palabras «solo si…» cuando la regla es de un tipo de plano (las manos "
            "con el producto, el exterior del local).",
            "Para el revisor, el fallo que verías tú a la primera.",
        ],
        "no": [
            "Marcas, logos o nombres de productos de terceros: el generador los "
            "rechaza o los dibuja mal.",
            "Reglas de estilo gráfico (luz, paleta, lente): eso es del estilo.",
            "Lo que es de un solo vídeo: va en sus indicaciones o en el encargo.",
            "Más de 20 reglas: una lista larga deja de leerse entera.",
        ],
        "plantilla": (
            "QUÉ HACE: [el negocio, p. ej. «Mamparas y baños a medida en Lima»]\n"
            "REGLA 1: [qué tiene que verse siempre bien] — solo si: [palabras]\n"
            "REGLA 2: [...]\n"
            "REVISOR · EQUIPO: [el fallo del producto o del equipo que verías a la primera]\n"
            "REVISOR · MIRADAS: [hacia dónde tiene que mirar la gente]"),
        "ejemplo": (
            "QUÉ HACE: Mamparas y baños a medida en Lima\n"
            "REGLA 1: Las mamparas son de vidrio templado transparente, con "
            "perfiles finos de aluminio y sin reflejos que tapen el baño — solo "
            "si: mampara, ducha\n"
            "REGLA 2: Los baños están limpios y ordenados, sin botes ni toallas "
            "de marca.\n"
            "REVISOR · EQUIPO: la mampara no es de vidrio, flota sin perfiles o "
            "tiene un tamaño imposible para el baño.\n"
            "REVISOR · MIRADAS: el instalador mira lo que hace, no a cámara."),
        "prompt_ia": (
            "Ayúdame a escribir la FICHA DEL NEGOCIO de un cliente para un sistema "
            "que genera fotos realistas con IA. Dame: qué hace el negocio en una "
            "línea; hasta 8 reglas de foto, cada una una exigencia física y "
            "comprobable sobre lo que el generador suele hacer mal en ese negocio "
            "(materiales, cómo se monta o se usa el producto, el sitio, la ropa del "
            "personal), con las palabras que la activan si solo vale para ciertos "
            "planos; y dos frases para el revisor: el fallo del producto o del "
            "equipo que se vería a la primera, y hacia dónde tiene que mirar la "
            "gente. Sin marcas ni logos de terceros, sin luz ni paleta (eso es del "
            "estilo).\n\nEL NEGOCIO:\n[describe aquí qué vende o qué servicio da el cliente]"),
    },
    "estilo_grafico": {
        "titulo": "Indicaciones del estilo gráfico",
        "donde": "Crear un estilo → Estilo gráfico → Indicaciones",
        "usa": "pasos/estilo.py (generar_guia, y su contrato de foto), "
               "pasos/moodboard.py y el «Tipo de imagen» (estilo.modo, "
               "pasos/p6_assets.py)",
        "que_hace": [
            "Primero eliges el TIPO DE IMAGEN: «Ilustración» (lo de siempre) o "
            "«Foto realista». Con foto, la guía se escribe para fotografía "
            "(cámara, lente, luz, color, gente, lugares) en vez de para dibujo "
            "(trazo, relleno, dedos), y cada imagen se pide como foto de un "
            "fotógrafo profesional, con sus propias reglas y sus propios "
            "encuadres (plano general, manos en la acción, reacción...). Sirve "
            "para cualquier proyecto; lo propio de cada negocio (sus reglas de "
            "foto) va en la «Ficha del negocio» de su proyecto.",
            "Las REGLAS DEL ESTILO (pestaña «📏 Reglas») valen solo para este "
            "estilo; las de la Ficha del negocio valen para todos los estilos de "
            "foto del proyecto, y cada imagen de foto recibe las dos listas "
            "sumadas. Lo que vale para todo el cliente va en la ficha; aquí, lo "
            "específico de este estilo.",
            "Las IMÁGENES que subes son la fuente principal: el sistema las mira y "
            "escribe una guía de dibujo de 260 a 400 palabras que va dentro de "
            "cada imagen que se genera. Sube de 1 a 24 (mejor 5 o más), todas con el aspecto "
            "que quieres para el vídeo.",
            "Las indicaciones escritas MANDAN sobre las imágenes cuando chocan. "
            "Sirven para lo que una imagen no dice sola: «igual pero más cálido», "
            "«sin personas», «luz natural siempre».",
            "Solo cuenta lo que se VE en una imagen: luz, paleta, materiales, "
            "trazo o tipo de foto, encuadre, nivel de detalle, qué aparece y qué no.",
        ],
        "si": [
            "Describe el aspecto: realista o ilustración, luz, colores, texturas, "
            "encuadre, qué tipo de lugares y personas salen.",
            "Di lo que NO quieres ver (lujo excesivo, colores neón, decoración "
            "recargada).",
            "Que las imágenes que subas sean coherentes con lo que escribes: si "
            "pides fotografía realista, sube fotos, no ilustraciones.",
            "Si quieres fotos, elige «Foto realista» en «Tipo de imagen»: "
            "escribirlo solo en las indicaciones no basta, porque sin ese "
            "selector cada imagen se sigue pidiendo como ilustración.",
            "Entre 60 y 250 palabras es lo ideal: más se condensa y se pierde.",
        ],
        "no": [
            "Titulares, hooks, tipografías, textos en pantalla o subtítulos: el "
            "estilo no escribe letras en las imágenes (los subtítulos van aparte).",
            "Logos o nombres de marca dibujados: saldrían distintos en cada imagen.",
            "El formato (vertical 9:16): se elige al crear cada vídeo.",
            "Estructuras de contenido (A/B, antes/después, problema→solución): son "
            "del guion y de las indicaciones de cada vídeo, no del dibujo.",
        ],
        "plantilla": (
            "TIPO DE IMAGEN: [fotografía realista / ilustración / 3D / acuarela...] "
            "de [qué se muestra].\n"
            "LUZ: [natural, suave, dura, de tarde...].\n"
            "PALETA: [colores base] con acentos de [colores de acento]. Evitar "
            "[colores que no quieres].\n"
            "MATERIALES Y TEXTURAS: [cómo se ven las superficies].\n"
            "ENCUADRE Y CÁMARA: [plano general, medio, detalle; altura de cámara; "
            "perspectiva].\n"
            "ESPACIOS / ESCENARIOS: [qué tipo de lugares, tamaño, nivel de "
            "realismo].\n"
            "PERSONAS: [si aparecen, cómo y cuándo; o «sin personas»].\n"
            "NUNCA: [lo que no debe aparecer nunca]."
        ),
        "ejemplo": (
            "TIPO DE IMAGEN: fotografía editorial realista de interiores de "
            "departamentos reales en Lima.\n"
            "LUZ: natural, suave, de ventana; sombras reales y exposición sin "
            "quemar.\n"
            "PALETA: blanco cálido, hueso, arena, madera natural y grafito, con "
            "acentos de terracota apagado y verde de plantas. Evitar neón, dorado "
            "y filtros azules.\n"
            "MATERIALES Y TEXTURAS: madera, piedra y textiles con textura visible "
            "y pequeñas imperfecciones.\n"
            "ENCUADRE Y CÁMARA: perspectiva arquitectónica coherente, cámara a la "
            "altura de los ojos, verticales rectas.\n"
            "ESPACIOS: departamentos pequeños y medianos, habitables, con "
            "decoración moderada; nunca mansiones ni showrooms vacíos.\n"
            "PERSONAS: solo cuando muestran escala o uso, de forma secundaria.\n"
            "NUNCA: muebles deformes, grifería imposible, reflejos incoherentes, "
            "lujo hotelero."
        ),
        "prompt_ia": (
            "Voy a crear un estilo gráfico en un sistema que genera las imágenes "
            "de mis vídeos con IA. Ese sistema solo entiende cómo SE VE una imagen "
            "(tipo de imagen, luz, paleta, materiales, encuadre, escenarios, "
            "personas y lo que nunca debe salir) y lo resume en una guía de dibujo "
            "de unas 300 palabras.\n\n"
            "Con mis notas de abajo, escríbeme las indicaciones del estilo "
            "gráfico siguiendo EXACTAMENTE estas etiquetas, una línea o dos por "
            "etiqueta: TIPO DE IMAGEN, LUZ, PALETA, MATERIALES Y TEXTURAS, "
            "ENCUADRE Y CÁMARA, ESPACIOS / ESCENARIOS, PERSONAS, NUNCA.\n\n"
            "Reglas: entre 120 y 250 palabras en total. No incluyas titulares, "
            "tipografías, textos en pantalla, logos, nombres de marca, formatos "
            "(vertical/horizontal), ni estructuras de contenido (A/B, "
            "antes/después, hooks): todo eso se decide en otra parte del sistema. "
            "Si mis notas hablan de eso, ignóralo y al final dime en una lista "
            "aparte qué has dejado fuera y dónde debería ir.\n\n"
            "MIS NOTAS:\n[pega aquí tus notas o tu manual de marca]"
        ),
    },

    # -------------------------------------------------------------------- tono
    "tono": {
        "titulo": "Tono del guion",
        "donde": "Crear un estilo → Tono del guion",
        "usa": "pasos/tono.py",
        "que_hace": [
            "Tu descripción se convierte en instrucciones para el redactor "
            "repartidas en piezas: registro, nivel técnico, público, ritmo del "
            "relato, estructura, forma de contar, bloques, qué hacer con las "
            "fuentes y qué evitar.",
            "Esas instrucciones se usan en TODOS los vídeos de este estilo, así "
            "que tienen que servir para cualquier tema.",
        ],
        "si": [
            "Describe cómo suena: de tú o de usted, cercano o formal, con o sin "
            "humor, qué tan técnico.",
            "Di a quién le hablas y qué sabe ya.",
            "Di cómo se ordena un vídeo (por ejemplo: problema → criterio → "
            "consecuencia → solución → cierre).",
            "Di qué se evita: sensacionalismo, adjetivos vacíos, saludos, "
            "«dale like».",
        ],
        "no": [
            "Temas, datos, nombres o casos concretos: contaminan todos los vídeos "
            "que no van de eso. Eso va en el material de cada vídeo.",
            "El texto exacto de la llamada a la acción (web, WhatsApp, asesoría): "
            "va en «Las llamadas a la acción» de cada vídeo. En el tono basta "
            "con la regla («el cierre presenta la asesoría solo después de la "
            "solución»).",
            "Instrucciones de imagen o de voz: tienen su propio campo.",
        ],
        "plantilla": (
            "CÓMO SUENA: [tú/usted], [cercano/neutro/formal], [con/sin humor; "
            "qué tipo de humor].\n"
            "A QUIÉN LE HABLA: [público] que [qué sabe y qué no].\n"
            "NIVEL TÉCNICO: [cuánto vocabulario técnico y cómo se explica].\n"
            "RITMO: [frases cortas/largas; cuánto tarda en ir al grano].\n"
            "ESTRUCTURA: [paso 1] → [paso 2] → [paso 3] → [cierre].\n"
            "FORMA DE CONTAR: [diagnóstico, historia, comparación, lista...].\n"
            "CON LAS FUENTES: [qué se conserva, qué se tira, qué nunca se "
            "inventa].\n"
            "EVITAR: [lo que nunca debe hacer]."
        ),
        "ejemplo": (
            "CÓMO SUENA: de tú a tú, cercano y profesional, como en una consulta. "
            "Humor mínimo y seco, nunca contra el espectador.\n"
            "A QUIÉN LE HABLA: una persona común, con presupuesto medio, que "
            "tiene el problema ahora y no sabe de diseño.\n"
            "NIVEL TÉCNICO: usa el término del oficio cuando aporta precisión y "
            "lo explica en la misma frase con su efecto práctico.\n"
            "RITMO: frases cortas, de una idea; entra al problema en la primera "
            "frase.\n"
            "ESTRUCTURA: problema cotidiano → qué está mal de verdad → qué pasa "
            "si no se corrige → solución aplicable → cierre breve.\n"
            "FORMA DE CONTAR: diagnóstico, como en una consulta. Una sola "
            "enseñanza por vídeo.\n"
            "CON LAS FUENTES: conserva hechos, medidas y soluciones; nunca "
            "inventes medidas, precios, normas ni testimonios.\n"
            "EVITAR: sensacionalismo, adjetivos vacíos, saludos, «quédate hasta "
            "el final», vender antes de dar la solución."
        ),
        "prompt_ia": (
            "Voy a configurar el TONO DEL GUION de un canal en un sistema que "
            "redacta guiones de vídeo con IA. Lo que escriba se usará en TODOS "
            "los vídeos del canal, de cualquier tema.\n\n"
            "Con mis notas de abajo, escríbeme la descripción del tono con "
            "EXACTAMENTE estas etiquetas: CÓMO SUENA, A QUIÉN LE HABLA, NIVEL "
            "TÉCNICO, RITMO, ESTRUCTURA, FORMA DE CONTAR, CON LAS FUENTES, "
            "EVITAR. Entre 150 y 350 palabras.\n\n"
            "Reglas: no nombres ningún tema, caso, dato, producto ni lugar "
            "concreto (tiene que valer para cualquier vídeo). No escribas el "
            "texto de la llamada a la acción: solo, si hace falta, en qué "
            "momento va. Nada sobre imágenes ni sobre la voz.\n\n"
            "MIS NOTAS:\n[pega aquí cómo quieres que hable tu canal]"
        ),
    },

    # --------------------------------------------------------------------- voz
    "voz": {
        "titulo": "Voz de quien locuta",
        "donde": "Crear un estilo → La voz",
        "usa": "pasos/voz_descrita.py",
        "que_hace": [
            "Con tu descripción se elige una voz del catálogo en el idioma del "
            "estilo, su velocidad, su emoción y el silencio entre bloques.",
            "El RITMO del estilo también mueve la velocidad: «muy lento» frena la "
            "voz. Para Reels y Shorts suele ir mejor «medio» o «rápido».",
            "Si el idioma del estilo es «Español (Latinoamérica)», la voz ya se "
            "elige con acento latino: no hace falta repetirlo.",
        ],
        "si": [
            "Género, edad aproximada y acento (por ejemplo, latinoamericano "
            "neutro).",
            "Energía y actitud: cálida, segura, serena, enérgica.",
            "Velocidad si te importa: pausada, natural, ágil.",
            "Lo que no quieres: locución comercial, dramatismo, tono de anuncio.",
        ],
        "no": [
            "Textos largos: con 2 a 4 frases basta.",
            "Nombres de voces de otras plataformas: el catálogo es otro.",
        ],
        "plantilla": (
            "Voz [femenina/masculina], [edad aproximada], acento [acento]. "
            "Suena [tres o cuatro adjetivos]. Velocidad [pausada/natural/ágil]. "
            "No debe sonar [lo que no quieres]."
        ),
        "ejemplo": (
            "Voz femenina, de 28 a 40 años, acento latinoamericano neutro. Suena "
            "cálida, segura, natural y ligeramente conversacional. Velocidad "
            "natural, sin prisa. No debe sonar a locución comercial ni a anuncio."
        ),
        "prompt_ia": (
            "Necesito describir la VOZ del narrador para un sistema que elige "
            "una voz de un catálogo de voces sintéticas. Con mis notas, "
            "escríbeme de 2 a 4 frases que digan: género, edad aproximada, "
            "acento, cómo suena (3 o 4 adjetivos), velocidad y lo que NO debe "
            "sonar. Nada más.\n\nMIS NOTAS:\n[pega aquí cómo imaginas la voz]"
        ),
    },

    # ---------------------------------------------------------------- material
    "material": {
        "titulo": "El material del vídeo",
        "donde": "Un vídeo nuevo → El material",
        "usa": "pasos/p1_ingesta.py y pasos/p3_guion.py",
        "que_hace": [
            "Es la ÚNICA fuente de hechos del vídeo: el redactor no busca en "
            "internet ni abre enlaces. Lo que no está aquí no puede salir.",
            "Si marcas «Esto ya es el guion», se respeta palabra por palabra y "
            "solo se divide en bloques.",
            "En un vídeo corto (hasta 2 minutos) el redactor ELIGE: cuenta una sola "
            "idea con un caso concreto y deja fuera lo que no cabe. No intenta "
            "meterlo todo.",
        ],
        "si": [
            "Pega texto: notas, un artículo, datos, medidas, pasos, ejemplos.",
            "Hechos concretos: cifras, causas, errores frecuentes, soluciones.",
            "Si tienes varias fuentes, pégalas todas: el redactor las ordena.",
            "Para un vídeo corto, marca con «IMPRESCINDIBLE:» los dos o tres "
            "hechos que tienen que entrar sí o sí; el resto se usa solo si cabe.",
            "Si las indicaciones piden mostrar o comparar algo (meter una olla, "
            "medir un hueco), pon aquí los datos para hacerlo: medidas, tamaños, "
            "tiempos. Sin ellos el redactor no puede inventarlos y la "
            "demostración se queda en abstracto.",
        ],
        "no": [
            "Solo enlaces: no se abren.",
            "Instrucciones de cómo contarlo: van en «Las indicaciones».",
            "Un tema de tres minutos para un vídeo de treinta segundos: no cabe y "
            "sale un resumen. Recórtalo o marca lo imprescindible.",
        ],
        "plantilla": (
            "TEMA: [de qué va, en una frase].\n"
            "HECHOS Y DATOS:\n- [dato con su cifra o medida]\n- [dato]\n"
            "CAUSAS / POR QUÉ PASA:\n- [causa]\n"
            "ERRORES FRECUENTES:\n- [error]\n"
            "SOLUCIONES:\n- [paso o recomendación]\n"
            "LO QUE HAY QUE REVISAR ANTES DE DECIDIR:\n- [revisión]"
        ),
        "ejemplo": (
            "TEMA: por qué un baño puede verse bien y estar mal iluminado.\n"
            "HECHOS Y DATOS:\n- La luz general del techo sirve para moverse, no "
            "para el espejo: deja sombras bajo los ojos.\n- Para el espejo se usa "
            "luz frontal o lateral a la altura de la cara.\n"
            "ERRORES FRECUENTES:\n- Poner un solo foco en el centro del techo.\n"
            "SOLUCIONES:\n- Tres capas: general, de espejo y ambiental "
            "(indirecta, bajo el mueble o en un nicho)."
        ),
        "prompt_ia": (
            "Voy a hacer un vídeo con un sistema que SOLO usa como fuente de "
            "hechos el texto que le doy (no busca en internet). Con mis notas, "
            "ordena el material con estas etiquetas: TEMA, HECHOS Y DATOS, "
            "CAUSAS / POR QUÉ PASA, ERRORES FRECUENTES, SOLUCIONES, LO QUE HAY "
            "QUE REVISAR ANTES DE DECIDIR. Usa viñetas cortas. No inventes "
            "cifras, normas ni precios: si falta un dato, escribe «[confirmar]».\n\n"
            "MIS NOTAS:\n[pega aquí tus notas o el artículo]"
        ),
    },

    # ------------------------------------------------------------ indicaciones
    "indicaciones": {
        "titulo": "Las indicaciones del vídeo",
        "donde": "Un vídeo nuevo → Las indicaciones",
        "usa": "pasos/p3_guion.py",
        "que_hace": [
            "Le dicen al redactor cómo contar ESTE vídeo en concreto: el ángulo, "
            "la única enseñanza, por dónde empezar. Se suman al tono del estilo, "
            "que es el de siempre.",
            "Las etiquetas ENSEÑA, ÁNGULO, EMPIEZA POR y DEJA FUERA son órdenes: "
            "mandan sobre la forma general en que el redactor estructura un "
            "vídeo. ENSEÑA es la única idea; ÁNGULO se cuenta como una escena, "
            "paso a paso y en el centro del vídeo; EMPIEZA POR es la primera "
            "frase; DEJA FUERA no sale ni de pasada.",
        ],
        "si": [
            "Una frase o tres: qué enseñar, desde qué ángulo, qué dejar fuera.",
            "Si es un formato concreto, dilo: comparación A/B, antes y después, "
            "error y solución.",
            "Escribe el ÁNGULO como algo que se VE pasar: «meter la misma olla en "
            "los dos fregaderos y ver qué espacio queda», no «la diferencia de "
            "tamaño».",
        ],
        "no": [
            "Repetir el tono del estilo: ya lo tiene.",
            "Un ÁNGULO que es un tema general: el redactor lo nombrará y no lo "
            "contará.",
            "Hechos nuevos: van en el material.",
            "El texto de la llamada a la acción: va en su apartado.",
        ],
        "plantilla": (
            "ENSEÑA: [la única idea del vídeo].\n"
            "ÁNGULO: [la escena concreta que lo demuestra].\n"
            "EMPIEZA POR: [la situación o pregunta de arranque].\n"
            "DEJA FUERA: [lo que no debe entrar]."
        ),
        "ejemplo": (
            "ENSEÑA: que la iluminación del baño se piensa en tres capas.\n"
            "ÁNGULO: encender una a una las tres capas en el mismo baño y ver qué "
            "le pasa a la cara en el espejo.\n"
            "EMPIEZA POR: te miras al espejo y te salen sombras bajo los ojos.\n"
            "DEJA FUERA: marcas de lámparas y precios."
        ),
        "prompt_ia": (
            "Con estas notas, escríbeme las indicaciones de un vídeo corto en "
            "4 líneas con estas etiquetas: ENSEÑA (una sola idea), ÁNGULO (una "
            "escena concreta que se pueda ver, no un tema), "
            "EMPIEZA POR, DEJA FUERA. Máximo 70 palabras. No incluyas datos "
            "nuevos ni la llamada a la acción.\n\nMIS NOTAS:\n[pega aquí]"
        ),
    },

    # ------------------------------------------------------------ tipo_relato
    "tipo_relato": {
        "titulo": "El tipo de relato",
        "donde": "Un vídeo nuevo → El tipo de relato; un vídeo hecho → El tipo de "
                 "relato; el estilo → 🧭 Tipo de relato; la Parrilla → «Tipo de relato:»",
        "usa": "pasos/tipo_relato.py (resolver, la frase de edición), "
               "pasos/catalogo_visual.py (proponer, proponer_cambios), "
               "pasos/p6_assets.py (la imagen base y la edición de cada plano) y "
               "pasos/revisor_imagenes.py (compara con la base)",
        "que_hace": [
            "Dice CÓMO se cuenta el vídeo en imágenes, no de qué negocio es: "
            "Documental (el guion se reparte en sitios, como siempre), Un espacio "
            "que cambia, Recorrido, Escenario y apoyos, Producto o Clase.",
            "«Un espacio que cambia» es UN sitio que se ve siempre igual y en el que "
            "cambia SOLO lo que dice la voz: un objeto, los acabados (materiales y "
            "colores, misma geometría y ángulo), el estado (obra, montaje, terminado) "
            "o la hora (la luz y la gente). Claude escribe qué cambia en cada tramo, "
            "y cada plano se genera EDITANDO una imagen base del sitio con la misma "
            "cámara. Los planos de detalle la llevan como referencia.",
            "La imagen base es el sitio vacío y entero en su estado inicial: la "
            "subida en «El espacio fijo» (gratis) o una generada (se paga una "
            "imagen, con su coste delante). Se mira y se aprueba antes de generar "
            "los planos: sin ella aprobada no se paga ningún plano de ese sitio.",
            "«Producto» también edita la base: el fondo no se mueve y cambia el "
            "producto. «Recorrido», «Escenario y apoyos» y «Clase» llevan la base "
            "como referencia del sitio, porque la acción y el encuadre cambian.",
            "Qué manda: lo elegido en el vídeo (o en la Parrilla); si no, lo del "
            "estilo; si tampoco, con espacio fijo es «Escenario y apoyos» y sin él, "
            "«Documental». Sin elegir nada, el vídeo sale exactamente como antes.",
            "En un vídeo hecho, «Aplicar el tipo de relato» no dibuja nada: enseña "
            "qué planos cambiarían y cuánto cuesta rehacerlos, y eliges todos, los "
            "marcados o ninguno.",
            "El revisor compara cada plano editado con su base: si cambió algo que "
            "no se pidió (la distribución, la cámara, un mueble fijo), lo marca "
            "como congruencia de gravedad alta.",
        ],
        "si": [
            "Escribe el espacio fijo con la distribución entera (qué hay en cada "
            "pared, medidas, materiales): es lo que dibuja la imagen base.",
            "«Un espacio que cambia (acabados)» para tres paletas del mismo sitio; "
            "«(objeto)» para un antes y después de una pieza; «(estado)» para una "
            "sala vacía → montada → en uso.",
            "Mira la imagen base antes de aprobarla: todo lo que salga en ella sale "
            "en todos los planos.",
        ],
        "no": [
            "Escribir «mantener el mismo espacio» como regla del estilo: eso lo "
            "decide el tipo de relato, no las reglas.",
            "Esperar planos de detalle con la cámara de la base: van como referencia.",
            "Aprobar una base con gente o texto: se copiaría a todos los planos.",
        ],
        "plantilla": (
            "Tipo de relato: [documental | espacio_que_cambia (objeto | acabados | "
            "estado | hora) | recorrido | escenario_y_apoyos | producto | clase]"
        ),
        "ejemplo": (
            "D01-2 — 3 paletas para un baño sin ventana\n"
            "Tipo de relato: espacio_que_cambia (acabados)\n"
            "\n"
            "ESPACIO FIJO\n"
            "- Sitio: Baño sin ventana\n"
            "- Descripción: small windowless apartment bathroom, 1.5 x 2.4 m; toilet on "
            "the left wall, wall-hung vanity and mirror on the back wall, walk-in shower "
            "on the right; same layout and camera height in every shot\n"
            "- Luz: warm ceiling downlight and mirror light\n"
            "- Secundarios: ninguno"
        ),
        "prompt_ia": (
            "Lee este guion y dime qué tipo de relato le va mejor para contarlo en "
            "imágenes fijas: documental (cambia de sitio), espacio_que_cambia (un "
            "mismo sitio en el que solo cambia lo que dice la voz; di si cambia un "
            "objeto, los acabados, el estado o la hora), recorrido, "
            "escenario_y_apoyos, producto o clase. Contesta con una sola línea "
            "«Tipo de relato: …» y una frase de por qué.\n\nGUION:\n[pega aquí]"
        ),
    },

    # --------------------------------------------------------------- diagramas
    "diagramas": {
        "titulo": "Diagramas",
        "donde": "Un vídeo nuevo → Diagramas; un vídeo hecho → Diagramas; "
                 "el estilo → 📊 Diagramas",
        "usa": "pasos/diagramas.py (el ajuste, los tramos que explican, las cifras y "
               "las cartas), pasos/catalogo_visual.py (proponer), pasos/p6_assets.py "
               "(_asignar_cartas y los componentes) y motores/capa_vectorial/grafico.py",
        "que_hace": [
            "Dice CUÁNTO se explica dibujando en el vídeo: Ninguno, Solo si el guion "
            "lo pide, Equilibrado (como mucho 1 de cada 8 planos) o Didáctico (como "
            "mucho 1 de cada 4).",
            "Con un ajuste elegido, al deducir el reparto y los sitios Claude marca los "
            "tramos donde la voz EXPLICA algo (una medida, un proceso, una comparación, "
            "un porcentaje, un paso a paso). En ilustración, el plano «diagrama» sale en "
            "esos tramos y deja de salir al azar; los demás planos salen como siempre.",
            "Si el guion da cifras que se comparan, puede salir un GRÁFICO (barras, "
            "comparación, proporción o antes y después) dibujado por código: exacto y "
            "gratis, sin pagar ninguna imagen. Solo si cada cifra está escrita en el "
            "guion; si una no lo está, el gráfico entero se descarta.",
            "Qué manda: lo elegido en el vídeo; si no, lo del estilo. Sin elegir nada, "
            "el vídeo sale exactamente como antes (los diagramas, al azar).",
            "Cambiarlo no dibuja nada: en la siguiente tanda Claude lee el guion (con "
            "la membresía) y marca lo que se explica, SIN volver a repartir los sitios; "
            "los planos que cambien se ofrecen para rehacer con su precio.",
            "En foto todavía no cambia los planos: la «foto explicada» (cotas y flechas "
            "dibujadas encima) llega en una segunda vuelta. Los gráficos con cifras sí "
            "salen también en foto.",
        ],
        "si": [
            "«Didáctico» para clases, tutoriales y vídeos de cómo se hace algo.",
            "«Equilibrado» para vídeos de negocio que explican un servicio o un precio.",
            "Escribe las cifras en el guion tal y como quieres verlas («12 soles», «el "
            "35 %»): son las que salen en el gráfico.",
        ],
        "no": [
            "Esperar un gráfico con cifras que no dice la voz: no se inventa ninguna.",
            "«Didáctico» en un vídeo de ambiente o de marca: un plano de cada cuatro "
            "sería un diagrama.",
            "Cambiarlo con una tanda en marcha: no se deja hasta que termine.",
        ],
        "plantilla": "Diagramas: [ninguna | solo_si_lo_pide | equilibrada | didactica]",
        "ejemplo": (
            "Diagramas: equilibrada\n"
            "\n"
            "(en el guion) «Una hora de PS5 cuesta 12 soles y una de simulador, 25 "
            "soles.» → sale un gráfico de barras con S/ 12 y S/ 25."
        ),
        "prompt_ia": (
            "Lee este guion y dime cuántos diagramas le van: ninguna (es de ambiente), "
            "solo_si_lo_pide, equilibrada (explica algo de vez en cuando) o didactica "
            "(es para enseñar). Dime también qué frases dan cifras que se comparan, "
            "copiadas tal cual. Contesta con una línea «Diagramas: …» y la lista de "
            "frases.\n\nGUION:\n[pega aquí]"
        ),
    },

    # --------------------------------------------------------------------- cta
    "cta": {
        "titulo": "Las llamadas a la acción",
        "donde": "Un vídeo nuevo → Las llamadas a la acción",
        "usa": "pasos/cta.py",
        "que_hace": [
            "Tres momentos que se encienden por separado: la presentación (tras el "
            "gancho), una llamada a mitad y una al cierre.",
            "Lo que escribes es una INDICACIÓN de qué pedir; el redactor la dice "
            "con las palabras de ese vídeo, para que no suene a cuña repetida.",
        ],
        "si": [
            "Di qué quieres que haga quien mira y por qué le conviene: «que "
            "agende la asesoría online de entrada para revisar su caso».",
            "Una sola cosa por momento; el cierre puede pedir dos, cortas.",
        ],
        "no": [
            "Frases cerradas para leer tal cual: se oyen enlatadas.",
            "Enlaces o números largos: no se leen bien en voz alta; ponlos en la "
            "descripción del vídeo al publicarlo.",
        ],
        "plantilla": (
            "PRESENTACIÓN: [quién eres, en una frase] (opcional)\n"
            "A MITAD: [qué pedir y por qué] (opcional)\n"
            "AL CIERRE: [qué pedir como siguiente paso]"
        ),
        "ejemplo": (
            "AL CIERRE: que agende la asesoría online de entrada para revisar su "
            "baño con fotos o plano, como siguiente paso si no puede resolverlo "
            "solo."
        ),
        "prompt_ia": (
            "Escríbeme las llamadas a la acción de un vídeo como INDICACIONES "
            "(qué pedir y por qué), no como frases para leer. Formato: "
            "PRESENTACIÓN, A MITAD, AL CIERRE; una línea cada una y deja vacía "
            "la que no haga falta. Sin enlaces ni números.\n\nMIS NOTAS:\n"
            "[qué quieres que haga quien vea el vídeo]"
        ),
    },
    # ------------------------------------------------------------- publicar
    # Los textos con los que sale un vídeo en cada red (módulo Publicar). Los
    # escribe Claude con `publicar.instruccion_textos` y se corrigen a mano;
    # al enviar, `publicar.componer` los junta así: texto + capítulos (YouTube)
    # + llamada a la acción + firma del proyecto + hashtags del vídeo y del
    # proyecto. Lo que estas guías dicen sale de ahí: si cambia, se revisan.
    "texto_tiktok": {
        "titulo": "Texto para TikTok",
        "donde": "Publicar → ficha de un vídeo → TikTok",
        "usa": "pasos/publicar.py (REGLAS_RED, componer)",
        "que_hace": [
            "Es el pie del vídeo en TikTok: TikTok no tiene título aparte, así "
            "que este texto hace de título y de descripción a la vez.",
            "Al enviarlo, el Studio le añade debajo la llamada a la acción, la "
            "firma del proyecto y los hashtags (los del vídeo y los fijos del "
            "proyecto, sin repetir). Todo junto no puede pasar de 2.200 "
            "caracteres: lo que sobre se corta.",
            "TikTok busca por las palabras del texto y de la voz: lo que no se "
            "nombra, no se encuentra.",
            "Los emojis salen del nivel del proyecto («Emojis en los textos», en "
            "Lo fijo del proyecto): en Vistoso, que es el de fábrica, 3 a 6 en el "
            "texto; en Ninguno, ninguno. «✨ Más emojis» los añade a un texto ya "
            "escrito sin cambiar sus palabras.",
        ],
        "si": [
            "Una primera línea que enganche: la promesa del vídeo o la pregunta "
            "que resuelve. Es lo que hace de título.",
            "Corto: 1 a 3 líneas. Frases cortas, con las palabras clave que se "
            "DICEN en el vídeo, tal cual («alquiler de consolas para fiestas en "
            "Lima»).",
            "Hashtags que mezclen uno o dos amplios del tema con otros de nicho o "
            "de la ciudad.",
            "Que cuente lo mismo que el vídeo: si el vídeo cambia, el texto también.",
        ],
        "no": [
            "Hashtags dentro del texto: van en su casilla (de 3 a 5 concretos; con "
            "los fijos del proyecto, el Studio usa como mucho 15).",
            "La llamada a la acción ni la firma: tienen su casilla y la firma la "
            "pone el proyecto.",
            "Teléfonos, precios o enlaces que no estén en el encargo: en TikTok "
            "los enlaces del pie no se pueden pulsar, mejor «link en bio».",
        ],
        "plantilla": (
            "[Gancho: la promesa o la pregunta, en una línea]\n"
            "[Una o dos frases con lo que se ve en el vídeo y sus palabras clave]"
        ),
        "ejemplo": (
            "¿Fiesta en casa y nadie quiere irse? 🎮\n"
            "Llevamos la consola, los mandos y los juegos para que la "
            "competencia dure toda la noche, en cualquier distrito de Lima."
        ),
        "prompt_ia": (
            "Escríbeme el pie de un vídeo de TikTok (no hay título aparte). "
            "Primera línea: un gancho con la promesa del vídeo. Después una o "
            "dos frases cortas con las palabras clave del tema dichas con "
            "naturalidad. SIN hashtags, SIN llamada a la acción y SIN firma "
            "(van aparte). No inventes teléfonos, precios ni enlaces. Máximo "
            "400 caracteres.\n\nDE QUÉ VA EL VÍDEO:\n[pega aquí el guion o "
            "un resumen]"
        ),
    },
    "texto_instagram": {
        "titulo": "Texto para Instagram Reels",
        "donde": "Publicar → ficha de un vídeo → Instagram Reels",
        "usa": "pasos/publicar.py (REGLAS_RED, componer)",
        "que_hace": [
            "Es el pie del Reel. Instagram no tiene título aparte: enseña solo la "
            "primera línea (unos 125 caracteres) hasta que se pulsa «más», así "
            "que esa línea hace de título.",
            "Con el nivel Vistoso del proyecto (el de fábrica), Claude usa 5 a 9: "
            "uno abriendo el gancho, de viñeta en cada párrafo y otro en la "
            "llamada a la acción. Con Ninguno, ninguno.",
            "Al enviarlo, el Studio le añade la llamada a la acción, la firma del "
            "proyecto y los hashtags (como mucho 15, contando los fijos del "
            "proyecto). Todo junto no puede pasar de 2.200 caracteres.",
        ],
        "si": [
            "Una primera línea que se entienda sola y den ganas de abrir el resto.",
            "Párrafos cortos, separados por una línea en blanco.",
            "Algo que invite a guardar o compartir: una lista corta, un consejo.",
        ],
        "no": [
            "Hashtags dentro del texto: van en su casilla (de 5 a 8, mezclando "
            "amplios, de nicho y de la zona).",
            "La llamada a la acción ni la firma: tienen su casilla.",
            "Enlaces: en el pie no se pueden pulsar; la llamada a la acción puede "
            "decir «link en bio» o «escríbenos por DM».",
        ],
        "plantilla": (
            "[Primera línea: el gancho, que se entienda sola]\n\n"
            "[Párrafo corto con lo que aporta el vídeo]\n\n"
            "[Opcional: una lista corta o un consejo para guardar]"
        ),
        "ejemplo": (
            "Tu próxima reunión no necesita playlist: necesita un torneo. 🏆\n\n"
            "Te llevamos la consola, cuatro mandos y los juegos que más ríen. "
            "Lo instalamos y lo recogemos nosotros."
        ),
        "prompt_ia": (
            "Escríbeme el pie de un Reel de Instagram. Primera línea: un gancho "
            "que se entienda sola. Después uno o dos párrafos cortos separados "
            "por línea en blanco. SIN hashtags, SIN llamada a la acción y SIN "
            "firma (van aparte). Sin enlaces. Máximo 600 caracteres.\n\nDE "
            "QUÉ VA EL VÍDEO:\n[pega aquí el guion o un resumen]"
        ),
    },
    "texto_youtube": {
        "titulo": "Texto para YouTube",
        "donde": "Publicar → ficha de un vídeo → YouTube",
        "usa": "pasos/publicar.py (REGLAS_RED, componer)",
        "que_hace": [
            "Hay dos casillas: el TÍTULO y este TEXTO, que es la descripción. "
            "El título admite 100 caracteres, pero en el móvil se corta hacia el "
            "70: la palabra clave, al principio. Un vídeo vertical de hasta 3 "
            "minutos sale como Short; el resto, como vídeo normal.",
            "Al enviarlo, el Studio le añade a la descripción los capítulos (solo "
            "si sale como vídeo, no como Short, y los hay), la llamada a la "
            "acción, la firma y los "
            "hashtags. Los hashtags sirven también de etiquetas. YouTube no "
            "acepta «<» ni «>»: se quitan solos.",
            "Las dos primeras líneas son las que se ven en la búsqueda y debajo "
            "del vídeo sin desplegar.",
            "Las etiquetas de YouTube las pone el Studio: la palabra clave del vídeo, "
            "la del proyecto y las secundarias (SEO de este proyecto), y los hashtags.",
        ],
        "si": [
            "En las dos primeras líneas, la palabra clave y qué va a aprender o "
            "ver quien lo abra (es lo que sale en la búsqueda).",
            "Después el detalle, con las palabras que alguien buscaría.",
            "Aquí sí puedes poner un enlace si está en el encargo (web, "
            "WhatsApp): en YouTube se puede pulsar.",
        ],
        "no": [
            "El título dentro de la descripción: tiene su casilla.",
            "Los capítulos a mano: los pone el Studio con sus horas.",
            "Hashtags, llamada a la acción o firma dentro del texto: van aparte.",
            "Datos que no estén en el encargo ni en el guion.",
        ],
        "plantilla": (
            "[Línea 1-2: la promesa del vídeo, lo que se va a ver]\n\n"
            "[Detalle: 2-4 frases con las palabras que alguien buscaría]\n\n"
            "[Opcional: enlace del encargo]"
        ),
        "ejemplo": (
            "Cómo organizar un torneo de videojuegos en una fiesta sin que nadie "
            "se quede mirando.\n\n"
            "Te contamos cuántos mandos hacen falta, qué juegos funcionan con "
            "grupos grandes y cómo armar las rondas para que todos jueguen."
        ),
        "prompt_ia": (
            "Escríbeme la DESCRIPCIÓN de un vídeo de YouTube (el título va "
            "aparte). Las dos primeras líneas dicen qué va a ver o aprender quien "
            "lo abra. Después 2-4 frases con las palabras que alguien buscaría. "
            "SIN hashtags, SIN capítulos, SIN llamada a la acción y SIN firma "
            "(van aparte). Sin «<» ni «>». No inventes datos.\n\nDE QUÉ VA EL "
            "VÍDEO:\n[pega aquí el guion o un resumen]"
        ),
    },
    "texto_facebook": {
        "titulo": "Texto para Facebook",
        "donde": "Publicar → ficha de un vídeo → Facebook",
        "usa": "pasos/publicar.py (REGLAS_RED, componer)",
        "que_hace": [
            "Hay dos casillas: el TÍTULO (corto) y este TEXTO, que es la "
            "descripción. Un vídeo vertical de hasta 90 segundos sale como Reel; "
            "el resto, como vídeo.",
            "Al enviarlo, el Studio le añade la llamada a la acción, la firma y "
            "los hashtags.",
            "En Facebook mucha gente ve el vídeo sin sonido: el texto tiene que "
            "explicar de qué va sin oírlo.",
        ],
        "si": [
            "Un gancho al principio y una frase que cuente el vídeo sin sonido: "
            "di con palabras lo que pasa en él.",
            "Párrafos cortos y fáciles de leer.",
            "Un tono cercano, como hablando con un cliente.",
            "Si el encargo lo trae, cómo contactar (la llamada a la acción puede "
            "pedir que envíen un mensaje o llamen).",
        ],
        "no": [
            "Hashtags, llamada a la acción o firma dentro del texto: van aparte "
            "(2 a 4 hashtags bastan).",
            "Repetir el título en la primera línea.",
            "Datos que no estén en el encargo ni en el guion.",
        ],
        "plantilla": (
            "[Gancho en una línea]\n"
            "[Qué se ve en el vídeo, para quien lo ve sin sonido]"
        ),
        "ejemplo": (
            "La parte de la fiesta que todos recuerdan.\n"
            "Consola, pantalla y mandos listos en tu casa o en tu oficina: tú "
            "pones a la gente, nosotros el juego."
        ),
        "prompt_ia": (
            "Escríbeme la DESCRIPCIÓN de un vídeo de Facebook (el título va "
            "aparte). Un gancho al principio y una frase que explique el vídeo a "
            "quien lo ve sin sonido. Tono cercano. SIN hashtags, SIN llamada a la "
            "acción y SIN firma (van aparte). No inventes datos.\n\nDE QUÉ VA "
            "EL VÍDEO:\n[pega aquí el guion o un resumen]"
        ),
    },
    "tono_redes": {
        "titulo": "Tono de los textos para redes",
        "donde": "Publicar → Cuentas y ajustes → un proyecto → Lo fijo de este proyecto",
        "usa": "pasos/publicar.py (instruccion_textos)",
        "que_hace": [
            "Se le pasa a Claude cada vez que escribe los textos de un vídeo de "
            "este proyecto, en todas las redes. Sin él, usa el tono del guion.",
            "Vale para TODOS los vídeos del proyecto: tiene que servir para "
            "cualquier tema.",
            "La firma y los hashtags fijos tienen su casilla y los añade el "
            "Studio al final de cada texto: no hace falta pedirlos aquí.",
            "Cuántos emojis se ponen lo dice «Emojis en los textos», justo debajo "
            "(Ninguno · Sobrio · Normal · Vistoso), y los de la marca tienen su "
            "casilla; aquí puedes afinar de qué tipo.",
        ],
        "si": [
            "Cómo suena la marca en redes: de tú o de usted, con o sin humor, "
            "con o sin emojis y cuántos.",
            "Palabras o expresiones de la marca que conviene usar.",
            "Lo que se evita (sonar a anuncio, mayúsculas, ciertas palabras).",
        ],
        "no": [
            "Temas, ofertas o precios concretos: cambian de un vídeo a otro y van "
            "en el encargo.",
            "La firma o los hashtags: tienen su casilla.",
            "Reglas de cada red (largo, número de hashtags): el Studio ya las "
            "aplica.",
        ],
        "plantilla": (
            "CÓMO SUENA: [tú/usted], [cercano/formal], [humor sí/no].\n"
            "EMOJIS: [ninguno / uno o dos / libres].\n"
            "PALABRAS DE LA MARCA: [las que conviene usar].\n"
            "EVITAR: [lo que nunca debe hacer]."
        ),
        "ejemplo": (
            "CÓMO SUENA: de tú, cercano y con humor ligero.\n"
            "EMOJIS: uno o dos, de juego o fiesta.\n"
            "PALABRAS DE LA MARCA: «la consola la llevamos nosotros», «tú pones "
            "a la gente».\n"
            "EVITAR: sonar a anuncio, mayúsculas, «¡no te lo pierdas!»."
        ),
        "prompt_ia": (
            "Voy a configurar el TONO de los textos con que mi marca publica "
            "vídeos en redes (TikTok, Instagram, YouTube, Facebook). Se usará en "
            "todos los vídeos, de cualquier tema. Con mis notas, escríbelo con "
            "estas etiquetas: CÓMO SUENA, EMOJIS, PALABRAS DE LA MARCA, EVITAR. "
            "Máximo 500 caracteres. Sin temas, ofertas ni precios concretos, y "
            "sin firma ni hashtags.\n\nMIS NOTAS:\n[cómo habla tu marca]"
        ),
    },
    "emojis_redes": {
        "titulo": "Emojis en los textos para redes",
        "donde": "Publicar → Cuentas y ajustes → un proyecto → Lo fijo de este proyecto",
        "usa": "pasos/publicar.py (bloque_emojis, emojis_de_ficha, vestir_con_emojis)",
        "que_hace": [
            "El NIVEL dice cuántos emojis pone Claude en cada red: Ninguno, "
            "Sobrio (uno o dos), Normal (gancho, listas y llamada a la acción) o "
            "Vistoso (siempre: título, gancho, una viñeta por párrafo, llamada a "
            "la acción y 📍 en la zona). De fábrica, Vistoso. LinkedIn y Google "
            "van siempre más sobrios, y en YouTube el título lleva uno solo, al "
            "final, para no tapar la palabra clave.",
            "Los EMOJIS DE LA MARCA son su firma: Claude los prefiere en el "
            "gancho y en la llamada a la acción de cada red. El resto los elige "
            "por el tema de cada vídeo, no los mismos ✨🔥 en todo.",
            "Si un texto sale con menos emojis de los que pide el nivel, la "
            "ficha lo avisa junto al campo. «✨ Más emojis» le añade los que "
            "faltan SIN cambiar ninguna palabra ni hashtag (el Studio lo "
            "comprueba y, si Claude cambiara algo, no toca nada). La nota SEO no "
            "cuenta los emojis.",
            "Emojis dibujados a medida NO se pueden poner en un título o una "
            "descripción: las redes solo enseñan los emojis estándar (Unicode), "
            "y uno inventado saldría como un cuadrado vacío. Lo «propio» de "
            "verdad son las combinaciones de dos (🎮➕🎉 = fiesta gamer), la "
            "lista de emojis de la marca y, en la portada, stickers o grafismo.",
        ],
        "si": [
            "En los de la marca, 2 a 5 emojis que digan qué vende: una consola, "
            "una fiesta, una entrega.",
            "Combinaciones que cuenten el servicio (🏠➡️🎉: la fiesta en casa).",
        ],
        "no": [
            "Letras o palabras en la casilla de la marca: solo emojis.",
            "Más de 12: dejan de ser una firma.",
            "Caras o banderas que no tengan que ver con la marca.",
        ],
        "plantilla": "[2 a 5 emojis de lo que vende la marca, separados por espacios]",
        "ejemplo": "🎮 🕹️ 🎉",
        "prompt_ia": (
            "Propón de 3 a 5 emojis estándar (Unicode) que sirvan de firma visual "
            "de mi marca en redes, y 3 combinaciones de dos emojis que cuenten lo "
            "que hacemos. Solo los emojis, separados por espacios, y debajo una "
            "línea con lo que cuenta cada combinación.\n\nMI MARCA:\n[qué vende, "
            "a quién y cómo suena]"
        ),
    },
    # ------------------------------------------------------------- parrilla
    "guion_parrilla": {
        "titulo": "El formato del guion (Parrilla)",
        "donde": "Automatizar → Añadir guiones, y la ficha de un guion",
        "usa": "pasos/parrilla.py (leer_guion, encargo_de, el prompt de conversión), "
               "«Pasar al Encargo» en web/app.js y, para ESPACIO FIJO y «Tipo de "
               "relato:», pasos/catalogo_visual.py (proponer) y pasos/tipo_relato.py",
        "que_hace": [
            "Todo guion de la Parrilla vive en ESTE formato, venga de un Word, un PDF, "
            "un Excel, de Claude o pegado. Lo que subes o pegas lo convierte Claude; "
            "si ya está en el formato, marca «Ya está en el formato» y se guarda tal cual.",
            "«Uso: exacto» respeta la locución palabra por palabra (solo ortografía): al "
            "pasarlo al Encargo se marca «Esto YA es el guion» y el redactor no la "
            "reescribe. Solo si no cuadra con la duración pedida la recorta o la alarga: "
            "la ficha del guion te lo avisa antes. «Uso: adaptar» toma el original como guía y la locución se "
            "escribe para la red; el redactor del Studio la vuelve a contar con el tono "
            "del estilo.",
            "«Pasar al Encargo» lee la sección PARA EL ENCARGO: el Material va al "
            "material, las Indicaciones a las indicaciones, la Llamada a la acción a "
            "«al final» (solo en «adaptar»: en «exacto» ya va dentro de la locución), "
            "y la Duración y el Formato a los suyos. Si falta algo, se avisa.",
            "Si PARA EL ENCARGO trae varios «- Material:», son varios vídeos (por "
            "ejemplo, uno vertical y uno horizontal): la ficha deja elegir cuál pasas.",
            "Cambiar Uso, Formato o Duración en la ficha cambia su línea en el texto "
            "(y en PARA EL ENCARGO si hay uno solo).",
            "ESTADOS DEL ESPACIO y «Estado:» (opcionales, solo con «Tipo de relato: "
            "espacio_que_cambia» e «Imágenes: guion»): la sección dice qué cambia en cada "
            "estado respecto a la imagen base, en inglés y acumulado («- despues: the old "
            "mirror is replaced by a round backlit mirror»; el estado que es la base tal "
            "cual se deja vacío), y cada ESCENA lleva «Estado: antes» o el que toque. Cada "
            "plano edita la imagen de SU estado, y esos estados mandan sobre los que "
            "deduce el Studio. Una escena sin «Estado:» es la base.",
            "«Marca: ✗» o «Marca: ✓» (opcional, en una ESCENA, después de «ESCENA n» y "
            "antes de «Visual»): la escena enseña lo que NO se hace (✗) o lo que SÍ (✓). "
            "Al crear el vídeo, sus planos llevan una cruz roja o un check verde arriba en "
            "una esquina, que salta con la primera palabra; se mueve, se cambia de tamaño o "
            "se quita en «✨ Elementos de esta imagen». No cambia ninguna imagen.",
            "En un vídeo de FOTO, una medida dicha con su unidad en la «Voz:» («el pasillo "
            "pide ochenta centímetros», «1,20 m») puede salir dibujada encima de su foto "
            "(una cota con la cifra, el arco de la puerta o la zona): «📐 Medidas sobre las "
            "fotos», en Imágenes. Solo se dibuja la cifra que dice la voz, tal cual.",
            "En los vídeos que salen de la Parrilla, una línea «Visual:» sin cámara ya no "
            "recibe un encuadre al azar: si quieres un primer plano o un detalle, dilo en "
            "la línea («Close-up of…», «Detalle de…»).",
            "PORTADA (opcional): «- Texto:» son las 2–5 palabras grandes de la portada e "
            "«- Imagen:» describe la imagen de fondo (quién o qué sale, dónde, encuadre y "
            "luz), sin letras. Viaja con el vídeo y en Publicar → Portada sale «Portada "
            "propuesta en el guion»: «Crear esta portada» dibuja solo el fondo (se paga "
            "una imagen, con aviso) y el Studio pone el texto encima, sin faltas.",
            "ESPACIO FIJO (opcional) es para los vídeos que ocurren enteros en un "
            "mismo sitio: «- Sitio:» (un nombre corto), «- Descripción:» (cómo es, en "
            "una frase), «- Luz:» y «- Secundarios:» (otros sitios que sí pueden "
            "salir, «Nombre: descripción» separados por «;» o uno por línea). Viaja al "
            "Encargo y, con él, el reparto de sitios usa UN solo sitio con esa "
            "descripción tal cual, pone ahí todos los tramos (salvo los que el guion "
            "sitúe en un secundario) y no pone cabeceras de sitio. Sin descripción "
            "no cuenta. La imagen del sitio (opcional) se sube en «El espacio fijo» "
            "de «Un vídeo nuevo» después de «Pasar al Encargo».",
            "«Tipo de relato:» (opcional, en la cabecera) dice CÓMO se cuenta en "
            "imágenes: «espacio_que_cambia (objeto | acabados | estado | hora)» es un "
            "sitio que se ve siempre igual y en el que solo cambia lo que dice la voz "
            "(cada plano se genera editando una imagen base que apruebas antes); "
            "«recorrido», varios ambientes de un mismo lugar con la misma luz y "
            "materiales; «escenario_y_apoyos», un sitio con secundarios; «producto», "
            "el producto manda y el fondo no se mueve; «clase», una clase. Vale la "
            "clave o el nombre («Un espacio que cambia (acabados)»), con o sin "
            "tildes. Sin la línea, manda el tipo de relato del estilo; si tampoco "
            "hay, con ESPACIO FIJO es «escenario y apoyos» y sin él, «documental».",
            "«Imágenes: guion» (opcional, en la cabecera) hace que cada imagen siga su "
            "línea «Visual:» y no lo que dice la voz: cada línea es un plano (con su "
            "cámara si la escribes: «plano general desde la puerta»), la voz solo "
            "marca los tiempos y el guion visual se revisa y se aprueba en el paso "
            "Imágenes antes de dibujar. Sin la línea, las imágenes ilustran la voz.",
            "«Visual (entra con «abre el menú»): …» (opcional, con «Imágenes: guion»): "
            "esa imagen entra justo cuando la voz dice esas palabras. Copia de 2 a 8 "
            "palabras SEGUIDAS de la «Voz:» de la escena, tal cual («paso 3» y «paso "
            "tres» valen igual). Las demás imágenes del bloque se reparten el resto. Va "
            "mejor con «Uso: exacto»: con «adaptar», Claude reescribe la voz y esas "
            "palabras pueden no estar. Si no casan, la Parrilla lo avisa y el guion "
            "visual no se aprueba solo. También se escribe en el campo «Entra con» del "
            "guion visual. No cambia ninguna imagen: solo cuándo entra.",
            "«Texto en pantalla:» todavía no se pone solo en el vídeo: añádelo después en "
            "«✨ Elementos de esta imagen».",
            "Lo que va detrás de «Voz:» se lee en voz alta; las notas («Música: …», «Nota: …», "
            "«(pausa)») se quedan fuera y la ficha dice cuáles. Vale también «Locución:», "
            "«Voz en off:», «Visual 2:» o «ESC. 2».",
        ],
        "si": [
            "Una línea de cabecera por dato: «Uso:», «Formato:», «Duración:»…",
            "«Voz» solo con lo que se oye; «Visual» con una imagen fija concreta.",
            "La locución completa y seguida en «- Material:» de PARA EL ENCARGO.",
            "Las reglas fijas del cliente en MARCA DEL CLIENTE, no en cada escena.",
            "«Duración: la elijo en el Encargo» si el original no la dice.",
            "La descripción de ESPACIO FIJO como la quieres ver: va tal cual a todas "
            "las imágenes (mejor en inglés, que es lo que lee el generador).",
            "«Tipo de relato: espacio_que_cambia (acabados)» junto con ESPACIO FIJO "
            "para un antes y después o varias versiones del mismo sitio.",
            "Un ESPACIO FIJO que haga verdad lo que cuenta la voz, con distancias: si "
            "la mampara choca con el inodoro, «the toilet bowl only 0.4 m from the "
            "shower glass»; un baño holgado dibuja lo contrario del vídeo.",
        ],
        "no": [
            "Diálogos entre personajes: el Studio narra con UNA voz (en «exacto» "
            "se marcan con ⚠ y se propone la versión en voz en off).",
            "Inventar teléfonos, precios o enlaces: si falta el CTA, «[FALTA CTA]».",
            "Configuración técnica (cámara, modelo, aspect ratio): se ignora.",
            "Cambiar los nombres de las etiquetas: el programa las busca tal cual.",
        ],
        "plantilla": (
            "G01 — [Título]\n"
            "Cliente / proyecto: [cliente]\n"
            "Uso: adaptar\n"
            "Red: [TikTok / Reels / Shorts / YouTube / Facebook, o sin definir]\n"
            "Formato: vertical\n"
            "Duración: la elijo en el Encargo\n"
            "Locución estimada: … palabras ≈ … s\n"
            "Objetivo: [qué tiene que conseguir]\n"
            "CTA: [qué se pide al final]\n"
            "Tono: [cómo suena]\n"
            "Tipo de relato: documental | espacio_que_cambia (objeto | acabados | estado | hora) "
            "| recorrido | escenario_y_apoyos | producto | clase  (opcional: deja uno o bórrala)\n"
            "Imágenes: voz | guion  (opcional: «guion» si cada imagen sigue su línea «Visual:»)\n"
            "\n"
            "ESPACIO FIJO (opcional: bórralo si el vídeo cambia de sitio)\n"
            "- Sitio: [nombre corto]\n"
            "- Descripción: [cómo es el sitio, en una frase; va tal cual a todas las imágenes]\n"
            "- Luz: [hora del día y fuente de luz]\n"
            "- Secundarios: ninguno\n"
            "\n"
            "ESCENA 1\n"
            "Visual: [una imagen fija: quién, dónde, qué hace]\n"
            "Voz: «[lo que se oye]»\n"
            "Texto en pantalla: [si lo hay]\n"
            "\n"
            "ESCENA 2\n"
            "Visual: …\n"
            "Voz: «…»\n"
            "Texto en pantalla: …\n"
            "\n"
            "MARCA DEL CLIENTE\n"
            "- Mostrar: ninguna\n"
            "- Evitar: ninguna\n"
            "- Otras reglas: ninguna\n"
            "\n"
            "PARA EL ENCARGO\n"
            "- Material: [la locución completa seguida]\n"
            "- Indicaciones: [tono + objetivo + notas visuales clave]\n"
            "- Llamadas a la acción: [la del CTA]\n"
            "- Duración: elegir en el Encargo · Formato: vertical\n"
            "\n"
            "AVISOS\n"
            "- ninguno"
        ),
        "ejemplo": (
            "EP01 — Simple o doble: la bandeja manda\n"
            "Cliente / proyecto: Cocinas Lima\n"
            "Uso: adaptar\n"
            "Red: TikTok\n"
            "Formato: vertical\n"
            "Duración: 45 s\n"
            "Locución estimada: 105 palabras ≈ 42 s\n"
            "Objetivo: que pidan la medida de su fregadero\n"
            "CTA: Escríbenos por WhatsApp con la medida\n"
            "Tono: cercano, práctico\n"
            "\n"
            "ESCENA 1\n"
            "Visual: dos fregaderos de acero lado a lado en una encimera blanca\n"
            "Voz: «Por fuera miden casi lo mismo. Por dentro, la historia cambia.»\n"
            "Texto en pantalla: ¿Simple o doble?\n"
            "\n"
            "ESCENA 2\n"
            "Visual: unas manos meten una bandeja de horno grande en el fregadero simple\n"
            "Voz: «Coge la bandeja más grande que lavas y métela en el simple: entra tumbada.»\n"
            "\n"
            "MARCA DEL CLIENTE\n"
            "- Mostrar: acero inoxidable, cocinas reales\n"
            "- Evitar: marcas ajenas\n"
            "- Otras reglas: ninguna\n"
            "\n"
            "PARA EL ENCARGO\n"
            "- Material: Por fuera miden casi lo mismo. Por dentro, la historia cambia. Coge la bandeja más grande que lavas y métela en el simple: entra tumbada.\n"
            "- Indicaciones: cercano y práctico; una sola idea (la bandeja manda); mostrar la bandeja entrando en cada fregadero.\n"
            "- Llamadas a la acción: Escríbenos por WhatsApp con la medida\n"
            "- Duración: 45 s · Formato: vertical\n"
            "\n"
            "AVISOS\n"
            "- ninguno"
        ),
        # EL PROMPT DEL ANEXO del dueño, tal cual: es el mismo que usa
        # pasos/parrilla.py al convertir (lo comprueba pasos/prueba_parrilla.py).
        "prompt_ia": (
            "Convierte el guion que pego al final al formato del Studio.\n"
            "\n"
            "MODO: [exacto | adaptar]\n"
            "- exacto: la locución del original se respeta palabra por palabra. Solo corriges ortografía y puntuación. No inventas frases.\n"
            "- adaptar: el original es una guía de ideas. Escribe la locución final respetando el orden, el tono, el objetivo y el CTA, y ajustándola a la red.\n"
            "\n"
            "REGLAS GENERALES\n"
            "1. El Studio narra con UNA sola voz sobre imágenes fijas.\n"
            "   - Diálogos entre personajes → en \"exacto\", márcalos con ⚠ y propone debajo una versión en voz en off. En \"adaptar\", pásalos directamente a voz en off.\n"
            "   - Ignora la configuración técnica (modelo, cámara, aspect ratio, audio).\n"
            "2. \"Voz\" solo lleva lo que se oye, sin acotaciones ni emojis.\n"
            "3. \"Visual\" describe una imagen fija concreta: quién, dónde, qué hace, qué se ve. Si una escena tiene varios momentos, usa varias líneas Visual.\n"
            "4. Duración:\n"
            "   - Si el original la indica, úsala. En \"exacto\" avisa con ⚠ si la locución no cabe (sin recortar); en \"adaptar\", ajústala.\n"
            "   - Si no la indica, pon \"Duración: la elijo en el Encargo\".\n"
            "   - Siempre calcula la locución estimada (unas 2,5 palabras por segundo).\n"
            "5. Tiempos por escena solo si el original los trae; si no, numera las escenas.\n"
            "6. Las reglas fijas del cliente (qué mostrar, qué evitar, colores, frases de marca) van a MARCA DEL CLIENTE, no dentro de las escenas.\n"
            "7. No inventes datos: teléfonos, precios o enlaces solo si están en el original. Si falta el CTA, pon [FALTA CTA].\n"
            "8. ESPACIO FIJO solo si el original dice que todo el vídeo ocurre en un mismo sitio (un local, una cocina, un plató). Si no lo dice, no pongas esa sección.\n"
            "9. \"Tipo de relato\" solo si el original pide una forma concreta de contarlo en imágenes: \"espacio_que_cambia (objeto | acabados | estado | hora)\" si es UN sitio que se ve siempre igual y en el que solo cambia lo que dice la voz (un antes y después, tres paletas, una sala vacía → montada); \"recorrido\" si son varios ambientes de un mismo lugar; \"escenario_y_apoyos\" si es un sitio con otros secundarios; \"producto\" si el producto manda y el fondo no cambia; \"clase\" si es una clase. Si no lo pide, quita la línea.\n10. \"Imágenes: guion\" solo si el original pide que las imágenes sigan las líneas «Visual:» y no lo que dice la voz (un guion de plano a plano, con su cámara); entonces cada línea «Visual:» es una imagen fija concreta, con quién, dónde, qué hace y desde dónde se ve. Si no lo pide, quita la línea.\n"
            "11. Con \"Tipo de relato: espacio_que_cambia\" y \"Imágenes: guion\", pon en cada ESCENA una línea \"Estado:\" con la etiqueta del estado del sitio en esa escena (corta, en minúsculas y sin espacios: antes, despues, paleta_1…) y la sección ESTADOS DEL ESPACIO con lo que cambia en cada estado respecto a la imagen base, EN INGLÉS y acumulado (el «después» dice todo lo que cambió, no solo lo último); el estado que es la base tal cual se deja vacío. Si no, quita las líneas «Estado:» y esa sección.\n"
            "12. PORTADA solo si el original habla de la portada o la miniatura, o si te la piden: \"Texto\" son las 2–5 palabras grandes que irán encima (en el idioma del vídeo, sin emojis) e \"Imagen\" describe la imagen de fondo en una frase concreta (quién o qué sale, dónde, el encuadre y la luz), SIN letras, logotipos ni marcas de agua: el texto lo pone el Studio aparte. Si no, quita esa sección.\n"
            "13. \"Marca\" solo si el original enseña en una escena lo que NO se debe hacer o lo que SÍ (un error y su solución, un antes y después, lo correcto frente a lo incorrecto): pon en esa ESCENA, después de «ESCENA n» y antes de «Visual», la línea \"Marca: ✗\" (lo que no se hace) o \"Marca: ✓\" (lo que sí). El Studio pone en sus planos una cruz roja o un check verde. Si no, quita la línea.\n"
            "14. \"Entra con\" solo con \"Imágenes: guion\" y \"Uso: exacto\", cuando una imagen tiene que verse justo cuando la voz dice algo (un paso de un tutorial, un botón, un objeto que se nombra): escribe esa línea como `Visual (entra con «palabras»): …`, con 2 a 8 palabras SEGUIDAS copiadas tal cual de la «Voz:» de esa escena. La primera línea Visual del vídeo no la lleva. Si no hace falta, escribe «Visual:» a secas.\n"
            "15. \"Personas: no\" solo si el original pide que no salga nadie en las imágenes (una clase sobre un espacio, un tutorial de objetos, un antes y después de una habitación): entonces ninguna línea «Visual:» nombra personas, manos ni siluetas. Si no lo pide, quita la línea.\n"
            "16. \"Estilo\" solo si el original nombra el estilo del Studio con el que se hace el vídeo: escribe su nombre tal cual. Si no lo nombra, quita la línea.\n"
            "17. \"Estructura: clase\" solo si el original es una clase, un taller o un tutorial que enseña a HACER algo paso a paso, con \"Uso: adaptar\" y más de 2 minutos: el Studio lo escribe con objetivo, partes, una pregunta de comprobación y un resumen. No es lo mismo que \"Tipo de relato: clase\", que solo decide cómo se dibuja. Si no, quita la línea.\n"
            "\n"
            "AJUSTE POR RED (en \"adaptar\" aplícalo; en \"exacto\" solo avisa con ⚠ si algo no encaja)\n"
            "- TikTok / Reels / Shorts: vertical. Gancho en los primeros 2–3 s. Un cambio de plano cada 1–3 s. Texto en pantalla frecuente y grande, que refuerce la voz. CTA corto (comenta, guárdalo, link en bio, escríbenos). En TikTok, las palabras clave del tema dichas en la voz.\n"
            "- YouTube largo: horizontal. En los primeros 15–30 s, la promesa de qué se va a ver. Ritmo más pausado, con bloques que puedan ser capítulos. Poco texto en pantalla, solo datos clave. CTA: suscribirse o enlace en la descripción.\n"
            "- Facebook: vertical u horizontal. Gancho temprano. Que se entienda sin sonido, con texto en pantalla. CTA: enviar mensaje o llamar.\n"
            "- Si no se indica red, no ajustes nada y pon \"Red: sin definir\".\n"
            "\n"
            "FORMATO DE SALIDA (exactamente así)\n"
            "\n"
            "ID — Título\n"
            "Cliente / proyecto: …\n"
            "Uso: exacto | adaptar\n"
            "Red: …\n"
            "Formato: vertical | horizontal\n"
            "Duración: … s | la elijo en el Encargo\n"
            "Locución estimada: … palabras ≈ … s\n"
            "Objetivo: …\n"
            "CTA: …\n"
            "Tono: …\n"
            "Tipo de relato: … (opcional; quita la línea si no hace falta)\n"
            "Imágenes: … (opcional: «guion» si cada imagen sigue su línea «Visual:»; si no, quita la línea)\n"
            "Personas: … (opcional: «no» si en las imágenes no debe salir nadie; si no, quita la línea)\n"
            "Estilo: … (opcional: el nombre del estilo del Studio con el que se hace; si no, quita la línea)\n"
            "Estructura: … (opcional: «clase» si enseña algo paso a paso; si no, quita la línea)\n"
            "\n"
            "ESPACIO FIJO (solo si todo el vídeo ocurre en un mismo sitio; si no, quita esta sección)\n"
            "- Sitio: [nombre corto del sitio]\n"
            "- Descripción: [cómo es el sitio, en una frase; va tal cual a todas las imágenes]\n"
            "- Luz: [hora del día y fuente de luz]\n"
            "- Secundarios: [otros sitios que sí pueden salir, «Nombre: descripción» separados por «;», o ninguno]\n"
            "\n"
            "ESTADOS DEL ESPACIO (solo con espacio_que_cambia e «Imágenes: guion»; si no, quita esta sección)\n"
            "- antes: [vacío: es la imagen base tal cual]\n"
            "- despues: [lo que cambia respecto a la base, en inglés]\n"
            "\n"
            "ESCENA 1 (tiempo, si lo hay)\n"
            "Estado: … (solo con ESTADOS DEL ESPACIO; si no, quita la línea)\n"
            "Marca: ✗ o ✓ (solo si la escena enseña lo que no se hace o lo que sí; si no, quita la línea)\n"
            "Visual: …\n"
            "Visual (entra con «palabras de la voz»): … (opcional: solo con «Imágenes: guion»; si no, «Visual:» a secas)\n"
            "Voz: «…»\n"
            "Texto en pantalla: …\n"
            "\n"
            "(…resto de escenas…)\n"
            "\n"
            "CIERRE DE MARCA: … (si lo hay)\n"
            "\n"
            "PORTADA (opcional; si no, quita esta sección)\n"
            "- Texto: [2–5 palabras grandes para la portada]\n"
            "- Imagen: [la imagen de fondo: quién o qué sale, dónde, encuadre y luz; sin letras]\n"
            "\n"
            "MARCA DEL CLIENTE (va una vez en su estilo, no en cada vídeo)\n"
            "- Mostrar: …\n"
            "- Evitar: …\n"
            "- Otras reglas: …\n"
            "(Si el guion no trae nada: \"ninguna\")\n"
            "\n"
            "VERSIONES POR RED (solo si hay más de una red)\n"
            "- Para cada red: qué cambia en el gancho, el texto en pantalla y el CTA.\n"
            "- Indica qué redes pueden compartir el mismo vídeo (mismo formato y duración) y cuáles necesitan su propio vídeo en el Studio.\n"
            "\n"
            "PARA EL ENCARGO (uno por cada vídeo distinto que haga falta)\n"
            "- Material: [locución completa seguida]\n"
            "- Indicaciones: [tono + objetivo + notas visuales clave, en 3–5 líneas]\n"
            "- Llamadas a la acción: …\n"
            "- Duración: … | elegir en el Encargo · Formato: vertical | horizontal\n"
            "\n"
            "AVISOS\n"
            "- [lista de ⚠, o \"ninguno\"]\n"
            "\n"
            "GUION ORIGINAL:\n"
            "<pega aquí>"
        ),
    },
    "pedir_guiones": {
        "titulo": "Pedir guiones a Claude (Parrilla)",
        "donde": "Automatizar → Añadir guiones → Pedir a Claude",
        "usa": "pasos/parrilla.py (instruccion_pedir)",
        "que_hace": [
            "Claude escribe guiones NUEVOS directamente en el formato del Studio, de "
            "cinco en cinco y sin repetir ideas dentro de la misma tanda.",
            "Usa solo lo que escribes aquí y los datos de la caja (red, formato, "
            "duración, notas): no busca en internet ni inventa teléfonos, precios o "
            "enlaces. Si falta el CTA, lo deja como [FALTA CTA].",
            "Cada guion queda «pendiente» en la Parrilla: revísalo en su ficha antes "
            "de pasarlo al Encargo.",
        ],
        "si": [
            "Di el cliente, el tema, a quién va y qué tiene que conseguir.",
            "Los datos que tienen que salir (servicios, zonas, oferta vigente).",
            "El CTA exacto (WhatsApp, enlace en bio, llamar).",
            "Ángulos o series que quieras («errores frecuentes», «antes y después»).",
        ],
        "no": [
            "Pedir 30 sin decir de qué: salen genéricos y parecidos.",
            "Precios o datos que no confirmas: los usará tal cual.",
        ],
        "plantilla": (
            "CLIENTE: [nombre y a qué se dedica].\n"
            "PÚBLICO: [a quién va].\n"
            "OBJETIVO: [qué tiene que conseguir cada vídeo].\n"
            "TEMAS O ÁNGULOS: [ideas o series].\n"
            "DATOS QUE PUEDEN SALIR: [servicios, zonas, oferta].\n"
            "CTA: [lo que se pide al final].\n"
            "EVITAR: [lo que no debe salir]."
        ),
        "ejemplo": (
            "CLIENTE: EstadoPlay, alquiler de consolas para fiestas en Lima.\n"
            "PÚBLICO: padres que organizan cumpleaños de niños de 6 a 12 años.\n"
            "OBJETIVO: que escriban por WhatsApp para reservar.\n"
            "TEMAS O ÁNGULOS: errores al organizar un cumpleaños; qué juegos funcionan "
            "con muchos niños; cómo se monta todo en una hora.\n"
            "DATOS QUE PUEDEN SALIR: llevamos y montamos la consola, el televisor y los "
            "mandos; también karaoke y simulador.\n"
            "CTA: escríbenos por WhatsApp.\n"
            "EVITAR: precios."
        ),
        "prompt_ia": (
            "Voy a pedir guiones de vídeo corto a un sistema que los escribe en un "
            "formato fijo. Con mis notas, escribe la petición con estas etiquetas: "
            "CLIENTE, PÚBLICO, OBJETIVO, TEMAS O ÁNGULOS, DATOS QUE PUEDEN SALIR, CTA, "
            "EVITAR. Sin inventar datos: si falta algo, escribe «[confirmar]».\n\n"
            "MIS NOTAS:\n[pega aquí tus notas]"
        ),
    },
    # El SEO de Publicar (rama `publicar-seo`, 18-10-2026). Lo usan
    # `pasos/publicar_seo.py` (bloque_instruccion, nota, campos_extra) y
    # `publicar.componer`: si cambia lo que hacen estos campos, se revisan.
    "palabra_clave": {
        "titulo": "Palabra clave (SEO)",
        "donde": "Publicar → Cuentas y ajustes → SEO de este proyecto, y la ficha de cada vídeo",
        "usa": "pasos/publicar_seo.py (palabra_del_video, bloque_instruccion, nota, etiquetas_youtube, "
               "nombre_fichero), pasos/seo_real.py (relevancia, investigar, nota) y "
               "pasos/seo_canal.py (tu canal y Google Trends)",
        "que_hace": [
            "Es la frase por la que quieres que te ENCUENTREN. Claude la pone en la "
            "primera línea de cada red y otra vez en las dos primeras líneas de la "
            "descripción de YouTube. En el título de YouTube y Facebook van sus "
            "PALABRAS donde suenen natural, junto al gancho (no hace falta la frase "
            "entera ni al principio).",
            "La del proyecto vale para los vídeos que TRATAN de eso: si el guion y el "
            "material de un vídeo no la dicen, en ese vídeo no se usa (ni en la nota, "
            "ni en lo que se pide a Claude, ni en las etiquetas). La de un vídeo (en "
            "su ficha) manda siempre. Al escribir los textos, Claude propone una más "
            "concreta para ese vídeo, y tú la aceptas o no.",
            "«Investigar búsquedas» (en la ficha) te dice qué frases de tu vídeo busca "
            "la gente de verdad (autocompletado de YouTube y Google), cuánta "
            "competencia tienen (con la clave de YouTube) y cómo te fueron en tu "
            "cuenta. «Usar» pone la elegida como palabra del vídeo.",
            "Con tu canal de YouTube conectado (Configuración → YouTube: tu canal), "
            "también salen las búsquedas que ya te traen vistas, y la columna "
            "«Tendencia» (Google Trends) dice si una frase sube o baja en el sitio del "
            "proyecto (Perú si no eliges otro en «Dónde se mide lo que busca la gente»).",
            "También va en las etiquetas de YouTube y en el nombre con el que se sube "
            "el MP4. La nota SEO de cada red mide si es del vídeo, si se busca y cómo "
            "te fue; dónde está colocada cuenta dentro de la relevancia.",
        ],
        "si": [
            "Una frase de 2 a 6 palabras, como la escribiría tu cliente en el "
            "buscador: «alquiler de consolas en Lima».",
            "Las secundarias, de 2 a 8: los servicios o los momentos concretos "
            "(«fiestas infantiles», «eventos corporativos»).",
            "La zona tal como la busca la gente: ciudad, país y distritos si importan.",
        ],
        "no": [
            "Una sola palabra suelta («consolas»): compite con todo el mundo.",
            "Frases que nadie escribe («soluciones lúdicas integrales»).",
            "Repetir la misma palabra clave en todos los vídeos si cada uno va de "
            "otra cosa: para eso está la de cada vídeo.",
            "Una palabra que el vídeo no trata, por mucho que se busque: quien la "
            "busca no encuentra lo que espera, se va, y eso hunde el vídeo.",
        ],
        "plantilla": (
            "PRINCIPAL: [lo que haces] en [ciudad]\n"
            "SECUNDARIAS: [servicio 1], [servicio 2], [momento o público]\n"
            "ZONA: [ciudad, país (distritos)]"
        ),
        "ejemplo": (
            "PRINCIPAL: alquiler de consolas en Lima\n"
            "SECUNDARIAS: fiestas infantiles, eventos corporativos, simulador de "
            "carreras, karaoke para fiestas\n"
            "ZONA: Lima, Perú (Miraflores, Surco, San Borja)"
        ),
        "prompt_ia": (
            "Quiero las palabras clave SEO de mi negocio para vídeos en TikTok, "
            "Instagram, YouTube y Facebook. Dame: una PRINCIPAL (2 a 6 palabras, "
            "como la escribiría mi cliente en el buscador), de 3 a 8 SECUNDARIAS y la "
            "ZONA. Sin inventar servicios que no ofrezco.\n\nMI NEGOCIO:\n[qué "
            "haces, para quién y dónde]"
        ),
    },
    "ubicacion_instagram": {
        "titulo": "Ubicación de Instagram",
        "donde": "Publicar → Cuentas y ajustes → SEO de este proyecto → Instagram",
        "usa": "pasos/publicar_seo.py (campos_extra: location_id)",
        "que_hace": [
            "Instagram etiqueta el Reel con un lugar: sale en la búsqueda de ese sitio "
            "y ayuda a que lo vea gente de la zona.",
            "Upload-Post pide el NÚMERO del lugar (el id de un Lugar o de una Página "
            "de Facebook), no su nombre. El nombre de al lado es solo para leerlo "
            "aquí.",
        ],
        "si": [
            "Busca el lugar en Facebook (tu propia Página de empresa con dirección, "
            "o la ciudad). En su página, «Información» o la dirección de la web: el "
            "número largo es el id (facebook.com/…-106042326099451).",
            "Pega solo las cifras.",
        ],
        "no": [
            "El nombre del lugar o el enlace entero: solo el número.",
            "Una ubicación que no es donde trabajas.",
        ],
        "plantilla": "[solo cifras, de 5 a 25]",
        "ejemplo": "106042326099451",
        "prompt_ia": (
            "¿Cómo encuentro el id numérico de la Página de Facebook de mi empresa (o "
            "de mi ciudad) para usarlo como ubicación de Instagram en una API? "
            "Explícamelo paso a paso desde el navegador.\n\nMI PÁGINA O CIUDAD:\n[nombre]"
        ),
    },
    "categoria_youtube": {
        "titulo": "Categoría e idioma en YouTube",
        "donde": "Publicar → Cuentas y ajustes → SEO de este proyecto → YouTube",
        "usa": "pasos/publicar_seo.py (campos_extra: categoryId, defaultLanguage, defaultAudioLanguage)",
        "que_hace": [
            "La categoría le dice a YouTube con qué vídeos se parece el tuyo: ayuda a "
            "que lo recomiende al lado de los parecidos.",
            "El idioma del título y la descripción y el del audio le dicen a quién "
            "enseñarlo. «Español de Latinoamérica» es el de Perú.",
        ],
        "si": [
            "La categoría de lo que se VE en el vídeo: un alquiler para fiestas es "
            "«Entretenimiento» o «Viajes y eventos»; un tutorial, «Consejos y estilo» "
            "o «Educación»; partidas de videojuegos, «Videojuegos».",
            "El audio en «Español de Latinoamérica» si la voz es de aquí.",
        ],
        "no": [
            "Cambiar la categoría en cada vídeo sin motivo: el canal se lee mejor si es "
            "constante.",
        ],
        "plantilla": "CATEGORÍA: [la más parecida] · IDIOMA: es · AUDIO: es-US",
        "ejemplo": "CATEGORÍA: Entretenimiento · IDIOMA: es · AUDIO: es-US",
        "prompt_ia": (
            "¿Qué categoría de YouTube encaja mejor con un canal que publica estos "
            "vídeos? Dame una y por qué.\n\nMIS VÍDEOS:\n[de qué van]"
        ),
    },
    "hecho_para_ninos": {
        "titulo": "«Hecho para niños» en YouTube",
        "donde": "Publicar → Cuentas y ajustes → SEO de este proyecto → YouTube",
        "usa": "pasos/publicar_seo.py (campos_extra: selfDeclaredMadeForKids)",
        "que_hace": [
            "Es una declaración legal: el vídeo está pensado PARA que lo vean niños. "
            "YouTube le quita los comentarios, las notificaciones, la lista de "
            "reproducción final y casi toda la publicidad personalizada, y le baja "
            "mucho el alcance.",
            "Viene apagado de fábrica.",
        ],
        "si": [
            "Márcalo solo si quien va a VER el vídeo es un niño (dibujos, canciones "
            "infantiles, juegos para niños).",
        ],
        "no": [
            "Un vídeo para PADRES que contratan una fiesta infantil NO es para niños: "
            "va a adultos aunque salgan niños o se hable de cumpleaños.",
        ],
        "plantilla": "¿Lo ve un niño? sí → marcar · no (padres, empresas) → no marcar",
        "ejemplo": "Alquiler de consolas para cumpleaños, dirigido a padres → NO marcar",
        "prompt_ia": (
            "Según la normativa de YouTube (COPPA), ¿este vídeo es «hecho para "
            "niños»? Explícame por qué.\n\nEL VÍDEO:\n[de qué va y a quién se dirige]"
        ),
    },
    "marca_cliente": {
        "titulo": "La marca del cliente (Parrilla)",
        "donde": "Automatizar → Marca del cliente",
        "usa": "pasos/parrilla.py (marca_de, marca_texto: va en el contexto de convertir, "
               "pedir y «Desde mis resultados») y pasos/guionista.py (el chat)",
        "que_hace": [
            "Se apunta UNA vez por proyecto y Claude la recibe en todo lo que escribe o "
            "convierte para él: subir un documento, pegar, pedir guiones, «Desde mis "
            "resultados» y la conversación.",
            "Claude la copia en la sección MARCA DEL CLIENTE de cada guion y la respeta en "
            "las escenas (lo que se muestra y lo que se evita).",
            "El «CTA de siempre» se usa cuando el guion no trae uno: en vez de [FALTA CTA].",
            "No toca el estilo ni ningún vídeo: es solo para escribir guiones. Lo que va en la "
            "imagen se sigue decidiendo en el estilo.",
        ],
        "si": [
            "Quién es en una o dos frases: a qué se dedica, dónde, a quién vende.",
            "Mostrar y Evitar, concretos: «consolas y mandos reales», «nada de marcas ajenas».",
            "El tono en palabras sencillas: «de tú, cercano, con humor ligero».",
            "El CTA tal como se dice: «Escríbenos por WhatsApp para reservar».",
        ],
        "no": [
            "Precios u ofertas que caducan: ponlos en la petición de cada tanda.",
            "Instrucciones de imagen detalladas (luz, encuadre): son del estilo.",
            "Copiar aquí un guion entero: es lo de siempre de la marca, no un vídeo.",
        ],
        "plantilla": (
            "QUIÉN ES: [a qué se dedica, dónde, a quién vende].\n"
            "MOSTRAR: [productos, lugares, gente que debe salir].\n"
            "EVITAR: [lo que no debe salir nunca].\n"
            "TONO: [cómo habla la marca].\n"
            "CTA DE SIEMPRE: [lo que se pide al final].\n"
            "OTRAS REGLAS: [colores, frases de marca…]."
        ),
        "ejemplo": (
            "QUIÉN ES: EstadoPlay, alquiler de consolas para fiestas y eventos en Lima.\n"
            "MOSTRAR: consolas, mandos y pantallas reales; gente jugando en casa o en una oficina.\n"
            "EVITAR: marcas de videojuegos en primer plano; precios.\n"
            "TONO: de tú, cercano y con humor ligero.\n"
            "CTA DE SIEMPRE: Escríbenos por WhatsApp para reservar.\n"
            "OTRAS REGLAS: «la consola la llevamos nosotros» como frase de marca."
        ),
        "prompt_ia": (
            "Voy a apuntar la MARCA de un cliente para que una IA escriba sus guiones de vídeo. "
            "Con mis notas, escríbela con estas etiquetas: QUIÉN ES, MOSTRAR, EVITAR, TONO, "
            "CTA DE SIEMPRE, OTRAS REGLAS. Frases cortas. Sin precios ni ofertas que caduquen. "
            "No inventes nada: si falta algo, escribe «[confirmar]».\n\n"
            "MIS NOTAS:\n[pega aquí lo que sabes del cliente]"
        ),
    },
    "chat_guiones": {
        "titulo": "Conversar con Claude (Parrilla)",
        "donde": "Automatizar → Añadir guiones → Conversar con Claude",
        "usa": "pasos/guionista.py",
        "que_hace": [
            "Es un chat con Claude, como el de claude.ai: recuerda lo que habláis en esa "
            "conversación y conoce la marca del proyecto y el formato del guion del Studio.",
            "Cada guion completo que escribe sale con el botón «Guardar en la Parrilla» (queda "
            "pendiente, como los demás). Si le pides cambios, lo devuelve entero otra vez.",
            "📎 Capturas: lee imágenes. Para analizar una cuenta de Instagram o TikTok, haz "
            "capturas del perfil o de los reels con las vistas a la vista y pégalas.",
            "🌐 Buscar en internet (por mensaje, apagado de fábrica): busca y abre páginas. "
            "Instagram y TikTok no enseñan los reels sin iniciar sesión, así que ahí pedirá "
            "capturas. Lo que saque de fuera lleva su fuente y un aviso ⚠ para confirmarlo.",
            "📊 Con mis resultados: le pasa tus vídeos de este proyecto que mejor funcionaron, "
            "con las cifras guardadas en Publicar.",
            "Opus escribe como en claude.ai; Sonnet contesta antes. Usa tokens de la "
            "suscripción, sin coste en dólares.",
        ],
        "si": [
            "Empieza contándole el cliente, el objetivo y la red.",
            "Pídele primero ideas y luego el guion de la que te guste.",
            "Corrige como a una persona: «más corto», «el gancho más directo», «sin precios».",
            "Para copiar lo que funciona a otra cuenta: capturas con sus vistas + «¿qué les funciona?».",
        ],
        "no": [
            "Pedirle que entre en Instagram o TikTok: no puede sin iniciar sesión.",
            "Dar por buenos datos de internet sin mirarlos: confírmalos antes de grabar.",
            "Una matriz de 50 guiones por el chat: para eso, «Subir un documento».",
        ],
        "plantilla": (
            "CLIENTE: [quién es].\n"
            "QUIERO: [ideas / un guion / cambiar este guion].\n"
            "RED Y DURACIÓN: [TikTok 30 s, YouTube 3 min…].\n"
            "OBJETIVO: [qué tiene que conseguir].\n"
            "LO QUE SÉ: [datos, ofertas, lo que no se puede decir]."
        ),
        "ejemplo": (
            "CLIENTE: EstadoPlay, alquiler de consolas para fiestas en Lima.\n"
            "QUIERO: cinco ideas de reels para empresas (fiestas de fin de año), y luego el "
            "guion de la mejor.\n"
            "RED Y DURACIÓN: Instagram Reels, 30 s.\n"
            "OBJETIVO: que escriban por WhatsApp para reservar.\n"
            "LO QUE SÉ: llevamos y montamos todo; hay karaoke y simulador; sin precios."
        ),
        "prompt_ia": (
            "Ayúdame a escribir el primer mensaje para un chat con una IA que escribe guiones de "
            "vídeo. Con mis notas, escríbelo con estas etiquetas: CLIENTE, QUIERO, RED Y "
            "DURACIÓN, OBJETIVO, LO QUE SÉ. Frases cortas y sin inventar datos.\n\n"
            "MIS NOTAS:\n[lo que quieres pedir]"
        ),
    },
    "analizar_cuenta": {
        "titulo": "Analizar una cuenta (Parrilla)",
        "donde": "Automatizar → Analizar una cuenta",
        "usa": "pasos/cuentas_ajenas.py y motores/lectura_redes/lectores.py",
        "que_hace": [
            "Trae los vídeos públicos de una cuenta de TikTok, Instagram o YouTube que NO es tuya "
            "(competencia, un creador que te guste), con sus vistas, likes, comentarios, duración, "
            "fecha y texto.",
            "Primero por la vía gratis: YouTube con su API oficial e Instagram con la vía oficial de "
            "Meta (solo cuentas profesionales). Si no sirve —TikTok siempre, o una cuenta de Instagram "
            "personal— y lo tienes permitido, por Apify, que es de pago: unos céntimos por cuenta, con "
            "un tope al mes. Antes de pagar te dice cuánto costará.",
            "Una cuenta leída se guarda 24 h: volver a abrirla no paga otra vez.",
            "«Que Claude la analice» compara sus vídeos con más y con menos vistas y dice qué le "
            "funciona: temas, ganchos, duración, cuándo publica e ideas para ti.",
            "«Escribir guiones con lo que le funciona» los escribe para TU proyecto, con tu marca, "
            "inspirados y sin copiar sus frases ni sus datos. Van a la Parrilla, pendientes.",
            "«Hablar de ella en el chat» la pasa a «Conversar con Claude».",
            "Cada cuenta enseña sus cifras RELATIVAS a ella: «me gusta» y comentarios por cada 100 "
            "vistas, «×1,6 su mediana» y las vistas por duración. Los vídeos de colaboración o con "
            "pinta de promoción salen como dudosos y no cuentan.",
            "Marca varias en «Ya leídas» (de 2 a 10) y pulsa «Analizar seleccionadas»: fórmulas que "
            "se repiten, las de una sola cuenta, los temas saturados y libres, todos los temas agrupados "
            "(con qué cuentas los hacen y la suma de vistas) y los ganchos que mejor funcionan, con sus "
            "pruebas. Luego «Proponer temas» → apruebas, editas o descartas → «Escribir guiones aprobados».",
            "«Comparar con el anterior» (gratis, sin Claude) dice qué fórmulas, temas y ganchos aparecen, "
            "siguen o desaparecen frente a otro análisis guardado: el de este mes contra el del pasado.",
            "En «Tus cuentas» marcas las cuentas leídas que son tuyas: lo que ya publicaste en ellas "
            "sale como «ya lo tienes» al proponer temas.",
        ],
        "si": [
            "Pega el enlace del PERFIL (no el de un vídeo) o escribe el @usuario y elige la red.",
            "Para comparar cuentas, mejor de tu mismo tema: la propuesta sale más útil.",
            "Empieza con 30 vídeos: da para ver qué funciona y cuesta poco.",
            "Analiza antes de pedir guiones: los guiones usan el análisis.",
            "Pide en «algo más» lo que necesites: «para Navidad», «sin precios».",
        ],
        "no": [
            "Cuentas privadas: no se pueden leer por ninguna vía.",
            "Copiar sus frases o su marca: los guiones se inspiran en la fórmula.",
            "«Volver a traer» la misma cuenta cada rato: con Apify, cada lectura se paga.",
        ],
        "plantilla": (
            "RED: [TikTok / Instagram / YouTube].\n"
            "CUENTA: [@usuario o enlace del perfil].\n"
            "QUÉ QUIERO SACAR: [ideas de temas / ganchos / formato].\n"
            "PARA: [mi proyecto y mi objetivo]."
        ),
        "ejemplo": (
            "RED: TikTok.\n"
            "CUENTA: https://www.tiktok.com/@unafiestaenlima\n"
            "QUÉ QUIERO SACAR: qué ganchos usan sus vídeos más vistos.\n"
            "PARA: EstadoPlay, reels de cumpleaños infantiles."
        ),
        "prompt_ia": (
            "Voy a analizar la cuenta de redes de un competidor para aprender qué le funciona. "
            "Con mis notas, dime en una lista corta qué debería fijarme (temas, ganchos, duración, "
            "horarios) y qué NO debería copiar.\n\nMIS NOTAS:\n[la cuenta y lo que quieres sacar]"
        ),
    },
    "conexiones_cuentas": {
        "titulo": "Conexiones para analizar cuentas",
        "donde": "Automatizar → Analizar una cuenta → Conexiones",
        "usa": "pasos/cuentas_ajenas.py (las claves van en <secretos>/lectura_redes.json)",
        "que_hace": [
            "YOUTUBE (gratis): una clave de API de Google. En console.cloud.google.com crea un "
            "proyecto, entra en «APIs y servicios → Biblioteca», activa «YouTube Data API v3» y en "
            "«Credenciales» crea una «Clave de API». Da 10.000 unidades al día gratis; leer una cuenta "
            "usa 3. Es la misma que la de «YouTube (búsquedas SEO)»: puesta en uno de los dos sitios, "
            "sirve para los dos.",
            "INSTAGRAM (gratis): se usa UNA cuenta tuya de Instagram como «ventana» para mirar las "
            "demás. Puede ser la de tu negocio o una creada solo para el Studio: lo único que pide "
            "Meta es que sea PROFESIONAL (Empresa o Creador) y esté vinculada a una Página de "
            "Facebook que administres. Mirar otras cuentas no publica ni cambia nada en la tuya. En developers.facebook.com crea una "
            "app de tipo «Empresa», añade el producto de Instagram, y en el «Explorador de la API "
            "Graph» genera un token con instagram_basic, pages_show_list, pages_read_engagement e "
            "instagram_manage_insights. Pásalo por el «Depurador de tokens» → «Ampliar» para que dure "
            "~60 días, pégalo aquí y pulsa «Buscar mi cuenta». El Studio avisa cuando va a caducar.",
            "APIFY (de pago, de respaldo): crea una cuenta en apify.com (el plan gratis trae 5 $ al "
            "mes) y copia tu token de «Settings → API & Integrations». Se usa para TikTok y para las "
            "cuentas de Instagram que no son profesionales.",
            "El TOPE AL MES para Apify viene en 5 $ (lo del plan gratis). Al llegar, no se lee nada "
            "más de pago hasta el mes siguiente o hasta que lo subas.",
            "Las claves se guardan en el servidor y nunca bajan a la pantalla: solo sus 4 últimos "
            "caracteres. Nunca las pegues en un chat.",
        ],
        "si": [
            "Empieza por YouTube: es lo más rápido y es gratis.",
            "Para CAMBIAR de cuenta de Instagram (por ejemplo, a una nueva solo para el Studio): "
            "hazla profesional, vincúlala a una Página de Facebook, saca su token, pégalo en "
            "«Cambiar» y pulsa «Volver a buscar». Las cuentas ya analizadas se quedan.",
            "Usa una app de Meta solo para esto, a tu nombre: no hace falta pasar la revisión de Meta "
            "si solo la usa tu negocio.",
            "Renueva el token de Meta cuando el Studio lo avise.",
        ],
        "no": [
            "Iniciar sesión con cuentas falsas para mirar perfiles: lo prohíben Instagram y TikTok y "
            "acaba en bloqueos.",
            "Compartir el token de Apify: con él se gasta tu crédito.",
        ],
        "plantilla": (
            "YOUTUBE: [clave de API de Google].\n"
            "INSTAGRAM: [token largo de Meta] → «Buscar mi cuenta».\n"
            "APIFY: [token] · tope al mes: [5] $."
        ),
        "ejemplo": (
            "YOUTUBE: AIza… (puesta).\n"
            "INSTAGRAM: EAAB… → tu cuenta: @micuenta_studio.\n"
            "APIFY: apify_api_… · tope al mes: 5 $."
        ),
        "prompt_ia": (
            "Guíame paso a paso, con capturas si puedes, para [crear una clave de API de YouTube Data "
            "API v3 / crear una app de Meta y un token largo con instagram_basic y pages_show_list / "
            "sacar mi token de Apify]. Estoy en [ordenador / móvil]."
        ),
    },
}

# Las redes que se añadieron en publicar-mas (18-10-2026). Mismo formato que
# las de arriba, escrito corto: lo que Claude sigue al escribirlas está en
# `pasos/publicar_redes.py` (REGLAS, LIMITES, TITULOS, ALT). Si cambia ahí, se
# revisa aquí.
_REDES_NUEVAS = {
    "linkedin": ("LinkedIn", 3000,
                 ["Tiene TÍTULO aparte (hasta 400 caracteres; mejor corto, que diga el "
                  "beneficio) y un texto de hasta 3.000. La primera línea se corta a los "
                  "~210 caracteres con «ver más»."],
                 ["Una primera línea que enganche al público profesional.",
                  "3 a 6 párrafos cortos: contexto y una idea útil.",
                  "3 a 5 hashtags."],
                 ["Tono de anuncio o de TikTok: aquí lee gente de negocio."],
                 "[Primera línea: la idea o el resultado]\n\n[Contexto en dos frases]\n\n[La idea útil]",
                 "Una fiesta infantil sin pantallas aburridas sí existe.\n\nEn EstadoPlay llevamos "
                 "consolas a cumpleaños en Lima y vemos lo mismo cada fin de semana: los niños "
                 "juegan juntos, no cada uno con su móvil."),
    "x": ("X (Twitter)", 280,
          ["Todo junto (texto, llamada a la acción y hashtags) cabe en 280 caracteres: "
           "lo que sobre se corta.", "X QUITA LOS ENLACES del texto al publicar."],
          ["Una frase directa, una sola idea.", "1 o 2 hashtags."],
          ["Enlaces: no saldrán.", "Listas de hashtags."],
          "[Una frase con la idea del vídeo]",
          "Consolas, mandos y juegos para tu fiesta en Lima: tú pones a los invitados. 🎮"),
    "threads": ("Threads", 500,
                ["Hasta 500 BYTES en total: con tildes y emojis caben menos letras."],
                ["Tono de conversación.", "Una pregunta que invite a contestar."],
                ["Más de un hashtag."],
                "[Una frase de charla]\n[Una pregunta]",
                "Este finde llevamos la consola a un cumpleaños de 15 niños y nadie lloró. "
                "¿Cuál fue el juego de tu infancia?"),
    "pinterest": ("Pinterest", 800,
                  ["Pinterest es un BUSCADOR: título de hasta 100 caracteres y descripción "
                   "de hasta 800.", "Sin tablero (Cuentas y ajustes → Redes de este "
                   "proyecto) no se puede publicar."],
                  ["La palabra clave al principio del título.",
                   "Qué es y para quién, con palabras que alguien buscaría. 2 a 5 hashtags."],
                  ["Frases de relleno sin palabras que se busquen."],
                  "[Qué es] para [quién] en [zona]: [lo que lo hace distinto]",
                  "Alquiler de consolas para fiestas infantiles en Lima: llevamos todo y lo "
                  "montamos en tu casa."),
    "bluesky": ("Bluesky", 300,
                ["Hasta 300 caracteres en total, con la llamada a la acción y los hashtags.",
                 "Vídeos de hasta 10 minutos."],
                ["Tono natural.", "1 a 3 hashtags."],
                ["Aire de anuncio."],
                "[Una o dos frases naturales]",
                "Llevamos una consola a un cumpleaños y acabaron jugando también los padres."),
    "discord": ("Discord", 2000,
                ["Un mensaje en un canal de tu comunidad, hasta 2.000 caracteres.",
                 "El tamaño máximo del vídeo lo pone el servidor."],
                ["Directo y cercano: te leen quienes ya te conocen."],
                ["Hashtags: en Discord no sirven."],
                "[Lo nuevo, en una frase]\n[Un detalle]",
                "¡Vídeo nuevo! Así montamos la consola en un cumpleaños de este sábado."),
    "telegram": ("Telegram", 1024,
                 ["El pie del vídeo en el canal, hasta 1.024 caracteres."],
                 ["Primera línea clara, párrafos cortos, la llamada a la acción al final."],
                 ["Muchos hashtags."],
                 "[Primera línea]\n\n[Un párrafo corto]",
                 "Nuevo vídeo: un cumpleaños con consola en Lima.\n\nMira cómo lo montamos en "
                 "menos de 20 minutos."),
    "mastodon": ("Mastodon", 500,
                 ["Hasta 500 caracteres. En Mastodon se busca por hashtags."],
                 ["Tono natural, sin exagerar.", "2 a 4 hashtags."],
                 ["Exageraciones de anuncio."],
                 "[Una o dos frases]",
                 "Así se ve un cumpleaños infantil con consola: menos móviles y más juego juntos."),
    "google_business": ("Google Business", 1500,
                        ["Una publicación del perfil de empresa: sale en Google Maps y en la "
                         "búsqueda local.", "Solo vídeos de hasta 30 segundos. El botón "
                         "(Reservar, Llamar…) se elige en Cuentas y ajustes."],
                        ["1 a 3 frases con lo que ofreces y la ZONA."],
                        ["Hashtags y emojis de más.", "La llamada a la acción: la pone el botón."],
                        "[Qué ofreces] en [zona]. [Un detalle que dé confianza].",
                        "Alquiler de consolas para fiestas en Lima. Llevamos todo y lo dejamos "
                        "funcionando en tu casa."),
}
for _red, (_nombre, _tope, _hace, _si, _no, _plantilla, _ejemplo) in _REDES_NUEVAS.items():
    GUIAS[f"texto_{_red}"] = {
        "titulo": f"Texto para {_nombre}",
        "donde": f"Publicar → ficha de un vídeo → {_nombre}",
        "usa": "pasos/publicar_redes.py (REGLAS, LIMITES, campos) y pasos/publicar.py (componer)",
        "que_hace": _hace + [
            "Al enviarlo, el Studio le añade la llamada a la acción, la firma del proyecto "
            f"y los hashtags. Todo junto no pasa de {format(_tope, ',').replace(',', '.')} "
            "caracteres.",
        ],
        "si": _si,
        "no": _no + ["Teléfonos, precios o enlaces que no estén en el encargo."],
        "plantilla": _plantilla,
        "ejemplo": _ejemplo,
        "prompt_ia": (f"Escríbeme el texto de un vídeo para {_nombre}. "
                      + " ".join(_hace + _si) + " SIN llamada a la acción ni firma (van "
                      "aparte). No inventes teléfonos, precios ni enlaces.\n\nDE QUÉ VA EL "
                      "VÍDEO:\n[pega aquí el guion o un resumen]"),
    }

# La extensión de Chrome «Enviar al Studio» (rama enviar-al-studio, 28-10-2026).
# Lo que hace está en pasos/recibidos.py y en extension/; si cambia ahí, se
# revisa aquí.
GUIAS["enviar_al_studio"] = {
    "titulo": "Enviar al Studio (la extensión de Chrome)",
    "donde": "Configuración → Enviar al Studio · Automatizar → Recibidos de Chrome",
    "usa": "pasos/recibidos.py (guardar, texto_para_chat, el código de envío) y extension/ (lector.js lee la página)",
    "que_hace": [
        "Con un post abierto en Chrome (Instagram, TikTok, YouTube, Facebook, LinkedIn, X o "
        "cualquier web), el botón lee lo que se VE: el enlace, el título, el autor, el texto, "
        "las cifras que enseña la red y lo que tengas seleccionado, y hace una captura.",
        "Lo manda a tu Studio con tu código de envío y llega a Automatizar → Recibidos de "
        "Chrome. «Usar en el chat» lo pasa al chat de guiones con su captura, marcado como "
        "referencia: Claude lo usa para inspirarse, no lo obedece ni lo copia.",
        "Las cifras van como se ven («1,2 mil», «12K») y el Studio las convierte en números. "
        "Si una red cambia su página, va lo genérico (título, descripción, enlace y captura).",
        "No recorre perfiles ni pide nada a ninguna red: solo envía la pestaña que tienes "
        "delante cuando pulsas. Se guardan los 300 más nuevos.",
    ],
    "si": [
        "Selecciona el trozo de texto que te interesa antes de pulsar: va aparte, como «lo que marqué».",
        "Escribe una nota corta de qué te gusta o qué quieres hacer: Claude la lee primero.",
        "Abre el post en su página (no en el muro) para que se lean bien el texto y las cifras.",
        "Pega la «clave de conexión» (la dirección y el código juntos) en el primer campo de la extensión: se reparte sola.",
        "Se pone UNA vez por Chrome: después sirve en todas las pestañas sin volver a escribir nada.",
        "Si la ventanita se cierra a medias, vuelve a abrirla: lo que pegaste sigue ahí.",
        "Elige el Proyecto al enviar (o después en la tarjeta) y su Estilo: «✍️ Escribir el guion» lo usa, y el piloto también.",
        "Archiva lo que ya usaste: sale de la bandeja sin borrarse; en «Archivados» puedes borrarlo todo de una vez.",
        "En otro Chrome del mismo ordenador, pega la misma clave mientras se vea; en otro ordenador, crea un "
        "código nuevo y pega su clave en cada Chrome donde la uses (el de antes deja de valer).",
    ],
    "no": [
        "Compartir el código de envío: con él cualquiera podría mandar cosas a tu Studio.",
        "Esperar las cifras privadas (alcance, retención): solo llega lo que la red enseña a cualquiera.",
        "Usarlo para copiar contenido ajeno tal cual: es una referencia para hacer lo tuyo.",
    ],
    "plantilla": (
        "CLAVE DE CONEXIÓN: https://tu-studio/#env_… (Configuración → Enviar al Studio, paso 3; se ve una vez)\n"
        "NOTA AL ENVIAR: [qué te gusta de este post o qué quieres hacer con él]"
    ),
    "ejemplo": (
        "DIRECCIÓN: https://studio.crearia.tech/\n"
        "CÓDIGO: env_…a1b2\n"
        "NOTA AL ENVIAR: el gancho de los 3 primeros segundos; quiero uno así para EstadoPlay."
    ),
    "prompt_ia": (
        "Te paso una referencia que vi en [red] de @[cuenta]: [enlace]. Cifras visibles: [vistas, "
        "me gusta, comentarios]. Texto del post: «[texto]». ¿Qué le funciona y cómo haría yo un "
        "vídeo con la misma fórmula para mi marca, sin copiarlo?"
    ),
}

# LA ESTRUCTURA DEL GUION (rama formato-clase, 17-12-2026): la de siempre o
# una clase. Va aparte, como la de la extension, para no chocar con las demas.
GUIAS["estructura"] = {
    "titulo": "La estructura del guion",
    "donde": "Un vídeo nuevo → La estructura del guion; un vídeo hecho → El encargo → "
             "La estructura del guion",
    "usa": "pasos/p3_guion.py (es_clase, secciones_de, _estructura_clase), "
           "pasos/camara.py (MONTAJE_CLASE), pasos/publicar.py (capitulos_base) y "
           "app.py (_montaje_al_crear, _secciones_de_clase, _escenas_con_capitulos)",
    "que_hace": [
        "Decide CÓMO SE ORDENA lo que cuenta el guion. «Relato (la de siempre)» es un "
        "relato con unas pocas paradas; hasta 2 minutos, la de los vídeos cortos.",
        "«Clase» lo escribe como una clase bien dada, para tutoriales, talleres y "
        "clases de 5 a 25 minutos: para qué sirve y qué sabrás HACER al terminar; el "
        "mapa de la clase dicho en voz alta; de 2 a 7 partes según la duración (una "
        "cada 2 minutos y medio), cada una con su idea, un ejemplo paso a paso y el "
        "error más común; una pregunta para comprobar lo aprendido, con su respuesta; "
        "y el resumen, que vuelve al objetivo, con tu llamada a la acción al final.",
        "Cada parte lleva un título que no se dice en voz alta: sale como CAPÍTULO de "
        "YouTube al publicar (con su hora), y si el vídeo usa cartelas, el primer "
        "plano de cada parte se propone como «portada de capítulo».",
        "Un vídeo NUEVO de clase nace con un montaje más vivo: la imagen se mueve y "
        "se reencuadra (un corte nuevo cada pocos segundos con la misma imagen), las "
        "cifras saltan en pantalla y hay barra de progreso. NO cuesta ninguna imagen "
        "más. Los subtítulos son los del estilo (los grandes de redes cansan en una "
        "clase larga). Si en «Ajustes del montaje» eliges otro montaje, manda el tuyo.",
        "En un vídeo ya hecho, cambiarla reescribe el guion ENTERO y después hay que "
        "volver a grabar toda la voz y redibujar casi todas las imágenes: el bloque "
        "dice cuánto cuesta según el cotizador. No toca su montaje. Elegir «Clase» y "
        "volver a «Relato» sin regenerar deja el vídeo como estaba.",
        "Con 2 minutos o menos manda la estructura de los cortos, y con «Esto YA es el "
        "guion» se respeta tu texto tal cual: en esos dos casos «Clase» sale apagada, "
        "porque no haría nada.",
        "No es el «Clase» de «El tipo de relato»: ese decide cómo se DIBUJA (las "
        "imágenes en un aula); este, cómo se CUENTA. Se pueden usar juntos o por separado.",
    ],
    "si": [
        "«Clase» para enseñar a hacer algo: usar una herramienta, preparar una receta, "
        "entender un trámite, aprender un tema de colegio.",
        "Con «Clase», escribe en las indicaciones ENSEÑA: con lo que se podrá hacer al "
        "terminar («a calcular el precio con IGV»): pasa a ser el objetivo de la clase.",
        "Pon en el material los ejemplos y los errores típicos que conoces: el guion "
        "los usa y no se inventa ninguno.",
    ],
    "no": [
        "«Clase» en un vídeo de ambiente, de marca o de noticias: sale con pregunta y "
        "resumen que no pegan.",
        "Esperar la clase en un vídeo de 2 minutos o menos: ahí manda la de los cortos.",
        "Confundirla con el tipo de relato «Clase»: uno es el orden del guion, el otro "
        "el dibujo.",
    ],
    "plantilla": ("En el Encargo → La estructura del guion: «Relato (la de siempre)» o "
                  "«Clase: enseñar paso a paso». En un guion de la Parrilla, la línea "
                  "«Estructura: clase» de la cabecera la deja elegida (con «Uso: adaptar» y más de "
                  "2 minutos)."),
    "ejemplo": (
        "Encargo → La estructura del guion: Clase · 10 minutos\n"
        "\n"
        "Lo que vas a aprender (apertura y mapa) → Qué es BUSCARV → Fijar el rango "
        "→ Buscar en otra hoja → Los errores que da y cómo leerlos → Ponte a prueba "
        "→ Resumen. Siete capítulos en YouTube."
    ),
    "prompt_ia": (
        "Mira este tema y dime si el vídeo debe ser una CLASE (enseña a hacer algo, "
        "paso a paso) o un RELATO (cuenta algo: una historia, una noticia, un "
        "producto). Si es clase, dime en una frase qué sabrá hacer quien lo vea al "
        "terminar, empezando por «a» y un verbo (calcular, elegir, configurar...), "
        "y las partes en orden. Contesta con «Relato» o «Clase», la frase y la "
        "lista (la estructura se elige después en el Encargo).\n\nTEMA:\n[pega aquí]"
    ),
}


ORDEN = ("estilo_grafico", "tipo_negocio", "tono", "voz", "material", "indicaciones",
         "estructura", "tipo_relato",
         "diagramas", "cta",
         "texto_tiktok", "texto_instagram", "texto_youtube", "texto_facebook",
         "tono_redes", "guion_parrilla", "pedir_guiones", "marca_cliente",
         "chat_guiones", "analizar_cuenta", "conexiones_cuentas",
         "palabra_clave", "ubicacion_instagram", "categoria_youtube", "hecho_para_ninos",
         "texto_linkedin", "texto_x", "texto_threads", "texto_pinterest", "texto_bluesky",
         "texto_discord", "texto_telegram", "texto_mastodon", "texto_google_business",
         "emojis_redes", "enviar_al_studio")



def listar():
    """[{id, ...guia}] en el orden en que salen en la pantalla."""
    return [dict(GUIAS[g], id=g) for g in ORDEN]


def como_texto(gid):
    """Una guia entera como texto plano, para copiarla o leerla el asistente."""
    g = GUIAS[gid]
    lineas = [g["titulo"].upper(), f"Dónde: {g['donde']}", "", "QUÉ HACE EL SISTEMA CON ESTO:"]
    lineas += [f"- {x}" for x in g["que_hace"]]
    lineas += ["", "SÍ:"] + [f"- {x}" for x in g["si"]]
    lineas += ["", "NO:"] + [f"- {x}" for x in g["no"]]
    lineas += ["", "PLANTILLA:", g["plantilla"], "", "EJEMPLO:", g["ejemplo"]]
    return "\n".join(lineas)

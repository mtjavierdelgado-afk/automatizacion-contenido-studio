**Las imágenes ya no se pagan con la idea de otra frase (21-12-2026)**
- Al cambiar el corte de un vídeo (por ejemplo, de «Lo que dice el guion» a «Lo que dice la voz»), lo que se escribió para cada plano ya no pasa a otro plano con el mismo número. Cada descripción recuerda la frase para la que se escribió, y si la frase cambió no se usa.
- «Generar lo pendiente» vuelve a escribir qué se ve en cada plano cuando hay planos nuevos sin imagen y sin descripción. Antes bastaba con que un plano tuviera la suya, y los demás repetían la línea de su bloque en 2 a 5 imágenes seguidas.
- El efecto 2.5D ya no se aplica a los planos donde salen personas, porque les deformaba la cara. Si en un plano concreto lo quieres igual, actívalo en su diapositiva.
- Los vídeos ya hechos no se vuelven a pagar. Si se remonta uno con 2.5D, sus planos con personas saldrán sin ese efecto.
- **Vídeos sin personas**: nuevo ajuste del vídeo («sin_personas»). Con él, el tipo de plano que se pide a cada imagen nunca lleva gente: plano general vacío, detalle, objeto en primer término, contraluz de los objetos, a ras de suelo, etc. Además, cada imagen termina prohibiendo personas, manos y caras. Antes, en modo foto, 11 de los 12 tipos de plano metían personas («retrato de una persona», «siluetas», «manos») aunque el guion no las pidiera. Por ahora se activa desde la API; el interruptor en pantalla viene después.

- **«Personas: no» en el guion de la Parrilla, y la casilla «Sin personas» en el Encargo.** Un vídeo marcado así no lleva a nadie en sus imágenes: ni personas, ni manos, ni siluetas. Lo usan también «Pasar al Encargo» y el piloto automático. En ese vídeo no se adjuntan las referencias del estilo con caras o cuerpos. Los tipos de plano son los de un sitio vacío, y si la descripción de un plano ya dice cómo se ve («visto desde arriba», «plano abierto desde la puerta»), se usa ese encuadre.
- **Ver los prompts sin pagar.** `GET /api/proyectos/<id>/planos/prompts` devuelve el texto exacto que recibiría la IA para cada plano, con sus referencias. Sirve para revisarlo antes de gastar.

- **«Estilo: <nombre>» en el guion de la Parrilla.** Escribe en la cabecera del guion el nombre de un estilo del Studio (por ejemplo «Estilo: Interiores de noche») y ese estilo sale elegido al abrir el guion. Lo usan «Pasar al Encargo», «Hacer el vídeo completo» y el piloto automático por calendario. No importan las mayúsculas ni las tildes. Si no hay ningún estilo con ese nombre, o hay dos que se llaman igual, el guion lo avisa y tienes que elegir el estilo a mano.
- **«Duplicar» un estilo lo deja en el mismo proyecto.** Antes la copia salía sin proyecto y no aparecía donde la habías duplicado.
- **Los rótulos grandes (cartelas) ya no salen sobre frases que no son suyas al cambiar el corte.** Si un vídeo pasa de imágenes largas a imágenes cortas, cada rótulo va al plano donde la voz empieza a decir su frase. Antes caía en el mismo número de plano, aunque ahí ya se dijera otra cosa (en la clase C6M01, «El problema es que sea el único» salía mientras la voz hablaba de las esquinas). Mover un rótulo puede juntar o partir planos, y las imágenes de esos planos se vuelven a pagar. Los vídeos ya hechos no cambian: un rótulo cuyo plano solo se partió, se juntó con un vecino o se tradujo sigue donde estaba. Si su frase ya no la dice ningún plano, el informe lo avisa en vez de quitarlo en silencio. Y volver a guardar los rótulos desde la pantalla ya no los devuelve a su número viejo.

**Volver a cortar sin dibujar desde la API (22 de diciembre)**
- `POST /api/proyectos/<id>/pasos/assets/ejecutar` acepta `{"solo_cortar": true}`:
  vuelve a cortar el vídeo (por ejemplo, para que unos rótulos nuevos lleguen
  al montaje) sin dibujar ni pagar ninguna imagen. Si el corte nuevo necesita
  una imagen que no existe, se queda sin hacer y la pantalla la enseña con su
  precio, como siempre.

**El número del rótulo de capítulo ya no tapa el título (22 de diciembre)**
- En «La portada de capítulo», el número gigante del fondo va abajo a la
  derecha y algo más pequeño, en vez de quedar justo detrás del título, donde
  el «3» y el «5» se mezclaban con las letras. En vertical sigue centrado.

**«Parte 2 de 5» se lee en el móvil.** En el rótulo de capítulo, la línea de arriba es más grande, con más peso y en el color de la raya, para que se lea también en una pantalla pequeña.

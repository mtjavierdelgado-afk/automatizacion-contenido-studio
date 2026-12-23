**El Studio dice cuándo Claude se está cobrando (23 de diciembre)**
- Si el servidor usa una clave de API de Claude en vez de tu suscripción, sale un aviso fijo: «⚠ Claude está cobrando por uso». Los botones dejan de decir «gratis» en lo que hace Claude.
- En ese modo, lo que cobra Claude sale en el gasto de cada vídeo y **cuenta en el tope del piloto**. Antes el tope no lo veía. Con el mismo tope pueden detenerse más vídeos: súbelo en los ajustes del piloto si hace falta.
- Con la suscripción todo sigue como siempre, sin importe.

**El piloto se para cuando toca, y sigue solo cuando puede**
- Parar un vídeo justo cuando empezaba lo dejaba como «cancelado» mientras seguía trabajando por detrás. Ahora se para de verdad.
- Un aviso viejo de «cupo de Claude agotado» podía tener el piloto esperando sin fin. Ahora caduca y se vuelve a mirar.
- Si el cupo de Claude se acaba a mitad de un vídeo, el piloto lo aparta y lo retoma solo cuando vuelve, hasta tres veces y con su mismo tope. Lo ya pagado no se repite.
- Si le habías dado a «Seguir igualmente», no se olvida cuando el vídeo tiene que esperar.
- Si no puede leer cuánto lleva gastado un vídeo, se para. Antes contaba 0 $.
- Al parar un vídeo del piloto automático, te dice si después empezará otro.

**Piloto automático: avisos y vídeos terminados a mano**
- Si Telegram falla en ese momento, el aviso se envía más tarde. Antes se perdía.
- Un vídeo que falló y terminaste tú a mano vuelve al calendario y espera tu OK. No se publica solo, tampoco en el nivel 3.
- Un vídeo ya programado en las redes no se puede quitar de la lista sin más, porque saldría igual: pulsa «No publicar».

**Mensajes más claros**
- Parar la voz ya no dice que Cartesia se cortó.
- Un fallo inesperado se explica en español y lleva un código: dáselo al asistente y sabrá cuál es.
- Los avisos y las guías ya no mandan a pestañas que no existen, y los errores llevan sus tildes.
- Si un vídeo falla al crearse, no queda uno vacío en Tus proyectos.

**El manual y el asistente, al día**
- El manual explica la cola, la clave de API de Claude, la Ficha del negocio, «Entra con», «Sin personas», cada escena con su voz, hacer un vídeo en otro idioma, el Revisor de imágenes y cómo se pronuncia una palabra.
- El asistente parte del manual y de las novedades recientes, y ya no de documentos antiguos.

**En el servidor: `asvs reiniciar` no corta un vídeo a medias**
- Si hay algo en marcha, te lo dice y no reinicia. Para hacerlo igualmente: `asvs reiniciar --forzar`.

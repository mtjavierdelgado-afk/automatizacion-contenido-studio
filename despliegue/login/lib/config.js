'use strict';
/**
 * Configuracion central. Todo lo sensible viene de variables de entorno
 * (systemd las inyecta desde el .env del login: /opt/as-video-studio/login/.env).
 */
const path = require('path');

function bool(value, fallback) {
  if (value === undefined || value === '') return fallback;
  return ['1', 'true', 'yes', 'on'].includes(String(value).toLowerCase());
}

const config = {
  env: process.env.NODE_ENV || 'production',
  host: process.env.HOST || '127.0.0.1',
  port: Number(process.env.PORT || 3000),

  // URL publica. La canonica: la que se ensena y a la que se redirige.
  appUrl: process.env.APP_URL || '',

  // TODOS los nombres por los que se puede entrar, para comprobar el Origin de
  // las peticiones (anti-CSRF). Es una lista y no un valor porque el sitio
  // responde por varios nombres a la vez -- su dominio, el `www.` y el de la
  // maquina -- y con uno solo entrar por cualquiera de los otros daba «Origen
  // no permitido». Se declara a mano en APP_ORIGENES (separados por comas):
  // deducirla del Host de la peticion seria dejar que la ponga quien llama.
  origenes: (process.env.APP_ORIGENES || process.env.APP_URL || '')
    .split(',').map((s) => s.trim()).filter(Boolean),

  dataDir: process.env.DATA_DIR || path.join(__dirname, '..', '..', 'data'),

  sessionSecret: process.env.SESSION_SECRET || '',
  sessionName: process.env.SESSION_NAME || 'svi.sid',
  // Duracion de sesion (12 h por defecto), renovada en cada peticion.
  sessionMaxAgeMs: Number(process.env.SESSION_MAX_AGE_MS || 12 * 60 * 60 * 1000),

  // En produccion vamos detras de nginx con TLS: cookies solo por HTTPS.
  secureCookies: bool(process.env.SECURE_COOKIES, true),
  trustProxy: Number(process.env.TRUST_PROXY || 1),

  // Politica de bloqueo. Desde el 10-09-2026 el login no lleva usuario: sin
  // nombre no hay cuenta a la que apuntar el fallo. Entonces se bloqueaba el
  // ACCESO ENTERO, y eso dejaba a cualquiera desde internet cerrarle la puerta
  // al dueno. Desde el 23-12-2026 el bloqueo es POR DIRECCION DE ORIGEN, y los
  // fallos del conjunto solo hacen esperar (`frenoMs` en lib/db.js). Contra la
  // fuerza bruta sigue estando lo de siempre: el limite por minuto de nginx,
  // el de 20 cada cuarto de hora por direccion y las contrasenas de 24 letras.
  maxFailedAttempts: Number(process.env.MAX_FAILED_ATTEMPTS || 8),
  lockoutMinutes: Number(process.env.LOCKOUT_MINUTES || 15),

  // El id del VPS en el panel de Hostinger (el numero de la URL del panel y del
  // nombre de la maquina, `srv<ID>`). Solo sirve para el enlace de «he olvidado
  // la contrasena» de la pantalla de acceso: la copia de la contrasena se lee
  // desde la consola web de ese panel. Vacio, la pantalla enlaza al listado de
  // VPS y el resto de las instrucciones vale igual.
  hostingerVpsId: String(process.env.HOSTINGER_VPS_ID || '').trim(),

  // A DONDE SE VA quien ya tiene sesion y abre el login. En esta instalacion el
  // estudio vive en la raiz, asi que el defecto es `/`. El despliegue doble
  // (v1 en la raiz con su panel de Node en `/studio`) lo declara con
  // APP_INICIO=/studio. Antes estaba escrito `/studio` a fuego, y aqui esa ruta
  // la contesta el estudio con un 404: quien volvia al login con la sesion
  // abierta (un marcador, el boton Atras) acababa mirando un JSON de error.
  inicio: (process.env.APP_INICIO || '/').trim() || '/',
};

if (!config.sessionSecret || config.sessionSecret.length < 32) {
  console.error(
    '[config] FATAL: falta SESSION_SECRET (o es demasiado corto: minimo 32 caracteres).\n' +
    '         Genera uno con: node -e "console.log(require(\'crypto\').randomBytes(48).toString(\'hex\'))"'
  );
  process.exit(1);
}

module.exports = config;

'use strict';
/**
 * Capa de datos (SQLite via better-sqlite3, sincrono y sin servidor aparte).
 * Dos ficheros: app.db (usuarios y auditoria) y sessions.db (sesiones).
 */
const fs = require('fs');
const path = require('path');
const Database = require('better-sqlite3');
const config = require('./config');

fs.mkdirSync(config.dataDir, { recursive: true, mode: 0o700 });

const db = new Database(path.join(config.dataDir, 'app.db'));
db.pragma('journal_mode = WAL');   // mejor concurrencia lectura/escritura
db.pragma('foreign_keys = ON');
db.pragma('busy_timeout = 5000');

db.exec(`
  CREATE TABLE IF NOT EXISTS users (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    username        TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    display_name    TEXT,
    email           TEXT,
    password_hash   TEXT    NOT NULL,
    role            TEXT    NOT NULL DEFAULT 'user',
    is_active       INTEGER NOT NULL DEFAULT 1,
    failed_attempts INTEGER NOT NULL DEFAULT 0,
    locked_until    TEXT,
    last_login_at   TEXT,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
  );

  CREATE TABLE IF NOT EXISTS login_events (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    username   TEXT,
    user_id    INTEGER REFERENCES users(id) ON DELETE SET NULL,
    ip         TEXT,
    user_agent TEXT,
    success    INTEGER NOT NULL,
    reason     TEXT,
    at         TEXT NOT NULL DEFAULT (datetime('now'))
  );

  CREATE INDEX IF NOT EXISTS idx_login_events_at ON login_events(at DESC);

  -- LOS FALLOS, POR DIRECCION DE ORIGEN (23-12-2026). El login no pide usuario
  -- (10-09-2026), asi que un fallo no es de ninguna cuenta. Hasta ahora se
  -- contaban todos en UNA fila y a los 8 se cerraba la puerta para la
  -- instalacion entera: cualquiera desde internet dejaba fuera al dueno
  -- mandando ocho contrasenas malas cada cuarto de hora. Ahora se cierra la
  -- puerta a la direccion que falla, y el conjunto de fallos solo FRENA (ver
  -- frenoMs). La tabla vieja (bloqueo) se queda en las bases ya creadas, sin
  -- que nadie la mire.
  CREATE TABLE IF NOT EXISTS fallos_origen (
    origen          TEXT    PRIMARY KEY,
    failed_attempts INTEGER NOT NULL DEFAULT 0,
    locked_until    TEXT,
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
  );
`);

const stmt = {
  findByUsername: db.prepare('SELECT * FROM users WHERE username = ?'),
  findById:       db.prepare('SELECT * FROM users WHERE id = ?'),
  countUsers:     db.prepare('SELECT COUNT(*) AS n FROM users'),
  listUsers:      db.prepare(
    'SELECT id, username, display_name, email, role, is_active, last_login_at, created_at ' +
    'FROM users ORDER BY id'
  ),
  insertUser: db.prepare(`
    INSERT INTO users (username, display_name, email, password_hash, role)
    VALUES (@username, @display_name, @email, @password_hash, @role)
  `),
  updatePassword: db.prepare(`
    UPDATE users SET password_hash = ?, failed_attempts = 0, locked_until = NULL,
                     updated_at = datetime('now')
    WHERE id = ?
  `),
  registerSuccess: db.prepare(`
    UPDATE users SET failed_attempts = 0, locked_until = NULL,
                     last_login_at = datetime('now'), updated_at = datetime('now')
    WHERE id = ?
  `),
  registerFailure: db.prepare(`
    UPDATE users SET failed_attempts = failed_attempts + 1, updated_at = datetime('now')
    WHERE id = ?
  `),
  lockAccount: db.prepare(`
    UPDATE users SET locked_until = datetime('now', ?), updated_at = datetime('now')
    WHERE id = ?
  `),
  insertLoginEvent: db.prepare(`
    INSERT INTO login_events (username, user_id, ip, user_agent, success, reason)
    VALUES (@username, @user_id, @ip, @user_agent, @success, @reason)
  `),
  recentEvents: db.prepare(
    'SELECT username, ip, success, reason, at FROM login_events ORDER BY id DESC LIMIT ?'
  ),
  // Las cuentas contra las que se comprueba la contrasena (ver lib/acceso.js).
  listActive: db.prepare('SELECT * FROM users WHERE is_active = 1 ORDER BY id'),
  // Los fallos por direccion de origen.
  origenLeer:  db.prepare('SELECT * FROM fallos_origen WHERE origen = ?'),
  origenFallo: db.prepare(`
    INSERT INTO fallos_origen (origen, failed_attempts) VALUES (?, 1)
    ON CONFLICT(origen) DO UPDATE SET failed_attempts = failed_attempts + 1,
                                      updated_at = datetime('now')
  `),
  origenBloquear: db.prepare(`
    UPDATE fallos_origen SET locked_until = datetime('now', ?), updated_at = datetime('now')
    WHERE origen = ?
  `),
  origenLimpiar: db.prepare('DELETE FROM fallos_origen WHERE origen = ?'),
  origenLimpiarTodos: db.prepare('DELETE FROM fallos_origen'),
  // Una racha se olvida cuando lleva parada lo que dura un bloqueo y no hay
  // ninguno vivo: la tabla tampoco crece sin fin.
  origenCaducar: db.prepare(`
    DELETE FROM fallos_origen
    WHERE updated_at <= datetime('now', ?)
      AND (locked_until IS NULL OR locked_until <= datetime('now'))
  `),
  fallosRecientes: db.prepare(
    "SELECT COALESCE(SUM(failed_attempts), 0) AS n FROM fallos_origen WHERE updated_at > datetime('now', ?)"
  ),
};

/** Devuelve los minutos que le quedan de bloqueo, o 0 si no esta bloqueado. */
function lockRemainingMinutes(user) {
  if (!user || !user.locked_until) return 0;
  const until = new Date(user.locked_until.replace(' ', 'T') + 'Z').getTime();
  if (Number.isNaN(until)) return 0;
  const diffMs = until - Date.now();
  return diffMs > 0 ? Math.ceil(diffMs / 60000) : 0;
}

/* ------------------------------------------------ el bloqueo del acceso ----
 * A quien se le cierra la puerta es a la DIRECCION que falla (N fallos, M
 * minutos, configurables en el .env). Lo que suman las demas no cierra nada:
 * hace esperar unos segundos a cada intento, tambien al bueno. */

/** La direccion a la que se le apuntan los fallos. En IPv6 es su red /64: quien
 *  tiene una suele tener la red entera, y cambiando de direccion dentro de ella
 *  empezaria de cero cada vez. */
function origenDe(ip) {
  const s = String(ip || '').trim().toLowerCase().split('%')[0];
  const v4 = /^(?:::ffff:)?(\d{1,3}(?:\.\d{1,3}){3})$/.exec(s);
  if (v4) return v4[1];
  if (!s.includes(':')) return s || 'desconocida';
  const [izq, der] = s.split('::');
  const partes = izq ? izq.split(':') : [];
  if (der !== undefined) {
    const cola = der ? der.split(':') : [];
    while (partes.length + cola.length < 8) partes.push('0');
    partes.push(...cola);
  }
  return partes.slice(0, 4).map(x => (parseInt(x, 16) || 0).toString(16)).join(':') + '::/64';
}

/** Minutos que le quedan al bloqueo de esa direccion, o 0. */
function minutosDeBloqueo(origen) {
  return lockRemainingMinutes(stmt.origenLeer.get(origen));
}

/** Apunta un fallo de esa direccion y devuelve cuantos lleva seguidos. */
function registrarFallo(origen) {
  stmt.origenCaducar.run(`-${Number(config.lockoutMinutes) || 15} minutes`);
  const fila = stmt.origenLeer.get(origen);
  // Si tenia un bloqueo y ya ha vencido, la racha anterior no cuenta: este es
  // el primer fallo de la nueva.
  if (fila && fila.locked_until && lockRemainingMinutes(fila) === 0) stmt.origenLimpiar.run(origen);
  stmt.origenFallo.run(origen);
  return (stmt.origenLeer.get(origen) || {}).failed_attempts || 0;
}

function bloquearAcceso(origen, minutos) {
  stmt.origenBloquear.run(`+${Number(minutos) || 15} minutes`, origen);
}

/** Con direccion, olvida los fallos de esa; sin ella, los de todas (el CLI). */
function limpiarBloqueo(origen) {
  if (origen === undefined) stmt.origenLimpiarTodos.run();
  else stmt.origenLimpiar.run(origen);
}

/** Lo que se hace esperar a un intento por los fallos de TODAS las direcciones:
 *  nada hasta maxFailedAttempts, y de ahi medio segundo mas por fallo, con diez
 *  segundos de tope. Es un freno, no un cierre: con la contrasena buena se
 *  entra siempre. */
function frenoMs() {
  const n = stmt.fallosRecientes.get(`-${Number(config.lockoutMinutes) || 15} minutes`).n || 0;
  return Math.min(10000, Math.max(0, n - config.maxFailedAttempts + 1) * 500);
}

module.exports = {
  db, stmt, lockRemainingMinutes, origenDe, frenoMs,
  minutosDeBloqueo, registrarFallo, bloquearAcceso, limpiarBloqueo,
};

'use strict';
/**
 * El bloqueo por direccion de origen, el freno del conjunto y el cierre de
 * sesiones al cambiar la contrasena.
 *
 *     node despliegue/login/pruebas/bloqueo.js
 *
 * Con las bases de datos de verdad en una carpeta temporal. Si better-sqlite3
 * no esta instalado (un portatil), usa el SQLite que trae Node 22: las mismas
 * consultas contra el mismo motor.
 */
const fs = require('fs');
const os = require('os');
const path = require('path');
const Module = require('module');
const { spawnSync } = require('child_process');

const dir = process.env.DATA_DIR || fs.mkdtempSync(path.join(os.tmpdir(), 'bloqueo-'));
process.env.SESSION_SECRET = process.env.SESSION_SECRET || 'prueba'.repeat(8);
process.env.DATA_DIR = dir;

try { require('better-sqlite3'); } catch {
  const { DatabaseSync } = require('node:sqlite');
  class Doble extends DatabaseSync { pragma(x) { this.exec(`PRAGMA ${x}`); } }
  const cargar = Module._load;
  Module._load = function (que, ...resto) {
    return que === 'better-sqlite3' ? Doble : cargar.call(this, que, ...resto);
  };
}

// La misma puerta para el CLI: se carga con el doble ya puesto.
if (process.argv[2] === '--cli') {
  process.argv.splice(2, 1);
  require('../bin/user.js');
  return;
}

let fallos = 0;
let total = 0;
function igual(que, dio, esperaba) {
  const ok = JSON.stringify(dio) === JSON.stringify(esperaba);
  total += 1;
  if (!ok) fallos += 1;
  console.log(`${ok ? '  ok  ' : ' FALLO'} ${que}  ->  ${JSON.stringify(dio)}`
              + (ok ? '' : `  (esperaba ${JSON.stringify(esperaba)})`));
}

const config = require('../lib/config');
const {
  db, stmt, origenDe, frenoMs, minutosDeBloqueo, registrarFallo, bloquearAcceso, limpiarBloqueo,
} = require('../lib/db');

console.log('-- la direccion');
igual('IPv4', origenDe('203.0.113.7'), '203.0.113.7');
igual('IPv4 dentro de IPv6', origenDe('::ffff:203.0.113.7'), '203.0.113.7');
igual('IPv6: dos de la misma red son la misma',
  origenDe('2001:db8:1:2::5') === origenDe('2001:0db8:1:2:aaaa:bbbb:cccc:dddd'), true);
igual('IPv6: dos redes son dos', origenDe('2001:db8:1:2::5') === origenDe('2001:db8:1:3::5'), false);
igual('sin direccion', origenDe(undefined), 'desconocida');

console.log('-- quien falla se queda fuera; los demas no');
const malo = '198.51.100.1';
const dueno = '203.0.113.7';
let n = 0;
for (let i = 0; i < config.maxFailedAttempts; i += 1) n = registrarFallo(malo);
igual('cuenta los fallos', n, config.maxFailedAttempts);
bloquearAcceso(malo, config.lockoutMinutes);
igual('la que fallo, bloqueada', minutosDeBloqueo(malo), config.lockoutMinutes);
igual('el dueno, no', minutosDeBloqueo(dueno), 0);
igual('pero el conjunto frena', frenoMs() > 0, true);
for (let i = 0; i < 400; i += 1) registrarFallo(`198.51.${100 + (i % 20)}.${i % 250}`);
igual('y nunca mas de diez segundos', frenoMs(), 10000);
limpiarBloqueo(dueno);
igual('entrar bien no perdona a la que fallo', minutosDeBloqueo(malo) > 0, true);
limpiarBloqueo();
igual('unlock las limpia todas', [minutosDeBloqueo(malo), frenoMs()], [0, 0]);

console.log('-- un bloqueo vencido empieza de cero, y las rachas viejas se olvidan');
registrarFallo(malo); registrarFallo(malo);
db.prepare("UPDATE fallos_origen SET locked_until = datetime('now', '-1 minutes')").run();
igual('el primero de la nueva racha', registrarFallo(malo), 1);
db.prepare("UPDATE fallos_origen SET locked_until = NULL, updated_at = datetime('now', '-1 days')").run();
registrarFallo(dueno);
igual('la vieja ya no esta', stmt.origenLeer.get(malo) || null, null);

console.log('-- cambiar la contrasena cierra las sesiones de esa cuenta, y solo esas');
const cli = (...a) => spawnSync(process.execPath, [__filename, '--cli', ...a],
  { env: { ...process.env, DATA_DIR: dir }, encoding: 'utf8' });
cli('create', 'ana', '--password', 'llave-de-ana-123');
cli('create', 'bruno', '--password', 'llave-de-bruno-456');
const Database = require('better-sqlite3');
const ses = new Database(path.join(dir, 'sessions.db'));
ses.exec('CREATE TABLE IF NOT EXISTS sessions (sid TEXT NOT NULL PRIMARY KEY, sess JSON NOT NULL, expire TEXT NOT NULL)');
const abrir = () => {
  for (const [sid, u] of [['a1', 'ana'], ['a2', 'ana'], ['b1', 'bruno']]) {
    ses.prepare('INSERT OR REPLACE INTO sessions VALUES (?, ?, ?)')
      .run(sid, JSON.stringify({ userId: stmt.findByUsername.get(u).id }), '2099-01-01T00:00:00Z');
  }
};
const quedan = () => ses.prepare('SELECT sid FROM sessions ORDER BY sid').all().map(x => x.sid);
abrir();
let r = cli('passwd', 'ana', '--password', 'otra-llave-de-ana');
igual('passwd', [r.status, quedan()], [0, ['b1']]);
abrir();
r = cli('poner', 'ana', '--password', 'tercera-llave-de-ana');
igual('poner', [r.status, quedan()], [0, ['b1']]);

console.log(fallos ? `\n${fallos} FALLOS de ${total}` : `\nBLOQUEO OK: ${total} comprobaciones pasan`);
process.exitCode = fallos ? 1 : 0;

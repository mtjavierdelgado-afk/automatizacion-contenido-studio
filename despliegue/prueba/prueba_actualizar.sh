#!/usr/bin/env bash
# -----------------------------------------------------------------------------
#  Prueba de `asvs actualizar` en una raiz FALSA, sin tocar el servidor.
#
#  systemctl, curl, npm, pip, chown y sleep son dobles que apuntan lo que se
#  les pide; el codigo «nuevo» es un tar hecho aqui. Se comprueba lo que la
#  revision del 16-10-2026 encontro roto:
#
#    A. pip falla        -> no se toca nada: ni se para el estudio ni cambia app/
#    B. npm falla        -> igual, y el error de npm se ENSENA (antes se tragaba)
#    C. la version nueva no contesta en /api/salud -> se vuelve a la anterior
#    D. todo bien        -> codigo nuevo, reglas.json y cache intactos, mandos
#                           instalados, repositorio apuntado; y la configuracion
#                           del servidor al dia: la unidad que cambia se instala
#                           (con daemon-reload) y la que no, ni se toca; el
#                           snippet de nginx nuevo entra (nginx -t y reload); el
#                           sitio que edito certbot queda tal cual; al entorno se
#                           le ANADEN las variables que faltan sin tocar las demas
#    E. nginx -t falla   -> los snippets vuelven a los de antes y nginx no se
#                           recarga; el resto de la actualizacion sigue
#    C (ademas)          -> al deshacer, unidades, lanzador y entorno vuelven
#
#      bash despliegue/prueba/prueba_actualizar.sh
#
#  Hay que correrla como root (asvs lo exige); no escribe fuera de su carpeta
#  temporal: los mandos van a ASVS_BIN, systemd a ASVS_SYSTEMD y nginx a
#  ASVS_NGINX, que apuntan dentro. Un asvs que nombre /etc sin admitirlas NO
#  se corre (la vez anterior, uno sin ASVS_BIN dejo dobles en /usr/local/bin).
# -----------------------------------------------------------------------------
set -uo pipefail

AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ASVS="${ASVS_A_PROBAR:-$AQUI/../asvs}"
# Un asvs sin ASVS_BIN instalaria sus mandos en /usr/local/bin DE VERDAD
# (paso al comprobar que esta prueba falla con el asvs viejo): no se corre.
grep -q 'ASVS_BIN' "$ASVS" || { echo "este asvs no admite ASVS_BIN: no se prueba, para no tocar /usr/local/bin"; exit 2; }
if grep -q '/etc/systemd' "$ASVS" && ! grep -q 'ASVS_SYSTEMD' "$ASVS"; then
  echo "este asvs escribe en /etc/systemd sin admitir ASVS_SYSTEMD: no se prueba"; exit 2
fi
if grep -q '/etc/nginx' "$ASVS" && ! grep -q 'ASVS_NGINX' "$ASVS"; then
  echo "este asvs escribe en /etc/nginx sin admitir ASVS_NGINX: no se prueba"; exit 2
fi
T="$(mktemp -d "${TMPDIR:-/tmp}/prueba_asvs.XXXXXX")"
trap '[ -n "${ASVS_TRAZA:-}" ] && tail -n 25 "$T/salida"; rm -rf "$T"' EXIT
FALLOS=0
COMPROBACIONES=0

ok() {
  COMPROBACIONES=$((COMPROBACIONES + 1))
  if eval "$1"; then echo "  ok   $2"; else echo "    FALLO: $2"; FALLOS=$((FALLOS + 1)); fi
}

# ------------------------------------------------------------- los dobles
mkdir -p "$T/bin"
cat > "$T/bin/systemctl" <<'EOF'
#!/bin/sh
[ "$1" = "is-active" ] && { [ ! -f "$PRUEBA/parado" ]; exit; }
[ "$1" = "restart" ] && rm -f "$PRUEBA/parado"
echo "systemctl $*" >> "$PRUEBA/llamadas"
[ "$1" = "daemon-reload" ] && [ -f "$PRUEBA/daemon_roto" ] && exit 1
exit 0
EOF
cat > "$T/bin/curl" <<'EOF'
#!/bin/sh
destino=""; url=""; config=""
echo "curl $*" >> "$PRUEBA/llamadas"
while [ $# -gt 0 ]; do
  case "$1" in
    -o) destino="$2"; shift 2 ;;
    -K) [ "$2" = "-" ] && config="$(cat)" && printf '%s\n' "$config" > "$PRUEBA/curl_entrada"; shift 2 ;;
    -*) shift ;;
    *) url="$1"; shift ;;
  esac
done
case "$url" in
  *codeload*) [ -f "$PRUEBA/repo_privado" ] && exit 22; cp "$PRUEBA/nuevo.tgz" "$destino" ;;
  # la API de GitHub: solo con el token bueno (que llega por la entrada)
  *api.github.com/repos/*/tarball/*)
    printf '%s' "$config" | grep -q "Bearer token_bueno" || exit 22
    cp "$PRUEBA/nuevo.tgz" "$destino" ;;
  *api.github.com/repos/*/branches/*)
    printf '%s' "$config" | grep -q "Bearer token_bueno" || exit 22 ;;
  */api/trabajos*)
    [ -f "$PRUEBA/no_contesta" ] && exit 28
    # `trabajo_desde`: a partir de que consulta hay un trabajo en marcha
    n="$(grep -c '/api/trabajos' "$PRUEBA/llamadas")"
    if [ -f "$PRUEBA/trabajo_desde" ] && [ "$n" -ge "$(cat "$PRUEBA/trabajo_desde")" ]; then
      echo '{"trabajos":[{"id":"t1"}]}'
    else echo '{"trabajos":[]}'; fi ;;
  */api/piloto)
    [ -f "$PRUEBA/piloto_mudo" ] && exit 22
    [ -f "$PRUEBA/piloto_raro" ] && { echo '{}'; exit 0; }
    if [ -f "$PRUEBA/piloto_trabajando" ]; then echo '{"cuenta":{"trabajando":1}}'
    else echo '{"cuenta":{"trabajando":0}}'; fi ;;
  */api/salud*)
    # la version «nueva» no arranca si asi lo pide el escenario
    if grep -q v2 "$RAIZ_FALSA/app/app.py" && [ -f "$PRUEBA/nueva_rota" ]; then exit 7; fi
    echo '{"ok":true}' ;;
  */api/health*) echo ok ;;
  *) exit 6 ;;
esac
EOF
cat > "$T/bin/npm" <<'EOF'
#!/bin/sh
echo "npm $* en $(pwd)" >> "$PRUEBA/llamadas"
if [ -f "$PRUEBA/npm_roto" ]; then echo "npm ERR! sin red (falso)" >&2; exit 1; fi
mkdir -p node_modules/nuevo && echo nuevo > node_modules/nuevo/index.js
EOF
cat > "$T/bin/nginx" <<'EOF'
#!/bin/sh
echo "nginx $*" >> "$PRUEBA/llamadas"
[ -f "$PRUEBA/nginx_roto" ] && { echo "nginx: [emerg] falso" >&2; exit 1; }
# -T: lo que nginx carga DE VERDAD (como en Debian, solo sites-enabled/*)
[ "$1" = "-T" ] && cat "$PRUEBA"/etc/nginx/sites-enabled/* 2>/dev/null
exit 0
EOF
printf '#!/bin/sh\nexit 0\n' > "$T/bin/chown"
printf '#!/bin/sh\nexit 0\n' > "$T/bin/sleep"
if ! command -v rsync >/dev/null 2>&1; then
  printf '#!/bin/sh\nexec python3 "%s" "$@"\n' "$AQUI/rsync_falso.py" > "$T/bin/rsync"
fi
chmod +x "$T"/bin/*
export PRUEBA="$T" PATH="$T/bin:$PATH"

# --------------------------------------------------- el codigo nuevo (v2)
mkdir -p "$T/fuente/repo-main/motores/reglas" "$T/fuente/repo-main/despliegue/login"
echo "print('v2')" > "$T/fuente/repo-main/app.py"
echo "fastapi" > "$T/fuente/repo-main/requirements.txt"
echo '{"de_fabrica": true}' > "$T/fuente/repo-main/motores/reglas/reglas.json"
echo "login v2" > "$T/fuente/repo-main/despliegue/login/server.js"
echo '{"tarifas": "v2"}' > "$T/fuente/repo-main/tarifas.json"
printf '#!/bin/sh\necho asvs v2\n' > "$T/fuente/repo-main/despliegue/asvs"
printf '#!/bin/sh\necho clave v2\n' > "$T/fuente/repo-main/despliegue/estudio-clave"
# LAS PLANTILLAS DE VERDAD: las del arbol que se esta probando
DESPL="$AQUI/.."
for f in plantillas.sh as-video-studio.service as-video-login.service \
         asvs-proxy.conf asvs-proxy-largo.conf estudio-edge nginx-sitio.conf; do
  cp "$DESPL/$f" "$T/fuente/repo-main/despliegue/$f"
done
tar -czf "$T/nuevo.tgz" -C "$T/fuente" repo-main

# ---------------------------------------------- una instalacion v1 de pie
montar() {
  local R="$T/raiz"
  rm -rf "$R" "$T/llamadas" "$T/curl_entrada" "$T/repo_privado" "$T/token" "$T/npm_roto" "$T/nueva_rota" "$T/pip_roto" "$T/binarios" \
         "$T/etc" "$T/nginx_roto" "$T/viejo" "$T/daemon_roto" "$T/trabajo_desde" "$T/piloto_trabajando" "$T/piloto_mudo" "$T/piloto_raro" "$T/no_contesta" "$T/parado"
  mkdir -p "$R/app/motores/reglas" "$R/app/cache" "$R/app/despliegue/login" \
           "$R/login/node_modules/viejo" "$R/login/datos" "$R/datos" "$R/venv/bin" "$T/binarios"
  echo "print('v1')" > "$R/app/app.py"
  echo "solo en v1" > "$R/app/viejo.py"
  echo '{"aprendido": true}' > "$R/app/motores/reglas/reglas.json"
  echo "cache" > "$R/app/cache/algo"
  echo "login v1" > "$R/login/server.js"
  echo "db" > "$R/login/datos/usuarios.db"
  printf 'PORT=3000\nAPP_URL=http://ejemplo.test\nSECRETO=x\n' > "$R/login/.env"
  # el entorno de un servidor viejo: con un valor cambiado a mano y una
  # variable propia, y sin las que trajo una version posterior
  printf 'PUERTO=8110\nESTUDIO_LOTES=3\nPROPIA=la_mia\n' > "$R/datos/entorno"

  # LA CONFIGURACION DEL SISTEMA, en la raiz falsa
  . "$DESPL/plantillas.sh"
  mkdir -p "$T/etc/systemd/system" "$T/etc/nginx/snippets" \
           "$T/etc/nginx/sites-available" "$T/etc/nginx/sites-enabled" "$T/viejo"
  # la unidad del estudio, de una version anterior (sin una linea)
  grep -v '^TimeoutStopSec' "$DESPL/as-video-studio.service" > "$T/viejo/studio.service"
  plantilla_unidad "$T/viejo/studio.service" "$R" studio > "$T/etc/systemd/system/as-video-studio.service"
  # la del login, ya al dia
  plantilla_unidad "$DESPL/as-video-login.service" "$R" studio > "$T/etc/systemd/system/as-video-login.service"
  touch -d '2001-01-01' "$T/etc/systemd/system/as-video-login.service"
  cp "$DESPL/asvs-proxy.conf" "$T/etc/nginx/snippets/"
  touch -d '2001-01-01' "$T/etc/nginx/snippets/asvs-proxy.conf"
  echo "# snippet viejo" > "$T/etc/nginx/snippets/asvs-proxy-largo.conf"
  cp "$T/etc/nginx/snippets/asvs-proxy-largo.conf" "$T/viejo/largo.conf"
  # el sitio, como lo deja certbot --nginx despues del instalador
  # (de ANTES de la pagina del cliente: sin su zona ni su location)
  awk '/location \^~ \/cliente\//{salta=1} salta{ if ($0 ~ /^    }/) salta=0; next } /asvs_cliente/{next} {print}' \
    "$DESPL/nginx-sitio.conf" > "$T/viejo/plantilla_sitio"
  plantilla_sitio "$T/viejo/plantilla_sitio" ejemplo.test 8111 3000 > "$T/etc/nginx/sites-available/as-video-studio"
  cat >> "$T/etc/nginx/sites-available/as-video-studio" <<'EOF'
    listen 443 ssl http2; # managed by Certbot
    ssl_certificate /etc/letsencrypt/live/ejemplo.test/fullchain.pem; # managed by Certbot
server {
    if ($host = ejemplo.test) { return 301 https://$host$request_uri; } # managed by Certbot
}
EOF
  cp "$T/etc/nginx/sites-available/as-video-studio" "$T/viejo/sitio"
  # como en una instalacion de Debian: sites-enabled enlaza a sites-available
  ln -s ../sites-available/as-video-studio "$T/etc/nginx/sites-enabled/as-video-studio"
  # el lanzador del navegador, de una version anterior
  printf '#!/bin/sh\nexec /usr/bin/navegador-falso --no-sandbox "$@"\n' > "$T/binarios/estudio-edge"
  cp "$T/binarios/estudio-edge" "$T/viejo/edge"
  cp "$R/datos/entorno" "$T/viejo/entorno"
  cat > "$R/venv/bin/pip" <<'EOF'
#!/bin/sh
echo "pip $*" >> "$PRUEBA/llamadas"
[ -f "$PRUEBA/pip_roto" ] && { echo "ERROR: sin red (falso)" >&2; exit 1; }
exit 0
EOF
  chmod +x "$R/venv/bin/pip"
  touch "$T/llamadas"
}

correr() {
  ASVS_TOKEN_FICHERO="$T/token/github_token" \
  ASVS_RAIZ="$T/raiz" RAIZ_FALSA="$T/raiz" ASVS_BIN="$T/binarios" ASVS_REPO="yo/estudio" \
    ASVS_SYSTEMD="$T/etc/systemd/system" ASVS_NGINX="$T/etc/nginx" ASVS_FUENTES="/fuentes/falsas" \
    bash ${ASVS_TRAZA:-} "$ASVS" actualizar "$@" > "$T/salida" 2>&1
}

echo "[A] pip falla: no se toca nada"
montar; touch "$T/pip_roto"; correr; codigo=$?
ok '[ $codigo -ne 0 ]' "sale con error"
ok 'grep -q "v1" "$T/raiz/app/app.py"' "el codigo sigue siendo el de antes"
ok '! grep -q "systemctl stop" "$T/llamadas"' "y el estudio no se ha parado"

echo "[B] npm falla: no se toca nada, y se dice por que"
montar; touch "$T/npm_roto"; correr; codigo=$?
ok '[ $codigo -ne 0 ]' "sale con error"
ok 'grep -q "v1" "$T/raiz/app/app.py" && grep -q "login v1" "$T/raiz/login/server.js"' \
   "el codigo y el login siguen como estaban"
ok '! grep -q "systemctl stop" "$T/llamadas"' "y el estudio no se ha parado"
ok 'grep -q "npm ERR! sin red" "$T/salida"' "el error de npm se ensena, no se traga"

echo "[B2] un trabajo en marcha: no se corta (cierre-studio, 22-12)"
montar; echo 1 > "$T/trabajo_desde"; correr; codigo=$?
ok '[ $codigo -ne 0 ] && ! grep -q codeload "$T/llamadas"' "si ya lo habia, ni se baja el codigo"
montar; echo 2 > "$T/trabajo_desde"; correr; codigo=$?
ok '[ $codigo -ne 0 ] && grep -q codeload "$T/llamadas" && ! grep -q "systemctl" "$T/llamadas"' \
   "si empieza mientras se baja, no se para el estudio"
ok 'grep -q "v1" "$T/raiz/app/app.py" && grep -q "login v1" "$T/raiz/login/server.js" && grep -q "no se ha cambiado nada" "$T/salida"' \
   "no cambia nada y se dice"
montar; touch "$T/piloto_trabajando"; correr; codigo=$?
ok '[ $codigo -ne 0 ] && ! grep -q "systemctl" "$T/llamadas"' "un video del piloto entre dos pasos tambien cuenta"
montar; echo 2 > "$T/trabajo_desde"; correr --forzar; codigo=$?
ok '[ $codigo -eq 0 ] && grep -q "v2" "$T/raiz/app/app.py"' "y con --forzar se actualiza igual"

montar; touch "$T/no_contesta"; correr; codigo=$?
ok '[ $codigo -ne 0 ] && ! grep -q "systemctl" "$T/llamadas" && grep -q "no contesta" "$T/salida"' \
   "en marcha pero sin contestar: no se da por libre"
for pega in piloto_mudo piloto_raro; do
  montar; touch "$T/$pega"; correr; codigo=$?
  ok '[ $codigo -ne 0 ] && ! grep -q "systemctl" "$T/llamadas"' "el piloto sin respuesta clara ($pega): tampoco"
done
montar; touch "$T/no_contesta" "$T/parado"; correr; codigo=$?
ok '[ $codigo -eq 0 ] && grep -q "v2" "$T/raiz/app/app.py"' "y con el estudio parado se actualiza (puede ser el arreglo)"

echo "[B3] asvs reiniciar: tampoco corta lo que este en marcha (A3, 23-12)"
reiniciar() {
  ASVS_RAIZ="$T/raiz" RAIZ_FALSA="$T/raiz" ASVS_BIN="$T/binarios" bash "$ASVS" reiniciar "$@" > "$T/salida" 2>&1
}
montar; echo 1 > "$T/trabajo_desde"; reiniciar; codigo=$?
ok '[ $codigo -ne 0 ] && ! grep -q "systemctl restart" "$T/llamadas" && grep -q "asvs reiniciar --forzar" "$T/salida"' \
   "con un trabajo en marcha no reinicia, y dice como forzarlo"
montar; touch "$T/piloto_trabajando"; reiniciar; codigo=$?
ok '[ $codigo -ne 0 ] && ! grep -q "systemctl restart" "$T/llamadas"' "ni con un video del piloto entre dos pasos"
montar; echo 1 > "$T/trabajo_desde"; reiniciar --forzar
ok 'grep -q "systemctl restart" "$T/llamadas"' "con --forzar si"
montar; reiniciar
ok 'grep -q "systemctl restart" "$T/llamadas"' "sin nada en marcha reinicia"
montar; touch "$T/no_contesta"; reiniciar
ok 'grep -q "systemctl restart" "$T/llamadas"' "y si el estudio esta colgado, tambien: para eso sirve"

echo "[C] la version nueva no contesta: se vuelve a la anterior"
montar; touch "$T/nueva_rota"; correr; codigo=$?
ok '[ $codigo -ne 0 ]' "sale con error"
ok 'grep -q "v1" "$T/raiz/app/app.py" && [ -f "$T/raiz/app/viejo.py" ]' \
   "el codigo vuelve a ser el de antes, entero"
ok 'grep -q "login v1" "$T/raiz/login/server.js" && [ -d "$T/raiz/login/node_modules/viejo" ]' \
   "y el login con sus librerias de antes"
ok 'grep -q aprendido "$T/raiz/app/motores/reglas/reglas.json"' "reglas.json intacto"
ok '[ -f "$T/raiz/login/datos/usuarios.db" ] && grep -q SECRETO "$T/raiz/login/.env"' \
   "los datos y el .env del login, intactos"
ok '[ ! -f "$T/binarios/asvs" ]' "y no se instalan los mandos de la version rota"
ok '[ "$(grep -c "systemctl restart" "$T/llamadas")" -ge 2 ]' "se re-arranca tras deshacer"
ok 'cmp -s "$T/etc/systemd/system/as-video-studio.service" <(plantilla_unidad "$T/viejo/studio.service" "$T/raiz" studio)' \
   "la unidad vuelve a la de antes"
ok 'cmp -s "$T/etc/nginx/snippets/asvs-proxy-largo.conf" "$T/viejo/largo.conf"' "el snippet, al de antes"
ok 'cmp -s "$T/binarios/estudio-edge" "$T/viejo/edge" && cmp -s "$T/raiz/datos/entorno" "$T/viejo/entorno"' \
   "y el lanzador y el entorno, como estaban"
ok '[ "$(grep -c "systemctl daemon-reload" "$T/llamadas")" -ge 2 ]' "con daemon-reload tambien al deshacer"

echo "[D] todo bien"
montar; correr; codigo=$?
ok '[ $codigo -eq 0 ]' "sale bien ($(tail -n 3 "$T/salida" | tr '\n' ' '))"
ok 'grep -q "v2" "$T/raiz/app/app.py" && [ ! -f "$T/raiz/app/viejo.py" ]' "el codigo es el nuevo"
ok 'grep -q aprendido "$T/raiz/app/motores/reglas/reglas.json"' "reglas.json no se pisa"
ok '[ -f "$T/raiz/app/cache/algo" ]' "la cache sigue"
ok 'grep -q "login v2" "$T/raiz/login/server.js" && [ -d "$T/raiz/login/node_modules/nuevo" ]' \
   "el login nuevo, con las librerias instaladas"
ok '[ -f "$T/raiz/login/datos/usuarios.db" ] && grep -q SECRETO "$T/raiz/login/.env"' \
   "los datos y el .env del login, intactos"
ok '[ ! -d "$T/raiz/app/despliegue/login/node_modules" ]' "las librerias no se cuelan en app/"
ok '[ -x "$T/binarios/asvs" ] && [ -x "$T/binarios/estudio-clave" ]' "los mandos, instalados"
ok 'grep -q "yo/estudio" "$T/raiz/datos/repositorio"' "y se apunta de donde vino"
ok '[ "$(grep -n "pip install" "$T/llamadas" | head -1 | cut -d: -f1)" -lt "$(grep -n "systemctl stop" "$T/llamadas" | head -1 | cut -d: -f1)" ]' \
   "pip va ANTES de parar el estudio"
# la profundidad 2.5D (18-10): su pip de onnxruntime tambien va antes de parar
# (sin red son minutos de reintentos y no pueden ser minutos de web caida), y
# una descarga del modelo que falla no para la actualizacion (ya sale bien arriba)
ok '! grep -q "onnxruntime" "$T/llamadas" || [ "$(grep -n "onnxruntime" "$T/llamadas" | tail -1 | cut -d: -f1)" -lt "$(grep -n "systemctl stop" "$T/llamadas" | head -1 | cut -d: -f1)" ]' \
   "la librería de la profundidad, también antes de parar"
ok 'grep -q "onnxruntime" "$T/llamadas"' "y se intenta instalar si falta"
ok 'cmp -s "$T/etc/systemd/system/as-video-studio.service" <(plantilla_unidad "$DESPL/as-video-studio.service" "$T/raiz" studio)' \
   "la unidad que cambio se instala nueva"
ok 'grep -q "systemctl daemon-reload" "$T/llamadas"' "y se hace daemon-reload"
ok '[ "$(grep -n "daemon-reload" "$T/llamadas" | head -1 | cut -d: -f1)" -lt "$(grep -n "systemctl restart" "$T/llamadas" | head -1 | cut -d: -f1)" ]' \
   "antes de re-arrancar los servicios"
ok '[ "$(date -r "$T/etc/systemd/system/as-video-login.service" +%Y)" = 2001 ]' \
   "la unidad que no cambia ni se toca"
ok 'cmp -s "$T/etc/nginx/snippets/asvs-proxy-largo.conf" "$DESPL/asvs-proxy-largo.conf" && [ "$(date -r "$T/etc/nginx/snippets/asvs-proxy.conf" +%Y)" = 2001 ]' \
   "el snippet que cambio entra; el otro, ni se toca"
ok 'grep -q "nginx -t" "$T/llamadas" && grep -q "systemctl reload nginx" "$T/llamadas"' "nginx -t y reload"
ok '! diff "$T/viejo/sitio" "$T/etc/nginx/sites-available/as-video-studio" | grep -q "^<"' "ni una sola linea quitada"
ok '[ "$(grep -c "location ^~ /cliente/" "$T/etc/nginx/sites-available/as-video-studio")" = 1 ] && [ "$(grep -c "zone=asvs_cliente:" "$T/etc/nginx/sites-available/as-video-studio")" = 1 ]' \
   "se le añade la pagina del cliente: su location y su zona, una vez"
ok '[ "$(grep -n "location ^~ /cliente/" "$T/etc/nginx/sites-available/as-video-studio" | cut -d: -f1)" -lt "$(grep -n "location / {" "$T/etc/nginx/sites-available/as-video-studio" | cut -d: -f1)" ] && [ "$(grep -n "zone=asvs_cliente:" "$T/etc/nginx/sites-available/as-video-studio" | cut -d: -f1)" -lt "$(grep -n "^server {" "$T/etc/nginx/sites-available/as-video-studio" | head -1 | cut -d: -f1)" ]' \
   "la location antes de «location / {» y la zona fuera de server"
ok 'awk "/location \\^~ \\/cliente\\//,/^    }/" "$T/etc/nginx/sites-available/as-video-studio" | grep -q "proxy_pass http://127.0.0.1:8111;"' \
   "con el MISMO puerto que usa el estudio en ese sitio (8111)"
ok 'awk "/location \\^~ \\/cliente\\//,/^    }/" "$T/etc/nginx/sites-available/as-video-studio" | grep -q "limit_req zone=asvs_cliente" && ! awk "/location \\^~ \\/cliente\\//,/^    }/" "$T/etc/nginx/sites-available/as-video-studio" | grep -q auth_request' \
   "con su limite y SIN pasar por el login"
ok 'grep -q "abierta sin login" "$T/salida"' "y lo dice (comprobado con nginx -T)"
ok 'grep -q "X-Asvs-Publico 1" "$T/etc/nginx/sites-available/as-video-studio" && grep -q "access_log off" "$T/etc/nginx/sites-available/as-video-studio" && grep -q "error_log .* crit" "$T/etc/nginx/sites-available/as-video-studio" && grep -q "request_uri !~" "$T/etc/nginx/sites-available/as-video-studio"' \
   "marca lo publico, no deja el token en el registro y solo acepta las direcciones del cliente"
ok 'diff <(awk "/location \\^~ \\/cliente\\//,/^    }/" "$T/etc/nginx/sites-available/as-video-studio" | sed "s/127.0.0.1:8111/127.0.0.1:8110/") <(awk "/location \\^~ \\/cliente\\//,/^    }/" "$DESPL/nginx-sitio.conf") >/dev/null' \
   "la location que añade es la MISMA que la de una instalacion nueva"
ok 'grep -q "^exec /usr/bin/navegador-falso --no-sandbox --disable-dev-shm-usage" "$T/binarios/estudio-edge"' \
   "el lanzador del navegador, al dia y con el MISMO navegador"
ok 'grep -qx "ESTUDIO_LOTES=3" "$T/raiz/datos/entorno" && grep -qx "PROPIA=la_mia" "$T/raiz/datos/entorno" && [ "$(grep -c "^PUERTO=" "$T/raiz/datos/entorno")" = 1 ] && [ "$(grep -c "^ESTUDIO_LOTES=" "$T/raiz/datos/entorno")" = 1 ]' \
   "el entorno conserva lo que tenia (ESTUDIO_LOTES=3, PROPIA, un solo PUERTO)"
ok 'grep -qx "ESTUDIO_EDGE=/usr/local/bin/estudio-edge" "$T/raiz/datos/entorno" && grep -qx "HOME=$T/raiz/home" "$T/raiz/datos/entorno"' \
   "y se le anaden las variables que faltaban"
ok '[ -f "$T/raiz/anterior/config/lista" ] && [ "$(wc -l < "$T/raiz/anterior/config/lista")" -ge 4 ]' \
   "con copia de cada fichero cambiado en anterior/config"
cp "$T/etc/nginx/sites-available/as-video-studio" "$T/sitio_tras_d"
correr
ok 'cmp -s "$T/etc/nginx/sites-available/as-video-studio" "$T/sitio_tras_d"' "actualizar otra vez no la vuelve a añadir"

echo "[E] nginx -t falla: los snippets vuelven y nginx sigue como estaba"
montar; touch "$T/nginx_roto"; correr; codigo=$?
ok '[ $codigo -eq 0 ]' "la actualizacion del codigo sigue adelante"
ok 'cmp -s "$T/etc/nginx/snippets/asvs-proxy-largo.conf" "$T/viejo/largo.conf"' "el snippet vuelve al de antes"
ok '! grep -q "systemctl reload nginx" "$T/llamadas"' "y nginx no se recarga"
ok 'grep -q "nginx NO acepta" "$T/salida"' "y se dice claramente"
ok 'cmp -s "$T/etc/nginx/sites-available/as-video-studio" "$T/viejo/sitio"' "el sitio, intacto"
ok 'grep -q "NO acepta la pagina del cliente" "$T/salida"' "y lo de la pagina del cliente tambien se dice"

echo "[E2] un sitio sin «location / {»: no se toca y se avisa"
montar; sed -i 's|location / {|location /otra {|' "$T/etc/nginx/sites-available/as-video-studio"; cp "$T/etc/nginx/sites-available/as-video-studio" "$T/viejo/raro"; correr; codigo=$?
ok '[ $codigo -eq 0 ] && cmp -s "$T/etc/nginx/sites-available/as-video-studio" "$T/viejo/raro"' "sale bien y el sitio queda igual"
ok 'grep -q "añadela a mano" "$T/salida"' "y dice que se añada a mano"

echo "[E3] un bloque del 80 con su propio «location / {» delante: la de /cliente/ va al del estudio"
montar
python3 - "$T/etc/nginx/sites-available/as-video-studio" <<'PY'
import sys
p = sys.argv[1]; s = open(p).read()
s = s.replace("server {", "server {\n    listen 8080;\n    location / { return 301 https://$host$request_uri; }\n}\n\nserver {", 1)
open(p, "w").write(s)
PY
correr; codigo=$?
ok '[ $codigo -eq 0 ] && [ "$(grep -c "location ^~ /cliente/" "$T/etc/nginx/sites-available/as-video-studio")" = 1 ]' "sale bien, con una sola location /cliente/"
ok '[ "$(awk "/location \\^~ \\/cliente\\//{print NR; exit}" "$T/etc/nginx/sites-available/as-video-studio")" -gt "$(grep -n "return 301" "$T/etc/nginx/sites-available/as-video-studio" | head -1 | cut -d: -f1)" ]' \
   "y no en el bloque que solo redirige, sino en el del estudio"
ok '[ "$(grep -n "zone=asvs_cliente:" "$T/etc/nginx/sites-available/as-video-studio" | cut -d: -f1)" -lt "$(grep -n "^server {" "$T/etc/nginx/sites-available/as-video-studio" | head -1 | cut -d: -f1)" ]' "la zona, fuera de todo server"

echo "[E5] un sitio con la location de antes (sin error_log): se le añade solo eso"
montar; correr
sed -i '/as-video-studio.error.log crit/d' "$T/etc/nginx/sites-available/as-video-studio"; cp "$T/etc/nginx/sites-available/as-video-studio" "$T/viejo/sin_error_log"
correr; codigo=$?
ok '[ $codigo -eq 0 ] && [ "$(grep -c "as-video-studio.error.log crit" "$T/etc/nginx/sites-available/as-video-studio")" = 1 ] && [ "$(grep -c "location ^~ /cliente/" "$T/etc/nginx/sites-available/as-video-studio")" = 1 ]' \
   "se añade el error_log una vez, sin duplicar la location"
ok '[ "$(diff "$T/viejo/sin_error_log" "$T/etc/nginx/sites-available/as-video-studio" | grep -c "^>")" = 1 ] && ! diff "$T/viejo/sin_error_log" "$T/etc/nginx/sites-available/as-video-studio" | grep -q "^<"' \
   "y no cambia nada más"

echo "[E6] sites-enabled es una COPIA (como en el servidor): se edita la copia, que es la que vale"
montar; rm -f "$T/etc/nginx/sites-enabled/as-video-studio"; cp "$T/etc/nginx/sites-available/as-video-studio" "$T/etc/nginx/sites-enabled/as-video-studio"; cp "$T/etc/nginx/sites-available/as-video-studio" "$T/viejo/disponible"; correr; codigo=$?
ok '[ $codigo -eq 0 ] && [ "$(grep -c "location ^~ /cliente/" "$T/etc/nginx/sites-enabled/as-video-studio")" = 1 ]' "la location va en el fichero que nginx usa"
ok 'cmp -s "$T/etc/nginx/sites-available/as-video-studio" "$T/viejo/disponible"' "y sites-available no se toca"

echo "[E7] sites-enabled es un ENLACE: se edita su destino y el enlace sigue"
montar; rm -f "$T/etc/nginx/sites-enabled/as-video-studio"; ln -s "$T/etc/nginx/sites-available/as-video-studio" "$T/etc/nginx/sites-enabled/as-video-studio"; correr; codigo=$?
ok '[ $codigo -eq 0 ] && [ -L "$T/etc/nginx/sites-enabled/as-video-studio" ] && [ "$(grep -c "location ^~ /cliente/" "$T/etc/nginx/sites-available/as-video-studio")" = 1 ]' \
   "la location va en el destino y el enlace sigue siendo un enlace"

echo "[E8] una location de una prueba ANTIGUA (sin filtro ni X-Asvs-Publico): se renueva entera"
montar; correr
python3 - "$T/etc/nginx/sites-available/as-video-studio" <<'PY'
import re, sys
p = sys.argv[1]; s = open(p).read()
s = re.sub(r"\n        if \(\$request_uri.*?\n        \}", "", s, flags=re.S)
s = s.replace("        proxy_set_header X-Asvs-Publico 1;\n", "")
open(p, "w").write(s)
PY
ok '! grep -q "X-Asvs-Publico" "$T/etc/nginx/sites-available/as-video-studio"' "(preparado: la vieja no lleva X-Asvs-Publico)"
correr; codigo=$?
ok '[ $codigo -eq 0 ] && diff <(awk "/location \\^~ \\/cliente\\//,/^    }/" "$T/etc/nginx/sites-available/as-video-studio" | sed "s/127.0.0.1:8111/127.0.0.1:8110/") <(awk "/location \\^~ \\/cliente\\//,/^    }/" "$DESPL/nginx-sitio.conf") >/dev/null' \
   "queda igual que la de ahora (filtro, X-Asvs-Publico, error_log)"
ok '[ "$(grep -c "location ^~ /cliente/" "$T/etc/nginx/sites-available/as-video-studio")" = 1 ] && [ "$(grep -c "zone=asvs_cliente:" "$T/etc/nginx/sites-available/as-video-studio")" = 1 ]' "sin duplicar nada"
cp "$T/etc/nginx/sites-available/as-video-studio" "$T/sitio_e8"; correr
ok 'cmp -s "$T/etc/nginx/sites-available/as-video-studio" "$T/sitio_e8"' "y otra vez, sin tocarla"

echo "[E9] actualizar con el asvs VIEJO: la configuracion la hace el asvs nuevo que trae el codigo"
montar
cp "$ASVS" "$T/fuente/repo-main/despliegue/asvs"
tar -czf "$T/nuevo.tgz" -C "$T/fuente" repo-main
correr; codigo=$?
printf '#!/bin/sh\necho asvs v2\n' > "$T/fuente/repo-main/despliegue/asvs"
tar -czf "$T/nuevo.tgz" -C "$T/fuente" repo-main
ok '[ $codigo -eq 0 ] && grep -q "con el asvs nuevo" "$T/salida" && [ "$(grep -c "location ^~ /cliente/" "$T/etc/nginx/sites-available/as-video-studio")" = 1 ]' \
   "sale bien y la pagina del cliente queda puesta en la PRIMERA actualizacion"

echo "[E10] una location del cliente COMENTADA a mano: no se toma por buena ni se rompe el estudio"
montar
python3 - "$T/etc/nginx/sites-available/as-video-studio" <<'PY'
import sys
p = sys.argv[1]; s = open(p).read()
s = s.replace("    location / {", "#    location ^~ /cliente/ {\n#        proxy_pass http://127.0.0.1:8111;\n#    }\n    location / {", 1)
open(p, "w").write(s)
PY
correr; codigo=$?
ok '[ $codigo -eq 0 ] && grep -q "^    location / {" "$T/etc/nginx/sites-available/as-video-studio" && grep -q "^#    location ^~ /cliente/" "$T/etc/nginx/sites-available/as-video-studio"' \
   "el «location /» del estudio sigue y lo comentado se queda comentado"
ok '[ "$(grep -Ec "^[[:space:]]*location[[:space:]]+\^~[[:space:]]+/cliente/" "$T/etc/nginx/sites-available/as-video-studio")" = 1 ]' "y se pone la de verdad, una vez"

echo "[E11] nginx no carga el fichero editado: se dice"
montar; rm -f "$T/etc/nginx/sites-enabled/as-video-studio"; correr; codigo=$?
ok '[ $codigo -eq 0 ] && grep -q "nginx no lo esta usando" "$T/salida"' "dice que nginx no la esta usando"

echo "[E4] sin el sitio de nginx: se avisa y se sigue"
montar; rm -f "$T/etc/nginx/sites-available/as-video-studio"; correr; codigo=$?
ok '[ $codigo -eq 0 ] && grep -q "no encuentro el sitio de nginx" "$T/salida"' "sale bien y dice que /cliente/ no se abre"

echo "[F] falla algo al poner la configuracion (daemon-reload): se deshace y el estudio vuelve"
montar; touch "$T/daemon_roto"; correr; codigo=$?
ok '[ $codigo -ne 0 ]' "sale con error"
ok 'grep -q "v1" "$T/raiz/app/app.py"' "el codigo vuelve a ser el de antes"
ok 'grep -q "systemctl restart" "$T/llamadas"' "y el estudio se vuelve a arrancar (no se queda parado)"
ok 'cmp -s "$T/etc/systemd/system/as-video-studio.service" <(plantilla_unidad "$T/viejo/studio.service" "$T/raiz" studio)' \
   "con la unidad de antes"

echo "[G] no hay lanzador del navegador: se avisa y se sigue"
montar; rm -f "$T/binarios/estudio-edge"; correr; codigo=$?
ok '[ $codigo -eq 0 ]' "sale bien ($(tail -n 2 "$T/salida" | tr '\n' ' '))"
ok 'grep -q "v2" "$T/raiz/app/app.py"' "con el codigo nuevo"

echo "[H] las tarifas (medidor-claude-2): al dia si no se tocaron a mano"
montar; echo '{"tarifas": "v1"}' > "$T/raiz/datos/tarifas.json"; cp "$T/raiz/datos/tarifas.json" "$T/raiz/datos/tarifas.de_fabrica.json"
correr; codigo=$?
ok '[ $codigo -eq 0 ] && grep -q v2 "$T/raiz/datos/tarifas.json"' "las de fabrica de antes se cambian por las nuevas"
ok 'grep -q v1 "$T/raiz/datos/tarifas.json.anterior" && grep -q v2 "$T/raiz/datos/tarifas.de_fabrica.json"' \
   "dejando las de antes en tarifas.json.anterior y apuntando las de fabrica nuevas"
montar; echo '{"tarifas": "v1"}' > "$T/raiz/datos/tarifas.de_fabrica.json"; echo '{"tarifas": "mias"}' > "$T/raiz/datos/tarifas.json"
correr; codigo=$?
ok '[ $codigo -eq 0 ] && grep -q mias "$T/raiz/datos/tarifas.json" && [ ! -f "$T/raiz/datos/tarifas.json.anterior" ]' \
   "las cambiadas a mano no se tocan"
ok 'grep -q "cambiado a mano" "$T/salida"' "y se dice"
montar; echo '{"tarifas": "v2"}' > "$T/raiz/datos/tarifas.json"
correr; codigo=$?
ok '[ $codigo -eq 0 ] && grep -q v2 "$T/raiz/datos/tarifas.de_fabrica.json" && [ ! -f "$T/raiz/datos/tarifas.json.anterior" ]' \
   "ya al dia (la primera vez, sin de_fabrica): no se cambian y se apunta la de fabrica"
montar; rm -f "$T/raiz/datos/tarifas.json"
correr; codigo=$?
ok '[ $codigo -eq 0 ] && grep -q v2 "$T/raiz/datos/tarifas.json"' "si no habia tarifas, se ponen"

# EL REPOSITORIO PRIVADO (CIS 7, 04-11-2026): con token se baja por la API y el
# token NUNCA va en la linea de mandatos (ahi lo veria `ps`), solo por la entrada.
mandar() {  # asvs con un subcomando cualquiera, en la raiz falsa
  ASVS_TOKEN_FICHERO="$T/token/github_token" ASVS_RAIZ="$T/raiz" RAIZ_FALSA="$T/raiz" \
    ASVS_BIN="$T/binarios" ASVS_REPO="yo/estudio" ASVS_SYSTEMD="$T/etc/systemd/system" \
    ASVS_NGINX="$T/etc/nginx" ASVS_FUENTES="/fuentes/falsas" bash "$ASVS" "$@" > "$T/salida" 2>&1
}

echo "[I] repositorio privado sin token: falla sin tocar nada y dice que hace falta el token"
montar; touch "$T/repo_privado"; correr; codigo=$?
ok '[ $codigo -ne 0 ] && grep -q "v1" "$T/raiz/app/app.py"' "sale con error y el codigo sigue siendo el de antes"
ok '! grep -q "systemctl stop" "$T/llamadas"' "el estudio no se ha parado"
ok 'grep -q "asvs token poner" "$T/salida"' "y dice como poner el token"

echo "[J] con token: se baja por la API, el token por la entrada"
montar; touch "$T/repo_privado"; mkdir -p "$T/token"; echo "token_bueno" > "$T/token/github_token"
correr; codigo=$?
ok '[ $codigo -eq 0 ] && grep -q "v2" "$T/raiz/app/app.py"' "sale bien con el codigo nuevo"
ok 'grep -q "api.github.com/repos/yo/estudio/tarball/main" "$T/llamadas" && ! grep -q codeload "$T/llamadas"' \
   "baja de la API de GitHub, no de codeload"
ok '! grep -q token_bueno "$T/llamadas"' "el token NO sale en la linea de mandatos"
ok 'grep -q "Authorization: Bearer token_bueno" "$T/curl_entrada"' "va por la entrada de curl"

echo "[K] asvs token: poner (probado antes de guardar), ver y quitar"
montar; touch "$T/repo_privado"
ASVS_TOKEN_NUEVO="token_malo" mandar token poner; codigo=$?
ok '[ $codigo -ne 0 ] && [ ! -f "$T/token/github_token" ]' "un token que no puede leer el repo no se guarda"
ASVS_TOKEN_NUEVO="token_bueno" mandar token poner; codigo=$?
ok '[ $codigo -eq 0 ] && grep -qx token_bueno "$T/token/github_token"' "el bueno se guarda"
ok '[ "$(stat -c %a "$T/token/github_token")" = 600 ] && [ "$(stat -c %a "$T/token")" = 700 ]' \
   "solo lo lee root (600, carpeta 700)"
ok '! grep -q token_bueno "$T/salida" && ! grep -q token_bueno "$T/llamadas"' "y no se ensena en ningun sitio"
ASVS_TOKEN_NUEVO="token_malo" mandar token poner; codigo=$?
ok '[ $codigo -ne 0 ] && grep -qx token_bueno "$T/token/github_token"' "uno malo despues no pisa el bueno"
ASVS_TOKEN_NUEVO="no vale!" mandar token poner; codigo=$?
ok '[ $codigo -ne 0 ] && grep -qx token_bueno "$T/token/github_token"' "algo que no es un token se rechaza"
mandar token; codigo=$?
ok '[ $codigo -eq 0 ] && grep -q "puede leer" "$T/salida" && grep -q "\.\.\.ueno" "$T/salida"' \
   "asvs token dice que puede leer (y solo ensena el final)"
mandar repositorio otro/repo; codigo=$?
ok '[ $codigo -eq 0 ] && grep -qx "otro/repo" "$T/raiz/datos/repositorio"' "asvs repositorio comprueba con el token"
mandar token quitar; codigo=$?
ok '[ $codigo -eq 0 ] && [ ! -f "$T/token/github_token" ]' "quitar lo borra"
mandar repositorio otro/repo2; codigo=$?
ok '[ $codigo -ne 0 ] && grep -q "asvs token poner" "$T/salida"' "sin token, un repo privado no se acepta y dice por que"

echo
if [ "$FALLOS" -gt 0 ]; then
  echo "PRUEBA ACTUALIZAR CON FALLOS: $FALLOS de $COMPROBACIONES comprobaciones"
  exit 1
fi
echo "PRUEBA ACTUALIZAR OK: $COMPROBACIONES comprobaciones pasan"

#!/usr/bin/env bash
# Las suites en seco, con una linea por suite. El gemelo de pruebas.ps1 para
# Linux (el VPS, o un clon en cualquier maquina sin PowerShell).
#
#     bash pruebas.sh
#     PYTHON=/opt/as-video-studio/venv/bin/python bash pruebas.sh
#     bash pruebas.sh --solo prueba_api.py      # una suite suelta
#
# Lo mismo que avisa pruebas.ps1 vale aqui:
#   - prueba_pasos_visuales necesita el navegador (ESTUDIO_EDGE, o
#     microsoft-edge / google-chrome en el PATH). Sin el, falla diciendolo.
#   - prueba_pasos_voz sale a Cartesia de verdad SI hay clave.
#   - prueba_login llama al CLI de claude de verdad.
#   - NINGUNA paga una imagen (ver la cabecera de pasos/prueba_piezas.py).
#
# Codigos de salida de cada suite: 0 bien, 3 sin cupo de la suscripcion de
# Claude (se dice y NO se cuenta como fallo), cualquier otro es un fallo.
set -u

cd "$(dirname "${BASH_SOURCE[0]}")" || exit 2

PYTHON="${PYTHON:-}"
if [ -z "$PYTHON" ]; then
  if [ -x /opt/as-video-studio/venv/bin/python ]; then
    PYTHON=/opt/as-video-studio/venv/bin/python
  else
    PYTHON="$(command -v python3 || command -v python || true)"
  fi
fi
[ -n "$PYTHON" ] || { echo "no encuentro python: pasalo con PYTHON=/ruta/a/python"; exit 2; }
echo "interprete: $PYTHON"

TMP_BASE="${TMPDIR:-/tmp}"
# La carpeta que prueba_pasos_visuales reutiliza entre ejecuciones: si una
# pasada se corto a medias, la siguiente fallaria por estado sucio.
sucio="$TMP_BASE/estudio_prueba_visual"
rm -rf "$sucio" 2>/dev/null
[ -e "$sucio" ] && echo "AVISO  no se ha podido borrar $sucio: prueba_pasos_visuales puede fallar por estado sucio."

# El historico de tiempos, a una copia para toda la tanda (ver pruebas.ps1).
export ESTUDIO_ESTADISTICAS="$TMP_BASE/estudio_pruebas_estadisticas.json"
rm -f "$ESTUDIO_ESTADISTICAS"

suites=(
  prueba_api.py prueba_coste_capturas.py prueba_clases_css.py prueba_textos.py
  nucleo/prueba_nucleo.py nucleo/prueba_adversarial.py
  nucleo/prueba_manifiestos.py
  pasos/prueba_ajustes.py pasos/prueba_login.py
  pasos/prueba_asistente.py pasos/prueba_salud_cli.py
  pasos/prueba_enrutar_estilo.py
  pasos/prueba_p1.py pasos/prueba_p2.py pasos/prueba_p3.py
  pasos/prueba_cta.py
  pasos/prueba_pasos_guion.py pasos/prueba_marcas_tts.py
  pasos/prueba_pasos_voz.py pasos/prueba_pasos_visuales.py
  pasos/prueba_repaso.py pasos/prueba_revisor.py pasos/prueba_reglas_estilo.py
  pasos/prueba_portadas.py
  pasos/prueba_piezas.py pasos/prueba_conservar.py
  pasos/prueba_encuadres.py pasos/prueba_presets.py
  pasos/prueba_presets_light.py pasos/prueba_modo_foto.py
  pasos/prueba_publicar.py pasos/prueba_metricas_meta.py pasos/prueba_rango_fechas.py pasos/prueba_parrilla.py pasos/prueba_cuentas.py pasos/prueba_cuentas_gustan.py
  pasos/prueba_espacio_fijo.py pasos/prueba_tipo_relato.py pasos/prueba_dominios.py pasos/prueba_guion_visual.py pasos/prueba_visual_anclado.py pasos/prueba_corte_escenas.py pasos/prueba_parrilla_estados.py pasos/prueba_parrilla_marca.py pasos/prueba_relato_sin_cortes.py pasos/prueba_portada_guion.py
  pasos/prueba_gv_sitios.py
  pasos/prueba_piloto_al_dia.py
  pasos/prueba_direccion_al_dia.py
  pasos/prueba_cierre_studio.py
  pasos/prueba_graves.py pasos/prueba_youtube_cupo.py
  pasos/prueba_graves.py
  pasos/prueba_medios_motor.py
  pasos/prueba_medios_pantallas.py
  pasos/prueba_medios_publicar.py
  pasos/prueba_medios_piloto.py
  pasos/prueba_medios_montar.py
  pasos/prueba_medios_precio.py
  pasos/prueba_png_seguro.py
  pasos/prueba_diagramas.py
  pasos/prueba_foto_explicada.py
  pasos/prueba_cambio_en_pantalla.py
  pasos/prueba_ritmo_voz.py
  pasos/prueba_otro_idioma.py
  pasos/prueba_aprobacion.py
  pasos/prueba_diagnostico_velocidad.py
  pasos/prueba_traducciones.py
  pasos/prueba_recibidos.py
  pasos/prueba_quitar_planos.py
  pasos/prueba_insertar_planos.py
  pasos/prueba_seo_real.py
  pasos/prueba_seo_canal.py
  pasos/prueba_consumo_claude.py
  pasos/prueba_piloto.py
  pasos/prueba_piloto_auto.py pasos/prueba_telegram.py
  pasos/prueba_pulido_recibidos_tope.py
  pasos/prueba_tope_y_cotizador.py
  pasos/prueba_formato_clase.py
  pasos/prueba_graficas.py
  pasos/prueba_graficas_capas.py
  pasos/prueba_graficas_editor.py
  pasos/prueba_graficas_carrusel.py
  pasos/prueba_graficas_extras.py
  pasos/prueba_graficas_facil.py
  pasos/prueba_graficas_desde_video.py
  pasos/prueba_graficas_redes.py
  pasos/prueba_choques_reglas.py
  pasos/prueba_ramas_sin_choques.py
  herramientas/prueba_herramientas_prueba.py
  herramientas/prueba_prueba_diagramas.py
  pasos/prueba_vidiq.py
  prueba_recorrido.py
)

if [ "${1:-}" = "--solo" ] && [ -n "${2:-}" ]; then
  suites=("$2")
fi

fallos=0
for s in "${suites[@]}"; do
  salida="$("$PYTHON" "$s" 2>&1)"
  codigo=$?
  if [ "$codigo" -eq 0 ]; then
    linea="$(printf '%s\n' "$salida" | grep -E 'comprobaciones|pasan' | tail -1)"
    printf 'OK    %-32s %s\n' "$s" "$(echo "$linea" | sed 's/^[[:space:]]*//')"
  elif [ "$codigo" -eq 3 ]; then
    linea="$(printf '%s\n' "$salida" | grep -m1 'CUPO' || echo 'sin cupo de suscripcion')"
    printf 'CUPO  %-32s %s\n' "$s" "$linea"
  else
    fallos=$((fallos + 1))
    printf 'FALLA %-32s (codigo %s)\n' "$s" "$codigo"
    printf '%s\n' "$salida" | tail -14 | sed 's/^/        /'
  fi
done

# Las herramientas de analisis: una llamada a algo que ya no existe y una
# funcion que nadie alcanza son fallos que ninguna prueba ve.
echo
for h in herramientas/indefinidos_py.py herramientas/indefinidos_js.py \
         herramientas/huerfanas_js.py herramientas/sin_llamar_js.py \
         herramientas/alcanzables_js.py herramientas/atributos_py.py \
         herramientas/plantillas_py.py herramientas/repetidas_py.py \
         herramientas/css_sin_usar.py; do
  [ -f "$h" ] || continue
  resumen="$("$PYTHON" "$h" 2>&1 | grep -m1 -E ':|NO |NADIE|SOSPECHOSAS' || echo 'sin nada que decir')"
  printf 'ANAL  %-32s %s\n' "$h" "$resumen"
done

echo
if [ "$fallos" -gt 0 ]; then
  echo "$fallos suite(s) EN ROJO"
  exit 1
fi
echo "todas las suites en verde"
exit 0

#!/usr/bin/env bash
# Capturas automáticas del dashboard de Grafana (P95, VUs, RPS, errores) de cada corrida,
# con Chrome/Chromium headless en modo kiosco y el rango de tiempo exacto de results/corridas.csv.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
GRAFANA="${GRAFANA_URL:-http://localhost:3000}"
CHROME="$(command -v google-chrome || command -v chromium-browser || command -v chromium)"
[ -n "$CHROME" ] || { echo "No hay Chrome/Chromium: ver CAPTURAS.md para capturarlas a mano"; exit 1; }
mkdir -p "$HERE/screenshots"
PERFIL="$(mktemp -d)"; trap 'rm -rf "$PERFIL"' EXIT
tail -n +2 "$HERE/results/corridas.csv" | while IFS=, read -r nombre ini fin _; do
  desde=$((ini - 15000)); hasta=$((fin + 15000))
  url="$GRAFANA/d/k6-sca/k6-sca?orgId=1&from=$desde&to=$hasta&var-run=$nombre&kiosk"
  salida="$HERE/screenshots/grafana_${nombre}.png"
  "$CHROME" --headless=new --disable-gpu --hide-scrollbars --no-first-run --user-data-dir="$PERFIL" \
    --window-size=1600,960 --virtual-time-budget=25000 --screenshot="$salida" "$url" >/dev/null 2>&1
  echo "  $salida  ($(date -d @$((ini/1000)) '+%H:%M:%S') – $(date -d @$((fin/1000)) '+%H:%M:%S'))"
done

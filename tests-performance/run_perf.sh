#!/usr/bin/env bash
# Orquesta las pruebas de rendimiento ANTES y DESPUÉS de la optimización (migration_008).
#   1. Levanta postgres + api (desde ../sut) + influxdb + grafana.
#   2. ANTES: sin índices → siembra → EXPLAIN → carga → resiembra → estrés.
#   3. DESPUÉS: aplica migration_008 → mismo procedimiento.
#   4. Exporta results/{before,after}_{load,stress}.json (--summary-export), EXPLAIN, resumen y capturas.
# Uso: tests-performance/run_perf.sh        (VUS=30 THINK_TIME=1 por defecto; ~25 min)
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export UID_GID="$(id -u):$(id -g)"
mkdir -p results screenshots
dc() { docker compose "$@"; }
psql_db() { dc exec -T postgres psql -U postgres -d sca -v ON_ERROR_STOP=1 "$@"; }

echo "▶ Levantando el stack…"
dc up -d --build --wait postgres influxdb grafana api || { echo "✘ el stack no levantó"; exit 1; }
dc exec -T influxdb influx -execute 'DROP DATABASE k6; CREATE DATABASE k6' >/dev/null
: > results/corridas.csv
echo "corrida,inicio_ms,fin_ms,codigo_k6" >> results/corridas.csv

sin_indices()   { psql_db -qc "DROP INDEX IF EXISTS idx_movements_serial_id_desc; DROP INDEX IF EXISTS idx_movements_date;"; }
con_indices()   { psql_db -q -f /seed/migration_008.sql; }
sembrar()       { psql_db -q -f /seed/seed.sql | tee -a results/seed_volumenes.txt; }

correr_k6() {   # $1 = nombre de la corrida, $2 = script
  local nombre=$1 script=$2 ini fin cod
  echo "▶ k6 $nombre ($script)"
  ini=$(date +%s%3N)
  dc run --rm -e VUS="${VUS:-30}" -e THINK_TIME="${THINK_TIME:-1}" k6 run -q \
     --out influxdb=http://influxdb:8086/k6 --tag run="$nombre" \
     --summary-export "results/$nombre.json" "$script" > "results/${nombre}_k6.txt" 2>&1
  cod=$?
  fin=$(date +%s%3N)
  # --summary-export incluye setup_data (el JWT del login): no se guarda en el repo
  python3 -c "import json,sys; p=sys.argv[1]; d=json.load(open(p)); d.pop('setup_data',None); json.dump(d,open(p,'w'),indent=2)" "results/$nombre.json"
  echo "$nombre,$ini,$fin,$cod" >> results/corridas.csv
  tail -n 40 "results/${nombre}_k6.txt"
}

fase() {        # $1 = before | after
  local f=$1
  [ "$f" = before ] && sin_indices || con_indices
  : > results/seed_volumenes.txt
  sembrar >/dev/null
  [ "$f" = after ] && con_indices         # el seed hace TRUNCATE: asegura índices + ANALYZE
  psql_db -q -f "/seed/explain_${f}.sql" > "explain_${f}.txt"
  correr_k6 "${f}_load" load_test.js
  sembrar >/dev/null; [ "$f" = after ] && con_indices
  sleep 10
  correr_k6 "${f}_stress" stress_test.js
}

fase before
fase after
sembrar > results/seed_volumenes.txt     # deja constancia de los volúmenes sembrados

echo "▶ Analizando resultados…"
python3 analizar.py
echo "▶ Capturando Grafana…"
./capturar_grafana.sh
echo "✔ Listo. Resultados en $HERE/results y capturas en $HERE/screenshots"

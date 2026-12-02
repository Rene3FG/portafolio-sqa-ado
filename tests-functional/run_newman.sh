#!/usr/bin/env bash
# Ejecuta la colección Postman con newman (reporters cli + junit + htmlextra).
# Si no hay API escuchando en BASE_URL, la levanta (uvicorn sobre ./sut, BD local, DISABLE_SYNC=1).
# Salidas: results/newman_junit.xml, results/newman_report.html, results/newman_cli.txt
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
OUT="$HERE/results"; mkdir -p "$OUT"
BASE_URL="${BASE_URL:-http://localhost:8000}"
PORT="${BASE_URL##*:}"
export DATABASE_URL="${DATABASE_URL:-postgresql://postgres:sqa@127.0.0.1:5434/sca}"
PY="${PYTHON:-$ROOT/.venv/bin/python}"

limpiar_series() {  # series 91000-91999 = datos creados por la colección
  "$PY" - <<'PY'
import os
from sqlalchemy import create_engine, text
with create_engine(os.environ["DATABASE_URL"]).begin() as c:
    for t in ("movements", "records", "trips"):
        c.execute(text(f"DELETE FROM {t} WHERE serial_number BETWEEN 91000 AND 91999"))
PY
}

API_PID=""
if ! curl -fs -o /dev/null "$BASE_URL/health"; then
  echo "Levantando la API en el puerto $PORT…"
  [ -x "$HERE/run_tests.sh" ] && docker start sqa-pg >/dev/null 2>&1 || true
  (cd "$ROOT/sut" && DISABLE_SYNC=1 JWT_SECRET="${JWT_SECRET:-sqa-portafolio-jwt-secret-local-0123456789abcdef}" \
     PYTHONPATH="$ROOT/sut" "$PY" scripts/reset_demo.py >/dev/null && \
     DISABLE_SYNC=1 JWT_SECRET="${JWT_SECRET:-sqa-portafolio-jwt-secret-local-0123456789abcdef}" \
     exec "$PY" -m uvicorn api:app --host 127.0.0.1 --port "$PORT" --log-level warning) &
  API_PID=$!
  trap '[ -n "$API_PID" ] && kill $API_PID 2>/dev/null' EXIT
fi
"$HERE/smoke_test.sh" "$BASE_URL" || exit 1
limpiar_series

npx -y -p newman@6 -p newman-reporter-htmlextra newman run "$HERE/postman/SCA.postman_collection.json" \
  -e "$HERE/postman/local.postman_environment.json" --env-var "baseUrl=$BASE_URL" \
  -r cli,junit,htmlextra \
  --reporter-junit-export "$OUT/newman_junit.xml" \
  --reporter-htmlextra-export "$OUT/newman_report.html" \
  --reporter-htmlextra-title "SCA — Pruebas de caja negra (Postman/newman)" \
  --color off 2>&1 | grep -v '^npm warn' | tee "$OUT/newman_cli.txt"
estado=${PIPESTATUS[0]}
limpiar_series
echo "newman terminó con código $estado"
exit "$estado"

#!/usr/bin/env bash
# Ejecuta el arnés PyTest (unitarias + integración) con cobertura de sentencias y ramas.
# Salidas en tests-functional/results/: coverage.txt, coverage.xml, junit.xml, htmlcov/, pytest_output.txt
# Uso: tests-functional/run_tests.sh
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/tests-functional/results"
PY="${PYTHON:-$ROOT/.venv/bin/python}"
mkdir -p "$OUT"
cd "$ROOT"

# Postgres local de pruebas (Docker, puerto 5434) con el esquema del SUT. Nunca Supabase.
export DATABASE_URL="${DATABASE_URL:-postgresql://postgres:sqa@127.0.0.1:5434/sca}"
if [[ "$DATABASE_URL" == *":5434/"* ]]; then
  if ! docker ps -a --format '{{.Names}}' | grep -qx sqa-pg; then
    docker run -d --name sqa-pg -e POSTGRES_PASSWORD=sqa -e POSTGRES_DB=sca -p 5434:5432 postgres:17-alpine >/dev/null
    until docker exec sqa-pg psql -U postgres -d sca -qc 'select 1' >/dev/null 2>&1; do sleep 1; done
    docker exec -i sqa-pg psql -U postgres -d sca -q < sut/demo/schema_local.sql 2>/dev/null
  else
    docker start sqa-pg >/dev/null
    until docker exec sqa-pg psql -U postgres -d sca -qc 'select 1' >/dev/null 2>&1; do sleep 1; done
  fi
fi

"$PY" -m pytest tests-functional sut/tests -p no:cacheprovider \
  --cov --cov-branch --cov-config=.coveragerc \
  --cov-report=term-missing --cov-report=html:"$OUT/htmlcov" --cov-report=xml:"$OUT/coverage.xml" \
  --junitxml="$OUT/junit.xml" 2>&1 | tee "$OUT/pytest_output.txt"
estado=${PIPESTATUS[0]}
"$PY" -m coverage report --rcfile=.coveragerc > "$OUT/coverage.txt"
rm -f "$OUT/htmlcov/.gitignore"   # coverage.py lo crea con "*"; el reporte HTML sí se versiona
sed -i "s#<source>[^<]*/sut</source>#<source>sut</source>#" "$OUT/coverage.xml"   # ruta relativa (SonarCloud)
echo "pytest terminó con código $estado (≠0 si hay pruebas fallidas: ver resultados.md)"
exit "$estado"

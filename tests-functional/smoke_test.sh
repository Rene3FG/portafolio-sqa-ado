#!/usr/bin/env bash
# Smoke test de la API: espera a que levante, valida /health y /areas y hace login.
# Sale con código ≠ 0 al primer fallo.
# Uso: tests-functional/smoke_test.sh [BASE_URL]      (por defecto http://localhost:8000)
set -uo pipefail
BASE="${1:-${BASE_URL:-http://localhost:8000}}"
USUARIO="${SMOKE_USER:-admin}"
PASSWORD="${SMOKE_PASSWORD:-demo2026}"
ESPERA="${SMOKE_TIMEOUT:-60}"

falla() { echo "❌ SMOKE FALLÓ: $*" >&2; exit 1; }
ok()    { echo "✅ $*"; }
command -v curl >/dev/null || falla "falta curl"
command -v python3 >/dev/null || falla "falta python3"

echo "Esperando a $BASE (máx. ${ESPERA}s)…"
for ((i = 0; i < ESPERA; i++)); do
  curl -fs -o /dev/null "$BASE/health" && break
  sleep 1
done
((i < ESPERA)) || falla "la API no respondió en ${ESPERA}s"
ok "API arriba en ${i}s"

cuerpo=$(curl -s -w '\n%{http_code}' "$BASE/health")
codigo=${cuerpo##*$'\n'}; json=${cuerpo%$'\n'*}
[ "$codigo" = 200 ] || falla "/health devolvió HTTP $codigo: $json"
echo "$json" | python3 -c 'import sys,json; d=json.load(sys.stdin); sys.exit(0 if d=={"status":"ok","db":"ok"} else 1)' \
  || falla "/health no es {\"status\":\"ok\",\"db\":\"ok\"}: $json"
ok "/health → 200 $json"

cuerpo=$(curl -s -w '\n%{http_code}' "$BASE/areas")
codigo=${cuerpo##*$'\n'}; json=${cuerpo%$'\n'*}
[ "$codigo" = 200 ] || falla "/areas devolvió HTTP $codigo"
n=$(echo "$json" | python3 -c 'import sys,json; d=json.load(sys.stdin); assert isinstance(d,list) and all({"id","nombre","capacidad"}<=set(x) for x in d); print(len(d))') \
  || falla "/areas no devolvió una lista de áreas válida: $json"
[ "$n" -gt 0 ] || falla "/areas devolvió una lista vacía (¿BD sin sembrar?)"
ok "/areas → 200, $n áreas"

cuerpo=$(curl -s -w '\n%{http_code}' -H 'Content-Type: application/json' \
  -d "{\"username\":\"$USUARIO\",\"password\":\"$PASSWORD\"}" "$BASE/login")
codigo=${cuerpo##*$'\n'}; json=${cuerpo%$'\n'*}
[ "$codigo" = 200 ] || falla "/login devolvió HTTP $codigo: $json"
token=$(echo "$json" | python3 -c 'import sys,json; print(json.load(sys.stdin)["token"])') || falla "login sin token"
codigo=$(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $token" "$BASE/me")
[ "$codigo" = 200 ] || falla "/me con el token del login devolvió HTTP $codigo"
ok "/login → 200 y el token es aceptado por /me"
echo "SMOKE OK"

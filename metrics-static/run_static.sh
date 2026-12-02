#!/usr/bin/env bash
# Inspección estática del backend del SUT (./sut). Genera los reportes en esta carpeta.
# Uso: metrics-static/run_static.sh   (requiere .venv con radon, flake8, bandit, pylint)
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
BIN="${VENV_BIN:-$ROOT/.venv/bin}"
# Por defecto se analiza la copia BASE del SUT (commit "SUT base", sin los cambios de la auditoría),
# para que las cifras sean reproducibles. SUT_REF=WORKTREE analiza sut/ tal como está ahora.
SUT_REF="${SUT_REF:-$(git -C "$ROOT" log --format=%h --grep='^SUT base' -1)}"
if [ "$SUT_REF" = "WORKTREE" ]; then
  SRC="$ROOT/sut"
else
  SRC="$(mktemp -d)"; trap 'rm -rf "$SRC"' EXIT
  git -C "$ROOT" archive "$SUT_REF" sut | tar -x -C "$SRC"; SRC="$SRC/sut"
fi
echo "Analizando SUT @ $SUT_REF"
cd "$SRC"
# Módulos de producción del backend (se excluyen pruebas, scripts y demo)
MODS="analiticas.py api.py chat.py chat_tools.py checkin.py config.py db_client.py main.py mapping.py routing.py sheets_client.py sync_engine.py sync_once.py tiempo.py"

"$BIN/radon" cc $MODS -s -a            > "$HERE/radon_cc.txt"
"$BIN/radon" cc $MODS -s -j            > "$HERE/radon_cc.json"
"$BIN/radon" mi $MODS -s               > "$HERE/radon_mi.txt"
"$BIN/radon" raw $MODS -s              > "$HERE/radon_raw.txt"
"$BIN/flake8" $MODS --max-line-length=120 --statistics --count > "$HERE/flake8_report.txt"
"$BIN/flake8" $MODS --statistics --count > "$HERE/flake8_report_pep8_79.txt"
"$BIN/bandit" $MODS -f txt             > "$HERE/bandit_report.txt" 2>/dev/null
"$BIN/bandit" $MODS -f json -o "$HERE/bandit_report.json" -q 2>/dev/null
"$BIN/pylint" $MODS --disable=all --enable=duplicate-code --min-similarity-lines=4 \
    > "$HERE/pylint_duplicates.txt"
"$BIN/python" "$HERE/cbo_lcom.py" "$SRC" > "$HERE/cbo_lcom_output.txt"
echo "Reportes generados en $HERE"

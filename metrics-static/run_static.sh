#!/usr/bin/env bash
# Inspección estática del backend del SUT (./sut). Genera los reportes en esta carpeta.
# Uso: metrics-static/run_static.sh   (requiere .venv con radon, flake8, bandit, pylint)
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
BIN="${VENV_BIN:-$ROOT/.venv/bin}"
cd "$ROOT/sut"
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
"$BIN/python" "$HERE/cbo_lcom.py" "$ROOT/sut" > "$HERE/cbo_lcom_output.txt"
echo "Reportes generados en $HERE"

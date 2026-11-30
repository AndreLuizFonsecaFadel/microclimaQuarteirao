#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 2 ] || [ "$#" -gt 6 ]; then
    echo "uso: bash execucao/roda_transiente_termico.sh CASO DELTA_T_S [ENTRADA_JSON] [--retomar] [--relaxacao VALOR]" >&2
    exit 2
fi

RAIZ=$(cd "$(dirname "$0")/.." && pwd)
python3 "$RAIZ/execucao/roda_transiente_termico.py" "$@"

#!/bin/bash
# Enfileirar apos a reconstrucao; preserva os processor*/.
#SBATCH -A ee
#SBATCH -p cpu
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -t 04:00:00

RAIZ="${1:?raiz ausente}"
CASO="${2:?caso ausente}"
DESTINO="${3:?destino ausente}"
INTERVALO="${4:-288}"
QUADROS="${5:-50}"
set --
source "$RAIZ/../ativar_v2606.sh"
set -euo pipefail
[ "${WM_PROJECT_VERSION:-}" = v2606 ] || { echo "ERRO: v2606 ausente" >&2; exit 1; }
python3 -u "$RAIZ/geometria/gera_videos_termicos_paralelos.py" \
    "$CASO" "$DESTINO" --intervalo "$INTERVALO" --quadros "$QUADROS"

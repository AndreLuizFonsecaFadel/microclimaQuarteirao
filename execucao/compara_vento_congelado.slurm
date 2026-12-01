#!/bin/bash
# Comparacao apos a reconstrucao; nao altera a referencia.
#SBATCH -A ee
#SBATCH -p cpu_short
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -t 00:45:00

RAIZ="${1:?raiz ausente}"
CASO="${2:?caso ausente}"
source "$RAIZ/../ativar_v2606.sh"
set -euo pipefail
REFERENCIA=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["referencia"])' \
    "$CASO/vento_congelado.json")
python3 "$RAIZ/verificacao/termica/compara_vento_congelado.py" \
    "$REFERENCIA" "$CASO" "$CASO/comparacao_vento_congelado.json"

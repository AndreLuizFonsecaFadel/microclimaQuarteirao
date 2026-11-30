#!/bin/bash
# Submeter simulacao e reconstrucao com dependencia afterok.
#SBATCH -A ee
#SBATCH -p cpu_short
#SBATCH -N 1
#SBATCH -n 9
#SBATCH -t 00:45:00

RAIZ="${1:?raiz ausente}"
CASO="${2:?caso ausente}"
source "$RAIZ/../ativar_v2606.sh"
set -euo pipefail
[ "${WM_PROJECT_VERSION:-}" = v2606 ] || { echo "ERRO: v2606 ausente" >&2; exit 1; }
[ "$SLURM_NTASKS" = 9 ] || { echo "ERRO: esperadas 9 tarefas" >&2; exit 1; }
if [ -f "$CASO/caso_quadrantes.json" ]; then
    LIB="$RAIZ/workspace/bibliotecas_microclima/libmicroclimaControlePasso.so"
    [ -f "$LIB" ] || { echo "ERRO: biblioteca do limitador ausente: $LIB" >&2; exit 1; }
    export LD_LIBRARY_PATH="$RAIZ/workspace/bibliotecas_microclima:${LD_LIBRARY_PATH:-}"
fi
cd "$CASO"
python3 "$RAIZ/execucao/roda_termico_adaptativo.py" "$CASO" --validar
[ "$(foamDictionary -entry numberOfSubdomains -value system/decomposeParDict)" = 8 ] \
    || { echo "ERRO: esperados 8 subdominios" >&2; exit 1; }
for processador in processor[0-9]*; do
    [ ! -e "$processador" ] || { echo "ERRO: caso ja decomposto" >&2; exit 1; }
done
decomposePar -case "$CASO" > log.decomposePar 2>&1
python3 -u "$RAIZ/execucao/roda_termico_adaptativo.py" "$CASO"

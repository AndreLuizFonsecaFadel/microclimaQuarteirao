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
# MQC_BIBLIOTECAS aponta outra pasta de .so sem tocar na que rodadas vivas usam
BIBLIOTECAS="${MQC_BIBLIOTECAS:-$RAIZ/workspace/bibliotecas_microclima}"
set -euo pipefail
[ "${WM_PROJECT_VERSION:-}" = v2606 ] || { echo "ERRO: v2606 ausente" >&2; exit 1; }
TAREFAS=9
if [ -f "$CASO/constant/zonasTermicas.contrato" ]; then TAREFAS=8; fi   # C++: sem callback Python
[ "$SLURM_NTASKS" = "$TAREFAS" ] || { echo "ERRO: esperadas $TAREFAS tarefas" >&2; exit 1; }
if [ -f "$CASO/caso_quadrantes.json" ]; then
    LIB="$BIBLIOTECAS/libmicroclimaControlePasso.so"
    [ -f "$LIB" ] || { echo "ERRO: biblioteca do limitador ausente: $LIB" >&2; exit 1; }
    export LD_LIBRARY_PATH="$BIBLIOTECAS:${LD_LIBRARY_PATH:-}"
fi
if [ "$TAREFAS" = 8 ]; then
    LIB="$BIBLIOTECAS/libmicroclimaZonas.so"
    [ -f "$LIB" ] || { echo "ERRO: biblioteca das zonas ausente: $LIB" >&2; exit 1; }
    export LD_LIBRARY_PATH="$BIBLIOTECAS:${LD_LIBRARY_PATH:-}"
fi
cd "$CASO"
# 3o argumento "retomar": continua dos processor*/ existentes (so caso C++)
RETOMAR=()
if [ "${3:-}" = retomar ]; then RETOMAR=(--retomar); fi
python3 "$RAIZ/execucao/roda_termico_adaptativo.py" "$CASO" --validar "${RETOMAR[@]}"
[ "$(foamDictionary -entry numberOfSubdomains -value system/decomposeParDict)" = 8 ] \
    || { echo "ERRO: esperados 8 subdominios" >&2; exit 1; }
if [ "${#RETOMAR[@]}" = 0 ]; then
    for processador in processor[0-9]*; do
        [ ! -e "$processador" ] || { echo "ERRO: caso ja decomposto" >&2; exit 1; }
    done
    decomposePar -case "$CASO" > log.decomposePar 2>&1
fi
python3 -u "$RAIZ/execucao/roda_termico_adaptativo.py" "$CASO" "${RETOMAR[@]}"

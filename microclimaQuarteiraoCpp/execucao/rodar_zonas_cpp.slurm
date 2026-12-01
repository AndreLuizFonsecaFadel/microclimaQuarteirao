#!/bin/bash
# Simulacao com o acoplamento em C++ (functionObject zonasTermicas): sem
# supervisor Python e sem comms. Mesma alocacao do Python menos a 9a tarefa.
#SBATCH -A ee
#SBATCH -p cpu_short
#SBATCH -N 1
#SBATCH -n 8
#SBATCH -t 00:45:00

RAIZ="${1:?raiz ausente}"
CASO="${2:?caso ausente}"
source "$RAIZ/../ativar_v2606.sh"
set -euo pipefail
[ "${WM_PROJECT_VERSION:-}" = v2606 ] || { echo "ERRO: v2606 ausente" >&2; exit 1; }
for lib in libmicroclimaControlePasso libmicroclimaZonas; do
    [ -f "$RAIZ/workspace/bibliotecas_microclima/$lib.so" ] \
        || { echo "ERRO: $lib.so ausente; compile antes" >&2; exit 1; }
done
export LD_LIBRARY_PATH="$RAIZ/workspace/bibliotecas_microclima:${LD_LIBRARY_PATH:-}"
cd "$CASO"
[ -f constant/zonasTermicas.contrato ] || { echo "ERRO: caso nao convertido" >&2; exit 1; }
NRANKS=$(foamDictionary -entry numberOfSubdomains -value system/decomposeParDict)
[ "$SLURM_NTASKS" = "$NRANKS" ] \
    || { echo "ERRO: $SLURM_NTASKS tarefas e $NRANKS subdominios" >&2; exit 1; }
for processador in processor[0-9]*; do
    [ ! -e "$processador" ] || { echo "ERRO: caso ja decomposto" >&2; exit 1; }
done
if [ "$NRANKS" = 1 ]; then
    buoyantPimpleFoam -case "$CASO" > log.buoyantPimpleFoam 2>&1
else
    decomposePar -case "$CASO" > log.decomposePar 2>&1
    mpirun --bind-to none -np "$NRANKS" buoyantPimpleFoam -case "$CASO" -parallel > log.buoyantPimpleFoam 2>&1
fi

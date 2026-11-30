#!/bin/bash
# Executa o caso PIMPLE transiente. Submeta por submete_transiente.sh.
#SBATCH -A ee
#SBATCH -p cpu_short
#SBATCH -N 1
#SBATCH -n 8
#SBATCH -t 00:30:00

RODADA="$PWD"
source /nethome/dados/chave/br79/OpenFOAM/br79-v2606/ativar_v2606.sh
set -e
cd "$RODADA"

N=$(foamDictionary -entry numberOfSubdomains -value system/decomposeParDict)
[ "$N" = "$SLURM_NTASKS" ] || {
    echo "ERRO: $N subdominios, $SLURM_NTASKS tarefas" >&2
    exit 1
}
SOLVER=$(foamDictionary -entry application -value system/controlDict)
[ "$SOLVER" = "pimpleFoam" ] || {
    echo "ERRO: application inesperada: $SOLVER" >&2
    exit 1
}

echo "versao=$WM_PROJECT_VERSION solver=$SOLVER processos=$N host=$(hostname) job=$SLURM_JOB_ID"
decomposePar -force > log.decomposePar 2>&1
mpirun -np "$N" pimpleFoam -parallel > log.pimpleFoam 2>&1
tail -n 5 log.pimpleFoam

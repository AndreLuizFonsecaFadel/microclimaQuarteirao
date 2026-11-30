#!/bin/bash
# Simulacao de uma rodada (simpleFoam paralelo). Nao submeta direto: use
# execucao/submete_rodada.sh, que fixa -D, o nome do job e a reconstrucao e o video
# dependentes. SEM --exclusive: o job reserva so os nucleos que pede.
#SBATCH -A ee
#SBATCH -p cpu_short
#SBATCH -N 1
#SBATCH -n 8
#SBATCH -t 01:00:00

# o sbatch -D define o diretorio de trabalho; SLURM_SUBMIT_DIR seria de onde se submeteu
RODADA="$PWD"
# o ativar_v2606.sh devolve status nao nulo em algum ponto: o set -e so vale depois dele
source /nethome/dados/chave/br79/OpenFOAM/br79-v2606/ativar_v2606.sh
set -e
cd "$RODADA"
N=$(foamDictionary -entry numberOfSubdomains -value system/decomposeParDict)
[ "$N" = "$SLURM_NTASKS" ] || { echo "ERRO: $N subdominios, $SLURM_NTASKS tarefas" >&2; exit 1; }
echo "versao=$WM_PROJECT_VERSION processos=$N host=$(hostname) job=$SLURM_JOB_ID"

decomposePar -force > log.decomposePar 2>&1
mpirun -np "$N" simpleFoam -parallel > log.simpleFoam 2>&1
# processor*/ ficam: a reconstrucao e outro job
tail -n 3 log.simpleFoam

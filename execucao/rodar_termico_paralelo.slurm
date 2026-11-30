#!/bin/bash
# Submeter por execucao/submete_termico_paralelo.sh.
#SBATCH -A ee
#SBATCH -p cpu_short
#SBATCH -N 1
#SBATCH -n 9
#SBATCH -t 00:45:00

RAIZ="${1:?raiz do projeto ausente}"
CASO="${2:?caso ausente}"
DELTA="${3:?deltaT ausente}"
PROCESSOS=8

source "$RAIZ/../ativar_v2606.sh"
set -euo pipefail
if [ "${WM_PROJECT_VERSION:-}" != "v2606" ]; then
    echo "ERRO: ambiente OpenFOAM v2606 nao foi carregado" >&2
    exit 1
fi
cd "$CASO"
python3 -c 'import sys; sys.path.insert(0, sys.argv[1] + "/execucao"); import roda_transiente_termico as s; s.valida_caso(sys.argv[2], float(sys.argv[3]), sys.argv[2] + "/caso_janelas.json", False)' "$RAIZ" "$CASO" "$DELTA"
N=$(foamDictionary -entry numberOfSubdomains -value system/decomposeParDict)
if [ "$N" != "$PROCESSOS" ] || [ "$SLURM_NTASKS" != 9 ]; then
    echo "ERRO: esperados 8 subdominios e 9 tarefas reservadas" >&2
    exit 1
fi
for processador in processor[0-9]*; do
    if [ -e "$processador" ]; then
        echo "ERRO: caso ja decomposto; nao sobrescrevendo $processador" >&2
        exit 1
    fi
done
echo "versao=$WM_PROJECT_VERSION processos=$PROCESSOS host=$(hostname) job=$SLURM_JOB_ID"
decomposePar -case "$CASO" > log.decomposePar 2>&1
python3 -u "$RAIZ/execucao/roda_transiente_termico_paralelo.py" \
    "$CASO" "$DELTA" "$PROCESSOS"

#!/bin/bash
# Enfileira simulacao transiente e reconstrucao em jobs separados.
# Uso: bash execucao/submete_transiente.sh <caso-transiente>
set -euo pipefail

AQUI="$(cd "$(dirname "$0")" && pwd)"
RODADA=$(cd "${1:?uso: bash execucao/submete_transiente.sh <caso-transiente>}" && pwd)
NOME=$(basename "$RODADA")

if [ ! -f "$RODADA/system/controlDict" ] || [ ! -f "$RODADA/system/decomposeParDict" ]; then
    echo "ERRO: caso sem system/controlDict ou system/decomposeParDict: $RODADA" >&2
    exit 1
fi

SOLVER=$(awk '/^application[[:space:]]/ {gsub(";", "", $2); print $2; exit}' \
    "$RODADA/system/controlDict")
N=$(awk '/^numberOfSubdomains[[:space:]]/ {gsub(";", "", $2); print $2; exit}' \
    "$RODADA/system/decomposeParDict")
if [ "$SOLVER" != "pimpleFoam" ] || [ "$N" != "8" ]; then
    echo "ERRO: esperado pimpleFoam e 8 subdominios; encontrados $SOLVER e $N." >&2
    exit 1
fi

for processador in "$RODADA"/processor[0-9]*; do
    if [ -e "$processador" ]; then
        echo "ERRO: caso ja decomposto; nao sobrescrevendo $processador" >&2
        exit 1
    fi
done

JOB_SIM=$(sbatch --parsable -D "$RODADA" -J "trans_$NOME" -n "$N" \
    -o "$RODADA/log.slurm_trans.%j.out" -e "$RODADA/log.slurm_trans.%j.err" \
    "$AQUI/rodar_transiente.slurm")
JOB_REC=$(sbatch --parsable -D "$RODADA" -J "rec_$NOME" -n 1 -t 00:30:00 \
    -o "$RODADA/log.slurm_rec.%j.out" -e "$RODADA/log.slurm_rec.%j.err" \
    --dependency=afterok:"$JOB_SIM" \
    "$AQUI/reconstruir_rodada.slurm")
echo "simulacao=$JOB_SIM reconstrucao=$JOB_REC"

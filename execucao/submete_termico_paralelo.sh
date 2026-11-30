#!/usr/bin/env bash
# Simulacao MPI e reconstrucao em jobs separados; -n apenas mostra os comandos.
set -euo pipefail

SIMULAR=0
if [ "${1:-}" = "-n" ]; then SIMULAR=1; shift; fi
if [ "$#" -ne 2 ]; then
    echo "uso: bash execucao/submete_termico_paralelo.sh [-n] CASO DELTA_T_S" >&2
    exit 2
fi
RAIZ=$(cd "$(dirname "$0")/.." && pwd)
CASO=$(cd "$1" && pwd)
DELTA=$2
NOME=$(basename "$CASO")
if [ ! -f "$CASO/system/controlDict" ] || [ ! -f "$CASO/caso_janelas.json" ]; then
    echo "ERRO: caso sem controlDict ou contrato de janelas" >&2
    exit 1
fi
if [ -e "$CASO/termica_estado.json" ] || [ -e "$CASO/termica_concluida.json" ]; then
    echo "ERRO: caso ja contem estado termico; nao iniciar outra rodada" >&2
    exit 1
fi
for processador in "$CASO"/processor[0-9]*; do
    if [ -e "$processador" ]; then
        echo "ERRO: caso ja decomposto: $processador" >&2
        exit 1
    fi
done
CMD=(sbatch --parsable -D "$CASO" -J "term_${NOME}" \
    -o "$CASO/log.slurm_termico.%j.out" -e "$CASO/log.slurm_termico.%j.err" \
    "$RAIZ/execucao/rodar_termico_paralelo.slurm" "$RAIZ" "$CASO" "$DELTA")
if [ "$SIMULAR" = 1 ]; then
    printf '%q ' "${CMD[@]}"
    printf '\nReconstrucao: afterok do job de simulacao\n'
    exit 0
fi
JOB_SIM=$("${CMD[@]}")
echo "simulacao=$JOB_SIM"
if ! JOB_REC=$(sbatch --parsable -D "$CASO" -J "rec_${NOME}" \
    -o "$CASO/log.slurm_rec.%j.out" -e "$CASO/log.slurm_rec.%j.err" \
    --dependency="afterok:$JOB_SIM" "$RAIZ/execucao/reconstruir_rodada.slurm"); then
    echo "ERRO: simulacao $JOB_SIM submetida, mas reconstrucao nao foi enfileirada" >&2
    exit 1
fi
echo "reconstrucao=$JOB_REC"

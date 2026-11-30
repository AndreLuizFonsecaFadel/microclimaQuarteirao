#!/usr/bin/env bash
# Simulacao MPI adaptativa e reconstrucao em jobs separados.
set -euo pipefail

SIMULAR=0
if [ "${1:-}" = "-n" ]; then SIMULAR=1; shift; fi
LONGO=0
if [ "${1:-}" = "--longo" ]; then LONGO=1; shift; fi
TEMPO=""
if [ "${1:-}" = "--tempo" ]; then
    [ "$LONGO" = 0 ] || { echo "ERRO: --longo e --tempo sao exclusivos" >&2; exit 2; }
    [ "$#" -ge 2 ] || { echo "ERRO: falta valor de --tempo" >&2; exit 2; }
    TEMPO="$2"
    [[ "$TEMPO" =~ ^([0-9]+-)?[0-9]{1,2}:[0-9]{2}:[0-9]{2}$ ]] \
        || { echo "ERRO: tempo deve usar [dias-]HH:MM:SS" >&2; exit 2; }
    shift 2
fi
if [ "$#" -ne 1 ]; then
    echo "uso: bash execucao/submete_termico_adaptativo.sh [-n] [--longo | --tempo TEMPO] CASO" >&2
    exit 2
fi
RAIZ=$(cd "$(dirname "$0")/.." && pwd)
CASO=$(cd "$1" && pwd)
python3 "$RAIZ/execucao/roda_termico_adaptativo.py" "$CASO" --validar
if [ -f "$CASO/caso_quadrantes.json" ] && \
        [ ! -f "$RAIZ/workspace/bibliotecas_microclima/libmicroclimaControlePasso.so" ]; then
    echo "ERRO: biblioteca do limitador ausente; compile antes de submeter" >&2
    exit 1
fi
for processador in "$CASO"/processor[0-9]*; do
    if [ -e "$processador" ]; then
        echo "ERRO: caso ja decomposto: $processador" >&2
        exit 1
    fi
done
NOME=$(basename "$CASO")
CMD=(sbatch --parsable -D "$CASO" -J "term_${NOME}" \
    -o "$CASO/log.slurm_termico.%j.out" -e "$CASO/log.slurm_termico.%j.err")
if [ "$LONGO" = 1 ]; then CMD+=(-p cpu -t 3-00:00:00); fi
if [ -n "$TEMPO" ]; then CMD+=(-p cpu -t "$TEMPO"); fi
CMD+=("$RAIZ/execucao/rodar_termico_adaptativo.slurm" "$RAIZ" "$CASO")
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

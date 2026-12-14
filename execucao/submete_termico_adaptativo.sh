#!/usr/bin/env bash
# Simulacao MPI adaptativa e reconstrucao em jobs separados.
set -euo pipefail

SIMULAR=0
if [ "${1:-}" = "-n" ]; then SIMULAR=1; shift; fi
COMPARAR=0
if [ "${1:-}" = "--comparar" ]; then COMPARAR=1; shift; fi
RETOMAR=0
if [ "${1:-}" = "--retomar" ]; then RETOMAR=1; shift; fi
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
    echo "uso: bash execucao/submete_termico_adaptativo.sh [-n] [--comparar] [--retomar] [--longo | --tempo TEMPO] CASO" >&2
    exit 2
fi
RAIZ=$(cd "$(dirname "$0")/.." && pwd)
# MQC_BIBLIOTECAS aponta outra pasta de .so sem tocar na que rodadas vivas usam
BIBLIOTECAS="${MQC_BIBLIOTECAS:-$RAIZ/workspace/bibliotecas_microclima}"
CASO=$(cd "$1" && pwd)
if [ "$COMPARAR" = 1 ] && [ ! -f "$CASO/vento_congelado.json" ]; then
    echo "ERRO: --comparar requer caso de vento congelado" >&2
    exit 1
fi
VALIDA=(python3 "$RAIZ/execucao/roda_termico_adaptativo.py" "$CASO" --validar)
if [ "$RETOMAR" = 1 ]; then VALIDA+=(--retomar); fi
"${VALIDA[@]}"
if [ -f "$CASO/caso_quadrantes.json" ] && \
        [ ! -f "$BIBLIOTECAS/libmicroclimaControlePasso.so" ]; then
    echo "ERRO: biblioteca do limitador ausente; compile antes de submeter" >&2
    exit 1
fi
if grep -q 'type[[:space:]]*acoplamentoEsparso' "$CASO/system/controlDict" && \
        [ ! -f "$BIBLIOTECAS/libmicroclimaAcoplamentoEsparso.so" ]; then
    echo "ERRO: biblioteca do acoplamento esparso ausente; compile antes de submeter" >&2
    exit 1
fi
# Caso convertido para o acoplamento C++: 8 tarefas (sem o callback Python)
CPP=0
if [ -f "$CASO/constant/zonasTermicas.contrato" ]; then
    CPP=1
    [ -f "$BIBLIOTECAS/libmicroclimaZonas.so" ] || {
        echo "ERRO: libmicroclimaZonas ausente; compile antes de submeter" >&2
        exit 1
    }
fi
if [ "$RETOMAR" = 0 ]; then
    for processador in "$CASO"/processor[0-9]*; do
        if [ -e "$processador" ]; then
            echo "ERRO: caso ja decomposto: $processador" >&2
            exit 1
        fi
    done
fi
NOME=$(basename "$CASO")
CMD=(sbatch --parsable -D "$CASO" -J "term_${NOME}" \
    -o "$CASO/log.slurm_termico.%j.out" -e "$CASO/log.slurm_termico.%j.err")
if [ "$CPP" = 1 ]; then CMD+=(-n 8); fi
if [ "$LONGO" = 1 ]; then CMD+=(-p cpu -t 3-00:00:00); fi
if [ -n "$TEMPO" ]; then CMD+=(-p cpu -t "$TEMPO"); fi
CMD+=("$RAIZ/execucao/rodar_termico_adaptativo.slurm" "$RAIZ" "$CASO")
if [ "$RETOMAR" = 1 ]; then CMD+=(retomar); fi
if [ "$SIMULAR" = 1 ]; then
    printf '%q ' "${CMD[@]}"
    printf '\nReconstrucao: afterok do job de simulacao\n'
    if [ "$COMPARAR" = 1 ]; then
        printf 'Comparacao: afterok do job de reconstrucao\n'
    fi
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
if [ "$COMPARAR" = 1 ]; then
    if ! JOB_CMP=$(sbatch --parsable -D "$CASO" -J "cmp_${NOME}" \
        -o "$CASO/log.slurm_compara.%j.out" -e "$CASO/log.slurm_compara.%j.err" \
        --dependency="afterok:$JOB_REC" "$RAIZ/execucao/compara_vento_congelado.slurm" \
        "$RAIZ" "$CASO"); then
        echo "ERRO: reconstrucao $JOB_REC submetida, mas comparacao nao foi enfileirada" >&2
        exit 1
    fi
    echo "comparacao=$JOB_CMP"
fi

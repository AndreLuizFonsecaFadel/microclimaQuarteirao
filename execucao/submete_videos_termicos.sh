#!/usr/bin/env bash
# Enfileira os dois videos padrao de uma rodada termica ja reconstruida.
set -euo pipefail

SIMULAR=0
if [ "${1:-}" = "-n" ]; then
    SIMULAR=1
    shift
fi
if [ "$#" -ne 6 ]; then
    echo "uso: bash execucao/submete_videos_termicos.sh [-n] CASO JOB_RECON DESTINO_TERMICO DESTINO_PLANOS INTERVALO QUADROS" >&2
    exit 2
fi

RAIZ=$(cd "$(dirname "$0")/.." && pwd)
CASO=$(cd "$1" && pwd)
JOB_RECON="$2"
case "$3" in
    /*) DESTINO_TERMICO="$3" ;;
    *) DESTINO_TERMICO="$RAIZ/$3" ;;
esac
case "$4" in
    /*) DESTINO_PLANOS="$4" ;;
    *) DESTINO_PLANOS="$RAIZ/$4" ;;
esac
INTERVALO="$5"
QUADROS="$6"

[[ "$JOB_RECON" =~ ^[0-9]+$ ]] || { echo "ERRO: JOB_RECON deve ser numerico" >&2; exit 2; }
[[ "$INTERVALO" =~ ^[1-9][0-9]*$ && "$QUADROS" =~ ^[1-9][0-9]*$ ]] || {
    echo "ERRO: INTERVALO e QUADROS devem ser inteiros positivos" >&2
    exit 2
}
[ -f "$CASO/system/decomposeParDict" ] || {
    echo "ERRO: caso decomposto invalido: decomposeParDict ausente em $CASO" >&2
    exit 1
}
# `case.foam` pode ser criado somente pela reconstrucao da qual estes jobs
# dependem; o pos-processador continua exigindo-o quando realmente executar.
[ ! -e "$DESTINO_TERMICO" ] || { echo "ERRO: destino termico ja existe" >&2; exit 1; }
[ ! -e "$DESTINO_PLANOS" ] || { echo "ERRO: destino dos planos ja existe" >&2; exit 1; }

TERM=(sbatch --parsable -D "$CASO" -J "vidTerm_$(basename "$CASO")"
      -o "$CASO/log.slurm_vidterm.%j.out" -e "$CASO/log.slurm_vidterm.%j.err"
      --dependency="afterok:$JOB_RECON" "$RAIZ/execucao/pos_termico_adaptativo.slurm"
      "$RAIZ" "$CASO" "$DESTINO_TERMICO" "$INTERVALO" "$QUADROS")
PLAN=(sbatch --parsable -D "$CASO" -J "vidPlan_$(basename "$CASO")"
      -o "$CASO/log.slurm_vidplan.%j.out" -e "$CASO/log.slurm_vidplan.%j.err"
      --dependency="afterok:$JOB_RECON" "$RAIZ/execucao/pos_vento_termico.slurm"
      "$RAIZ" "$CASO" "$DESTINO_PLANOS" "$INTERVALO" "$QUADROS")
if [ "$SIMULAR" = 1 ]; then
    printf 'termico: '; printf '%q ' "${TERM[@]}"; printf '\n'
    printf 'planos: '; printf '%q ' "${PLAN[@]}"; printf '\n'
    exit 0
fi
JOB_TERM=$("${TERM[@]}")
JOB_PLAN=$("${PLAN[@]}")
printf 'termico=%s\nplanos=%s\n' "$JOB_TERM" "$JOB_PLAN"

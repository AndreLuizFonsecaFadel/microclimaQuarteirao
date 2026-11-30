#!/bin/bash
# Uso: malha/submete_malha_variante.sh [-n] <diretorio-variante> E0a [E4 ...]
set -e
AQUI="$(cd "$(dirname "$0")" && pwd)"
SIM=0
if [ "${1:-}" = "-n" ]; then SIM=1; shift; fi
BASE=$(cd "${1:?diretorio variante ausente}" && pwd); shift
[ $# -gt 0 ] || { echo "uso: $0 [-n] <diretorio-variante> <cenario> [...]" >&2; exit 2; }
for c in "$@"; do
    CASO="$BASE/$c"
    [ -x "$CASO/system/Allmesh" ] || { echo "ERRO: sem $CASO/system/Allmesh" >&2; exit 1; }
    CMD=(sbatch -D "$CASO" -J "malha05_$c" -o "$CASO/log.slurm_malha.%j.out" "$AQUI/rodar_malha_variante.slurm")
    if [ "$SIM" -eq 1 ]; then echo "${CMD[@]}"; else "${CMD[@]}"; fi
done

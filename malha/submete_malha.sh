#!/bin/bash
# Submete a malha de um ou mais cenarios. Uso: malha/submete_malha.sh [-n] E4 [E3 ...]
# -n simula (mostra o comando, nao submete). O nome do job sai do cenario.
AQUI="$(cd "$(dirname "$0")" && pwd)"
RAIZ="$(dirname "$AQUI")"
SIM=0
if [ "$1" = "-n" ]; then SIM=1; shift; fi
[ $# -gt 0 ] || { echo "uso: $0 [-n] <cenario> [...]" >&2; exit 2; }
for c in "$@"; do
    caso="$RAIZ/familias/quarteirao/cenarios/$c"
    [ -x "$caso/system/Allmesh" ] || { echo "ERRO: sem $caso/system/Allmesh (rode malha/gera_malha.py)" >&2; exit 1; }
    cmd=(sbatch -D "$RAIZ" -J "malha_$c" -o "$caso/log.slurm_malha.%j.out" "$AQUI/malha.slurm" "$c")
    if [ $SIM -eq 1 ]; then echo "${cmd[@]}"; else "${cmd[@]}"; fi
done

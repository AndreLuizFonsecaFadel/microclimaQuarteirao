#!/bin/bash
# Malha de um cenario (serial). Nao submeta direto: use malha/submete_malha.sh <cenario>,
# que fixa o nome do job e o diretorio de trabalho.
#SBATCH -A ee
#SBATCH -p cpu_short
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -t 01:00:00

CENARIO="$1"
[ -n "$CENARIO" ] || { echo "uso: sbatch malha.slurm <cenario>" >&2; exit 2; }
RAIZ="$SLURM_SUBMIT_DIR"

# o ativar_v2606.sh devolve status nao nulo em algum ponto: o set -e so vale depois dele
source "$RAIZ/../ativar_v2606.sh"
set -e
"$RAIZ/familias/quarteirao/cenarios/$CENARIO/system/Allmesh"

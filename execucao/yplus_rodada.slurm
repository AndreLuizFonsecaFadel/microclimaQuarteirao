#!/bin/bash
# y+ do ultimo tempo reconstruido de uma rodada (Fase 5, D58). Uso:
#   sbatch -D <rodada> -J yplus_<cenario> execucao/yplus_rodada.slurm
# Escreve log.yPlus e <ultimo tempo>/yPlus na rodada. Um nucleo, sem --exclusive.
#SBATCH -A ee
#SBATCH -p cpu_short
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -t 00:20:00

RODADA="$PWD"
# o ativar_v2606.sh devolve status nao nulo em algum ponto: o set -e so vale depois dele
source /nethome/dados/chave/br79/OpenFOAM/br79-v2606/ativar_v2606.sh
set -e
cd "$RODADA"
simpleFoam -postProcess -func yPlus -latestTime > log.yPlus 2>&1
tail -n 2 log.yPlus

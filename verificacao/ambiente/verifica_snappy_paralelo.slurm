#!/usr/bin/env bash
#SBATCH -J mq_snappy_par
#SBATCH -A ee
#SBATCH -p cpu_short
#SBATCH -n 6
#SBATCH -t 00:30:00
#SBATCH -o log.slurm.%j
#
# Verifica se o snappyHexMesh roda em paralelo no v2606: decompoe a malha de
# fundo, gera em paralelo e reconstroi a malha. Caso de teste: tutorial
# windAroundBuildings copiado para workspace/verificacao_snappy.
# Uso: sbatch verifica_snappy_paralelo.slurm <diretorio do caso de teste>

CASO=${1:?informe o diretorio do caso de teste}
RAIZ=$(cd "$CASO/../.." && pwd)   # o caso fica em <projeto>/workspace/<caso>

source "$RAIZ/../ativar_v2606.sh"
cd "$CASO" || exit 1
N=$(foamDictionary -entry numberOfSubdomains -value system/decomposeParDict)
echo "versao=$WM_PROJECT_VERSION processos=$N host=$(hostname)"

run() { echo "== $*"; "$@" > "log.$1" 2>&1; echo "rc=$?"; }

run surfaceFeatureExtract
run blockMesh
run decomposePar
echo "== snappyHexMesh paralelo"
/usr/bin/time -v mpirun -np "$N" snappyHexMesh -parallel -overwrite \
    > log.snappyHexMesh 2> log.snappyHexMesh.time
echo "rc=$?"
echo "== reconstructParMesh"
reconstructParMesh -constant > log.reconstructParMesh 2>&1
echo "rc=$?"
echo "== checkMesh"
checkMesh > log.checkMesh 2>&1
echo "rc=$?"
grep -E "cells:|Mesh OK|Failed" log.checkMesh
grep -E "Elapsed \(wall|Maximum resident" log.snappyHexMesh.time

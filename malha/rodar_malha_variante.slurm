#!/bin/bash
# Gera uma malha variante ja preparada por gera_malha.py --destino.
# O sbatch deve fixar -D no diretorio do caso variante.
#SBATCH -A ee
#SBATCH -p cpu_short
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -t 01:00:00

source /nethome/dados/chave/br79/OpenFOAM/br79-v2606/ativar_v2606.sh
set -e
test -x "$PWD/system/Allmesh"
"$PWD/system/Allmesh"

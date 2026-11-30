#!/bin/bash
# Reconstrucao de uma rodada. Enfileirada por execucao/submete_rodada.sh com
# afterok da simulacao. Mantem os processor*/ (sem -rm): sao o que permite retomar.
#SBATCH -A ee
#SBATCH -p cpu_short
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -t 00:30:00

# o ativar_v2606.sh devolve status nao nulo em algum ponto: o set -e so vale depois dele
source /nethome/dados/chave/br79/OpenFOAM/br79-v2606/ativar_v2606.sh
set -e
reconstructPar -newTimes > log.reconstructPar 2>&1
touch case.foam    # o leitor OpenFOAM do ParaView exige um *.foam na raiz
tail -n 3 log.reconstructPar

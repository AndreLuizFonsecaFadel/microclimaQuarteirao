#!/bin/bash
# Gera o conjunto padrao de quatro vistas finais de uma rodada reconstruida.
# Uso via sbatch -D <caso>: view_padrao_rodada.slurm <diretorio-execucao>
#SBATCH -A ee
#SBATCH -p cpu_short
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -t 00:15:00

set -e
AQUI="$(cd "${1:?diretorio execucao ausente}" && pwd)"

bash "$AQUI/view_config_final.slurm" \
    "$AQUI/setup_video_U_z1p5.py" view_U_z1p5_final.png
bash "$AQUI/view_config_final.slurm" \
    "$AQUI/setup_view_U_z4p5.py" view_U_z4p5_final.png
bash "$AQUI/view_config_final.slurm" \
    "$AQUI/setup_video_U_z1p5_lic_esteiras.py" view_U_z1p5_lic_esteiras_final.png
bash "$AQUI/view_config_final.slurm" \
    "$AQUI/setup_video_U_z4p5_lic_esteiras.py" view_U_z4p5_lic_esteiras_final.png

echo "views_padrao=$PWD/view"

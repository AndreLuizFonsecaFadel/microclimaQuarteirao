#!/bin/bash
# Renderiza uma imagem final com a mesma vista definida para o video do caso.
# Enfileire por execucao/submete_rodada.sh; nao submeta diretamente.
#SBATCH -A ee
#SBATCH -p cpu_short
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -t 00:15:00

set -e
RODADA="$PWD"
AQUI=/nethome/dados/chave/br79/OpenFOAM/br79-v2606/microclimaQuarteirao/execucao
GERAVIDEO=/nethome/dados/chave/br79/OpenFOAM/br79-13/geraVideo
VIEW_DIR="$RODADA/view"
mkdir -p "$VIEW_DIR"

export REPO_ROOT="$(cd "$AQUI/../.." && pwd)"
export CASE_DIR="$RODADA"
export VIDEO_OUT_DIR="$VIEW_DIR"
export VIDEO_CONFIG="${VIDEO_CONFIG:-$AQUI/setup_video_U_z1p5.py}"
export VIDEO_WIDTH=1200 VIDEO_HEIGHT=1600
export FRAMES_ONLY=1 KEEP_FRAMES=1 MAX_DURATION_S=1 MAX_FPS=1 WORKERS=1

bash "$GERAVIDEO/rodarVideo.slurm"

FRAMES_DIR="$VIEW_DIR/frames_U_${SLURM_JOB_ID}"
if [ -f "$FRAMES_DIR/frame_000001.png" ]; then
    FRAME="$FRAMES_DIR/frame_000001.png"
elif [ -f "$FRAMES_DIR/frame_000000.png" ]; then
    FRAME="$FRAMES_DIR/frame_000000.png"
else
    echo "ERRO: o render terminou sem gerar um frame em $FRAMES_DIR" >&2
    exit 1
fi

mv -f "$FRAME" "$VIEW_DIR/view_U_z1p5_final.png"
bash "$AQUI/marcar_sondas_view.sh" "$VIEW_DIR/view_U_z1p5_final.png"
rm -f "$FRAMES_DIR/frame_000000.png" "$FRAMES_DIR/frame_000001.png"
rmdir "$FRAMES_DIR"
echo "view=$VIEW_DIR/view_U_z1p5_final.png"

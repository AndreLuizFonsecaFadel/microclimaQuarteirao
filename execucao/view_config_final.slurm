#!/bin/bash
# Renderiza o ultimo instante de um caso com uma configuracao do geraVideo.
# Uso via sbatch -D <caso>: view_config_final.slurm <config> <nome.png>
#SBATCH -A ee
#SBATCH -p cpu_short
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -t 00:15:00

set -e
CONFIG=${1:?configuracao ausente}
NOME=${2:?nome de saida ausente}
RODADA="$PWD"
AQUI="$(cd "$(dirname "$CONFIG")" && pwd)"
RAIZ="$(dirname "$AQUI")"
GERAVIDEO="$(cd "$RAIZ/../.." && pwd)/br79-13/geraVideo"
VIEW_DIR="$RODADA/view"
mkdir -p "$VIEW_DIR"

export REPO_ROOT="$(cd "$RAIZ/.." && pwd)"
export CASE_DIR="$RODADA"
export VIDEO_OUT_DIR="$VIEW_DIR"
export VIDEO_CONFIG="$CONFIG"
export VIDEO_WIDTH=1200 VIDEO_HEIGHT=1600
export FRAMES_ONLY=1 KEEP_FRAMES=1 MAX_DURATION_S=1 MAX_FPS=1 WORKERS=1

bash "$GERAVIDEO/rodarVideo.slurm"

FRAMES_DIR="$VIEW_DIR/frames_U_${SLURM_JOB_ID}"
if [ -f "$FRAMES_DIR/frame_000001.png" ]; then
    FRAME="$FRAMES_DIR/frame_000001.png"
elif [ -f "$FRAMES_DIR/frame_000000.png" ]; then
    FRAME="$FRAMES_DIR/frame_000000.png"
else
    echo "ERRO: render sem frame em $FRAMES_DIR" >&2
    exit 1
fi

mv -f "$FRAME" "$VIEW_DIR/$NOME"
rm -f "$FRAMES_DIR/frame_000000.png" "$FRAMES_DIR/frame_000001.png"
rmdir "$FRAMES_DIR"
echo "view=$VIEW_DIR/$NOME"

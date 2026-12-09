#!/bin/bash
#SBATCH -A ee
#SBATCH -p cpu
#SBATCH -N 1
#SBATCH -n 8
#SBATCH -t 02:00:00

# Video mp4 da vista isometrica de temperatura nos dois planos (ver
# geometria/gera_vista_isometrica_planos.py). Quadros em paralelo por particao.
RAIZ="${1:?raiz ausente}"
CASO="${2:?caso ausente}"
DESTINO="${3:?destino .mp4 ausente}"
PASSO="${4:-288}"
FIM="${5:-86400}"
FPS="${6:-2}"
set --
source "$RAIZ/../ativar_v2606.sh"
set -euo pipefail
[ "${WM_PROJECT_VERSION:-}" = v2606 ] || { echo "ERRO: v2606 ausente" >&2; exit 1; }
PARAVIEW_BIN="${PARAVIEW_BIN:-/nethome/dados/chave/br79/OpenFOAM/paraview6/bin}"
[ -x "$PARAVIEW_BIN/pvpython" ] || { echo "ERRO: pvpython ausente" >&2; exit 1; }
[ ! -e "$DESTINO" ] || { echo "ERRO: destino ja existe: $DESTINO" >&2; exit 1; }
unset DISPLAY
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
QUADROS="$(dirname "$DESTINO")/quadros_isometrica"
N=8
PIDS=()
for i in $(seq 0 $((N - 1))); do
    "$PARAVIEW_BIN/pvpython" --opengl-window-backend=OSMesa \
        "$RAIZ/geometria/gera_vista_isometrica_planos.py" \
        "$CASO" "$QUADROS" --sequencia --passo "$PASSO" --fim "$FIM" \
        --particao "$i/$N" --resolucao 1920 1080 &
    PIDS+=($!)
done
for pid in "${PIDS[@]}"; do wait "$pid"; done
ESPERADOS=$(python3 -c "print(int(round($FIM / $PASSO)))")
[ "$(ls "$QUADROS" | wc -l)" -eq "$ESPERADOS" ] || { echo "ERRO: quadros != $ESPERADOS" >&2; exit 1; }
ffmpeg -y -framerate "$FPS" -pattern_type glob -i "$QUADROS/quadro_*.png" \
    -c:v libx264 -pix_fmt yuv420p -crf 20 "$DESTINO"
echo "Video gravado em $DESTINO"

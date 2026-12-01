#!/bin/bash
#SBATCH -A ee
#SBATCH -p cpu
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -t 04:00:00

RAIZ="${1:?raiz ausente}"
CASO="${2:?caso ausente}"
DESTINO="${3:?destino ausente}"
INTERVALO="${4:-288}"
QUADROS="${5:-300}"
set --
source "$RAIZ/../ativar_v2606.sh"
set -euo pipefail
[ "${WM_PROJECT_VERSION:-}" = v2606 ] || { echo "ERRO: v2606 ausente" >&2; exit 1; }
PARAVIEW_BIN="${PARAVIEW_BIN:-/nethome/dados/chave/br79/OpenFOAM/paraview6/bin}"
[ -x "$PARAVIEW_BIN/pvpython" ] || { echo "ERRO: pvpython ausente" >&2; exit 1; }
unset DISPLAY
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
"$PARAVIEW_BIN/pvpython" --opengl-window-backend=OSMesa \
    "$RAIZ/geometria/gera_videos_vento_termico.py" \
    "$CASO" "$DESTINO" --intervalo "$INTERVALO" --quadros "$QUADROS"

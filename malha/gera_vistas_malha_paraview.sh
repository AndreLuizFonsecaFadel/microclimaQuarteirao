#!/bin/bash
# Vistas da malha no ParaView 6 (CPU/OSMesa). Uso: ./malha/gera_vistas_malha_paraview.sh [E0a ... E4]
# Mesmas razoes do geometria/gera_vistas_paraview.sh: o 5.13.3 do modulo segfalta neste no,
# o DISPLAY do SSH trava a janela e o pvpython segfalta com argumento vazio.
AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PARAVIEW_BIN="${PARAVIEW_BIN:-/nethome/dados/chave/br79/OpenFOAM/paraview6/bin}"
[ -x "$PARAVIEW_BIN/pvpython" ] || { echo "ERRO: pvpython nao encontrado em $PARAVIEW_BIN" >&2; exit 1; }
unset DISPLAY
export PATH="$PARAVIEW_BIN:$PATH"
exec pvpython --opengl-window-backend=OSMesa "$AQUI/gera_vistas_malha_paraview.py" "$@"

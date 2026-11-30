#!/bin/bash
# Gera as vistas isometricas da geometria com o ParaView 6 (render em CPU, OSMesa).
# Uso: ./geometria/gera_vistas_paraview.sh [E0a E0b E1 E2 E3 E4 casa_A casa_B casa_C casa_D]
# Sem argumentos gera tudo.
#
# - O ParaView 5.13.3 do modulo usa EGL e segfalta neste no (sem swrast_dri.so);
#   o do br79-13/geraVideo (paraview6) com OSMesa funciona.
# - O DISPLAY herdado do SSH com X-forwarding travaria a abertura da janela.
# - pvpython do ParaView 6 segfalta com argumento vazio: so repassar o que existe.

AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PARAVIEW_BIN="${PARAVIEW_BIN:-/nethome/dados/chave/br79/OpenFOAM/paraview6/bin}"

if [ ! -x "$PARAVIEW_BIN/pvpython" ]; then
    echo "ERRO: pvpython nao encontrado em $PARAVIEW_BIN (defina PARAVIEW_BIN)" >&2
    exit 1
fi

unset DISPLAY
export PATH="$PARAVIEW_BIN:$PATH"
exec pvpython --opengl-window-backend=OSMesa "$AQUI/gera_vistas_paraview.py" "$@"

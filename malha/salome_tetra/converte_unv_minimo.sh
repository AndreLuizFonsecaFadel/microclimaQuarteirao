#!/usr/bin/env bash
# Converte o UNV do gate SALOME e produz todas as evidencias no destino novo.
# Uso: converte_unv_minimo.sh ARQUIVO.unv CONTRATO.json DESTINO
set -eu

if [ "$#" -ne 3 ]; then
    echo "uso: $0 ARQUIVO.unv CONTRATO.json DESTINO" >&2
    exit 2
fi

gate_unv=$1
gate_contrato=$2
gate_destino=$3
gate_raiz=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
ativar_v2606=${V2606_ATIVAR:-/nethome/dados/chave/br79/OpenFOAM/br79-v2606/ativar_v2606.sh}

if [ ! -f "$gate_unv" ] || [ ! -f "$gate_contrato" ]; then
    echo "UNV ou contrato ausente" >&2
    exit 2
fi
if [ -e "$gate_destino" ]; then
    echo "destino ja existe: $gate_destino" >&2
    exit 2
fi
if [ ! -f "$ativar_v2606" ]; then
    echo "ativador v2606 ausente: $ativar_v2606" >&2
    exit 2
fi

# ideasUnvToFoam e checkMesh pertencem ao ambiente v2606, que nao e
# carregado automaticamente em sessoes nao interativas.
# shellcheck disable=SC1090
# O bashrc do OpenFOAM examina os argumentos posicionais da shell. Eles sao
# entradas deste script, nao argumentos do ativador; limpa-los evita que um
# arquivo UNV seja tratado como comando durante o source.
set --
set +u
set +e
source "$ativar_v2606"
status_ativacao=$?
set -e
set -u
if [ "$status_ativacao" -ne 0 ]; then
    echo "falha ao ativar OpenFOAM v2606" >&2
    exit "$status_ativacao"
fi
if ! command -v ideasUnvToFoam >/dev/null || ! command -v checkMesh >/dev/null; then
    echo "ambiente v2606 sem ideasUnvToFoam ou checkMesh" >&2
    exit 2
fi

mkdir -p "$gate_destino/system"
cat > "$gate_destino/system/controlDict" <<'EOF'
FoamFile
{
    version 2.0;
    format ascii;
    class dictionary;
    object controlDict;
}
application checkMesh;
startFrom startTime;
startTime 0;
stopAt endTime;
endTime 0;
deltaT 1;
writeControl timeStep;
writeInterval 1;
EOF
cat > "$gate_destino/system/fvSchemes" <<'EOF'
FoamFile
{
    version 2.0;
    format ascii;
    class dictionary;
    object fvSchemes;
}
ddtSchemes
{
    default Euler;
}
gradSchemes
{
    default Gauss linear;
}
divSchemes
{
    default none;
}
laplacianSchemes
{
    default Gauss linear corrected;
}
interpolationSchemes
{
    default linear;
}
snGradSchemes
{
    default corrected;
}
wallDist
{
    method meshWave;
}
EOF
cat > "$gate_destino/system/fvSolution" <<'EOF'
FoamFile
{
    version 2.0;
    format ascii;
    class dictionary;
    object fvSolution;
}
EOF

ideasUnvToFoam -case "$gate_destino" "$gate_unv" > "$gate_destino/ideasUnvToFoam.log" 2>&1
checkMesh -case "$gate_destino" -allTopology -allGeometry > "$gate_destino/checkMesh.log" 2>&1
python3 "$gate_raiz/malha/salome_tetra/verifica_tetra.py" \
    "$gate_destino/constant/polyMesh" > "$gate_destino/tetraedros.json"
python3 "$gate_raiz/microclimaQuarteiraoCpp/execucao/valida_rede_multizona.py" \
    "$gate_contrato" > "$gate_destino/valida_contrato.log"
python3 "$gate_raiz/microclimaQuarteiraoCpp/execucao/extrai_inventario_semantico.py" \
    --contrato "$gate_contrato" --poly-mesh "$gate_destino/constant/polyMesh" \
    "$gate_destino/inventario_semantico.json"
md5sum "$gate_unv" "$gate_contrato" "$gate_destino/constant/polyMesh/points" \
    "$gate_destino/constant/polyMesh/faces" "$gate_destino/constant/polyMesh/owner" \
    "$gate_destino/constant/polyMesh/neighbour" "$gate_destino/constant/polyMesh/boundary" \
    > "$gate_destino/md5sum.txt"

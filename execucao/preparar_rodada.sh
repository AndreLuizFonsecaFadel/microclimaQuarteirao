#!/bin/bash
# Monta o diretorio de uma rodada a partir de um cenario.
# Uso: execucao/preparar_rodada.sh <cenario> <destino> [endTime] [writeInterval] [ntasks]
#
# Copia system/ e constant/ (malha e modelo ja aplicados) do cenario, as condicoes
# de contorno de 0.orig e cria o perfil inicial da Fase 6 antes da decomposicao.
# oeste e leste ja saem do Allmesh como symmetry. Se CONDICOES apontar para um diretorio
# com 0/, ele substitui o 0.orig (uso de teste). MALHA pode apontar para um
# polyMesh alternativo; por padrao usa a malha oficial do cenario.
set -e
AQUI="$(cd "$(dirname "$0")" && pwd)"
RAIZ="$(dirname "$AQUI")"
C=${1:?cenario}; DEST=${2:?destino}
FIM=${3:-2000}; ESCREVE=${4:-100}; N=${5:-8}
ORIG="$RAIZ/familias/quarteirao/cenarios/$C"
MALHA_FONTE=${MALHA:-$ORIG/constant/polyMesh}

[ -d "$ORIG/0.orig" ] || [ -n "$CONDICOES" ] || { echo "ERRO: $C sem 0.orig: rode contorno/gera_contorno.py" >&2; exit 1; }
[ -d "$MALHA_FONTE" ] || { echo "ERRO: sem malha em $MALHA_FONTE" >&2; exit 1; }
[ -e "$DEST" ] && { echo "ERRO: $DEST ja existe" >&2; exit 1; }

if [ -z "$CONDICOES" ]; then
    set +e
    source "$RAIZ/../ativar_v2606.sh"
    STATUS=$?
    set -e
    [ "$STATUS" -eq 0 ] || { echo "ERRO: nao foi possivel ativar o ambiente v2606" >&2; exit 1; }
fi

mkdir -p "$DEST/constant"
cp -r "$ORIG/system" "$DEST/system"
cp -r "$MALHA_FONTE" "$ORIG/constant/transportProperties" \
      "$ORIG/constant/turbulenceProperties" "$DEST/constant/"
if [ -n "$CONDICOES" ]; then cp -r "$CONDICOES/0" "$DEST/0"; else cp -r "$ORIG/0.orig" "$DEST/0"; fi
sed -i "s/^endTime .*/endTime         $FIM;/; s/^writeInterval .*/writeInterval   $ESCREVE;/" \
    "$DEST/system/controlDict"

if [ -z "$CONDICOES" ]; then
    python3 "$RAIZ/fisica/gera_campo_inicial.py" "$DEST"
    DEST_ABS="$(cd "$DEST" && pwd)"
    if ! setExprFields -case "$DEST_ABS" -time 0 \
        -dict "$DEST_ABS/system/setExprFieldsDict" > "$DEST/log.setExprFields" 2>&1; then
        cat "$DEST/log.setExprFields" >&2
        echo "ERRO: setExprFields falhou; veja $DEST/log.setExprFields" >&2
        exit 1
    fi
else
    echo "CONDICOES definido: 0/ copiado sem aplicar setExprFields."
fi

cat > "$DEST/system/decomposeParDict" <<EOF
FoamFile { version 2.0; format ascii; class dictionary; object decomposeParDict; }
numberOfSubdomains $N;
method          scotch;
EOF
touch "$DEST/case.foam"
echo "$DEST: cenario=$C endTime=$FIM writeInterval=$ESCREVE ntasks=$N malha=$MALHA_FONTE"

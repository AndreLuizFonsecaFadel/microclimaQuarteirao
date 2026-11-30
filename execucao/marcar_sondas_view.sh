#!/bin/bash
set -euo pipefail

if [ "$#" -ne 1 ]; then
    echo "Uso: marcar_sondas_view.sh <view_U_z1p5_final.png>" >&2
    exit 2
fi

imagem="$1"
if [ ! -f "$imagem" ]; then
    echo "ERRO: imagem nao encontrada: $imagem" >&2
    exit 1
fi

if ! command -v identify >/dev/null 2>&1 || ! command -v convert >/dev/null 2>&1; then
    echo "ERRO: ImageMagick (identify e convert) e necessario para marcar as sondas." >&2
    exit 1
fi

dimensoes=$(identify -format '%wx%h' "$imagem")
if [ "$dimensoes" != "1200x1600" ]; then
    echo "ERRO: dimensoes inesperadas ($dimensoes); a projecao das sondas requer 1200x1600." >&2
    exit 1
fi

# Projecao da vista de cima para o dominio medido x=[-52,52], y=[-76,156].
# A area do corte ocupa x=[274,926), y=[73,1527) nesta tela de 1200x1600.
# Sondas em z=10,5 m nao pertencem ao plano e ficam de fora.
temporario=$(mktemp "${imagem}.tmp.XXXXXX")
trap 'rm -f -- "$temporario"' EXIT

convert "$imagem" \
    -fill '#ff2b90' -stroke '#101010' -strokewidth 3 \
    -draw 'circle 603,1302 611,1302' \
    -draw 'circle 603,1047 611,1047' \
    -draw 'circle 559,1047 567,1047' \
    -draw 'circle 634,1047 642,1047' \
    -fill '#101010' -stroke '#ffffff' -strokewidth 3 \
    -font DejaVu-Sans -pointsize 16 \
    -draw 'text 615,1298 "0"' \
    -draw 'text 598,1023 "2"' \
    -draw 'text 533,1042 "4"' \
    -draw 'text 647,1042 "5"' \
    "PNG:$temporario"

mv -f -- "$temporario" "$imagem"
trap - EXIT

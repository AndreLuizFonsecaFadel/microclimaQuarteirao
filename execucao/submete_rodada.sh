#!/bin/bash
# Submete simulacao -> reconstrucao -> quatro views; y+ e video sao opcionais.
# Uso: execucao/submete_rodada.sh [-n] [--sem-video] [--video] [--yplus] [--so-view | --so-video] <rodada>
# --so-view gera o conjunto padrao de quatro imagens de uma rodada reconstruida.
# --so-video gera apenas o video de uma rodada ja reconstruida.
# --yplus enfileira o calculo de y+ depois da reconstrucao.
# -n simula (mostra os comandos). O nome dos jobs sai do caminho da rodada.
AQUI="$(cd "$(dirname "$0")" && pwd)"
SIM=0; VIDEO=0; VIEW=1; SOVIDEO=0; SOVIEW=0; YPLUS=0
while [ $# -gt 0 ]; do
    case "$1" in
        -n) SIM=1; shift ;;
        --sem-video) VIDEO=0; shift ;;
        --video) VIDEO=1; shift ;;
        --so-video) SOVIDEO=1; shift ;;
        --so-view) SOVIEW=1; shift ;;
        --yplus) YPLUS=1; shift ;;
        *) break ;;
    esac
done
RODADA=$(cd "${1:?uso: $0 [-n] [--sem-video] [--yplus] <rodada>}" && pwd) || exit 1
if [ "$SOVIDEO" = 1 ] && [ "$SOVIEW" = 1 ]; then
    echo "ERRO: escolha apenas uma entre --so-view e --so-video" >&2
    exit 1
fi
if [ "$SOVIDEO" = 1 ]; then VIEW=0; VIDEO=1; fi
if [ "$SOVIEW" = 1 ]; then VIEW=1; VIDEO=0; fi
if { [ "$SOVIDEO" = 1 ] || [ "$SOVIEW" = 1 ]; } && [ "$YPLUS" = 1 ]; then
    echo "ERRO: --yplus exige a simulacao e a reconstrucao da rodada" >&2
    exit 1
fi
NOME=$(basename "$RODADA")
GERAVIDEO=/nethome/dados/chave/br79/OpenFOAM/br79-13/geraVideo
N=$(awk '/^numberOfSubdomains/ {gsub(";","",$2); print $2}' "$RODADA/system/decomposeParDict")
[ -n "$N" ] || { echo "ERRO: sem numberOfSubdomains em $RODADA/system/decomposeParDict" >&2; exit 1; }

# imprime so o id do job; em -n mostra o comando e devolve um id de mentira
sub() {
    if [ "$SIM" = 1 ]; then echo "sbatch $*" >&2; echo "<id>"; else sbatch --parsable "$@"; fi
}

DEP=()
RECON_DEP=()
if [ "$SOVIDEO" = 0 ] && [ "$SOVIEW" = 0 ]; then
    J1=$(sub -D "$RODADA" -J "sim_$NOME" -n "$N" -o "$RODADA/log.slurm_sim.%j.out" \
        "$AQUI/rodar_rodada.slurm") || exit 1
    J2=$(sub -D "$RODADA" -J "rec_$NOME" -o "$RODADA/log.slurm_rec.%j.out" \
        --dependency=afterok:"$J1" "$AQUI/reconstruir_rodada.slurm") || exit 1
    echo "simulacao=$J1 reconstrucao=$J2"
    RECON_DEP=(--dependency=afterok:"$J2")
    DEP=(--dependency=afterok:"$J2")
fi
if [ "$VIEW" = 1 ]; then
    JVIEW=$(sub -D "$RODADA" -J "view_$NOME" -n 1 -t 00:15:00 \
        -o "$RODADA/log.slurm_view.%j.out" -e "$RODADA/log.slurm_view.%j.err" \
        "${RECON_DEP[@]}" "$AQUI/view_padrao_rodada.slurm" "$AQUI") || exit 1
    echo "view=$JVIEW"
fi
[ "$YPLUS" = 0 ] || {
    J3=$(sub -D "$RODADA" -J "yp_$NOME" -n 1 \
        -o "$RODADA/log.slurm_yplus.%j.out" -e "$RODADA/log.slurm_yplus.%j.err" \
        "${DEP[@]}" "$AQUI/yplus_rodada.slurm") || exit 1
    echo "yplus=$J3"
    DEP=(--dependency=afterok:"$J3")
}
[ "$VIDEO" = 1 ] || exit 0

mkdir -p "$RODADA/video"
# a linha de comando sobrescreve o -p e as tarefas do rodarVideo.slurm, que nao pede --exclusive
# REPO_ROOT: o motor exige o caso dentro dele (o padrao e o br79-13)
export REPO_ROOT="$(cd "$AQUI/../.." && pwd)"
export CASE_DIR="$RODADA" VIDEO_OUT_DIR="$RODADA/video" \
    VIDEO_CONFIG="${VIDEO_CONFIG:-$AQUI/setup_video_U_z1p5.py}"
J4=$(sub -D "$RODADA" -J "vid_$NOME" -p cpu_short -N 1 -n 4 --ntasks-per-node=4 \
    -t 00:30:00 -o "$RODADA/log.slurm_video.%j.out" -e "$RODADA/log.slurm_video.%j.err" \
    "${DEP[@]}" "$GERAVIDEO/rodarVideo.slurm") || exit 1
echo "video=$J4"

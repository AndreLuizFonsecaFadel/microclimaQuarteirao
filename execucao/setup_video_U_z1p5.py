#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""Setup do geraVideo (br79-13) para o microclimaQuarteirao: |U| no plano z = 1,5 m.

O caso e a pasta de saida NAO se digitam aqui: execucao/submete_rodada.sh os passa
por CASE_DIR e VIDEO_OUT_DIR (o motor deixa a variavel de ambiente ter prioridade).

Vista de cima (posZ), norte (+y) para cima. Dominio de 104 x 232 m, razao 0,45:
quadro 720 x 1600. Escala manual 0 a 4 m/s: HIPOTESE (Uref = 3 m/s a 10 m, perfil
dando 2,18 m/s a 1,5 m); nao medida celula a celula.
"""

CAMINHOS = {
    "REPO_ROOT": "auto",
    "VIDEO_ROOT": "auto",
    "CASE_DIR": "auto",
    "VIDEO_OUT_DIR": "auto",
    "PARAVIEW_BIN": "auto",
}

CAMPO = {"FIELD_NAME": "U", "REGION_NAME": ""}

VIDEO = {
    "VIDEO_WIDTH": 720,
    "VIDEO_HEIGHT": 1600,
    "MAX_DURATION_S": 4,
    "MAX_FPS": 10,
    "INCLUDE_TIME_ZERO": 0,
    "KEEP_FRAMES": 0,
    "FRAMES_ONLY": 0,
    "VIDEO_SUFFIX": "U_z1p5",
    "SHOW_TITLE": 1,
    "VIDEO_TITLE": "U em z = 1,5 m (iteracoes)",
}

VISUALIZACAO = {
    "VIEW_MODE": "slice",
    "LIC_FIELD": "",
    "SLICE_AXIS": "z",
    "SLICE_POS": "1.5",
    "CLIP_INVERT": 0,
    "CLIP_CRINKLE": 0,
    "AUTO_CROP": 0,
}

CAMERA = {
    "OBS_DIR": "posZ",
    "CAMERA_ZOOM": "closest",
    "OBS_CENTER": "auto",
    "OBS_UP": "posY",
}

ESCALA_CORES = {
    "SCALE_MODE": "manual",
    "SCALE1_MIN": "0",
    "SCALE1_MAX": "4",
    "SCALE2_MIN": "0",
    "SCALE2_MAX": "4",
    "SCALE3_MIN": "0",
    "SCALE3_MAX": "4",
}

PARALELISMO = {"WORKERS": "auto"}

TRANSFORM = {"TRANSFORM_ENABLE": 0}

AMBIENTE = {
    "LOAD_FFMPEG_MODULE": 1,
    "OPENFOAM_BASHRC_CANDIDATES": [
        "$HOME/OpenFOAM/OpenFOAM-13/etc/bashrc",
        "$AREA_CHAVE/OpenFOAM/OpenFOAM-13/etc/bashrc",
    ],
}

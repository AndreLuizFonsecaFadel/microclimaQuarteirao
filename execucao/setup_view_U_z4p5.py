#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""Vista estatica de |U| no plano z = 4,5 m, dominio completo."""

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
    "MAX_DURATION_S": 1,
    "MAX_FPS": 1,
    "INCLUDE_TIME_ZERO": 0,
    "KEEP_FRAMES": 1,
    "FRAMES_ONLY": 1,
    "VIDEO_SUFFIX": "U_z4p5",
    "SHOW_TITLE": 1,
    "VIDEO_TITLE": "U em z = 4,5 m — iteracao final",
}

VISUALIZACAO = {
    "VIEW_MODE": "slice",
    "LIC_FIELD": "",
    "SLICE_AXIS": "z",
    "SLICE_POS": "4.5",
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

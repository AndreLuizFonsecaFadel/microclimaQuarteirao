#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""Video de |U| com LIC no plano z = 1,5 m, ampliado sobre casas e esteiras."""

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
    "MAX_DURATION_S": 10,
    "MAX_FPS": 10,
    "INCLUDE_TIME_ZERO": 1,
    "KEEP_FRAMES": 0,
    "FRAMES_ONLY": 0,
    "VIDEO_SUFFIX": "U_z1p5_lic_esteiras",
    "SHOW_TITLE": 1,
    "VIDEO_TITLE": "Linhas de escoamento em z = 1,5 m — casas e esteiras",
}

VISUALIZACAO = {
    "VIEW_MODE": "slice_lic",
    "LIC_FIELD": "U",
    "SLICE_AXIS": "z",
    "SLICE_POS": "1.5",
    "CLIP_INVERT": 0,
    "CLIP_CRINKLE": 0,
    "AUTO_CROP": 0,
}

CAMERA = {
    "OBS_DIR": "posZ",
    "CAMERA_ZOOM": "2.3",
    "OBS_CENTER": "0,10,1.5",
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

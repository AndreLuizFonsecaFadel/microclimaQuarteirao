#!/usr/bin/env pvpython
# -*- coding: utf-8 -*-
"""Renderiza no ParaView os STL SALOME em vista isometrica a 50 %.

Uso (na maquina que possuir pvpython):
  pvpython geometria/paraview_vista_isometrica.py [triSurface] [saida.png]

Le somente STL. Nao cria nem altera um caso OpenFOAM; a origem e a mesma
variante SALOME de cumeeira plana usada pelo manifesto canonico.
"""
from __future__ import print_function

import glob
import os
import sys

from paraview.simple import (CreateView,
                             ResetSession, STLReader, SaveScreenshot, Show)

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
ENTRADA_PADRAO = os.path.join(
    RAIZ, "workspace", "alternativa_salome_tetra_D93",
    "snappy_salome_cumeeira1m_v3", "constant", "triSurface")
SAIDA_PADRAO = os.path.join(AQUI, "figuras_paraview",
                             "E4_salome_paraview_isometrica_50.png")


def cor(nome):
    if "_janela_" in nome:
        return [0.16, 0.55, 0.75]
    if "casa_A_" in nome:
        return [0.85, 0.37, 0.01]
    if "casa_B_" in nome:
        return [0.10, 0.62, 0.47]
    if "casa_C_" in nome:
        return [0.46, 0.44, 0.70]
    if "casa_D_" in nome:
        return [0.91, 0.16, 0.54]
    return [0.55, 0.55, 0.55]


def camera_isometrica(view, fontes):
    limites = [fonte.GetDataInformation().GetBounds() for fonte in fontes]
    x0 = min(item[0] for item in limites); x1 = max(item[1] for item in limites)
    y0 = min(item[2] for item in limites); y1 = max(item[3] for item in limites)
    z0 = min(item[4] for item in limites); z1 = max(item[5] for item in limites)
    centro = [(x0 + x1) / 2.0, (y0 + y1) / 2.0, (z0 + z1) / 2.0]
    alcance = max(x1 - x0, y1 - y0, z1 - z0)
    view.CameraFocalPoint = centro
    view.CameraPosition = [centro[0] + 1.5 * alcance,
                           centro[1] - 1.5 * alcance,
                           centro[2] + 1.15 * alcance]
    view.CameraViewUp = [0.0, 0.0, 1.0]
    view.CameraParallelProjection = 1
    view.CameraParallelScale = 0.78 * alcance


def main(argv):
    if len(argv) > 3:
        sys.exit("uso: paraview_vista_isometrica.py [triSurface] [saida.png]")
    entrada = argv[1] if len(argv) >= 2 else ENTRADA_PADRAO
    saida = argv[2] if len(argv) >= 3 else SAIDA_PADRAO
    arquivos = sorted(glob.glob(os.path.join(entrada, "casa_*.stl")))
    if not arquivos:
        sys.exit("nenhum STL de casa em: " + entrada)
    diretorio = os.path.dirname(os.path.abspath(saida))
    if not os.path.isdir(diretorio):
        os.makedirs(diretorio)
    ResetSession()
    view = CreateView("RenderView")
    view.ViewSize = [1920, 1200]
    view.UseColorPaletteForBackground = 0
    view.Background = [1.0, 1.0, 1.0]
    view.OrientationAxesVisibility = 0
    view.UseLight = 1
    fontes = []
    for arquivo in arquivos:
        fonte = STLReader(FileNames=[arquivo])
        fonte.UpdatePipeline()
        representacao = Show(fonte, view)
        representacao.Representation = "Surface"
        representacao.ColorArrayName = [None, ""]
        representacao.Opacity = 0.5
        representacao.AmbientColor = cor(os.path.basename(arquivo))
        representacao.DiffuseColor = cor(os.path.basename(arquivo))
        representacao.Interpolation = "Flat"
        representacao.Specular = 0.0
        representacao.Ambient = 0.65
        representacao.Diffuse = 0.55
        # ``Surface`` (e nao ``Surface With Edges``) omite as bordas dos
        # triangulos, que nao sao arestas arquitetonicas.
        fontes.append(fonte)
    camera_isometrica(view, fontes)
    view.StillRender()
    SaveScreenshot(saida, view)
    print("gerado: " + os.path.relpath(os.path.abspath(saida), RAIZ))


if __name__ == "__main__":
    main(sys.argv)

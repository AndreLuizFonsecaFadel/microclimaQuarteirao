#!/usr/bin/env pvpython
# -*- coding: utf-8 -*-
"""Compoe as malhas CAD E4 em corte diagonal Crinkle Clip no ParaView.

Uso (no ParaView 6 com OSMesa):
  pvpython --opengl-window-backend=OSMesa \
      verificacao/termica/gera_vista_malhas_cad_e4.py [--lado-oposto] [saida.png]

Le somente as duas malhas OpenFOAM reconstruidas. O plano vertical
``x + 0,3 y = 0`` atravessa as casas A e D; Crinkle Clip mantem inteiras as
celulas interceptadas para que suas faces e arestas continuem visiveis.
"""
from __future__ import print_function

import os
import sys

from paraview.simple import (AssignViewToLayout, Clip, CreateLayout,
                             CreateView, OpenFOAMReader, ResetSession,
                             SaveScreenshot, Show, Text)


AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(AQUI))
CASOS = (
    ("snappyHexMesh", "workspace/termica_cad_e4/rodada24h_snappy/case.foam",
     [0.12, 0.39, 0.73]),
    ("Gmsh", "workspace/termica_cad_e4/rodada24h_gmsh/case.foam",
     [0.78, 0.22, 0.18]),
)
SAIDA_PADRAO = os.path.join(
    RAIZ, "workspace", "analises", "vista_malhas_cad_e4_20261204",
    "malhas_corte_crinkle_diagonal.png")


def texto(view, conteudo):
    fonte = Text(Text=conteudo)
    desenho = Show(fonte, view)
    desenho.WindowLocation = "Upper Left Corner"
    desenho.FontSize = 12
    desenho.Bold = 1
    desenho.Color = [0.05, 0.05, 0.05]
    return fonte


def configura_camera(view, lado_oposto):
    """Enquadra somente o quarteirao, nao o dominio CFD de 232 m."""
    view.CameraParallelProjection = 1
    view.CameraFocalPoint = [0.0, -1.0, 5.0]
    if lado_oposto:
        view.CameraPosition = [-59.0, 70.0, 52.0]
    else:
        view.CameraPosition = [59.0, -70.0, 52.0]
    view.CameraViewUp = [0.0, 0.0, 1.0]
    view.CameraParallelScale = 30.0


def corte_diagonal(entrada, lado_oposto):
    corte = Clip(Input=entrada)
    corte.ClipType = "Plane"
    corte.ClipType.Origin = [0.0, 0.0, 0.0]
    if lado_oposto:
        corte.ClipType.Normal = [-1.0, -0.3, 0.0]
    else:
        corte.ClipType.Normal = [1.0, 0.3, 0.0]
    corte.Crinkleclip = 1
    # A normal invertida preserva a metade complementar, mas faz a face
    # resultante do Crinkle Clip apontar para a camera do lado oposto.
    corte.Invert = 0
    return corte


def vista(nome, caminho_relativo, cor, lado_oposto):
    caminho = os.path.join(RAIZ, caminho_relativo)
    if not os.path.isfile(caminho):
        raise RuntimeError("caso ausente: " + caminho)
    leitor = OpenFOAMReader(FileName=caminho)
    leitor.MeshRegions = ["internalMesh"]
    leitor.CellArrays = []
    leitor.UpdatePipeline()
    foco = Clip(Input=leitor)
    foco.ClipType = "Box"
    foco.ClipType.Position = [-14.0, -28.0, -1.0]
    foco.ClipType.Length = [28.0, 56.0, 12.0]
    foco.Invert = 1
    foco.Exact = 1
    corte = corte_diagonal(foco, lado_oposto)
    corte.UpdatePipeline()
    view = CreateView("RenderView")
    view.UseColorPaletteForBackground = 0
    view.Background = [1.0, 1.0, 1.0]
    view.OrientationAxesVisibility = 0
    view.UseLight = 1
    desenho = Show(corte, view)
    desenho.Representation = "Surface With Edges"
    desenho.ColorArrayName = [None, ""]
    desenho.AmbientColor = cor
    desenho.DiffuseColor = cor
    desenho.EdgeColor = [0.08, 0.08, 0.08]
    desenho.LineWidth = 0.65
    desenho.Ambient = 0.35
    desenho.Diffuse = 0.65
    desenho.Opacity = 0.42
    casas = OpenFOAMReader(FileName=caminho)
    casas.MeshRegions = ["group/casasCoupled"]
    casas.CellArrays = []
    casas.UpdatePipeline()
    casas_cortadas = corte_diagonal(casas, lado_oposto)
    casas_cortadas.UpdatePipeline()
    casas_desenho = Show(casas_cortadas, view)
    casas_desenho.Representation = "Surface With Edges"
    casas_desenho.ColorArrayName = [None, ""]
    casas_desenho.AmbientColor = [0.92, 0.92, 0.92]
    casas_desenho.DiffuseColor = [0.92, 0.92, 0.92]
    casas_desenho.EdgeColor = [0.03, 0.03, 0.03]
    casas_desenho.LineWidth = 1.25
    casas_desenho.Ambient = 0.55
    casas_desenho.Diffuse = 0.45
    texto(view, nome + " — malha interna\nCorte vertical diagonal: Crinkle Clip")
    configura_camera(view, lado_oposto)
    return view


def main(argv):
    argumentos = argv[1:]
    lado_oposto = False
    if "--lado-oposto" in argumentos:
        argumentos.remove("--lado-oposto")
        lado_oposto = True
    if len(argumentos) > 1:
        sys.exit("uso: gera_vista_malhas_cad_e4.py [--lado-oposto] [saida.png]")
    saida = argumentos[0] if argumentos else SAIDA_PADRAO
    diretorio = os.path.dirname(os.path.abspath(saida))
    if not os.path.isdir(diretorio):
        os.makedirs(diretorio)
    ResetSession()
    layout = CreateLayout("Comparacao malhas CAD E4")
    esquerda = vista(CASOS[0][0], CASOS[0][1], CASOS[0][2], lado_oposto)
    AssignViewToLayout(view=esquerda, layout=layout, hint=0)
    direita = vista(CASOS[1][0], CASOS[1][1], CASOS[1][2], lado_oposto)
    layout.SplitHorizontal(0, 0.5)
    AssignViewToLayout(view=direita, layout=layout, hint=2)
    SaveScreenshot(saida, layout, ImageResolution=[2400, 1200])
    print("gerado: " + os.path.relpath(os.path.abspath(saida), RAIZ))


if __name__ == "__main__":
    main(sys.argv)

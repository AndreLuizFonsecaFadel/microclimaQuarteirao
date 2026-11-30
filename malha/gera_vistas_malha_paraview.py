#!/usr/bin/env pvpython
# -*- coding: utf-8 -*-
"""Vistas da malha grosseira (Fase 2, D49), renderizadas no ParaView 6 em CPU.

Por cenario, tres cortes da malha com as arestas das celulas:
  <E>_malha_corte_x_dominio     corte x = -6 m (passa pelas casas A e B), dominio inteiro
  <E>_malha_corte_x_quarteirao  mesmo corte, aproximado no quarteirao
  <E>_malha_planta_quarteirao   corte z = 0,5 m (primeira camada de celulas), vista de cima

Le familias/quarteirao/cenarios/<E>/case.foam; rodar depois do Allmesh. Uso:
    ./malha/gera_vistas_malha_paraview.sh [E0a E0b E1 E2 E3 E4]
"""

import os
import subprocess
import sys

from paraview.simple import (CreateView, OpenFOAMReader, Render, SaveScreenshot, Show,
                             Slice, Text)

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.normpath(os.path.join(AQUI, ".."))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
from gera_geometria import CENARIOS  # noqa: E402

DEST = os.path.join(AQUI, "figuras")
LARGURA, ALTURA = 1430, 780
FONTE = "/usr/share/fonts/dejavu/DejaVuSans.ttf"

# janela de cada vista: (centro horizontal, centro vertical, meia-altura visivel, plano do corte)
VISTAS = {
    "malha_corte_x_dominio": {"normal": [1, 0, 0], "origem": [-6.0, 0.0, 0.0], "olha": [-1, 0, 0],
                              "cima": [0, 0, 1], "centro": [-6.0, 40.0, 24.0], "escala": 69.0,
                              "titulo": u"corte x = -6 m, dominio"},
    "malha_corte_x_quarteirao": {"normal": [1, 0, 0], "origem": [-6.0, 0.0, 0.0], "olha": [-1, 0, 0],
                                 "cima": [0, 0, 1], "centro": [-6.0, 0.0, 8.0], "escala": 21.0,
                                 "titulo": u"corte x = -6 m, quarteirao"},
    "malha_planta_quarteirao": {"normal": [0, 0, 1], "origem": [0.0, 0.0, 0.5], "olha": [0, 0, -1],
                                "cima": [0, 1, 0], "centro": [0.0, 0.0, 0.5], "escala": 29.0,
                                "titulo": u"corte z = 0,5 m, quarteirao"},
}


def texto(view, conteudo, x, y, tamanho):
    t = Text(Text=conteudo)
    r = Show(t, view)
    r.FontFamily = "File"
    r.FontFile = FONTE
    r.FontSize = tamanho
    r.Color = [0.1, 0.1, 0.1]
    r.WindowLocation = "Any Location"
    r.Shadow = 0
    r.Position = [x / float(LARGURA), y / float(ALTURA)]
    return t


def le_celulas(cenario):
    import json
    try:
        return json.load(open(os.path.join(RAIZ, "familias", "quarteirao", "cenarios", cenario, "malha.json")))["celulas"]
    except (IOError, OSError, KeyError, ValueError):
        return None


def vista(cenario, nome, v):
    caso = os.path.join(RAIZ, "familias", "quarteirao", "cenarios", cenario, "case.foam")
    leitor = OpenFOAMReader(FileName=caso)
    leitor.MeshRegions = ["internalMesh"]
    leitor.CellArrays = []
    leitor.UpdatePipeline()
    corte = Slice(Input=leitor)
    corte.SliceType = "Plane"
    corte.SliceType.Origin = v["origem"]
    corte.SliceType.Normal = v["normal"]
    corte.Triangulatetheslice = 0

    view = CreateView("RenderView")
    view.ViewSize = [LARGURA, ALTURA]
    view.OrientationAxesVisibility = 0
    view.Background = [1, 1, 1]
    if hasattr(view, "UseColorPaletteForBackground"):
        view.UseColorPaletteForBackground = 0
    rep = Show(corte, view)
    rep.ColorArrayName = ["POINTS", ""]
    rep.SetRepresentationType("Surface With Edges")
    rep.DiffuseColor = [0.80, 0.90, 1.0]
    rep.AmbientColor = [0.80, 0.90, 1.0]
    rep.EdgeColor = [0.10, 0.10, 0.10]
    rep.LineWidth = 1.0

    view.CameraParallelProjection = 1
    Render(view)  # o primeiro Render reenquadra a camera; so depois dele a camera vale
    c = v["centro"]
    d = 400.0
    view.CameraFocalPoint = c
    view.CameraPosition = [c[0] - v["olha"][0] * d, c[1] - v["olha"][1] * d, c[2] - v["olha"][2] * d]
    view.CameraViewUp = v["cima"]
    view.CameraParallelScale = v["escala"]

    n = le_celulas(cenario)
    legenda = u"{} - {} - malha grosseira".format(cenario, v["titulo"])
    if n:
        legenda += u" ({} celulas no dominio)".format(n)
    texto(view, legenda, 14, ALTURA - 34, 20)
    Render(view)
    png = os.path.join(DEST, "{}_{}.png".format(cenario, nome))
    SaveScreenshot(png, view, ImageResolution=[LARGURA, ALTURA])
    print("gerado: " + os.path.relpath(png, RAIZ))
    pdf = png[:-4] + ".pdf"
    if subprocess.call(["convert", png, "-density", "130", pdf]) != 0:
        print("AVISO: convert falhou; sem PDF de " + os.path.basename(png))


def main():
    alvos = sys.argv[1:] or list(CENARIOS)
    if not os.path.isdir(DEST):
        os.makedirs(DEST)
    for c in alvos:
        if c not in CENARIOS:
            print("cenario desconhecido: " + c)
            sys.stdout.flush()
            os._exit(2)
        for nome, v in VISTAS.items():
            vista(c, nome, v)
    sys.stdout.flush()
    os._exit(0)


main()

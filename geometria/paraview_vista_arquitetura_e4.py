#!/usr/bin/env pvpython
# -*- coding: utf-8 -*-
"""Renderiza em ParaView/OSMesa o envelope e a configuracao interna declarada.

Uso:
  pvpython --opengl-window-backend=OSMesa \
      geometria/paraview_vista_arquitetura_e4.py [triSurface] [saida.png]

As paredes, portas, lajes e escada sao linhas de leitura, derivadas de
``arquitetura_e4.json``. Portanto esta imagem nao materializa CAD, STL, grupo
fisico SALOME, patch OpenFOAM ou malha: ela apenas torna inspecionavel a
configuracao parametrica antes dessa etapa.
"""
from __future__ import print_function

import glob
import json
import os
import sys

from paraview.simple import (CreateView, Line, ResetSession, STLReader,
                             SaveScreenshot, Show)

import gera_geometria as geometria

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
ARQUITETURA = os.path.join(AQUI, "arquitetura_e4.json")
ENTRADA_PADRAO = os.path.join(
    RAIZ, "workspace", "alternativa_salome_tetra_D93",
    "snappy_salome_cumeeira1m_v3", "constant", "triSurface")
SAIDA_PADRAO = os.path.join(
    AQUI, "figuras_paraview", "E4_arquitetura_C_isometrica_50.png")
ENTORNO_PADRAO = os.path.join(
    RAIZ, "familias", "quarteirao", "cenarios", "E4", "constant",
    "triSurface")

COR_ENVELOPE = [0.46, 0.44, 0.70]
COR_PAREDE = [0.18, 0.18, 0.18]
COR_LAJE = [0.42, 0.42, 0.42]
COR_PORTA = [0.93, 0.53, 0.08]
COR_ESCADA = [0.70, 0.12, 0.12]


def cor_envelope(nome):
    if "_janela_" in nome:
        return [0.10, 0.55, 0.78]
    if "casa_A_" in nome:
        return [0.85, 0.37, 0.01]
    if "casa_B_" in nome:
        return [0.10, 0.62, 0.47]
    if "casa_C_" in nome:
        return COR_ENVELOPE
    if "casa_D_" in nome:
        return [0.91, 0.16, 0.54]
    return [0.55, 0.55, 0.55]


def cor_entorno(nome):
    """Elementos sem papel no contrato termico interno usam escala de cinza."""
    if nome == "rua_asfalto.stl":
        return [0.24, 0.24, 0.24]
    if nome == "calcada.stl":
        return [0.62, 0.62, 0.62]
    if nome == "terreno_grama.stl":
        return [0.82, 0.82, 0.82]
    return [0.48, 0.48, 0.48]


def linha(view, p1, p2, cor, largura):
    """Acrescenta uma aresta sem depender de face, indice ou patch."""
    fonte = Line(Point1=p1, Point2=p2)
    fonte.UpdatePipeline()
    representacao = Show(fonte, view)
    representacao.ColorArrayName = [None, ""]
    representacao.AmbientColor = cor
    representacao.DiffuseColor = cor
    representacao.LineWidth = largura
    representacao.Ambient = 1.0
    representacao.Diffuse = 0.0
    return fonte


def plano_parede(view, x0, y0, x1, y1, z0, z1):
    """Desenha somente o contorno de uma parede interna nominal."""
    pontos = [[x0, y0, z0], [x1, y1, z0], [x1, y1, z1], [x0, y0, z1]]
    for indice in range(4):
        linha(view, pontos[indice], pontos[(indice + 1) % 4], COR_PAREDE, 4.0)


def porta(view, x, y, largura, altura, horizontal, z0):
    """Desenha o vao nominal, sem o transformar em abertura CFD."""
    metade = largura / 2.0
    if horizontal:
        p0 = [x - metade, y, z0]
        p1 = [x + metade, y, z0]
        p2 = [x + metade, y, z0 + altura]
        p3 = [x - metade, y, z0 + altura]
    else:
        p0 = [x, y - metade, z0]
        p1 = [x, y + metade, z0]
        p2 = [x, y + metade, z0 + altura]
        p3 = [x, y - metade, z0 + altura]
    for inicio, fim in ((p0, p1), (p1, p2), (p2, p3), (p3, p0)):
        linha(view, inicio, fim, COR_PORTA, 6.0)


def laje(view, x0, y0, x1, y1, z):
    pontos = [[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]]
    for indice in range(4):
        linha(view, pontos[indice], pontos[(indice + 1) % 4], COR_LAJE, 2.5)


def escada(view, caixa, largura, desnivel, origem, z0):
    """Desenha degraus esquematicos: doze partes iguais apenas para leitura."""
    x0, y0, x1, y1 = caixa
    x0 += origem[0]; x1 += origem[0]
    y0 += origem[1]; y1 += origem[1]
    quantidade = 12
    passo_y = (y1 - y0) / float(quantidade)
    for indice in range(quantidade + 1):
        y = y0 + indice * passo_y
        z = z0 + desnivel * indice / float(quantidade)
        linha(view, [x0, y, z], [x0 + largura, y, z], COR_ESCADA, 3.0)
    linha(view, [x0, y0, z0], [x0, y1, z0 + desnivel], COR_ESCADA, 2.0)
    linha(view, [x0 + largura, y0, z0], [x0 + largura, y1, z0 + desnivel],
          COR_ESCADA, 2.0)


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


def carrega_configuracao():
    with open(ARQUITETURA) as arquivo:
        return json.load(arquivo)


def desenha_interior(view, arquitetura):
    p = geometria.le_parametros()
    dim = geometria.dimensoes(p)
    casas = geometria.le_casas()
    for edificio in arquitetura["edificios"]:
        nome = edificio["referencia_envelope"].split(":", 1)[1]
        casa = geometria.casa_geometria(nome, casas[nome], p, dim)
        origem = [casa["x0"], casa["ya"]]
        for apartamento in edificio["apartamentos"]:
            for piso in apartamento["pisos"]:
                z0 = piso["cota_piso_m"]
                z1 = z0 + piso["altura_livre_m"]
                paredes = dict((tuple(sorted(item["zonas_conectadas"])), item)
                                for item in piso["paredes_internas"])
                for parede in piso["paredes_internas"]:
                    x0, y0, x1, y1 = parede["segmento_local_m"]
                    plano_parede(view, x0 + origem[0], y0 + origem[1],
                                  x1 + origem[0], y1 + origem[1], z0, z1)
                for abertura in piso["portas_internas"]:
                    x, y = abertura["centro_local_m"]
                    segmento = paredes[tuple(sorted(abertura["zonas_conectadas"]))]["segmento_local_m"]
                    horizontal = abs(segmento[1] - segmento[3]) < 1e-12
                    porta(view, x + origem[0], y + origem[1], abertura["largura_m"],
                          abertura["altura_m"], horizontal, z0)
            for elemento in apartamento.get("componentes_verticais", []):
                if elemento["tipo"] == "laje":
                    x0, y0, x1, y1 = elemento["retangulo_local_m"]
                    laje(view, x0 + origem[0], y0 + origem[1], x1 + origem[0],
                         y1 + origem[1], elemento["cota_inferior_m"])
                elif elemento["tipo"] == "escada":
                    escada(view, elemento["caixa_local_m"], elemento["largura_m"],
                           elemento["desnivel_m"], origem, 0.0)


def mostra_stl(view, arquivo, cor, opacidade):
    fonte = STLReader(FileNames=[arquivo])
    fonte.UpdatePipeline()
    representacao = Show(fonte, view)
    representacao.Representation = "Surface"
    representacao.ColorArrayName = [None, ""]
    representacao.Opacity = opacidade
    representacao.AmbientColor = cor
    representacao.DiffuseColor = cor
    representacao.Interpolation = "Flat"
    representacao.Specular = 0.0
    representacao.Ambient = 0.65
    representacao.Diffuse = 0.55
    return fonte


def main(argv):
    if len(argv) > 3:
        sys.exit("uso: paraview_vista_arquitetura_e4.py [triSurface] [saida.png]")
    entrada = argv[1] if len(argv) >= 2 else ENTRADA_PADRAO
    saida = argv[2] if len(argv) >= 3 else SAIDA_PADRAO
    arquivos = sorted(glob.glob(os.path.join(entrada, "casa_*.stl")))
    entorno = sorted(glob.glob(os.path.join(ENTORNO_PADRAO, "*.stl")))
    entorno = [arquivo for arquivo in entorno
               if not os.path.basename(arquivo).startswith("casa_")]
    if not arquivos:
        sys.exit("nenhum STL de casa em: " + entrada)
    if not entorno:
        sys.exit("nenhum STL de entorno em: " + ENTORNO_PADRAO)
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
    fontes_camera = []
    for arquivo in entorno:
        fonte = mostra_stl(view, arquivo,
                           cor_entorno(os.path.basename(arquivo)), 1.0)
        fontes.append(fonte)
        if os.path.basename(arquivo) != "terreno_grama.stl":
            fontes_camera.append(fonte)
    for arquivo in arquivos:
        fonte = mostra_stl(view, arquivo,
                           cor_envelope(os.path.basename(arquivo)), 0.5)
        fontes.append(fonte)
        fontes_camera.append(fonte)
    desenha_interior(view, carrega_configuracao())
    camera_isometrica(view, fontes_camera)
    view.StillRender()
    SaveScreenshot(saida, view)
    print("gerado: " + os.path.relpath(os.path.abspath(saida), RAIZ))


if __name__ == "__main__":
    main(sys.argv)

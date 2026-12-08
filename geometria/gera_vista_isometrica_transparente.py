#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Gera uma vista isometrica transparente das quatro casas E4.

Le, preferencialmente, os STL semanticos da variante SALOME de cumeeira plana.
As paredes e coberturas sao semitransparentes; as linhas internas mostram a
subdivisao de quatro zonas por piso adotada pelo contrato termico atual. Elas
sao uma ajuda de inspecao e nao uma nova superficie CFD.

Uso: python3 geometria/gera_vista_isometrica_transparente.py [saida.png]
"""
from __future__ import print_function

import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import colors as mcolors
from mpl_toolkits.mplot3d import Axes3D
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import gera_geometria as gg

DESTINO_PADRAO = os.path.join(AQUI, "figuras_matplotlib",
                              "E4_salome_isometrica_50.png")
CORES = {"A": "#d95f02", "B": "#1b9e77", "C": "#7570b3", "D": "#e7298a"}
COR_JANELA = "#2b8cbe"


def pasta_superficies():
    """Escolhe a fonte semantica mais completa, sem modificar nenhuma malha."""
    salome = os.path.join(
        gg.RAIZ, "workspace", "alternativa_salome_tetra_D93",
        "snappy_salome_cumeeira1m_v3", "constant", "triSurface")
    e4 = os.path.join(gg.RAIZ, "familias", "quarteirao", "cenarios", "E4",
                      "constant", "triSurface")
    if os.path.isdir(salome):
        return salome, "STL semanticos SALOME (cumeeira plana e janelas)"
    return e4, "STL E4 de referencia (sem janelas)"


def segmentos_internos(ax, casa, pavimentos):
    """Desenha a cruz dos quatro quadrantes e os niveis dos pisos."""
    x0, x1, xm = casa["x0"], casa["x1"], casa["xm"]
    y0, y1, ym = casa["ya"], casa["yb"], 0.5 * (casa["ya"] + casa["yb"])
    altura = casa["h"] / float(pavimentos)
    for piso in range(pavimentos):
        z0, z1 = piso * altura, (piso + 1) * altura
        # A cruz nos dois extremos e no meio do pavimento deixa a divisao
        # interna legivel independentemente de qual fachada esteja a frente.
        for z in (z0 + 0.03, 0.5 * (z0 + z1), z1 - 0.03):
            ax.plot([xm, xm], [y0, y1], [z, z], color="#171717", lw=1.25)
            ax.plot([x0, x1], [ym, ym], [z, z], color="#171717", lw=1.25)
        for x, y in ((xm, y0), (xm, y1), (x0, ym), (x1, ym), (xm, ym)):
            ax.plot([x, x], [y, y], [z0, z1], color="#171717", lw=1.05)
        if piso:
            ax.plot([x0, x1, x1, x0, x0], [y0, y0, y1, y1, y0],
                    [z0] * 5, color="#171717", lw=1.2, linestyle="--")


def arestas_aparentes(ax, casa, cor):
    """Desenha somente o contorno voltado ao observador, sem malha triangular."""
    x0, x1, xm = casa["x0"], casa["x1"], casa["xm"]
    y0, y1 = casa["ya"], casa["yb"]
    h, r = casa["h"], casa["r"]
    rgba = mcolors.to_rgba(cor, 0.98)
    # Para azimute -58, as fachadas sul (y0) e leste (x1) sao as aparentes.
    # Nao se desenham diagonais dos STL nem arestas traseiras atraves da parede.
    ax.plot([x0, x1], [y0, y0], [0.0, 0.0], color=rgba, lw=1.55)
    ax.plot([x0, x1], [y0, y0], [h, h], color=rgba, lw=1.55)
    ax.plot([x1, x1], [y0, y0], [0.0, h], color=rgba, lw=1.55)
    ax.plot([x1, x1], [y0, y1], [h, h], color=rgba, lw=1.55)
    if r > 0.0:
        # A fonte SALOME atual tem faixa plana de cumeeira de 1 m, nao uma
        # linha pontual; este perfil frontal a torna identificavel.
        meia_faixa = 0.5
        ax.plot([x0, xm - meia_faixa, xm + meia_faixa, x1],
                [y0, y0, y0, y0], [h, h + r, h + r, h],
                color=rgba, lw=1.8)
        ax.plot([xm - meia_faixa, xm - meia_faixa], [y0, y1],
                [h + r, h + r], color=rgba, lw=1.5)
        ax.plot([xm + meia_faixa, xm + meia_faixa], [y0, y1],
                [h + r, h + r], color=rgba, lw=1.5)


def desenha_casa(ax, pasta, letra, casa, pavimentos):
    """Superficies medidas dos STL, transparentes para revelar as zonas."""
    prefixo = "casa_" + letra + "_"
    for nome in sorted(os.listdir(pasta)):
        if not nome.startswith(prefixo) or not nome.endswith(".stl"):
            continue
        if nome.endswith("_piso.stl"):
            continue
        triangulos = gg.le_stl(os.path.join(pasta, nome))
        janela = "_janela_" in nome
        # A transparencia solicitada e 50 %. Arestas das faces trianguladas
        # sao removidas: elas sao artefatos da discretizacao, nao arestas da
        # geometria arquitetonica. Janelas recebem cor propria para leitura.
        face = mcolors.to_rgba(COR_JANELA if janela else CORES[letra],
                               0.92 if janela else 0.50)
        colecao = Poly3DCollection(triangulos, facecolors=face,
                                   edgecolors="none", linewidths=0.0)
        ax.add_collection3d(colecao)
    arestas_aparentes(ax, casa, CORES[letra])
    segmentos_internos(ax, casa, pavimentos)
    ax.text(casa["xm"], 0.5 * (casa["ya"] + casa["yb"]),
            casa["h"] + casa["r"] + 0.35, letra, color=CORES[letra],
            ha="center", va="bottom", weight="bold", size=12)


def proporcao(ax, limites):
    dx = limites[0][1] - limites[0][0]
    dy = limites[1][1] - limites[1][0]
    dz = limites[2][1] - limites[2][0]
    escala = max(dx, dy, dz)
    # Exagero vertical somente de visualizacao: torna visiveis zonas e pisos.
    fatores = (dx / escala, dy / escala, min(1.0, 3.0 * dz / escala))
    # matplotlib 3.0 nao possui set_box_aspect.
    ax.get_proj = lambda: Axes3D.get_proj(ax).dot(
        __import__("numpy").diag([fatores[0], fatores[1], fatores[2], 1.0]))


def main(argv):
    saida = argv[1] if len(argv) == 2 else DESTINO_PADRAO
    if len(argv) > 2:
        sys.exit("uso: gera_vista_isometrica_transparente.py [saida.png]")
    pasta, origem = pasta_superficies()
    if not os.path.isdir(pasta):
        sys.exit("STL E4 ausente; execute geometria/gera_geometria.py E4")
    parametros = gg.le_parametros()
    dimensoes = gg.dimensoes(parametros)
    casas = gg.le_casas()
    fig = plt.figure(figsize=(10, 7))
    ax = fig.add_axes([0.03, 0.10, 0.94, 0.82], projection="3d")
    for letra in "ABCD":
        casa = gg.casa_geometria(letra, casas[letra], parametros, dimensoes)
        desenha_casa(ax, pasta, letra, casa, casas[letra]["pavimentos"])
    limites = [dimensoes["quarteirao_x"], dimensoes["quarteirao_y"],
               (0.0, max(8.5, dimensoes["z"][0] + 10.0))]
    ax.set_xlim(*limites[0]); ax.set_ylim(*limites[1]); ax.set_zlim(*limites[2])
    proporcao(ax, limites)
    ax.view_init(24, -58)
    ax.set_xlabel("x leste [m]")
    ax.set_ylabel("y norte [m]")
    ax.set_zlabel("z [m]")
    ax.set_title("E4: quatro casas, envoltorias 50% transparentes e zonas atuais\n"
                 "(eixo vertical ampliado 3x apenas para inspecao)")
    fig.text(0.5, 0.02,
             "Azul: janelas fisicas; linhas coloridas: contornos aparentes; preto: zonas (nao CFD).",
             ha="center", fontsize=8)
    diretorio = os.path.dirname(os.path.abspath(saida))
    if not os.path.isdir(diretorio):
        os.makedirs(diretorio)
    fig.savefig(saida, dpi=180, bbox_inches="tight")
    plt.close(fig)
    print("origem: " + origem)
    print("gerado: " + os.path.relpath(os.path.abspath(saida), gg.RAIZ))


if __name__ == "__main__":
    main(sys.argv)

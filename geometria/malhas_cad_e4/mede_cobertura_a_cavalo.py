#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mede quanto da cobertura (classe B) cai a cavalo dos planos de quadrante.

Na malha por construcao os patches de parede, janela e piso tem dono unico. A
cobertura (empena, telhado, laje de cobertura) e um solido so por casa no CAD e
o peso por zona continua por projecao geometrica. Uma face que nao cruza o
plano x = xm nem y = ym recebe peso 1 para um quadrante com ou sem corte, logo
so as faces a cavalo dependem do metodo. Este script mede essa parcela na
``polyMesh`` do caso, por patch: e o teto do que um CAD com a cobertura
dividida por zona poderia mudar.

Uso: mede_cobertura_a_cavalo.py <caso>
"""
from __future__ import print_function

import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.normpath(os.path.join(AQUI, "..", ".."))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
sys.path.insert(0, os.path.join(RAIZ, "malha"))
import confere_malha
import gera_geometria
import quadrantes_superficie

SEPARADOR = "__"
SUFIXO_COBERTURA = "cobertura"
EPS = 1e-9


def e_classe_b(patch):
    """Cobertura: ``<grupo>__cobertura`` ou patch sem dono (sem ``__``)."""
    if not patch.startswith("casa_"):
        return False
    if SEPARADOR not in patch:
        return True
    return patch.partition(SEPARADOR)[2] == SUFIXO_COBERTURA


def mede(caso):
    pm = os.path.join(caso, "constant", "polyMesh")
    pontos = confere_malha.le_pontos(pm)
    faces = confere_malha.le_todas_as_faces(pm)
    parametros = gera_geometria.le_parametros()
    casas = gera_geometria.le_casas()
    dimensoes = gera_geometria.dimensoes(parametros)
    linhas = []
    for patch, inicio, quantidade in confere_malha.le_boundary(pm):
        if not quantidade or not e_classe_b(patch):
            continue
        nome = patch.split("_")[1]
        geo = gera_geometria.casa_geometria(
            nome, casas[nome], parametros, dimensoes)
        total = cavalo = 0.0
        n_cavalo = 0
        for face in faces[inicio:inicio + quantidade]:
            area, _ = confere_malha.area_e_momento(pontos, face)
            fracoes = quadrantes_superficie.fracoes(
                [pontos[i] for i in face], geo["xm"],
                (geo["ya"] + geo["yb"]) / 2.0)
            total += area
            if max(fracoes) < 1.0 - EPS:
                cavalo += area
                n_cavalo += 1
        linhas.append((patch, quantidade, total, n_cavalo, cavalo))
    return linhas


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    linhas = mede(os.path.abspath(argv[1]))
    for patch, n, total, nc, cavalo in linhas:
        print("{:46s} {:4d} faces {:8.2f} m2 | a cavalo {:3d} faces {:7.2f} m2 "
              "({:5.1f} %)".format(patch, n, total, nc, cavalo, 100.0 * cavalo / total))
    n = sum(l[1] for l in linhas)
    total = sum(l[2] for l in linhas)
    nc = sum(l[3] for l in linhas)
    cavalo = sum(l[4] for l in linhas)
    print("TOTAL {} faces {:.1f} m2 | a cavalo {} faces {:.1f} m2 ({:.2f} %)".format(
        n, total, nc, cavalo, 100.0 * cavalo / total))


if __name__ == "__main__":
    main(sys.argv)

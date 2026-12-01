#!/usr/bin/env python3
"""Gera a referencia de geometria que o teste C++ compara com o Python.

Roda o oraculo (geometria/quadrantes_superficie.py) sobre casos sinteticos e
sobre faces reais da rodada D93 e grava, em texto, entradas e saidas.

Formato, uma linha por caso:
  ok   <nome> <xc> <yc> <n> <x y z>*n <f0> <f1> <f2> <f3> <area_triangulada>
  erro <nome> <xc> <yc> <n> <x y z>*n
Uso: python3 gera_referencia_geometria_cpp.py [diretorio_comms_casasCoupled]
"""
import math
import os
import random
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
sys.path.insert(0, os.path.join(RAIZ, "termica"))
import quadrantes_superficie as quad
import external_coupled_quadrantes as ecq
import gera_geometria

SAIDA = os.path.join(RAIZ, "microclimaQuarteiraoCpp", "testes", "dados",
                     "referencia_geometria.txt")
COMMS = os.path.join(RAIZ, "workspace", "D93_quadrantes_24h_preparado",
                     "comms", "casasCoupled")
PASSO_AMOSTRA_REAL = 4


def linha(nome, vertices, xc, yc):
    cab = "%s %.17g %.17g %d %s" % (
        nome, xc, yc, len(vertices),
        " ".join("%.17g" % x for p in vertices for x in p))
    try:
        f = quad.fracoes(vertices, xc, yc)
        a = sum(quad.area(t) for t in quad.triangula(vertices))
    except ValueError:
        return "erro " + cab
    return "ok " + cab + " " + " ".join("%.17g" % x for x in f) + \
        " %.17g" % a


def sinteticos():
    casos = [
        ("quadrado", [(0, 0, 0), (2, 0, 0), (2, 2, 0), (0, 2, 0)], 1, 1),
        ("parede_xz", [(0, 0, 0), (2, 0, 0), (2, 0, 2), (0, 0, 2)], 0.5, 1),
        ("inclinada", [(0, 0, 0), (2, 0, 2), (2, 2, 2), (0, 2, 0)], 1, 1),
        ("L", [(0, 0, 0), (2, 0, 0), (2, 1, 0), (1, 1, 0), (1, 2, 0),
               (0, 2, 0)], 1, 1),
        ("L_horario", [(0, 2, 0), (1, 2, 0), (1, 1, 0), (2, 1, 0),
                       (2, 0, 0), (0, 0, 0)], 1, 1),
        ("coincide_corte", [(1, 0, 0), (1, 2, 0), (1, 0, 2)], 1, 1),
        ("degenerada", [(0, 0, 0), (1, 0, 0), (2, 0, 0)], 1, 1),
        ("fora_dos_quadrantes", [(5, 5, 0), (6, 5, 0), (6, 6, 0)], 0, 0),
        ("vertice_no_corte", [(0, 0, 0), (2, 0, 0), (2, 1, 0), (1, 2, 0),
                              (0, 1, 0)], 1, 1),
    ]
    rng = random.Random(20261201)
    for i in range(40):
        n = rng.randint(3, 9)
        angulos = sorted(rng.uniform(0, 2 * math.pi) for _ in range(n))
        raios = [rng.uniform(0.5, 3.0) for _ in range(n)]
        plano = [[rng.uniform(-1, 1) for _ in range(3)] for _ in range(2)]
        vert = [tuple(
            10 * j + raio * (math.cos(ang) * plano[0][j] +
                             math.sin(ang) * plano[1][j])
            for j in range(3)) for ang, raio in zip(angulos, raios)]
        if i % 2:
            vert.reverse()
        casos.append(("aleatorio_%02d" % i, vert,
                      rng.uniform(5, 15), rng.uniform(15, 25)))
    return casos


def reais(diretorio):
    pontos = ecq.le_geometria(os.path.join(diretorio, "patchPoints"), True)
    faces = ecq.le_geometria(os.path.join(diretorio, "patchFaces"), False)
    parametros = gera_geometria.le_parametros()
    casas = gera_geometria.le_casas()
    dimensoes = gera_geometria.dimensoes(parametros)
    saida = []
    for patch in sorted(faces):
        nome = patch.split("_")[1]
        geo = gera_geometria.casa_geometria(
            nome, casas[nome], parametros, dimensoes)
        yc = (geo["ya"] + geo["yb"]) / 2.0
        for k, face in enumerate(faces[patch]):
            if len(face) == 4 and k % PASSO_AMOSTRA_REAL:
                continue
            vertices = [pontos[patch][i] for i in face]
            saida.append(("%s#%d" % (patch, k), vertices, geo["xm"], yc))
    return saida


def main():
    diretorio = sys.argv[1] if len(sys.argv) > 1 else COMMS
    casos = sinteticos() + reais(diretorio)
    os.makedirs(os.path.dirname(SAIDA), exist_ok=True)
    with open(SAIDA, "w") as arq:
        for nome, vert, xc, yc in casos:
            arq.write(linha(nome, vert, xc, yc) + "\n")
    print("%d casos em %s" % (len(casos), SAIDA))


if __name__ == "__main__":
    main()

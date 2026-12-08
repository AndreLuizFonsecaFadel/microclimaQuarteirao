#!/usr/bin/env python3
"""Inventaria entidades OCC de um BREP no Gmsh fornecido pelo SALOME.

Uso (sempre no ambiente SALOME)::

    salome shell -- python3 inventaria_brep_gmsh.py entrada.brep saida.json

O arquivo resultante e apenas evidencia da importacao CAD: nao gera nem
altera malha ou caso OpenFOAM.
"""
from __future__ import print_function

import json
import os
import sys

GMSH_PYTHON = os.environ.get(
    "GMSH_PYTHON",
    "/nethome/dados/chave/br79/OpenFOAM/SALOME-9.14.0/BINARIES-CO7/gmsh/lib")
if GMSH_PYTHON not in sys.path:
    sys.path.insert(0, GMSH_PYTHON)
import gmsh


def arredonda(valores):
    return [round(valor, 9) for valor in valores]


if len(sys.argv) != 3:
    raise SystemExit("uso: inventaria_brep_gmsh.py entrada.brep saida.json")
entrada, saida = sys.argv[1:]
if not os.path.isfile(entrada):
    raise RuntimeError("BREP inexistente: " + entrada)
if os.path.exists(saida):
    raise RuntimeError("nao sobrescrevo inventario existente: " + saida)

gmsh.initialize()
try:
    gmsh.model.add("d93_brep_salome")
    gmsh.merge(entrada)
    gmsh.model.occ.synchronize()
    entidades = []
    for dimensao, etiqueta in gmsh.model.getEntities():
        caixa = gmsh.model.getBoundingBox(dimensao, etiqueta)
        try:
            centro = gmsh.model.occ.getCenterOfMass(dimensao, etiqueta)
        except Exception:
            centro = ((caixa[0] + caixa[3]) / 2.0,
                      (caixa[1] + caixa[4]) / 2.0,
                      (caixa[2] + caixa[5]) / 2.0)
        entidades.append({
            "dimensao": dimensao,
            "tag_gmsh": etiqueta,
            "bounding_box_m": arredonda(caixa),
            "centro_m": arredonda(centro),
        })
    resumo = {}
    for entidade in entidades:
        chave = str(entidade["dimensao"])
        resumo[chave] = resumo.get(chave, 0) + 1
    with open(saida, "w") as arquivo:
        json.dump({
            "origem_brep": os.path.abspath(entrada),
            "gmsh": gmsh.option.getString("General.Version"),
            "entidades_por_dimensao": resumo,
            "entidades": entidades,
        }, arquivo, indent=2, sort_keys=True)
        arquivo.write("\n")
    print("inventario Gmsh escrito: {}".format(saida))
    print("entidades por dimensao: {}".format(resumo))
finally:
    gmsh.finalize()

#!/usr/bin/env python3
"""Confere que uma polyMesh ASCII contem somente celulas tetraedricas.

Uso: verifica_tetra.py CAMINHO/constant/polyMesh
"""
from __future__ import print_function

import json
import os
import re
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(RAIZ, "malha"))
import confere_malha


def le_lista_inteiros(caminho):
    with open(caminho) as arquivo:
        texto = arquivo.read()
    inicio = texto.index("\n(") + 2
    fim = texto.rfind("\n)")
    if fim < inicio:
        raise ValueError("lista OpenFOAM invalida: " + caminho)
    return [int(valor) for valor in re.findall(r"(?m)^\s*(\d+)\s*$", texto[inicio:fim])]


def confere(poly_mesh):
    faces = confere_malha.le_todas_as_faces(poly_mesh)
    owner = le_lista_inteiros(os.path.join(poly_mesh, "owner"))
    neighbour = le_lista_inteiros(os.path.join(poly_mesh, "neighbour"))
    if len(faces) != len(owner):
        raise ValueError("faces e owner tem comprimentos distintos")
    if len(neighbour) > len(owner):
        raise ValueError("neighbour maior que owner")
    if not owner:
        raise ValueError("malha sem faces")
    ncells = max(owner + neighbour) + 1
    por_celula = [0] * ncells
    for celula in owner:
        por_celula[celula] += 1
    for celula in neighbour:
        por_celula[celula] += 1
    nao_triangulares = sum(1 for face in faces if len(face) != 3)
    nao_tetra = sum(1 for quantidade in por_celula if quantidade != 4)
    resultado = {
        "celulas": ncells,
        "faces": len(faces),
        "faces_nao_triangulares": nao_triangulares,
        "celulas_com_numero_de_faces_diferente_de_4": nao_tetra,
        "somente_tetraedros": nao_triangulares == 0 and nao_tetra == 0
    }
    if not resultado["somente_tetraedros"]:
        raise ValueError(json.dumps(resultado, sort_keys=True))
    return resultado


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    print(json.dumps(confere(argv[1]), indent=2, sort_keys=True))


if __name__ == "__main__":
    main(sys.argv)

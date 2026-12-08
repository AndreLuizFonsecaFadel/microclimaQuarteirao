"""Entrada batch do SALOME para o gate tetra minimo.

Execute com SALOME disponivel e a variavel SALOME_UNV apontando para um
destino novo: SALOME_UNV=... salome -t gera_malha_tetra_minima.py.
O cubo de ar de 2 m tem seis grupos de fronteira. Somente
salome_parede_teste entra no contrato termico minimo; os demais verificam que
o conversor preserva tambem fronteiras nao termicas.
"""
from __future__ import print_function

import os

import salome
salome.salome_init()

from salome.geom import geomBuilder
from salome.smesh import smeshBuilder
import SMESH


DESTINO = os.environ.get("SALOME_UNV")
if not DESTINO:
    raise RuntimeError("defina SALOME_UNV para o arquivo UNV de destino")
if os.path.exists(DESTINO):
    raise RuntimeError("destino UNV ja existe: " + DESTINO)


geompy = geomBuilder.New()
dominio = geompy.MakeBoxDXDYDZ(2.0, 2.0, 2.0)
geompy.addToStudy(dominio, "dominio_tetra_minimo")


def grupo_face(nome, ponto):
    """Cria um grupo geometrico de uma face identificada por ponto interno."""
    vertice = geompy.MakeVertex(ponto[0], ponto[1], ponto[2])
    face = geompy.GetFaceNearPoint(dominio, vertice)
    grupo = geompy.CreateGroup(dominio, geompy.ShapeType["FACE"])
    geompy.AddObject(grupo, geompy.GetSubShapeID(dominio, face))
    geompy.addToStudyInFather(dominio, grupo, nome)
    return grupo


grupos = [
    ("salome_solo", (1.0, 1.0, 0.0)),
    ("salome_topo", (1.0, 1.0, 2.0)),
    ("salome_entrada", (1.0, 0.0, 1.0)),
    ("salome_saida", (1.0, 2.0, 1.0)),
    ("salome_lateral_oeste", (0.0, 1.0, 1.0)),
    ("salome_parede_teste", (2.0, 1.0, 1.0)),
]

smesh = smeshBuilder.New()
malha = smesh.Mesh(dominio, "malha_tetra_minima")
# NETGEN_1D2D3D fornece de uma vez as hipoteses 1D, 2D e 3D. A combinacao
# explicita Segment + Triangle + Tetrahedron deixava a hipotese 1D sem
# parametro no SALOME 9.14 e a malha nao era calculada.
tetra = malha.Tetrahedron(algo=smeshBuilder.NETGEN_1D2D3D)
parametros = tetra.Parameters()
parametros.SetMaxSize(1.0)
parametros.SetMinSize(0.5)
parametros.SetSecondOrder(0)
parametros.SetOptimize(1)
if not malha.Compute():
    raise RuntimeError("SALOME nao gerou a malha tetra minima")
for nome, ponto in grupos:
    malha.GroupOnGeom(grupo_face(nome, ponto), nome, SMESH.FACE)
malha.ExportUNV(DESTINO)
if not os.path.isfile(DESTINO):
    raise RuntimeError("SALOME nao exportou UNV: " + DESTINO)
print("UNV gerado: " + DESTINO)

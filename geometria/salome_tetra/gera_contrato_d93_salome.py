"""Gera o contrato SALOME D93 a partir da topologia canônica D93.

Fonte declarada: ``workspace/D93_quadrantes_24h_preparado/caso_quadrantes.json``.
Nao copia o caso nem sua malha: reutiliza somente IDs estaveis, conectividade,
papel e o nome logico de cada patch. Para a variante, cada vinculo recebe o
grupo fisico SALOME homonimo; a area e medida posteriormente da polyMesh.
"""
from __future__ import print_function

import json
import os
import sys

DESTINO = os.environ.get("SALOME_CONTRATO")
if not DESTINO:
    raise RuntimeError("defina SALOME_CONTRATO para destino novo")
if os.path.exists(DESTINO):
    raise RuntimeError("destino de contrato ja existe: " + DESTINO)

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(RAIZ, "microclimaQuarteiraoCpp", "execucao"))
import extrai_inventario_semantico as inventario
import valida_rede_multizona as valida

REFERENCIA = os.path.join(RAIZ, "workspace", "D93_quadrantes_24h_preparado")
documento = inventario.manifesto_d93(REFERENCIA)
documento["id"] = "rede:d93-salome-tetra"
documento["origem_malha"] = "SALOME-OpenFOAM"
for entidade in documento["entidades"]:
    for vinculo in entidade.get("vinculos_malha", []):
        vinculo["grupo_fisico_salome"] = vinculo["patch_openfoam"]
valida.valida(documento)
with open(DESTINO, "w") as arquivo:
    json.dump(documento, arquivo, indent=2, sort_keys=True)
    arquivo.write("\n")
print("contrato SALOME D93 gerado: " + DESTINO)

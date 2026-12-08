#!/usr/bin/env python3
"""Gera uma malha volumetrica D93 no Gmsh do ambiente SALOME.

O BREP e produzido pelo SALOME e permanece a unica origem geometrica. Este
estagio produz deliberadamente um MSH2 intermediario: as janelas compartilham
superficies CAD com fachadas e recebem os grupos fisicos semanticos em um
estagio posterior, pela classificacao dos elementos de fronteira.

Uso::

    salome shell -- python3 gera_malha_d93_gmsh.py entrada.brep saida.msh
"""
from __future__ import print_function

import os
import sys

GMSH_PYTHON = os.environ.get(
    "GMSH_PYTHON",
    "/nethome/dados/chave/br79/OpenFOAM/SALOME-9.14.0/BINARIES-CO7/gmsh/lib")
if GMSH_PYTHON not in sys.path:
    sys.path.insert(0, GMSH_PYTHON)
import gmsh


if len(sys.argv) != 3:
    raise SystemExit("uso: gera_malha_d93_gmsh.py entrada.brep saida.msh")
entrada, saida = sys.argv[1:]
if not os.path.isfile(entrada):
    raise RuntimeError("BREP inexistente: " + entrada)
if os.path.exists(saida):
    raise RuntimeError("nao sobrescrevo MSH existente: " + saida)
fator_tamanho = float(os.environ.get("GMSH_SIZE_FACTOR", "1.0"))
if fator_tamanho <= 0.0:
    raise RuntimeError("GMSH_SIZE_FACTOR deve ser positivo")

gmsh.initialize()
try:
    gmsh.model.add("d93_salome_gmsh")
    gmsh.merge(entrada)
    gmsh.model.occ.synchronize()
    volumes = [tag for dim, tag in gmsh.model.getEntities(3) if dim == 3]
    if len(volumes) != 1:
        raise RuntimeError("esperado um volume de ar, obtidos {}".format(len(volumes)))
    superficies = [tag for dim, tag in gmsh.model.getEntities(2) if dim == 2]
    if len(superficies) < 29:
        raise RuntimeError("esperadas ao menos 29 superficies BREP, obtidas {}".format(len(superficies)))

    # Superficies 1--6 sao caixa externa; as restantes formam os obstaculos
    # D93. Quando as janelas foram impressas no CAD, elas tambem aparecem
    # como superficies independentes nessa lista.
    # A funcao de tamanho e medida da distancia real as fachadas/coberturas,
    # sem caixas internas artificiais. 1 m junto aos edificios, elevando de
    # forma continua a 8 m a 20 m deles, e o análogo da intencao de refino
    # graduado do snappyHexMesh (nao uma equivalencia elemento a elemento).
    casas = superficies[6:]
    distancia = gmsh.model.mesh.field.add("Distance")
    gmsh.model.mesh.field.setNumbers(distancia, "FacesList", casas)
    tamanho = gmsh.model.mesh.field.add("Threshold")
    gmsh.model.mesh.field.setNumber(tamanho, "InField", distancia)
    gmsh.model.mesh.field.setNumber(tamanho, "SizeMin", 1.0 * fator_tamanho)
    gmsh.model.mesh.field.setNumber(tamanho, "SizeMax", 8.0 * fator_tamanho)
    gmsh.model.mesh.field.setNumber(tamanho, "DistMin", 0.0)
    gmsh.model.mesh.field.setNumber(tamanho, "DistMax", 20.0)
    gmsh.model.mesh.field.setAsBackgroundMesh(tamanho)

    gmsh.model.addPhysicalGroup(3, volumes, 1)
    gmsh.model.setPhysicalName(3, 1, "ar_externo")
    for indice, superficie in enumerate(superficies, 1):
        gmsh.model.addPhysicalGroup(2, [superficie], indice)
        gmsh.model.setPhysicalName(2, indice, "cad_superficie_{:02d}".format(indice))

    gmsh.option.setNumber("Mesh.MshFileVersion", 2.2)
    gmsh.option.setNumber("Mesh.Binary", 0)
    gmsh.option.setNumber("Mesh.Algorithm", 6)
    gmsh.option.setNumber("Mesh.Algorithm3D", 1)
    gmsh.option.setNumber("Mesh.CharacteristicLengthMin", 0.5 * fator_tamanho)
    gmsh.option.setNumber("Mesh.CharacteristicLengthMax", 8.0 * fator_tamanho)
    gmsh.option.setNumber("Mesh.Optimize", 1)
    gmsh.option.setNumber("Mesh.OptimizeNetgen", 1)
    gmsh.option.setNumber("Mesh.Smoothing", 10)
    gmsh.model.mesh.generate(3)
    gmsh.write(saida)
    tipos, etiquetas, nos = gmsh.model.mesh.getElements(3)
    contagem = dict((str(tipo), len(lista) // gmsh.model.mesh.getElementProperties(tipo)[3])
                    for tipo, lista in zip(tipos, nos))
    print("MSH D93 gerado: {}".format(saida))
    print("fator de tamanho Gmsh: {}".format(fator_tamanho))
    print("tipos volumetricos Gmsh: {}".format(contagem))
finally:
    gmsh.finalize()

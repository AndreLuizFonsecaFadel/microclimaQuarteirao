#!/usr/bin/env python3
"""Exporta em STL as faces CAD D93 para uso do snappyHexMesh.

Uso::

  SALOME_BREP=entrada.brep SALOME_STL_DIR=destino salome -t $0

Cada STL e um grupo fisico semantico de edificio. As faces sao tiradas do
BREP, nao de uma malha OpenFOAM nem de indices de entidades OCC.
"""
from __future__ import print_function
import json
import os
import sys

import salome
salome.salome_init()
from salome.geom import geomBuilder

BREP = os.environ.get("SALOME_BREP")
DESTINO = os.environ.get("SALOME_STL_DIR")
if not BREP or not os.path.isfile(BREP):
    raise RuntimeError("defina SALOME_BREP para um BREP existente")
if not DESTINO or os.path.exists(DESTINO):
    raise RuntimeError("SALOME_STL_DIR deve ser um destino inexistente")

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
import gera_geometria as gg
import gera_janelas_piloto as jp


def perto(a, b, tolerancia=1.0e-6):
    return abs(a - b) <= tolerancia


def dentro(a, minimo, maximo, tolerancia=1.0e-6):
    return minimo - tolerancia <= a <= maximo + tolerancia


p = gg.le_parametros()
d = gg.dimensoes(p)
info = gg.le_casas()
casas = dict((nome, gg.casa_geometria(nome, info[nome], p, d)) for nome in "ABCD")
janelas = jp.janelas(jp.configura())
CUMEEIRA_LARGURA = float(os.environ.get("SALOME_CUMEEIRA_LARGURA", "0"))


def patch_da_casa(x, y, z):
    for nome in "ABCD":
        casa = casas[nome]
        meia = 0.5 * CUMEEIRA_LARGURA
        teto = casa["h"] + casa["r"] * (1.0 - max(abs(x - casa["xm"]), meia) / casa["sv"])
        orientacao = None
        if perto(x, casa["x0"]) and dentro(y, casa["ya"], casa["yb"]) and dentro(z, 0.0, casa["h"]): orientacao = "oeste"
        elif perto(x, casa["x1"]) and dentro(y, casa["ya"], casa["yb"]) and dentro(z, 0.0, casa["h"]): orientacao = "leste"
        elif perto(y, casa["ya"]) and dentro(x, casa["x0"], casa["x1"]) and dentro(z, 0.0, teto): orientacao = "sul"
        elif perto(y, casa["yb"]) and dentro(x, casa["x0"], casa["x1"]) and dentro(z, 0.0, teto): orientacao = "norte"
        if orientacao:
            for grupo, janela in janelas.items():
                if janela["casa"] == nome and janela["orientacao"] == orientacao:
                    for minimo, maximo in janela["caixas_m"]:
                        if dentro(x, minimo[0], maximo[0]) and dentro(y, minimo[1], maximo[1]) and dentro(z, minimo[2], maximo[2]): return grupo
            piso = ("_terreo" if z < p["pe_direito_m"] + p["espessura_laje_m"] else "_superior") if nome == "C" else ""
            return "casa_{}_parede_{}{}".format(nome, orientacao, piso)
        if casa["cobertura"] == "laje_exposta":
            if perto(z, casa["h"]) and dentro(x, casa["x0"], casa["x1"]) and dentro(y, casa["ya"], casa["yb"]): return "casa_{}_laje_cobertura".format(nome)
        elif dentro(x, casa["x0"], casa["x1"]) and dentro(y, casa["ya"], casa["yb"]) and perto(z, teto, 2.0e-6):
            if meia and abs(x - casa["xm"]) <= meia + 2.0e-6:
                return "casa_{}_telhado_cumeeira".format(nome)
            return "casa_{}_telhado_{}".format(nome, "oeste" if x < casa["xm"] else "leste")
    return None


esperados = set(janelas)
for nome in "ABCD":
    esperados.update("casa_{}_parede_{}{}".format(nome, ori, sufixo)
                     for ori in ("oeste", "leste", "sul", "norte")
                     for sufixo in (("_terreo", "_superior") if nome == "C" else ("",)))
    if casas[nome]["cobertura"] == "laje_exposta": esperados.add("casa_{}_laje_cobertura".format(nome))
    else:
        esperados.update(["casa_{}_telhado_oeste".format(nome), "casa_{}_telhado_leste".format(nome)])
        if CUMEEIRA_LARGURA: esperados.add("casa_{}_telhado_cumeeira".format(nome))

geompy = geomBuilder.New()
fluido = geompy.ImportBREP(BREP)
grupos = dict((nome, []) for nome in esperados)
for face in geompy.SubShapeAll(fluido, geompy.ShapeType["FACE"]):
    x, y, z = geompy.PointCoordinates(geompy.MakeCDG(face))
    nome = patch_da_casa(x, y, z)
    if nome is not None:
        grupos[nome].append(face)
ausentes = sorted(nome for nome in esperados if not grupos[nome])
if ausentes:
    raise RuntimeError("grupos CAD sem faces: " + ", ".join(ausentes))
os.makedirs(DESTINO)
manifesto = []
for nome in sorted(grupos):
    saida = os.path.join(DESTINO, nome + ".stl")
    # Deflexao absoluta de 1 mm: triangulacao da mesma face CAD para os dois
    # malhadores, sem empregar a polyMesh Gmsh como geometria de entrada.
    geompy.ExportSTL(geompy.MakeCompound(grupos[nome]), saida, 0.001, False)
    if not os.path.isfile(saida):
        raise RuntimeError("SALOME nao exportou STL: " + saida)
    manifesto.append({"grupo_fisico_salome": nome, "patch_openfoam": nome,
                      "arquivo_stl": os.path.basename(saida),
                      "faces_cad": len(grupos[nome])})
# O snappyHexMesh recebe cada cobertura inclinada como uma unica triSurface
# soldada: isto preserva a conectividade nas mudancas de inclinacao. Os grupos
# semanticos continuam no manifesto; a separacao em patches e feita depois na
# polyMesh por normal.
for casa in "ABC":
    componentes = (grupos["casa_{}_telhado_leste".format(casa)] +
                   grupos["casa_{}_telhado_oeste".format(casa)])
    nome_cumeeira = "casa_{}_telhado_cumeeira".format(casa)
    if nome_cumeeira in grupos:
        componentes += grupos[nome_cumeeira]
    telhado = geompy.MakeCompound(componentes)
    saida_telhado = os.path.join(DESTINO, "casa_{}_telhado_unificado.stl".format(casa))
    geompy.ExportSTL(telhado, saida_telhado, 0.001, False)
    if not os.path.isfile(saida_telhado):
        raise RuntimeError("SALOME nao exportou telhado {} unificado".format(casa))
with open(os.path.join(DESTINO, "manifesto_superficies_salome.json"), "w") as arquivo:
    json.dump({"origem_brep": os.path.abspath(BREP), "superficies": manifesto}, arquivo,
              indent=2, sort_keys=True)
    arquivo.write("\n")
print("STLs semanticos D93 exportados: {} grupos em {}".format(len(manifesto), DESTINO))

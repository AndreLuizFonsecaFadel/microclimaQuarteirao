"""Malha o ar externo E4 com Gmsh usando as superficies identificadas no CAD.

Uso no ambiente SALOME: python3 gera_gmsh_externo.py AR.brep SAIDA.msh FATOR
GMSH_PYTHON pode indicar o diretorio do modulo gmsh da instalacao utilizada.
"""
import hashlib
import json
import os
import sys

if len(sys.argv) != 4:
    raise SystemExit("uso: gera_gmsh_externo.py AR.brep SAIDA.msh FATOR")
brep, saida, fator_texto = sys.argv[1:]
fator = float(fator_texto)
if not os.path.isfile(brep) or os.path.exists(saida) or fator <= 0:
    raise RuntimeError("BREP inexistente, saida existente ou fator invalido")
if os.environ.get("GMSH_PYTHON"):
    sys.path.insert(0, os.environ["GMSH_PYTHON"])
import gmsh

raiz = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
with open(os.path.join(raiz, "geometria", "cad_salome_e4", "artefatos",
                       "inventario_estrutural.json")) as f:
    inventario = json.load(f)
with open(os.path.join(raiz, "geometria", "cad_salome_e4", "artefatos",
                       "e4_casas_cad.brep"), "rb") as f:
    if hashlib.sha256(f.read()).hexdigest() != inventario["brep"]["sha256"]:
        raise RuntimeError("BREP original nao corresponde ao inventario")
with open(os.path.join(raiz, "geometria", "manifestos",
                       "E4_salome_cumeeira1m.json")) as f:
    contrato = json.load(f)
esperados = {v["grupo_fisico_salome"] for e in contrato["entidades"]
             for v in e.get("vinculos_malha", [])
             if v["grupo_fisico_salome"].startswith("casa_")}
assinaturas = []
for entidade in inventario["entidades"]:
    nome = entidade.get("grupo_fisico_salome")
    if nome and nome.startswith("casa_"):
        for face in entidade["faces"]:
            assinaturas.append((nome, face))


def igual(a, b):
    return abs(a - b) <= 1e-6 * max(1.0, abs(a), abs(b))


gmsh.initialize()
try:
    gmsh.option.setNumber("General.NumThreads", 1)
    gmsh.model.add("e4_ar_externo")
    gmsh.merge(brep)
    gmsh.model.occ.synchronize()
    volumes = [tag for dim, tag in gmsh.model.getEntities(3)]
    if len(volumes) != 1:
        raise RuntimeError("esperado um unico volume exterior")
    esperados_volume = [v for v in inventario["volumes"] if v["rotulo"] == "fluido"]
    if len(esperados_volume) != 1:
        raise RuntimeError("inventario deve conter exatamente um volume de ar externo")
    volume = esperados_volume[0]
    caixa = gmsh.model.getBoundingBox(3, volumes[0])
    bbox = (caixa[0], caixa[3], caixa[1], caixa[4], caixa[2], caixa[5])
    if not (igual(gmsh.model.occ.getMass(3, volumes[0]), volume["volume_m3"])
            and all(igual(a, b) for a, b in zip(
                gmsh.model.occ.getCenterOfMass(3, volumes[0]), volume["cdg"]))
            and all(igual(a, b) for a, b in zip(bbox, volume["bbox"]))):
        raise RuntimeError("volume de entrada nao corresponde ao ar externo CAD")
    superficies = [tag for dim, tag in gmsh.model.getEntities(2)]
    casas = []
    grupos_encontrados = set()
    for tag in superficies:
        centro = gmsh.model.occ.getCenterOfMass(2, tag)
        area = gmsh.model.occ.getMass(2, tag)
        bb = gmsh.model.getBoundingBox(2, tag)
        caixa = (bb[0], bb[3], bb[1], bb[4], bb[2], bb[5])
        nomes = [nome for nome, face in assinaturas if igual(area, face["area"])
                 and all(igual(a, b) for a, b in zip(centro, face["cdg"]))
                 and all(igual(a, b) for a, b in zip(caixa, face["bbox"]))]
        if len(nomes) > 1:
            raise RuntimeError("assinatura de superficie ambigua: " + str(nomes))
        if nomes:
            casas.append(tag)
            grupos_encontrados.add(nomes[0])
    if grupos_encontrados != esperados:
        raise RuntimeError("grupos CAD divergentes: faltam {}; extras {}".format(
            sorted(esperados - grupos_encontrados),
            sorted(grupos_encontrados - esperados)))
    distancia = gmsh.model.mesh.field.add("Distance")
    gmsh.model.mesh.field.setNumbers(distancia, "FacesList", casas)
    tamanho = gmsh.model.mesh.field.add("Threshold")
    gmsh.model.mesh.field.setNumber(tamanho, "InField", distancia)
    gmsh.model.mesh.field.setNumber(tamanho, "SizeMin", fator)
    gmsh.model.mesh.field.setNumber(tamanho, "SizeMax", 8.0 * fator)
    gmsh.model.mesh.field.setNumber(tamanho, "DistMin", 0.0)
    gmsh.model.mesh.field.setNumber(tamanho, "DistMax", 20.0)
    gmsh.model.mesh.field.setAsBackgroundMesh(tamanho)
    gmsh.model.addPhysicalGroup(3, volumes, 1)
    gmsh.model.setPhysicalName(3, 1, "ar_externo")
    for indice, superficie in enumerate(superficies, 1):
        gmsh.model.addPhysicalGroup(2, [superficie], indice)
        gmsh.model.setPhysicalName(2, indice, "cad_superficie_{:03d}".format(indice))
    for chave, valor in (("Mesh.MshFileVersion", 2.2), ("Mesh.Binary", 0),
                         ("Mesh.Algorithm", 6), ("Mesh.Algorithm3D", 10),
                         ("Mesh.CharacteristicLengthMin", 0.5 * fator),
                         ("Mesh.CharacteristicLengthMax", 8.0 * fator),
                         ("Mesh.Optimize", 1), ("Mesh.OptimizeNetgen", 1),
                         ("Mesh.Smoothing", 10)):
        gmsh.option.setNumber(chave, valor)
    gmsh.model.mesh.generate(3)
    gmsh.model.mesh.optimize("Netgen")
    gmsh.write(saida)
    tipos, etiquetas, nos = gmsh.model.mesh.getElements(3)
    contagem = {str(tipo): len(lista) // gmsh.model.mesh.getElementProperties(tipo)[3]
                for tipo, lista in zip(tipos, nos)}
    print("Gmsh HXT: fator {}, {} superficies de casas, elementos {}".format(
        fator, len(casas), contagem))
finally:
    gmsh.finalize()

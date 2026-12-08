"""Exporta as faces externas com os nomes medidos no inventario CAD E4.

SALOME_E4_AR e SALOME_E4_STL indicam o BREP extraido e a pasta nova de saida.
"""
import hashlib
import json
import os

import salome
salome.salome_init()
from salome.geom import geomBuilder

raiz = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
cad = os.path.join(raiz, "geometria", "cad_salome_e4", "artefatos")
with open(os.path.join(cad, "inventario_estrutural.json")) as f:
    inventario = json.load(f)
with open(os.path.join(raiz, "geometria", "manifestos", "E4_salome_cumeeira1m.json")) as f:
    contrato = json.load(f)
brep = os.environ.get("SALOME_E4_AR")
destino = os.environ.get("SALOME_E4_STL")
if not brep or not os.path.isfile(brep) or not destino or os.path.exists(destino):
    raise RuntimeError("SALOME_E4_AR deve existir e SALOME_E4_STL deve ser novo")
with open(os.path.join(cad, "e4_casas_cad.brep"), "rb") as f:
    if hashlib.sha256(f.read()).hexdigest() != inventario["brep"]["sha256"]:
        raise RuntimeError("BREP original nao corresponde ao inventario")

esperados = {}
for entidade in contrato["entidades"]:
    for vinculo in entidade.get("vinculos_malha", []):
        nome = vinculo["patch_openfoam"]
        if nome.startswith("casa_"):
            if vinculo["grupo_fisico_salome"] != nome or nome in esperados:
                raise RuntimeError("mapeamento externo ambiguo: " + nome)
            esperados[nome] = entidade["id"]

assinaturas = []
for entidade in inventario["entidades"] + inventario["grupos_auxiliares"]:
    for face in entidade.get("faces", []):
        assinaturas.append((entidade.get("grupo_fisico_salome"), face))


def igual(a, b):
    return abs(a - b) <= 1e-6 * max(1.0, abs(a), abs(b))


geom = geomBuilder.New()
ar = geom.ImportBREP(brep)
if not geom.CheckShape(ar) or len(geom.SubShapeAll(ar, geom.ShapeType["SOLID"])) != 1:
    raise RuntimeError("ar externo nao e um unico solido CAD valido")
volumes_externos = [v for v in inventario["volumes"] if v["rotulo"] == "fluido"]
if len(volumes_externos) != 1:
    raise RuntimeError("inventario deve conter exatamente um volume de ar externo")
volume = volumes_externos[0]
if not (igual(geom.BasicProperties(ar)[2], volume["volume_m3"])
        and all(igual(a, b) for a, b in zip(
            geom.PointCoordinates(geom.MakeCDG(ar)), volume["cdg"]))
        and all(igual(a, b) for a, b in zip(
            geom.BoundingBox(ar, True), volume["bbox"]))):
    raise RuntimeError("ar externo nao corresponde ao volume do inventario CAD")
grupos = {nome: [] for nome in esperados}
sem_correspondencia = []
for face in geom.SubShapeAll(ar, geom.ShapeType["FACE"]):
    cdg = geom.PointCoordinates(geom.MakeCDG(face))
    area = geom.BasicProperties(face)[1]
    caixa = geom.BoundingBox(face, True)
    correspondencias = [
        nome for nome, dado in assinaturas
        if igual(area, dado["area"])
        and all(igual(a, b) for a, b in zip(cdg, dado["cdg"]))
        and all(igual(a, b) for a, b in zip(caixa, dado["bbox"]))
    ]
    if len(correspondencias) != 1:
        sem_correspondencia.append((cdg, area, correspondencias))
    elif correspondencias[0] in grupos:
        grupos[correspondencias[0]].append(face)
if sem_correspondencia:
    raise RuntimeError("faces sem correspondencia CAD unica: " + str(sem_correspondencia[:5]))
vazios = sorted(nome for nome, faces in grupos.items() if not faces)
if vazios:
    raise RuntimeError("grupos externos sem faces: " + ", ".join(vazios))
os.makedirs(destino)
superficies = []
for nome in sorted(grupos):
    caminho = os.path.join(destino, nome + ".stl")
    geom.ExportSTL(geom.MakeCompound(grupos[nome]), caminho, 0.001, False)
    if not os.path.isfile(caminho):
        raise RuntimeError("STL nao exportado: " + caminho)
    superficies.append({
        "id_estavel": esperados[nome], "grupo_fisico_salome": nome,
        "patch_openfoam": nome, "arquivo_stl": nome + ".stl",
        "faces_cad": len(grupos[nome]),
        "area_cad_m2": sum(geom.BasicProperties(f)[1] for f in grupos[nome]),
    })
for casa in "ABC":
    nomes = ["casa_{}_telhado_{}".format(casa, lado) for lado in ("leste", "oeste", "cumeeira")]
    faces = [face for nome in nomes for face in grupos[nome]]
    caminho = os.path.join(destino, "casa_{}_telhado_unificado.stl".format(casa))
    geom.ExportSTL(geom.MakeCompound(faces), caminho, 0.001, False)
    if not os.path.isfile(caminho):
        raise RuntimeError("telhado unificado nao exportado: " + caminho)
with open(os.path.join(destino, "manifesto_superficies_salome.json"), "w") as f:
    json.dump({"sha256_brep_cad": inventario["brep"]["sha256"],
               "superficies": superficies}, f, indent=2, sort_keys=True)
    f.write("\n")
print("Exportados {} grupos externos por assinatura CAD".format(len(grupos)))

"""Extrai do CAD E4 o volume de ar externo identificado no inventario.

SALOME_E4_SAIDA deve apontar para um diretorio existente, sem o BREP de saida.
Executar com salome start -t extrai_ar_externo.py.
"""
import hashlib
import json
import os

import salome
salome.salome_init()
from salome.geom import geomBuilder

raiz = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
artefatos = os.path.join(raiz, "geometria", "cad_salome_e4", "artefatos")
brep = os.path.join(artefatos, "e4_casas_cad.brep")
with open(os.path.join(artefatos, "inventario_estrutural.json")) as f:
    inventario = json.load(f)
with open(brep, "rb") as f:
    digest = hashlib.sha256(f.read()).hexdigest()
if digest != inventario["brep"]["sha256"]:
    raise RuntimeError("BREP nao corresponde ao inventario estrutural")
esperados = [v for v in inventario["volumes"] if v["rotulo"] == "fluido"]
if len(esperados) != 1:
    raise RuntimeError("inventario deve conter exatamente um volume fluido externo")
esperado = esperados[0]
saida_dir = os.environ.get("SALOME_E4_SAIDA")
if not saida_dir or not os.path.isdir(saida_dir):
    raise RuntimeError("SALOME_E4_SAIDA deve indicar diretorio existente")
saida = os.path.join(saida_dir, "ar_externo_e4.brep")
if os.path.exists(saida):
    raise RuntimeError("destino ja existe: " + saida)

geom = geomBuilder.New()
particao = geom.ImportBREP(brep)
if not geom.CheckShape(particao):
    raise RuntimeError("BREP original invalido")


def igual(a, b):
    return abs(a - b) <= 1e-6 * max(1.0, abs(a), abs(b))


def confere(solido):
    return (
        igual(geom.BasicProperties(solido)[2], esperado["volume_m3"])
        and all(igual(a, b) for a, b in zip(
            geom.PointCoordinates(geom.MakeCDG(solido)), esperado["cdg"]))
        and all(igual(a, b) for a, b in zip(
            geom.BoundingBox(solido, True), esperado["bbox"]))
    )


solidos = geom.SubShapeAll(particao, geom.ShapeType["SOLID"])
selecionados = [s for s in solidos if confere(s)]
if len(selecionados) != 1:
    raise RuntimeError("assinatura do ar externo casou {} solidos".format(len(selecionados)))
ar = selecionados[0]
if not geom.CheckShape(ar):
    raise RuntimeError("volume de ar externo invalido")
geom.ExportBREP(ar, saida)
if not os.path.isfile(saida):
    raise RuntimeError("SALOME nao exportou " + saida)
reaberto = geom.ImportBREP(saida)
if not geom.CheckShape(reaberto) or not confere(reaberto):
    raise RuntimeError("BREP de ar externo exportado nao confere")
print("Ar exterior validado: {} m3; {}".format(esperado["volume_m3"], saida))

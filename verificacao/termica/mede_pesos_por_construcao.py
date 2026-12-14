#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Compara o peso geometrico por quadrante com o dono por construcao.

Para cada face de contorno de um patch ``<grupo>__zona__<ed>__<piso>__<zona>``
(ver ``geometria/malhas_cad_e4/dono_da_face.py``), calcula o peso que o metodo
geometrico atual (``quadrantes_superficie.fracoes``, corte da casa) atribuiria
e o confronta com o peso 1 da zona-dona. Mede quanta area o metodo geometrico
espalharia para fora da zona-dona.

Uso: mede_pesos_por_construcao.py <malha> <contrato> [saida.json]
  <malha>     caso OpenFOAM com constant/polyMesh
  <contrato>  constant/zonasTermicas.contrato (linhas ``corte``)
"""
from __future__ import print_function

import json
import os
import re
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
sys.path.insert(0, os.path.join(RAIZ, "geometria", "malhas_cad_e4"))
import dono_da_face
import identificadores_e4 as ids
import quadrantes_superficie as qs


def le_pontos(texto):
    corpo = texto.split("\n(", 1)[1]
    return [tuple(float(x) for x in m.split())
            for m in re.findall(r"\(([^()\n]+)\)", corpo)]


def le_faces(texto):
    return [[int(x) for x in m.split()] for m in re.findall(r"\n\d+\(([^)]*)\)", texto)]


def le_patches(texto):
    for m in re.finditer(r"\n    (\S+)\n    \{(.*?)\n    \}", texto, re.S):
        yield (m.group(1),
               int(re.search(r"startFace\s+(\d+)", m.group(2)).group(1)),
               int(re.search(r"nFaces\s+(\d+)", m.group(2)).group(1)))


def mede(malha, contrato):
    poly = os.path.join(malha, "constant", "polyMesh")
    with open(os.path.join(poly, "points")) as f:
        pontos = le_pontos(f.read())
    with open(os.path.join(poly, "faces")) as f:
        faces = le_faces(f.read())
    with open(os.path.join(poly, "boundary")) as f:
        patches = list(le_patches(f.read()))
    cortes = {}
    with open(contrato) as f:
        for linha in f:
            p = linha.split()
            if p and p[0] == "corte":
                cortes[p[1]] = (float(p[2]), float(p[3]))
    total = {"faces": 0, "faces_divididas": 0, "faces_dono_diferente_da_maioria": 0,
             "area_m2": 0.0, "area_fora_da_zona_dona_m2": 0.0}
    por_patch = {}
    for nome, inicio, n in patches:
        info = dono_da_face.zona_do_patch(nome) if nome.startswith("casa_") else None
        if info is None or info[1] is None:
            continue
        grupo, zona = info
        quadrante = ids.QUADRANTES.index(zona.split("/")[-1])
        corte = cortes[grupo.split("_")[1]]
        for i in range(inicio, inicio + n):
            vertices = [pontos[k] for k in faces[i]]
            pesos = qs.fracoes(vertices, corte[0], corte[1])
            area = sum(qs.area(t) for t in qs.triangula(vertices))
            fora = area * (1.0 - pesos[quadrante])
            total["faces"] += 1
            total["area_m2"] += area
            total["area_fora_da_zona_dona_m2"] += fora
            total["faces_divididas"] += max(pesos) < 1.0 - 1e-9
            total["faces_dono_diferente_da_maioria"] += pesos.index(max(pesos)) != quadrante
            registro = por_patch.setdefault(nome, [0, 0.0])
            registro[0] += 1
            registro[1] += fora
    total["fracao_area_fora_da_zona_dona"] = (
        total["area_fora_da_zona_dona_m2"] / total["area_m2"] if total["area_m2"] else 0.0)
    pior = sorted(((v[1], k) for k, v in por_patch.items()), reverse=True)[:5]
    total["patches_com_maior_area_fora"] = [{"patch": k, "area_fora_m2": a} for a, k in pior]
    total["patches_por_construcao"] = len(por_patch)
    return total


def main():
    if len(sys.argv) not in (3, 4):
        raise SystemExit(__doc__)
    resultado = mede(sys.argv[1], sys.argv[2])
    texto = json.dumps(resultado, indent=1, sort_keys=True)
    print(texto)
    if len(sys.argv) == 4:
        with open(sys.argv[3], "w") as f:
            f.write(texto + "\n")


if __name__ == "__main__":
    main()

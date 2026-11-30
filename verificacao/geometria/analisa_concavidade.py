#!/usr/bin/env python3
"""Diagnostica o conjunto concaveCells do checkMesh v2606 em malha ASCII."""
import collections
import json
import math
import os
import re
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(ROOT, "malha"))
import confere_malha as cm


def lista_rotulos(caminho):
    with open(caminho) as f:
        texto = f.read()
    m = re.search(r"\n\s*(\d+)\s*\(([^()]*)\)", texto, re.S)
    if not m:
        raise ValueError("lista ausente: " + caminho)
    valores = [int(x) for x in m.group(2).split()]
    if len(valores) != int(m.group(1)):
        raise ValueError("contagem inconsistente: " + caminho)
    return valores


def menos(a, b):
    return tuple(x - y for x, y in zip(a, b))


def cruz(a, b):
    return (a[1]*b[2] - a[2]*b[1], a[2]*b[0] - a[0]*b[2],
            a[0]*b[1] - a[1]*b[0])


def produto(a, b):
    return sum(x*y for x, y in zip(a, b))


def geometria_face(pontos, face):
    ps = [pontos[i] for i in face]
    media = tuple(sum(p[k] for p in ps)/len(ps) for k in range(3))
    normal = [0.0, 0.0, 0.0]
    centro = [0.0, 0.0, 0.0]
    area = 0.0
    for a, b in zip(ps, ps[1:] + ps[:1]):
        v = cruz(menos(a, media), menos(b, media))
        peso = math.sqrt(produto(v, v))
        area += peso
        for k in range(3):
            normal[k] += v[k]
            centro[k] += peso * (a[k] + b[k] + media[k]) / 3.0
    modulo = math.sqrt(produto(normal, normal))
    if not area or not modulo:
        raise ValueError("face com area nula")
    return (tuple(x / area for x in centro),
            tuple(x / modulo for x in normal))


def diagnostica(caso):
    pm = os.path.join(caso, "constant", "polyMesh")
    pontos = cm.le_pontos(pm)
    faces = cm.le_todas_as_faces(pm)
    owner = lista_rotulos(os.path.join(pm, "owner"))
    neighbour = lista_rotulos(os.path.join(pm, "neighbour"))
    ids = set(lista_rotulos(os.path.join(pm, "sets", "concaveCells")))
    if len(owner) != len(faces):
        raise ValueError("owner e faces inconsistentes")
    adj = {i: [] for i in ids}
    for i, celula in enumerate(owner):
        if celula in adj:
            adj[celula].append(i)
    for i, celula in enumerate(neighbour):
        if celula in adj:
            adj[celula].append(i)
    geometrias = {i: geometria_face(pontos, faces[i])
                  for ff in adj.values() for i in ff}
    contagem = collections.Counter()
    por_faces = collections.Counter()
    desvios = []
    for celula, ff in adj.items():
        por_faces[str(len(ff))] += 1
        maior = (-float("inf"), 0.0)
        for i in ff:
            centro, normal = geometrias[i]
            if owner[i] != celula:
                normal = tuple(-x for x in normal)
            for j in ff:
                if i == j:
                    continue
                v = menos(geometrias[j][0], centro)
                tamanho = math.sqrt(produto(v, v))
                distancia = produto(v, normal)
                cos = distancia / tamanho if tamanho else 0
                if cos > maior[0]:
                    maior = (cos, distancia)
        if maior[0] <= -1e-6:
            contagem["nao_reproduzidas"] += 1
        elif maior[0] <= 1e-6:
            contagem["planar_mais_menos_1e-6"] += 1
        else:
            contagem["lado_positivo_acima_1e-6"] += 1
        desvios.append(maior[1])
    adjacentes = {}
    for nome, inicio, n in cm.le_boundary(pm):
        quant = sum(1 for i in range(inicio, inicio+n) if owner[i] in ids)
        if quant:
            adjacentes[nome] = quant
    desvios.sort()
    return {"celulas_total": cm.le_ncells(pm), "marcadas": len(ids),
            "tipos_por_numero_de_faces": dict(por_faces),
            "classificacao_coseno": dict(contagem),
            "maior_distancia_normal_m": max(desvios),
            "mediana_distancia_normal_m": desvios[len(desvios)//2],
            "faces_de_contorno_em_celulas_marcadas": adjacentes}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("uso: analisa_concavidade.py CASO")
    print(json.dumps(diagnostica(sys.argv[1]), indent=2, sort_keys=True))

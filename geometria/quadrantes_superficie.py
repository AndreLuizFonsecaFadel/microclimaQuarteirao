#!/usr/bin/env python3
"""Fracoes de area das faces em quatro quadrantes por recorte geometrico."""
import math


def area(poligono):
    if len(poligono) < 3:
        return 0.0
    origem = poligono[0]
    total = 0.0
    for i in range(1, len(poligono) - 1):
        a = [poligono[i][j] - origem[j] for j in range(3)]
        b = [poligono[i + 1][j] - origem[j] for j in range(3)]
        cruz = (a[1] * b[2] - a[2] * b[1],
                a[2] * b[0] - a[0] * b[2],
                a[0] * b[1] - a[1] * b[0])
        total += 0.5 * math.sqrt(sum(x * x for x in cruz))
    return total


def recorta(poligono, eixo, limite, lado):
    if not poligono:
        return []
    saida = []
    anterior = poligono[-1]
    dentro_anterior = lado * (anterior[eixo] - limite) >= 0
    for atual in poligono:
        dentro_atual = lado * (atual[eixo] - limite) >= 0
        if dentro_atual != dentro_anterior:
            frac = (limite - anterior[eixo]) / (atual[eixo] - anterior[eixo])
            saida.append(tuple(anterior[i] + frac * (atual[i] - anterior[i])
                               for i in range(3)))
        if dentro_atual:
            saida.append(atual)
        anterior, dentro_anterior = atual, dentro_atual
    return saida


def triangula(vertices):
    normal = [0.0, 0.0, 0.0]
    for i, p in enumerate(vertices):
        q = vertices[(i + 1) % len(vertices)]
        normal[0] += p[1] * q[2] - p[2] * q[1]
        normal[1] += p[2] * q[0] - p[0] * q[2]
        normal[2] += p[0] * q[1] - p[1] * q[0]
    eixo = max(range(3), key=lambda i: abs(normal[i]))
    eixos = [i for i in range(3) if i != eixo]
    pontos = [(p[eixos[0]], p[eixos[1]]) for p in vertices]

    def cruz(a, b, c):
        return ((b[0] - a[0]) * (c[1] - a[1]) -
                (b[1] - a[1]) * (c[0] - a[0]))

    soma = sum(pontos[i][0] * pontos[(i + 1) % len(pontos)][1] -
               pontos[(i + 1) % len(pontos)][0] * pontos[i][1]
               for i in range(len(pontos)))
    if abs(soma) < 1e-14:
        raise ValueError("face com projecao degenerada")
    sinal = 1 if soma > 0 else -1
    eps = 1e-12 * abs(soma)
    indices = list(range(len(vertices)))
    triangulos = []
    while len(indices) > 3:
        for pos, atual in enumerate(indices):
            anterior = indices[pos - 1]
            seguinte = indices[(pos + 1) % len(indices)]
            a, b, c = pontos[anterior], pontos[atual], pontos[seguinte]
            if sinal * cruz(a, b, c) <= eps:
                continue
            if any(
                    sinal * cruz(a, b, pontos[k]) >= -eps and
                    sinal * cruz(b, c, pontos[k]) >= -eps and
                    sinal * cruz(c, a, pontos[k]) >= -eps
                    for k in indices if k not in (anterior, atual, seguinte)):
                continue
            triangulos.append((vertices[anterior], vertices[atual], vertices[seguinte]))
            del indices[pos]
            break
        else:
            raise ValueError("face nao triangulavel: degenerada ou auto-intersectante")
    triangulos.append(tuple(vertices[i] for i in indices))
    return triangulos


def fracoes(vertices, x_centro, y_centro):
    if (len(vertices) < 3 or
            not all(math.isfinite(x) for p in vertices for x in p) or
            not math.isfinite(x_centro) or not math.isfinite(y_centro)):
        raise ValueError("geometria invalida")
    triangulos = triangula(vertices)
    total = sum(area(tri) for tri in triangulos)
    if total <= 0:
        raise ValueError("face com area nula")
    areas = [0.0] * 4
    for tri in triangulos:
        for ix, sx in enumerate((-1, 1)):
            for iy, sy in enumerate((-1, 1)):
                parte = recorta(recorta(tri, 0, x_centro, sx), 1, y_centro, sy)
                areas[2 * ix + iy] += area(parte)
    soma = sum(areas)
    if not math.isclose(soma, total, rel_tol=1e-8, abs_tol=1e-12):
        raise ValueError("face degenerada sobre plano de corte ou area inconsistente")
    return [a / soma for a in areas]

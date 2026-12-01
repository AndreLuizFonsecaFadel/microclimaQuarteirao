#!/usr/bin/env python3
"""Geometria da rosa no plano x=leste, y=norte."""
import math


CARDINAIS = ((0, 1, "N"), (1, 0, "L"), (0, -1, "S"), (-1, 0, "O"))


def vertices_rosa(x, y, raio):
    vertices = []
    for i in range(16):
        angulo = math.pi * i / 8.0
        comprimento = raio * (1.0 if i % 4 == 0 else 0.65 if i % 2 == 0 else 0.18)
        vertices.append((x + comprimento * math.cos(angulo),
                         y + comprimento * math.sin(angulo)))
    return vertices


def desenha_2d(eixo, centro, raio):
    from matplotlib.patches import Polygon
    x, y = centro
    eixo.add_patch(Polygon(vertices_rosa(x, y, raio), closed=True,
                           facecolor="white", edgecolor="black",
                           linewidth=1.0, alpha=0.85, zorder=10))
    for dx, dy, letra in CARDINAIS:
        eixo.text(x + dx * raio * 1.3, y + dy * raio * 1.3, letra,
                  ha="center", va="center", fontsize=10, fontweight="bold",
                  color="black", zorder=11)

#!/usr/bin/env python3
"""Classifica as 'Concave cells (using face planes)' do checkMesh (D53).

Uso (dentro do ambiente v2606, no diretorio do cenario):
    checkMesh -allGeometry -allTopology -writeSets vtk
    python3 malha/analisa_concave.py familias/quarteirao/cenarios/<E>

O teste do OpenFOAM marca a celula quando o centro de OUTRA face dela cai do
lado de fora, ou no proprio plano, de uma face (primitiveMeshCheck.C,
checkConcaveCells: "Concave or planar face"). Faces coplanares da mesma celula,
que o refino cria ao dividir uma face grande contra vizinhos menores, dao
cos = 0 e sao marcadas sem que a celula seja reentrante. Aqui se mede o cos de
cada celula marcada: ~0 e coplanar; positivo e reentrancia de verdade.
Le o polyMesh ASCII; precisa de numpy.
"""
import re
import sys
from collections import Counter

import numpy as np


def blocos(path):
    txt = open(path).read()
    m = re.search(r"\n(\d+)\s*\n\(", txt)
    body = txt[m.end():]
    return body[:body.rindex("\n)")]


def inteiros(path):
    return [int(v) for v in blocos(path).split()]


def centro_area(pts, f):
    # mesmo calculo do OpenFOAM: triangulos em torno da media dos vertices
    p = pts[f]
    c0 = p.mean(axis=0)
    soma_a, soma_ac, soma_n = 0.0, np.zeros(3), np.zeros(3)
    for i in range(len(f)):
        a, b = p[i], p[(i + 1) % len(f)]
        n = np.cross(b - a, c0 - a)
        area = np.linalg.norm(n)
        soma_n += n
        soma_a += area
        soma_ac += area * (a + b + c0) / 3.0
    return soma_ac / soma_a, 0.5 * soma_n


def main():
    base = sys.argv[1] + "/constant/polyMesh/"
    pts = np.array([[float(v) for v in l.strip("()").split()]
                    for l in blocos(base + "points").split("\n") if l.strip()])
    faces = [[int(v) for v in re.match(r"\d+\((.*)\)", l.strip()).group(1).split()]
             for l in blocos(base + "faces").split("\n") if l.strip()]
    own, nei = inteiros(base + "owner"), inteiros(base + "neighbour")
    sel, nivel = inteiros(base + "sets/concaveCells"), inteiros(base + "cellLevel")

    cfaces = {}
    for i, o in enumerate(own):
        cfaces.setdefault(o, []).append(i)
    for i, n in enumerate(nei):
        cfaces.setdefault(n, []).append(i)
    viz = {}
    for o, n in zip(own, nei):
        viz.setdefault(o, set()).add(n)
        viz.setdefault(n, set()).add(o)

    print("celulas {}  marcadas {}".format(len(nivel), len(sel)))
    todas, marc = Counter(nivel), Counter(nivel[c] for c in sel)
    for lv in sorted(todas):
        print("  nivel {}: {} celulas, {} marcadas ({:.1f} %)".format(
            lv, todas[lv], marc.get(lv, 0), 100.0 * marc.get(lv, 0) / todas[lv]))
    dif = sum(1 for c in sel if any(nivel[v] != nivel[c] for v in viz.get(c, ())))
    print("marcadas com vizinho de nivel diferente: {}; so vizinhos do mesmo nivel: {}".format(
        dif, len(sel) - dif))

    vals = []
    for c in sel:
        cf = {i: centro_area(pts, faces[i]) for i in cfaces[c]}
        pior = -9.0
        for i, (ci, ai) in cf.items():
            n = ai / np.linalg.norm(ai)
            if own[i] != c:
                n = -n
            for j, (cj, _) in cf.items():
                if j != i:
                    d = cj - ci
                    pior = max(pior, float((d / np.linalg.norm(d)).dot(n)))
        vals.append((pior, c))
    vals.sort(reverse=True)
    v = np.array([x[0] for x in vals])
    print("celulas marcadas por cos (0 = coplanar, >0 = reentrante):")
    for lim in (1e-6, 1e-4, 1e-3, 1e-2, 0.05, 0.1):
        print("  cos > {:g}: {}".format(lim, int((v > lim).sum())))
    print("10 piores (cos, celula, nivel, centro medio das faces):")
    for pior, c in vals[:10]:
        ctr = np.mean([centro_area(pts, faces[i])[0] for i in cfaces[c]], axis=0)
        print("  {:.3f}  {}  nivel {}  {}".format(pior, c, nivel[c], np.round(ctr, 1).tolist()))


if __name__ == "__main__":
    main()

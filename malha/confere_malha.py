#!/usr/bin/env python3
"""Confere a malha grosseira de cada cenario contra a geometria (Fase 2, D49).

Python 3.6, so stdlib. Le constant/polyMesh em ASCII (sem rodar OpenFOAM) e grava
familias/quarteirao/cenarios/<E>/malha.json com:
  celulas, volume da malha x esperado, area por patch x area do STL,
  patches presentes x esperados, MD5 do blockMeshDict e pontos fora da caixa de refino
  de nivel 3 iguais aos do E0a (o que prova a malha comum longe das casas).

Uso: python3 malha/confere_malha.py [E0a E0b E1 E2 E3 E4]   (sem argumento = os 6)
"""
import hashlib
import json
import os
import re
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
import gera_geometria as gg  # noqa: E402
sys.path.insert(0, os.path.join(RAIZ, "malha"))
import gera_malha as gm  # noqa: E402

CAMPO = re.compile(r"\(([^()]*)\)")


def pasta_do(cenario):
    return os.path.join(RAIZ, "familias", "quarteirao", "cenarios", cenario)


def le_pontos(pm):
    with open(os.path.join(pm, "points")) as f:
        texto = f.read()
    corpo = texto[texto.index("\n(") + 2:]
    pts = []
    for m in CAMPO.finditer(corpo):
        v = m.group(1).split()
        if len(v) == 3:
            pts.append((float(v[0]), float(v[1]), float(v[2])))
    return pts


def le_todas_as_faces(pm):
    with open(os.path.join(pm, "faces")) as f:
        texto = f.read()
    corpo = texto[texto.index("\n(") + 2:]
    return [[int(i) for i in g.split()] for g in re.findall(r"\d+\(([^()]*)\)", corpo)]


def le_boundary(pm):
    with open(os.path.join(pm, "boundary")) as f:
        texto = f.read()
    saida = []
    for m in re.finditer(r"\n\s*(\w+)\s*\{([^}]*)\}", texto):
        corpo = m.group(2)
        n = re.search(r"nFaces\s+(\d+)", corpo)
        s = re.search(r"startFace\s+(\d+)", corpo)
        if n and s:
            saida.append((m.group(1), int(s.group(1)), int(n.group(1))))
    return saida


def le_ncells(pm):
    with open(os.path.join(pm, "owner")) as f:
        cab = f.read(2000)
    return int(re.search(r"nCells:(\d+)", cab).group(1))


def area_e_momento(pts, face):
    """Area e integral de (centroide . area_vetor) da face, por leque a partir do 1o vertice."""
    p0 = pts[face[0]]
    area = 0.0
    mom = 0.0
    for i in range(1, len(face) - 1):
        a, b, c = p0, pts[face[i]], pts[face[i + 1]]
        u = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
        w = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
        n = (0.5 * (u[1] * w[2] - u[2] * w[1]), 0.5 * (u[2] * w[0] - u[0] * w[2]), 0.5 * (u[0] * w[1] - u[1] * w[0]))
        cen = ((a[0] + b[0] + c[0]) / 3.0, (a[1] + b[1] + c[1]) / 3.0, (a[2] + b[2] + c[2]) / 3.0)
        area += (n[0] ** 2 + n[1] ** 2 + n[2] ** 2) ** 0.5
        mom += cen[0] * n[0] + cen[1] * n[1] + cen[2] * n[2]
    return area, mom


def md5(caminho):
    h = hashlib.md5()
    with open(caminho, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def fora_da_caixa(pts, cx):
    """Pontos fora da caixa, em malha de 0,5 m: o snap desloca os pontos longe das casas
    (medido em E4: ate 6 cm a mais de 12 m da caixa de nivel 3), entao coordenada exata nao serve."""
    lo, hi = cx["min"], cx["max"]
    chaves = (tuple(round(v * 2.0) / 2.0 for v in q) for q in pts)
    return set(k for k in chaves
               if not (lo[0] <= k[0] <= hi[0] and lo[1] <= k[1] <= hi[1] and lo[2] <= k[2] <= hi[2]))


def confere(cenario, p, pm_par, pontos_e0a):
    pasta = pasta_do(cenario)
    pm = os.path.join(pasta, "constant", "polyMesh")
    dim = gg.dimensoes(p)
    todas = gg.le_casas()
    casas = [gg.casa_geometria(n, todas[n], p, dim) for n in gg.CASAS_POR_CENARIO[cenario]]
    geo = json.load(open(os.path.join(pasta, "geometria.json")))

    pts = le_pontos(pm)
    todas_faces = le_todas_as_faces(pm)
    patches = {}
    volume3 = 0.0
    for nome, inicio, n in le_boundary(pm):
        area = 0.0
        for face in todas_faces[inicio:inicio + n]:
            a, m = area_e_momento(pts, face)
            area += a
            volume3 += m
        patches[nome] = {"faces": n, "area_m2": round(area, 3)}
    volume = volume3 / 3.0

    (x0, x1), (y0, y1), (z0, z1) = dim["x"], dim["y"], dim["z"]
    vol_esperado = (x1 - x0) * (y1 - y0) * (z1 - z0) - sum(
        v["medido_m3"] for v in geo["conferencia_de_volume_por_casa"].values())

    esperados = ["terreno_grama", "topo", "sul", "norte", "oeste", "leste"]
    if cenario != "E0a":
        esperados += ["rua_asfalto", "calcada"]
    for c in casas:
        esperados += ["casa_{}_paredes".format(c["nome"]),
                      "casa_{}_{}".format(c["nome"], c["parte_cobertura"]),
                      "garagem_" + c["nome"]]

    areas = {}
    for nome, d in patches.items():
        ref = geo["superficies"].get(nome, {}).get("area_m2")
        areas[nome] = {"faces": d["faces"], "malha_m2": d["area_m2"], "stl_m2": ref}
        if ref:
            areas[nome]["variacao_pct"] = round(100.0 * (d["area_m2"] - ref) / ref, 2)

    caixa3 = [c for c in gm.caixas_de_refino(pm_par, dim) if c["nivel"] == 3][0]
    diferentes = None
    fora = fora_da_caixa(pts, caixa3)
    if pontos_e0a is not None:
        diferentes = len(fora ^ pontos_e0a)

    saida = {
        "cenario": cenario,
        "gerado_por": "malha/confere_malha.py",
        "celulas": le_ncells(pm),
        "pontos": len(pts),
        "volume_malha_m3": round(volume, 1),
        "volume_esperado_m3": round(vol_esperado, 1),
        "volume_variacao_pct": round(100.0 * (volume - vol_esperado) / vol_esperado, 3),
        "patches_faltando": sorted(set(esperados) - set(patches)),
        "patches_a_mais": sorted(set(patches) - set(esperados)),
        "patches": areas,
        "md5_blockMeshDict": md5(os.path.join(pasta, "system", "blockMeshDict")),
        "pontos_fora_da_caixa_nivel3": len(fora),
        "pontos_fora_da_caixa_nivel3_diferentes_do_E0a": diferentes,
    }
    with open(os.path.join(pasta, "malha.json"), "w") as f:
        json.dump(saida, f, indent=2, sort_keys=True)
        f.write("\n")
    return saida, fora


def main():
    alvos = sys.argv[1:] or list(gg.CENARIOS)
    p = gg.le_parametros()
    pm_par = gm.le_json("malha", "parametros_malha.json")
    dim = gg.dimensoes(p)
    caixa3 = [c for c in gm.caixas_de_refino(pm_par, dim) if c["nivel"] == 3][0]
    pontos_e0a = fora_da_caixa(le_pontos(os.path.join(pasta_do("E0a"), "constant", "polyMesh")), caixa3)
    md5s = set()
    ok = True
    print("{:5s} {:>8s} {:>12s} {:>9s} {:>9s}  {}".format("caso", "celulas", "volume m3", "var vol %", "pts dif.", "patches"))
    for c in alvos:
        r, _ = confere(c, p, pm_par, pontos_e0a)
        md5s.add(r["md5_blockMeshDict"])
        falta = r["patches_faltando"] + r["patches_a_mais"]
        ok = ok and not falta and r["pontos_fora_da_caixa_nivel3_diferentes_do_E0a"] == 0
        print("{:5s} {:8d} {:12.1f} {:9.3f} {:9d}  {}".format(
            c, r["celulas"], r["volume_malha_m3"], r["volume_variacao_pct"],
            r["pontos_fora_da_caixa_nivel3_diferentes_do_E0a"], "ok" if not falta else "FALTA/SOBRA " + str(falta)))
    print("blockMeshDict distintos entre os cenarios: {}".format(len(md5s)))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
